"""Local voice synthesis, word alignment, original effects and ASS captions."""

from difflib import SequenceMatcher
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import wave

import numpy as np


RATE = 24000
FPS = 30
VOICES = {'narrator': 'am_eric', 'left': 'am_eric', 'right': 'af_bella'}
VOICE_BLENDS = {}
VOICE_PITCH = {'narrator': 1.18, 'left': 1.18}  # Lift bright male narrator & lead to ~182 Hz viral pace


def write_wav(path, samples):
    with wave.open(str(path), 'wb') as file:
        file.setparams((1, 2, RATE, 0, 'NONE', ''))
        file.writeframes((samples.clip(-1, 1) * 32767).astype('<i2').tobytes())


def read_wav(path):
    with wave.open(str(path), 'rb') as file:
        if file.getparams()[:3] != (1, 2, RATE):
            raise ValueError('Expected mono PCM at 24 kHz')
        return np.frombuffer(file.readframes(file.getnframes()), dtype='<i2').astype(np.float32) / 32768


def align_words(text, transcript, length):
    words = text.split()
    normalize = lambda s: re.sub(r'\W', '', s.casefold())
    match = SequenceMatcher(None, [normalize(w) for w in words],
                            [normalize(w[0]) for w in transcript], autojunk=False)
    starts = {i + j: transcript[k + j][1] for i, k, n in match.get_matching_blocks() for j in range(n)}
    ends = {i + j: transcript[k + j][2] for i, k, n in match.get_matching_blocks() for j in range(n)}
    if len(starts) < max(1, math.ceil(len(words) * .50)):
        weights = np.array([max(2, len(normalize(word))) + (4 if word[-1] in '.?!' else 0)
                            for word in words])
        edges = np.r_[0, np.cumsum(weights)] * length / weights.sum()
        return [[word, round(float(edges[i]), 4), round(float(edges[i + 1]), 4)]
                for i, word in enumerate(words)], 'estimated'

    timings = []
    for i, word in enumerate(words):
        before = max((k for k in ends if k < i), default=-1)
        after = min((k for k in starts if k > i), default=len(words))
        left, right = ends.get(before, 0), starts.get(after, length)
        span = max(0, right - left) / max(1, after - before - 1)
        start = starts.get(i, left + (i - before - 1) * span)
        end = ends.get(i, start + span)
        start = min(length, max(start, timings[-1][2] if timings else 0))
        end = min(length, max(start, end))
        timings.append([word, round(start, 4), round(end, 4)])
    return timings, 'whisper'


def _find_ffmpeg(home):
    """Locate ffmpeg for clean formant-preserving pitch shifts."""
    override = os.getenv('SHORTFORGE_FFMPEG')
    if override:
        return str(Path(override).expanduser().resolve())
    on_path = shutil.which('ffmpeg')
    if on_path:
        return on_path
    suffix = '.exe' if os.name == 'nt' else ''
    filename = f'ffmpeg{suffix}'
    for pattern in (f'*/*/{filename}', f'*/{filename}'):
        for path in sorted((Path(home) / 'tools').glob(pattern), reverse=True):
            return str(path)
    return None


class Voice:
    def __init__(self, home):
        from kokoro_onnx import Kokoro

        self.tts = Kokoro(str(home / 'voices/kokoro-v1.0.int8.onnx'), str(home / 'voices/voices-v1.0.bin'))
        self.ffmpeg = _find_ffmpeg(home)
        self.aligner = None
        if (home / 'voice-alignment/model.bin').is_file():
            from faster_whisper import WhisperModel

            self.aligner = WhisperModel(str(home / 'voice-alignment'), device='cpu', compute_type='int8',
                                        cpu_threads=4, local_files_only=True)

    def _voice(self, speaker):
        if speaker in VOICE_BLENDS and hasattr(self.tts, 'get_voice_style'):
            try:
                styles = getattr(self.tts, 'get_voices', lambda: ())()
                recipe = VOICE_BLENDS[speaker]
                if not styles or all(name in styles for name, _ in recipe):
                    return sum(weight * self.tts.get_voice_style(name) for name, weight in recipe)
            except (KeyError, ValueError, TypeError, AttributeError):
                pass
        return VOICES[speaker]

    def _pitch_shift(self, raw, speaker, folder):
        factor = VOICE_PITCH.get(speaker, 1.0)
        ff = getattr(self, 'ffmpeg', None)
        if not ff or abs(factor - 1.0) <= 1e-3:
            return raw
        src = folder / 'voice.raw.wav'
        dst = folder / 'voice.shifted.wav'
        try:
            write_wav(src, raw)
            subprocess.run(
                [ff, '-hide_banner', '-v', 'error', '-y', '-i', str(src), '-ac', '1', '-ar', str(RATE),
                 '-af', f'rubberband=pitch={factor:.3f}:formant=preserved', str(dst)],
                check=True, capture_output=True, timeout=15,
            )
            return read_wav(dst)
        except (OSError, subprocess.SubprocessError, ValueError):
            return raw
        finally:
            src.unlink(missing_ok=True)
            dst.unlink(missing_ok=True)

    def synthesize(self, shot, folder, seed, first, last):
        if shot.speaker == 'none':
            frames = max(15, math.ceil(shot.blocking.hold * FPS))
            energy = np.zeros(frames)
            write_wav(folder / 'mix.wav', effects(frames * (RATE // FPS), shot, seed, energy, first, last))
            return {'frames': frames, 'energy': energy.tolist(), 'words': [], 'timing': 'silent beat'}
        raw, rate = self.tts.create(shot.text, voice=self._voice(shot.speaker), speed=SPEECH_SPEED, lang='en-us')
        if rate != RATE or raw.size < RATE // 5:
            raise RuntimeError('Kokoro returned unusable dialogue')
        loud = np.flatnonzero(np.abs(raw) > .007)
        if not loud.size:
            raise RuntimeError('Kokoro returned silent dialogue')
        raw = raw[max(0, loud[0] - 600):loud[-1] + 800]
        raw = self._pitch_shift(raw, shot.speaker, folder)
        raw = raw * (.61 / max(.23, float(np.max(np.abs(raw)))))
        voice_path = folder / 'voice.wav'
        write_wav(voice_path, raw)
        transcript = []
        if self.aligner:
            indices = np.arange(round(len(raw) * 16000 / RATE)) * (RATE / 16000)
            speech_16k = np.interp(indices, np.arange(len(raw)), raw).astype(np.float32)
            segments, _ = self.aligner.transcribe(speech_16k, language='en', beam_size=2,
                                                  word_timestamps=True, condition_on_previous_text=False)
            transcript = [(word.word.strip(), word.start, word.end)
                          for part in segments for word in (part.words or [])]
        words, timing = align_words(shot.text, transcript, len(raw) / RATE)
        lead = .05 if first else .03
        tail = .50 if last else .05
        if shot.blocking:
            tail += shot.blocking.hold
        frames = max(39, math.ceil((len(raw) / RATE + lead + tail) * FPS))
        samples_per_frame = RATE // FPS
        total = frames * samples_per_frame
        voice = np.zeros(total, dtype=np.float32)
        begin = round(lead * RATE)
        voice[begin:begin + len(raw)] = raw
        energy = np.sqrt(np.mean(voice.reshape(frames, samples_per_frame) ** 2, axis=1))
        bed = effects(total, shot, seed, energy, first, last)
        write_wav(folder / 'mix.wav', voice + bed)
        return {
            'frames': frames,
            'energy': np.round(np.clip(energy * 9, 0, 1), 3).tolist(),
            'words': [[word, round(start + lead, 4), round(end + lead, 4)] for word, start, end in words],
            'timing': timing,
        }


def effects(total, shot, seed, energy, first, last):
    rng = np.random.default_rng(seed)
    time = np.arange(total) / RATE
    if shot.blocking:
        return location_sound(shot.blocking.sound, time, energy, rng)
    # The low ambient chord and all transient effects are synthesized from scratch.
    freqs = (110, 164.81, 220) if shot.prop != 'cloud' else (130.81, 196, 261.63)
    bed = sum(np.sin(2 * np.pi * f * time + i) * .005 for i, f in enumerate(freqs))
    if shot.prop == 'cloud':
        soft = np.convolve(rng.uniform(-1, 1, total), np.ones(21) / 21, mode='same')
        bed += soft * .014
    ramp = np.minimum(np.minimum(time * 8, (time[-1] - time) * 8), 1)
    bed *= ramp
    if shot.action in ('offer', 'press', 'reveal') or last or first:
        start = .055 if first else (time[-1] - .64 if last else time[-1] * .57)
        pitch = {'bird': 620, 'cloud': 104, 'bell': 930, 'ticket': 479}.get(shot.prop, 395)
        t = np.maximum(0, time - start)
        envelope = (1 - np.exp(-t * 325)) * np.exp(-t * (5 if last else 12))
        effect = np.sin(2 * np.pi * t * pitch) + .43 * np.sin(2 * np.pi * t * pitch * 2.03)
        bed += .076 * effect * envelope
    duck = np.repeat(1 - .56 * np.clip(energy * 12, 0, 1), RATE // FPS)
    return bed * duck


def location_sound(cue, time, energy, rng):
    noise = rng.uniform(-1, 1, len(time))
    low = np.convolve(noise, np.ones(65) / 65, mode='same')
    swell = .55 + .45 * np.sin(time * 1.45 + .8)
    bed = (low * swell * .045 if cue in ('waves', 'wind', 'bell', 'footsteps')
           else low * .009 if cue != 'hush' else low * 0)
    if cue in ('bell', 'latch', 'chime'):
        start = time[-1] * (.40 if cue != 'latch' else .52)
        t = np.maximum(0, time - start)
        pitch = {'bell': 246, 'latch': 511, 'chime': 593}[cue]
        decay = {'bell': 2.9, 'latch': 21, 'chime': 4.4}[cue]
        envelope = (1 - np.exp(-t * 120)) * np.exp(-t * decay)
        partials = np.sin(t * pitch * math.tau) + .34 * np.sin(t * pitch * 2.17 * math.tau)
        bed += .090 * envelope * partials
        if cue == 'latch':
            bed += .22 * noise * envelope
    elif cue == 'footsteps':
        for start in np.arange(.14, max(.14, time[-1] - .12), .435):
            t = np.maximum(0, time - start)
            hit = (1 - np.exp(-t * 130)) * np.exp(-t * 28)
            bed += hit * (.05 * np.sin(t * 86 * math.tau) + low * .11)
    ramp = np.minimum(np.minimum(time * 12, (time[-1] - time) * 12), 1)
    return bed * ramp * np.repeat(1 - .36 * np.clip(energy * 9, 0, 1), RATE // FPS)


SPEECH_SPEED = 1.20  # short-form pace: crisp viral male narrator with zero dead air


def caption_groups(words):
    group = []
    for word in words:
        if group and (len(group) == 2 or len(' '.join(w[0] for w in group)) + len(word[0]) > 13):
            yield group
            group = []
        group.append(word)
        if word[0][-1] in '.!?':
            yield group
            group = []
    if group:
        yield group


def ass_time(value):
    centi = round(value * 100)
    seconds, centi = divmod(centi, 100)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02}:{seconds:02}.{centi:02}'


def captions(shot, words, width, height, title=None, chapter=None):
    accent = {'narrator': '9DEDD8', 'left': 'FFD380', 'right': '9DEDD8', 'none': 'FFD380'}[shot.speaker]
    if shot.blocking:
        accent = 'FFD380' if shot.speaker in ('narrator', 'left', 'none') else 'A1DCEB'
    color = accent[4:6] + accent[2:4] + accent[0:2]
    text_size = round(width * .090)
    stroke = max(4, round(width * .0095))
    heading_size = round(width * .048)
    start_x, start_y = round(width * .5), round(height * .68)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Arial,{text_size},&H00F5F3EE,&H00FFFFFF,&H00171413,&H66171413,-1,0,0,0,100,100,0,0,1,{stroke},{stroke // 2},2,10,10,10,1
Style: Chapter,Arial,{heading_size},&H00F5F3EE,&H00FFFFFF,&H00171413,&H80171413,-1,0,0,0,100,100,2,0,1,{stroke},{stroke // 2},7,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    if title:
        title = escape_ass(title.upper())
        prefix = escape_ass(chapter or 'SHORTFORGE ORIGINAL')
        tag = r'{\fad(190,220)\pos(' + f'{round(width * .10)},{round(height * .13)}' + ')}'
        label = r'{\c&H' + color + r'&\fs' + str(round(heading_size * .7)) + '}'
        line = tag + label + prefix + r'\N{\rChapter}' + title
        events.append(f'Dialogue: 1,0:00:00.00,0:00:02.70,Chapter,,0,0,0,,{line}')
    groups = list(caption_groups(words))
    for g_idx, group in enumerate(groups):
        next_start = groups[g_idx + 1][0][1] if g_idx + 1 < len(groups) else None
        for i, (_, start, end) in enumerate(group):
            until = group[i + 1][1] if i + 1 < len(group) else end + .055
            if next_start is not None:
                until = min(until, next_start - .002)
            if until - start < .018:
                continue
            tokens = [escape_ass(w[0]) for w in group]
            tokens[i] = r'{\1c&H' + color + '&}' + tokens[i] + r'{\1c&H00F5F3EE&}'
            position = r'{\pos(' + f'{start_x},{start_y}' + ')}'
            if i == 0:  # each new group pops in
                position += r'{\fscx118\fscy118\t(0,90,\fscx100\fscy100)}'
            line = position + ' '.join(tokens)
            events.append(f'Dialogue: 0,{ass_time(start)},{ass_time(until)},Caption,,0,0,0,,{line}')
    return header + '\n'.join(events) + '\n'


def escape_ass(text):
    return text.translate({ord('\\'): '／', ord('{'): '（', ord('}'): '）', ord('\n'): ' ', ord('\r'): ' '})

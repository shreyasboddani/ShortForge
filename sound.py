"""Local voice synthesis, word alignment, original effects and ASS captions."""

import asyncio
from difflib import SequenceMatcher
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import wave

import numpy as np


RATE = 24000
FPS = 30
VOICES = {'narrator': 'am_adam', 'left': 'am_adam', 'right': 'af_bella'}
VOICE_BLENDS = {
    'narrator': (('am_adam', .60), ('am_fenrir', .40)),
    'left': (('am_adam', .55), ('am_liam', .25), ('am_fenrir', .20)),
}
DEFAULT_VOICE_PRESET = 'adam_free'
ELEVENLABS_ADAM_ID = 'pNInz6obpgDQGcFmaJgB'
VOICE_PRESETS = {
    'adam_free': {
        'label': 'ElevenLabs Adam Style (Free Neural · Andrew Bright)',
        'backend': 'edge',
        'voices': {
            'narrator': ('en-US-AndrewMultilingualNeural', '+16%', '+5Hz'),
            'left': ('en-US-AndrewMultilingualNeural', '+16%', '+5Hz'),
            'right': ('en-US-AvaMultilingualNeural', '+14%', '+2Hz'),
        },
    },
    'adam_classic': {
        'label': 'ElevenLabs Adam Classic (Free Neural · Brian Deep)',
        'backend': 'edge',
        'voices': {
            'narrator': ('en-US-BrianMultilingualNeural', '+16%', '+2Hz'),
            'left': ('en-US-BrianMultilingualNeural', '+16%', '+2Hz'),
            'right': ('en-US-AvaMultilingualNeural', '+14%', '+2Hz'),
        },
    },
    'adam_high': {
        'label': 'TikTok Storyteller Bright (Free Neural · Guy Crisp)',
        'backend': 'edge',
        'voices': {
            'narrator': ('en-US-GuyNeural', '+16%', '+4Hz'),
            'left': ('en-US-GuyNeural', '+16%', '+4Hz'),
            'right': ('en-US-JennyNeural', '+14%', '+2Hz'),
        },
    },
    'local_kokoro': {
        'label': '100% Offline Local (Kokoro Adam + Fenrir Blend)',
        'backend': 'kokoro',
    },
    'elevenlabs': {
        'label': 'Official ElevenLabs API (Optional · Requires Your API Key)',
        'backend': 'elevenlabs',
        'voice_id': ELEVENLABS_ADAM_ID,
    },
}


def load_voice_settings(home):
    """Return configured narrator voice preset & optional ElevenLabs voice ID."""
    cfg = {'preset': DEFAULT_VOICE_PRESET, 'elevenlabs_voice_id': ELEVENLABS_ADAM_ID}
    path = Path(home) / 'voice.json' if home else None
    if path and path.is_file():
        try:
            saved = json.loads(path.read_text(encoding='utf-8-sig'))
            if isinstance(saved, dict):
                if saved.get('preset') in VOICE_PRESETS:
                    cfg['preset'] = saved['preset']
                if saved.get('elevenlabs_voice_id'):
                    cfg['elevenlabs_voice_id'] = str(saved['elevenlabs_voice_id']).strip()
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass
    override = os.getenv('SHORTFORGE_VOICE', '').strip()
    if override in VOICE_PRESETS:
        cfg['preset'] = override
    return cfg


def save_voice_settings(home, preset, elevenlabs_voice_id=ELEVENLABS_ADAM_ID):
    """Persist selected narrator preset locally outside Git."""
    if preset not in VOICE_PRESETS:
        raise ValueError(f'Unknown voice preset: {preset}')
    path = Path(home) / 'voice.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        'preset': preset,
        'elevenlabs_voice_id': (elevenlabs_voice_id or ELEVENLABS_ADAM_ID).strip(),
    }
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)
    return payload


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


_ONES = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen '
         'sixteen seventeen eighteen nineteen').split()
_TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()


def spell_number(n):
    """Spell 0-999 the way the scripts write numbers, so Whisper's "5" matches "five"."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10 - 2] + ('' if n % 10 == 0 else _ONES[n % 10])
    return _ONES[n // 100] + 'hundred' + ('' if n % 100 == 0 else spell_number(n % 100))


def align_strict(text, transcript, length):
    """Map the known script onto measured Whisper word spans.

    Whisper is only the clock: the script is already known, so ordinary mishearings ("at"/"it",
    "pass"/"passed") and merged tokens ("Nora's zero"/"norazero") take the heard word's measured span.
    A line is rejected when under 60% of its words are heard exactly or Whisper adds many extra words.
    """
    def clean(word):
        word = re.sub(r'\W', '', word.casefold())
        return spell_number(int(word)) if word.isdigit() and len(word) <= 3 else word
    source = text.split()
    target = [clean(token) for token in source]
    observed = [(clean(w), float(a), float(b)) for w, a, b in transcript if clean(w)]
    if not source or not observed:
        raise ValueError(f'No measured speech for {text!r}')
    spans, exact, extra = [None] * len(source), 0, []
    matcher = SequenceMatcher(None, target, [word for word, _, _ in observed], autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            for k in range(i2 - i1):
                spans[i1 + k] = observed[j1 + k][1:]
            exact += i2 - i1
        elif tag == 'insert':
            extra += [word for word, _, _ in observed[j1:j2]]
        elif tag == 'replace':
            if ''.join(target[i1:i2]) == ''.join(word for word, _, _ in observed[j1:j2]):
                exact += i2 - i1
            if i2 - i1 == j2 - j1:
                for k in range(i2 - i1):
                    spans[i1 + k] = observed[j1 + k][1:]
                continue
            start, end = observed[j1][1], observed[j2 - 1][2]
            weights = np.cumsum([0] + [max(1, len(target[i])) for i in range(i1, i2)])
            for k, i in enumerate(range(i1, i2)):
                spans[i] = (start + (end - start) * weights[k] / weights[-1],
                            start + (end - start) * weights[k + 1] / weights[-1])
    if exact < max(1, math.ceil(.6 * len(source))):
        heard = ' '.join(word for word, _, _ in observed)
        raise ValueError(f'Only {exact}/{len(source)} words heard exactly (heard {heard!r}) in {text!r}')
    if len(extra) > max(2, len(source) // 4):
        raise ValueError(f'Unexpected extra aligned speech {" ".join(extra)!r} in {text!r}')
    i = 0
    while i < len(source):  # words Whisper skipped share the gap between measured neighbours
        if spans[i] is not None:
            i += 1
            continue
        j = i
        while j < len(source) and spans[j] is None:
            j += 1
        left = spans[i - 1][1] if i else 0.
        right = spans[j][0] if j < len(source) else float(length)
        step = max(0., right - left) / (j - i)
        for k in range(i, j):
            spans[k] = (left + step * (k - i), left + step * (k - i + 1))
        i = j
    result = []
    for token, (start, end) in zip(source, spans):
        start = round(float(max(0., start, result[-1][2] if result else 0.)), 4)
        end = round(float(min(float(length), max(end, start + .01))), 4)
        if end <= start:
            raise ValueError(f'Empty measured interval for {token!r}')
        result.append([token, start, end])
    return result, 'whisper'


def _find_ffmpeg(home):
    """Locate ffmpeg for decoding neural audio streams to 24 kHz mono PCM."""
    override = os.getenv('SHORTFORGE_FFMPEG')
    if override:
        return str(Path(override).expanduser().resolve())
    on_path = shutil.which('ffmpeg')
    if on_path:
        return on_path
    if not home:
        return None
    suffix = '.exe' if os.name == 'nt' else ''
    filename = f'ffmpeg{suffix}'
    for pattern in (f'*/*/{filename}', f'*/{filename}'):
        for path in sorted((Path(home) / 'tools').glob(pattern), reverse=True):
            return str(path)
    return None


def _run_coro(factory):
    """Run an async coroutine cleanly even if the caller thread already has an event loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(factory())
    result, error = [], []

    def runner():
        try:
            result.append(asyncio.run(factory()))
        except BaseException as exc:  # pragma: no cover - thread boundary
            error.append(exc)

    import threading
    t = threading.Thread(target=runner, daemon=True)
    t.start()
    t.join()
    if error:
        raise error[0]
    return result[0]


def synthesize_preview(home, out_path, preset=None, text=None):
    """Generate a quick standalone WAV preview for the configured narrator voice."""
    from types import SimpleNamespace

    prev = os.environ.get('SHORTFORGE_VOICE')
    try:
        if preset in VOICE_PRESETS:
            os.environ['SHORTFORGE_VOICE'] = preset
        voice = Voice(home)
        raw, rate = voice._dialogue_samples(
            text or 'In this town, everyone whispers behind locked doors until noon.',
            'narrator',
        )
        if rate != RATE or raw.size < RATE // 5:
            raise RuntimeError('Voice preview returned unusable audio')
        loud = np.flatnonzero(np.abs(raw) > .007)
        if loud.size:
            raw = raw[max(0, loud[0] - 400):loud[-1] + 600]
        raw = raw * (.65 / max(.23, float(np.max(np.abs(raw)))))
        write_wav(out_path, raw)
        return Path(out_path)
    finally:
        if prev is None:
            os.environ.pop('SHORTFORGE_VOICE', None)
        else:
            os.environ['SHORTFORGE_VOICE'] = prev


class Voice:
    def __init__(self, home):
        from kokoro_onnx import Kokoro

        self.home = Path(home)
        self.tts = Kokoro(str(self.home / 'voices/kokoro-v1.0.int8.onnx'), str(self.home / 'voices/voices-v1.0.bin'))
        self.ffmpeg = _find_ffmpeg(self.home)
        self.aligner = None
        if (self.home / 'voice-alignment/model.bin').is_file():
            from faster_whisper import WhisperModel

            self.aligner = WhisperModel(str(self.home / 'voice-alignment'), device='cpu', compute_type='int8',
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

    def _decode_mp3(self, mp3_bytes):
        ff = getattr(self, 'ffmpeg', None)
        if not ff or not mp3_bytes:
            raise RuntimeError('FFmpeg or audio bytes missing for neural voice decode')
        proc = subprocess.run(
            [ff, '-hide_banner', '-v', 'error', '-f', 'mp3', '-i', 'pipe:0',
             '-f', 's16le', '-ac', '1', '-ar', str(RATE), 'pipe:1'],
            input=mp3_bytes, capture_output=True, check=True, timeout=20,
        )
        samples = np.frombuffer(proc.stdout, dtype='<i2').astype(np.float32) / 32768
        if samples.size < RATE // 5:
            raise RuntimeError('Decoded neural audio was empty')
        return samples, RATE

    def _synth_edge(self, text, speaker, preset_spec):
        import edge_tts

        voice_name, rate, pitch = preset_spec['voices'].get(speaker, preset_spec['voices']['narrator'])

        async def fetch():
            comm = edge_tts.Communicate(text, voice_name, rate=rate, pitch=pitch)
            buf = bytearray()
            async for chunk in comm.stream():
                if chunk.get('type') == 'audio':
                    buf.extend(chunk['data'])
            return bytes(buf)

        last_err = None
        for _ in range(2):
            try:
                audio = _run_coro(lambda: asyncio.wait_for(fetch(), timeout=20))
                if audio:
                    return self._decode_mp3(audio)
            except (OSError, TimeoutError, asyncio.TimeoutError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
                last_err = exc
        raise RuntimeError(f'Edge neural voice failed: {last_err}')

    def _elevenlabs_key(self):
        if key := os.getenv('ELEVENLABS_API_KEY', '').strip():
            return key
        try:
            from publishing import load_secret

            return (load_secret('elevenlabs_api_key') or '').strip()
        except Exception:
            return ''

    def _synth_elevenlabs(self, text, speaker, voice_id):
        key = self._elevenlabs_key()
        if not key:
            raise RuntimeError('No ElevenLabs API key configured')
        vid = voice_id if speaker != 'right' else 'EXAVITQu4vr4xnSDxMaL'  # Sarah for right dialogue
        payload = json.dumps({
            'text': text,
            'model_id': 'eleven_turbo_v2_5',
            'voice_settings': {'stability': 0.44, 'similarity_boost': 0.78, 'style': 0.25},
        }).encode('utf-8')
        req = urllib.request.Request(
            f'https://api.elevenlabs.io/v1/text-to-speech/{vid}',
            data=payload,
            headers={'xi-api-key': key, 'Content-Type': 'application/json', 'Accept': 'audio/mpeg'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            return self._decode_mp3(resp.read())

    def _synth_kokoro(self, text, speaker):
        return self.tts.create(text, voice=self._voice(speaker), speed=SPEECH_SPEED, lang='en-us')

    def _dialogue_samples(self, text, speaker):
        cfg = load_voice_settings(getattr(self, 'home', None))
        preset_key = cfg['preset']
        spec = VOICE_PRESETS.get(preset_key, VOICE_PRESETS[DEFAULT_VOICE_PRESET])
        backend = spec['backend']
        if backend == 'elevenlabs' and getattr(self, 'ffmpeg', None):
            try:
                return self._synth_elevenlabs(text, speaker, cfg.get('elevenlabs_voice_id') or ELEVENLABS_ADAM_ID)
            except Exception:
                # Fall back cleanly to free Edge Adam neural voice, then local Kokoro
                try:
                    return self._synth_edge(text, speaker, VOICE_PRESETS['adam_free'])
                except Exception:
                    pass
        elif backend == 'edge' and getattr(self, 'ffmpeg', None):
            try:
                return self._synth_edge(text, speaker, spec)
            except Exception:
                pass
        return self._synth_kokoro(text, speaker)

    def synthesize(self, shot, folder, seed, first, last, *, require_exact_alignment=False):
        if shot.speaker == 'none':
            frames = max(15, math.ceil(shot.blocking.hold * FPS))
            energy = np.zeros(frames)
            write_wav(folder / 'mix.wav', effects(frames * (RATE // FPS), shot, seed, energy, first, last))
            return {'frames': frames, 'energy': energy.tolist(), 'words': [], 'timing': 'silent beat'}
        raw, rate = self._dialogue_samples(shot.text, shot.speaker)
        if rate != RATE or raw.size < RATE // 5:
            raise RuntimeError('TTS engine returned unusable dialogue')
        loud = np.flatnonzero(np.abs(raw) > .007)
        if not loud.size:
            raise RuntimeError('TTS engine returned silent dialogue')
        raw = raw[max(0, loud[0] - 600):loud[-1] + 800]
        raw = raw * (.61 / max(.23, float(np.max(np.abs(raw)))))
        voice_path = folder / 'voice.wav'
        write_wav(voice_path, raw)
        transcript = []
        if self.aligner:
            indices = np.arange(round(len(raw) * 16000 / RATE)) * (RATE / 16000)
            speech_16k = np.interp(indices, np.arange(len(raw)), raw).astype(np.float32)
            def listen(prompt=None):
                segments, _ = self.aligner.transcribe(speech_16k, language='en', beam_size=2,
                                                      word_timestamps=True, condition_on_previous_text=False,
                                                      initial_prompt=prompt)
                return [(word.word.strip(), word.start, word.end)
                        for part in segments for word in (part.words or [])]
            transcript = listen()
        if require_exact_alignment:
            if not self.aligner:
                raise ValueError('Strict rendering needs the installed local Whisper alignment model.')
            try:
                words, timing = align_strict(shot.text, transcript, len(raw) / RATE)
            except ValueError as plain_error:
                # Plain listening can mishear short words ("reach" as "read"); retry once primed with the
                # known line. align_strict still rejects any missing, extra or different word.
                try:
                    words, timing = align_strict(shot.text, listen(shot.text), len(raw) / RATE)
                except ValueError as primed_error:
                    raise ValueError(f'{plain_error} | primed retry: {primed_error}') from None
        else:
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


def captions(shot, words, width, height, title=None, chapter=None, anime=False):
    accent = {'narrator': '9DEDD8', 'left': 'FFD380', 'right': '9DEDD8', 'none': 'FFD380'}[shot.speaker]
    if shot.blocking:
        accent = 'FFD380' if shot.speaker in ('narrator', 'left', 'none') else 'A1DCEB'
    color = accent[4:6] + accent[2:4] + accent[0:2]
    text_size = round(width * .090)
    stroke = max(4, round(width * .0095))
    heading_size = round(width * .048)
    # Keep the caption off the face, handover and drawing surface. Leave room below for app controls.
    detail = shot.blocking and (shot.camera in ('insert', 'left', 'right', 'shoulder') or
                                shot.action in ('give', 'draw', 'press', 'pick_up', 'set_down') or
                                shot.blocking.gesture == 'sketch')
    start_x, start_y = round(width * .5), round(height * (.765 if detail else .68))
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
    if anime:  # the genre's caption: one heavy uppercase word at a time, yellow with a dark outline, mid-frame
        y = round(height * (.70 if detail else .58))
        big = max(6, round(width * .016))
        header = header.replace(
            'Style: Caption,Arial,' + str(text_size) + ',&H00F5F3EE,&H00FFFFFF,&H00171413,&H66171413,-1,0,0,0,100,100,0,0,1,'
            + f'{stroke},{stroke // 2}',
            'Style: Caption,Arial Black,' + str(round(width * .085)) + ',&H0038E4FF,&H00FFFFFF,&H00401430,&H90200A18,'
            + f'-1,0,0,0,100,100,1,0,1,{big},{max(2, big // 3)}')
        for i, (word, start, end) in enumerate(words):
            until = words[i + 1][1] - .002 if i + 1 < len(words) else end + .12
            text = escape_ass(word.strip('.,!?;:"“”…()').upper())
            if not text or until - start < .018:
                continue
            pop = r'{\pos(' + f'{start_x},{y}' + r')\fscx128\fscy128\t(0,80,\fscx100\fscy100)}'
            events.append(f'Dialogue: 0,{ass_time(start)},{ass_time(until)},Caption,,0,0,0,,{pop}{text}')
        return header + '\n'.join(events) + '\n'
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


# Anime only: a synthesized sound-effect bank, mixed at the shot's cue (the same frame Blender times its hits to).
def _env(n, attack, decay):
    t = np.arange(n) / RATE
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / max(decay, 1e-4))


def _noise(n, rng, smooth=1):
    x = rng.standard_normal(n).astype(np.float32)
    if smooth > 1:  # crude low-pass: a moving average darkens the hiss
        x = np.convolve(x, np.ones(smooth) / smooth, mode='same') * math.sqrt(smooth)
    return x


def _tone(n, start, end):
    freq = np.geomspace(start, end, n)
    return np.sin(np.cumsum(2 * np.pi * freq / RATE))


def sfx_sound(kind, rng):
    """One effect as float samples, peak about 1; the mixer sets its level."""
    s = lambda seconds: int(seconds * RATE)
    if kind in ('ball_hit', 'ball_land'):  # a forearm slap; the floor answers lower and longer
        n = s(.18 if kind == 'ball_hit' else .3)
        low = (210, 150) if kind == 'ball_hit' else (130, 70)
        return _tone(n, *low) * _env(n, .001, .05) + _noise(n, rng, 1) * _env(n, .0005, .012) * .8
    if kind == 'bell':  # inharmonic bronze partials, the hum outliving the strike
        n = s(2.4); t = np.arange(n) / RATE
        return sum(a * np.sin(2 * np.pi * 587 * r * t) * np.exp(-t / d)
                   for r, a, d in ((.5, .35, 1.6), (1, 1, 1.1), (2.0, .5, .6), (2.76, .35, .35), (5.4, .2, .12))) / 2.2
    if kind == 'door':  # wood leaf on a hinge
        n = s(.5)
        return _tone(n, 150, 95) * _env(n, .03, .2) * .5 + _noise(n, rng, 12) * _env(n, .02, .25) * .5
    if kind == 'tap':
        n = s(.12)
        return _tone(n, 320, 180) * _env(n, .001, .03) + _noise(n, rng, 1) * _env(n, .0005, .008) * .4
    if kind == 'whoosh':
        n = s(.55); t = np.linspace(0, 1, n)
        return _noise(n, rng, 6) * np.sin(np.pi * t) ** 2 * .6
    if kind == 'impact':
        n = s(.5)
        return _tone(n, 90, 38) * _env(n, .002, .12) + _noise(n, rng, 2) * _env(n, .001, .015) * .7
    if kind == 'boom':
        n = s(1.6)
        return _tone(n, 62, 28) * _env(n, .004, .45) + _noise(n, rng, 40) * _env(n, .01, .5) * .8
    if kind == 'charge':
        n = s(.9); t = np.linspace(0, 1, n)
        return _tone(n, 180, 960) * t ** 2 * (.7 + .3 * np.sin(2 * np.pi * 18 * t))
    if kind == 'riser':
        n = s(1.4); t = np.linspace(0, 1, n)
        return (_noise(n, rng, 3) * .5 + _tone(n, 220, 880) * .5) * t ** 3
    if kind == 'sting':
        n = s(1.4)
        return sum(np.sin(2 * np.pi * f * np.arange(n) / RATE) for f in (659, 880, 1109, 1319)) / 4 * _env(n, .004, .4)
    if kind == 'shimmer':
        n = s(1.1); t = np.arange(n) / RATE
        return sum(np.sin(2 * np.pi * f * t) for f in (1760, 2217, 2637)) / 3 * np.sin(np.pi * t / t[-1]) * \
            (.6 + .4 * np.sin(2 * np.pi * 11 * t))
    if kind == 'heartbeat':
        n = s(1.6); out = np.zeros(n)
        for at in (0, .22, .8, 1.02):
            k = s(.18); i = s(at)
            out[i:i + k] += _tone(k, 70, 45) * _env(k, .004, .05)
        return out
    if kind == 'swell':
        n = s(2.2); t = np.linspace(0, 1, n)
        return sum(np.sin(2 * np.pi * f * np.arange(n) / RATE) for f in (220, 277, 330, 440)) / 4 * \
            np.sin(np.pi * t) ** 1.5
    if kind == 'slash':
        n = s(.22); t = np.linspace(0, 1, n)
        return _noise(n, rng) * np.sin(np.pi * t) * .8 + _tone(n, 3000, 900) * (1 - t) * .3
    if kind == 'thunder':
        n = s(2.4)
        return _noise(n, rng, 60) * _env(n, .02, .7) * (1 + .6 * (rng.random(n) > .996))
    if kind == 'crowd':
        n = s(2.0); t = np.linspace(0, 1, n)
        return _noise(n, rng, 14) * (.6 + .4 * np.sin(2 * np.pi * 1.3 * t)) * np.sin(np.pi * t) * .5
    if kind == 'footsteps':
        n = s(1.3); out = np.zeros(n)
        for at in (0, .32, .64, .96):
            k = s(.08); i = s(at)
            out[i:i + k] += _noise(k, rng, 8) * _env(k, .001, .02)
        return out
    return np.zeros(1)


LEADS = {'charge', 'riser'}         # build up and end on the cue
HEADS = {'swell', 'crowd', 'footsteps', 'heartbeat'}  # under the whole shot from its start
LEVEL = {'boom': .26, 'impact': .30, 'thunder': .20, 'whoosh': .24, 'slash': .20, 'sting': .20, 'charge': .16,
         'riser': .16, 'shimmer': .10, 'heartbeat': .30, 'swell': .10, 'crowd': .10, 'footsteps': .16}


def event_sounds(events):
    """(kind, frame, level) for what blender/events.py staged, read from its events.json: the sound plays on the frame
    the picture shows it, from the same solved times."""
    out = []
    for e in events or ():
        t = e.get('times') or {}
        if e.get('id', '').endswith('-ball'):
            out += [('ball_hit', t['contact'], .30)] if t.get('contact') else []
            out += [('ball_land', t['land'], .34)] if t.get('land') else []
        elif e.get('id', '').endswith('-chain'):
            out += [('door', t['open'] + 2 * k, .16) for k in range(e.get('doors_open') or 0) if t.get('open')]
            out += [('bell', f, (.06 if e.get('weak') else .22) * .7 ** k) for k, f in enumerate(e.get('strikes') or ())]
        elif e.get('id', '').endswith('-portions') and t.get('finish'):
            out.append(('tap', t['finish'], .18))
    return [(k, int(f), level) for k, f, level in out if isinstance(f, (int, float)) and f >= 1]


def anime_sfx(raw, plan, seed, first, events=None):
    """Mix a shot's storyboard sound effects and its staged world events (events.json rows) into its 16-bit mono
    mix bytes; returns new bytes of the same length."""
    mix = np.frombuffer(raw, '<i2').astype(np.float32) / 32767
    rng = np.random.default_rng(seed)
    frames = len(mix) // (RATE // FPS)
    cue = (6 if first else max(2, round(frames * .38))) * (RATE // FPS)
    kinds = list(plan.get('sfx') or [])
    if plan.get('transition') in ('whip', 'smash') and 'whoosh' not in kinds:
        kinds.append('whoosh')
    for kind in kinds:
        sound = sfx_sound(kind, rng) * LEVEL.get(kind, .2) * (.8 + .05 * plan.get('intensity', 2))
        at = 0 if kind in HEADS or (kind == 'whoosh' and plan.get('transition') in ('whip', 'smash')) else \
            max(0, cue - len(sound)) if kind in LEADS else cue
        end = min(len(mix), at + len(sound))
        mix[at:end] += sound[:end - at]
    for kind, frame, level in event_sounds(events):
        sound = sfx_sound(kind, rng) * level
        at = (frame - 1) * (RATE // FPS)
        end = min(len(mix), at + len(sound))
        if at < end:
            mix[at:end] += sound[:end - at]
    over = np.abs(mix) > .8  # soft knee above -2 dB only, so dialogue level is untouched
    mix[over] = np.sign(mix[over]) * (.8 + .2 * np.tanh((np.abs(mix[over]) - .8) / .2))
    return (mix * 32767).astype('<i2').tobytes()

"""Resumable Blender → captions → FFmpeg production."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import wave

from sound import FPS, Voice, anime_sfx, caption_groups, captions, load_voice_settings
import abort
from story import MAX_SECONDS, MIN_SECONDS


ROOT = Path(__file__).resolve().parent
HOME = Path(os.getenv('SHORTFORGE_HOME') or (
    Path(os.environ['LOCALAPPDATA']) / 'ShortForge' if os.name == 'nt'
    else Path.home() / '.local/share/shortforge'
)).resolve()
PRESETS = {'preview': (432, 768, 8), 'fast': (1080, 1920, 12),
           'balanced': (1080, 1920, 20), 'premium': (1080, 1920, 40)}
SCENE = ROOT / 'blender/scene.py'
JOURNEY = ROOT / 'blender/journey.py'
WORLDS_SCENE = ROOT / 'blender/worlds.py'
DETAILED_LOOK = ROOT / 'blender/look.py'
RULES = ROOT / 'blender/rules.py'
KIT = ROOT / 'blender/kit.py'
# anime-only picture code journey/kit import lazily; a change here must re-render the picture, not the voice
ANIME_HELPERS = tuple(ROOT / f'blender/{name}.py' for name in ('anime_motion', 'anime_sets', 'anime_avatar', 'creature', 'events'))
ENCODE_VERSION = 2


@lru_cache(maxsize=1)
def gpu_args():
    """Use Blender Vulkan GPU backend when supported on this machine (RX 9070 XT etc.)."""
    forced = os.getenv('SHORTFORGE_GPU_BACKEND', '').strip().lower()
    if forced == 'opengl':
        return ()
    if os.name == 'nt' or forced == 'vulkan':
        try:
            probe = subprocess.run([tool('blender'), '--gpu-backend', 'vulkan', '--gpu-device', 'help'],
                                   capture_output=True, text=True, timeout=8, encoding='utf-8', errors='replace')
            if probe.returncode == 0 and ('AMD' in probe.stdout or 'NVIDIA' in probe.stdout or 'Intel' in probe.stdout or forced == 'vulkan'):
                return ('--gpu-backend', 'vulkan')
        except (OSError, subprocess.SubprocessError, FileNotFoundError):
            pass
    return ()


def render_workers():
    """Parallel shot pipelines tuned for 16 GB GPUs + multi-core CPUs."""
    raw = os.getenv('SHORTFORGE_RENDER_WORKERS', '').strip()
    if raw.isdigit() and int(raw) >= 1:
        return min(6, int(raw))  # each strict Blender uses ~2 GB VRAM; 16 GB cards fit about 5
    return 2 if (os.cpu_count() or 4) >= 8 else 1


def tool(name):
    override = os.getenv(f'SHORTFORGE_{name.upper()}')
    if override:
        return str(Path(override).expanduser().resolve())
    on_path = shutil.which(name)
    if on_path:
        return on_path
    suffix = '.exe' if os.name == 'nt' else ''
    filename = name + suffix
    if name == 'blender':
        if os.name == 'nt':
            installed = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Blender Foundation'
            matches = sorted(installed.glob(f'Blender */{filename}'), reverse=True)
            if matches:
                return str(matches[0])
        elif sys.platform == 'darwin':
            app = Path('/Applications/Blender.app/Contents/MacOS/Blender')
            if app.exists():
                return str(app)
    for path in sorted((HOME / 'tools').glob(f'*/*/{filename}'), reverse=True):
        return str(path)
    for path in sorted((HOME / 'tools').glob(f'*/{filename}'), reverse=True):
        return str(path)
    raise FileNotFoundError(f'{name} is required. Run setup.ps1 or configure SHORTFORGE_{name.upper()}.')


def save_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def elapsed(start):
    return round(time.perf_counter() - start, 3)


class Paused(Exception):
    pass


class StoryDurationError(ValueError):
    pass


class Limits:
    def __init__(self, seconds=None, stop=None, disk_gb=3):
        self.deadline = time.monotonic() + seconds if seconds else math.inf
        self.stop = stop
        self.disk_gb = disk_gb

    def check(self):
        if self.stop and self.stop.exists():
            raise Paused('Pause requested')
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise Paused('Runtime budget reached')
        return min(remaining, 86400)

    def space(self):
        if shutil.disk_usage(HOME).free < self.disk_gb * 1024 ** 3:
            raise Paused(f'Free disk space fell below {self.disk_gb:g} GiB')


def command(args, limits, cwd=None, logfile=None, on_line=None):
    with logfile.open('w', encoding='utf-8') if logfile else open(os.devnull, 'w', encoding='utf-8') as log:
        use_pipe = (logfile is None) or (on_line is not None)
        process = subprocess.Popen([str(v) for v in args], cwd=cwd, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE if use_pipe else log, stderr=subprocess.STDOUT,
                                   text=True, encoding='utf-8', errors='replace',
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        abort.track(process)
        try:
            lines = []
            if use_pipe and on_line is not None:
                import threading

                def _pump():
                    for line in process.stdout:
                        if logfile:
                            log.write(line)
                            log.flush()
                        lines.append(line)
                        try:
                            on_line(line)
                        except Exception:
                            pass

                pump = threading.Thread(target=_pump, daemon=True)
                pump.start()
                while pump.is_alive():
                    limits.check()
                    pump.join(timeout=min(1.0, limits.check()))
                process.wait(timeout=5)
                stdout = ''.join(lines)
            else:
                while True:
                    try:
                        stdout, _ = process.communicate(timeout=min(2, limits.check()))
                        break
                    except subprocess.TimeoutExpired:
                        continue
            if process.returncode:
                limits.check()  # a pause kills the process; report that, not a crash
                detail = f' See {logfile}.' if logfile else f' {(stdout or "")[-700:]}'
                raise RuntimeError(f'{Path(args[0]).name} exited with {process.returncode}.{detail}')
            return stdout or ''
        finally:
            abort.untrack(process)
            if process.poll() is None:
                process.kill()
                process.wait()


def anime_cut(plan, frames, first):
    """Anime only: ffmpeg filters for the shot's entry transition, its impact frame and a light vignette."""
    cue = 6 if first else max(2, round(frames * .38))  # the frame Blender times hits to
    out = {'flash': ',fade=in:0:6:color=white', 'fade_white': ',fade=in:0:12:color=white',
           'fade_black': ',fade=in:0:10', 'smash': ',fade=in:0:2:color=white',
           'whip': ",avgblur=sizeX=60:sizeY=1:enable='lt(n,4)'"}.get(plan.get('transition'), '')
    if 'impact_frame' in (plan.get('fx') or []):  # two inverted, crushed frames: the anime impact flash
        hit = f"enable='between(n,{cue},{cue + 1})'"
        out += f",negate={hit},hue=s=0:{hit},eq=contrast=2.2:{hit}"
    return out + ',vignette=angle=PI/6'


def shot_signature(episode, shot, index, preset, encoder):
    design = episode.design
    pieces = None
    if design and shot.blocking:
        pieces = ([p.model_dump() for p in design.props if p.slot == shot.blocking.object],
                  [s.model_dump() for s in design.sets if s.location == shot.blocking.location])
    value = [episode.version, episode.title, episode.seed, episode.setting, index,
             len(episode.shots), preset, PRESETS[preset], encoder, shot.model_dump(), pieces]
    if episode.anime:
        value.append(episode.anime)
        value.append([hashlib.sha256(p.read_bytes()).hexdigest() for p in ANIME_HELPERS if p.is_file()])
    if episode.staging is not None:
        manifest = episode.staging
        beat = manifest.beats[index]
        scene = next(s for s in manifest.sets if s.id == beat.set_id)
        visible_cast = {actor.cast_id for actor in beat.actors}
        visible_props = {p.object_id for p in scene.objects + beat.objects}
        value.append([beat.model_dump(mode='json'), scene.model_dump(mode='json'),
                      [a.model_dump(mode='json') for a in manifest.cast if a.id in visible_cast],
                      [p.model_dump(mode='json') for p in manifest.props if p.id in visible_props]])
        for source in (ROOT / 'render_backend.py', ROOT / 'shot_manifest.py', ROOT / 'motion_plan.py', ROOT / 'lip_sync.py', ROOT / 'asset_library.py', ROOT / 'native_kit.py', ROOT / 'framing.py', ROOT / 'blender/strict.py', JOURNEY, SCENE, KIT, DETAILED_LOOK):
            value.append(hashlib.sha256(source.read_bytes()).hexdigest())
        from asset_library import ids_for_shot, resolve
        value.append({key: item['sha256'] for key,item in resolve(ids_for_shot(manifest,beat)).items()})
        if beat.speech:
            from lip_sync import lip_signature
            value.append(lip_signature())
        value.append(os.getenv('SHORTFORGE_BLENDER', ''))
    if episode.cast_look:
        value.append(episode.cast_look.model_dump())
    if episode.rule:
        value.append(episode.rule.model_dump())
    if episode.creature:
        value.append(episode.creature.model_dump())
    story_set = next((item for item in episode.sets or () if shot.blocking and item.slot == shot.blocking.location), None)
    if story_set:
        value.append(story_set.model_dump())
        value.append(hashlib.sha256(KIT.read_bytes()).hexdigest())
    sources = (SCENE, ROOT / 'sound.py', JOURNEY) if episode.version == 2 else (SCENE, ROOT / 'sound.py')
    if episode.version == 2:
        sources += (DETAILED_LOOK, ROOT / 'blender/stride.py') + ((RULES,) if episode.rule else ())
    if episode.version == 2 and episode.setting != 'coast':
        sources += (WORLDS_SCENE,)
    for source in sources:
        value.append(hashlib.sha256(source.read_bytes()).hexdigest())
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def render_episode(episode, folder, preset, encoder, limits, progress, caption_override=None, target_seconds=None):
    width, height, samples = PRESETS[preset]
    ff, probe = tool('ffmpeg'), tool('ffprobe')
    folder.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    brand = channel_brand()
    alignments = Counter()
    voice = None
    durations, stages, words = [], [], []
    ready_audio = []
    for i, shot in enumerate(episode.shots):
        limits.check()
        limits.space()
        part = folder / f'shot-{i + 1:02}'
        part.mkdir(exist_ok=True)
        signature = shot_signature(episode, shot, i, preset, encoder)
        metadata = part / 'stage.json'
        old = read_json(metadata) if metadata.exists() else {}
        subtitle_text = caption_override.get(str(i + 1)) if caption_override else None
        if old.get('signature') != signature:
            alternate = 'cpu' if encoder == 'amf' else 'amf'
            previous_signature = shot_signature(episode, shot, i, preset, alternate)
            if old.get('signature') == previous_signature:
                old = old | {'signature': signature}
                old.pop('picture_ready', None)
                frame_key = part / 'frames.key'
                if frame_key.exists() and frame_key.read_text() == previous_signature:
                    frame_key.write_text(signature, encoding='ascii')
                save_json(metadata, old)
            else:
                old = {'signature': signature}
        # Geometry/camera changes must not regenerate the measured audio, but voice settings must.
        audio_key = hashlib.sha256(json.dumps([shot.text, shot.speaker, shot.action, shot.prop,
                    shot.blocking.model_dump() if shot.blocking else None, episode.seed+i,
                    i == 0, i == len(episode.shots)-1, load_voice_settings(HOME),
                    episode.staging is not None, hashlib.sha256((ROOT / 'sound.py').read_bytes()).hexdigest()],
                    sort_keys=True).encode()).hexdigest()
        audio_cache_path = part / 'audio-stage.json'
        audio_cache = read_json(audio_cache_path) if audio_cache_path.is_file() else {}
        if audio_cache.get('key') == audio_key and (part / 'mix.wav').is_file():
            if old.get('audio_key') != audio_key:
                old.pop('picture_ready', None)
                if old.get('sound') and old.get('sound') != audio_cache['timeline']:
                    (part / 'frames.key').unlink(missing_ok=True)
            old.update(sound=audio_cache['timeline'], audio_key=audio_key)
            save_json(metadata, old)
        cached_audio = old.get('audio_key') == audio_key and old.get('sound') and (part / 'mix.wav').is_file()
        if cached_audio:
            timeline = old['sound']
        else:
            progress(f'Voice and alignment · {i + 1}/{len(episode.shots)}')
            clock = time.perf_counter()
            if voice is None:
                voice = Voice(HOME)
            if episode.staging is not None:
                timeline = voice.synthesize(shot, part, episode.seed + i, i == 0, i == len(episode.shots) - 1,
                                            require_exact_alignment=True)
            else:
                timeline = voice.synthesize(shot, part, episode.seed + i, i == 0, i == len(episode.shots) - 1)
            old.pop('picture_ready', None)
            (part / 'frames.key').unlink(missing_ok=True)
            old.update(sound=timeline, audio_key=audio_key, voice_seconds=elapsed(clock))
            save_json(audio_cache_path, {'key': audio_key, 'timeline': timeline})
            save_json(metadata, old)
        ready_audio.append((part, signature, metadata, old, subtitle_text, timeline))
    if episode.staging is not None:
        from render_backend import write_sync_report
        write_sync_report(episode.staging, [item[-1] for item in ready_audio], folder, limits)
    measured = sum(timeline['frames'] for *_, timeline in ready_audio) / FPS
    minimum_ratio = .90 if target_seconds and target_seconds >= 120 else .82
    if target_seconds and measured < max(MIN_SECONDS, minimum_ratio * target_seconds):
        raise StoryDurationError(f'The spoken cut is {measured:.1f}s for a {target_seconds}s brief. '
                                 'The story needs more developed beats before rendering.')
    progress_lock = threading.Lock()
    done_count = 0
    total_shots = len(episode.shots)

    def render_one(i, shot, audio):
        nonlocal done_count
        limits.check()
        limits.space()
        part, signature, metadata, old, subtitle_text, timeline = audio
        clocks = dict(old)
        frames = timeline['frames']
        caption_words = timeline['words']
        if subtitle_text:
            new = subtitle_text.split()
            if len(new) != len(caption_words):
                raise ValueError('Caption corrections must preserve the word count')
            caption_words = [[word, previous[1], previous[2]] for word, previous in zip(new, caption_words)]
        clip = part / 'picture.mp4'
        cached = (old.get('picture_ready') == ENCODE_VERSION and clip.is_file()
                  and old.get('subtitle_text') == subtitle_text)
        if not cached:
            prefix = part / 'frame-'
            first_missing = 1
            frame_key = part / 'frames.key'
            if frame_key.exists() and frame_key.read_text() == signature:
                while first_missing <= frames and Path(f'{prefix}{first_missing:04}.jpg').exists():
                    first_missing += 1
                if first_missing > 1 and first_missing <= frames:
                    # A process interrupted during JPEG write may leave its last frame incomplete.
                    first_missing -= 1
            else:
                for stale in part.glob('frame-????.jpg'):
                    stale.unlink()
            if first_missing > frames:
                last_image = Path(f'{prefix}{frames:04}.jpg')
                with last_image.open('rb') as image:
                    if last_image.stat().st_size < 2:
                        first_missing = frames
                    else:
                        image.seek(-2, os.SEEK_END)
                        if image.read() != b'\xff\xd9':
                            first_missing = frames
            frame_key.write_text(signature, encoding='ascii')
            if first_missing <= frames and episode.staging is not None:
                from render_backend import render_shot_frames
                with progress_lock:
                    progress(f'Blender strict · shot {i + 1}/{total_shots}')
                clock = time.perf_counter()
                render_shot_frames(episode.staging, i, timeline, part, width, height, limits, samples, first_missing)
                clocks['strict_blender_seconds'] = elapsed(clock)
            elif first_missing <= frames:
                with progress_lock:
                    progress(f'Blender · shot {i + 1}/{total_shots} · frame {first_missing}/{frames}')
                payload = {
                    'width': width, 'height': height, 'samples': samples, 'start': first_missing,
                    'frames': frames, 'energy': timeline['energy'], 'setting': episode.setting,
                    'words': timeline.get('words', []),
                    'output': str(part), 'seed': episode.seed, 'first': i == 0, 'shot': shot.model_dump(),
                    'detailed_look': episode.version == 2,
                    'design': episode.design.model_dump() if episode.design else None,
                    'cast_look': episode.cast_look.model_dump() if episode.cast_look else None,
                    'rule': episode.rule.model_dump() if episode.rule else None,
                    'sets': [item.model_dump() for item in episode.sets] if episode.sets else None,
                    'creature': episode.creature.model_dump() if episode.creature else None,
                    'index': i, 'mode': episode.mode, **({'anime': episode.anime} if episode.anime else {}),
                }
                job = part / 'blender.json'
                save_json(job, payload)
                clock = time.perf_counter()
                renderer = JOURNEY if episode.version == 2 else SCENE
                command([tool('blender'), *gpu_args(), '-b', '-t', '8', '--python-exit-code', '1',
                         '-P', renderer, '--', job], limits, logfile=part / 'render.log')
                clocks['blender_seconds'] = round(old.get('blender_seconds', 0) + elapsed(clock), 3)
            chapter = {'station': 'ALDER STATION', 'roof': 'THE WEATHER DESK',
                       'archive': 'THE SOUND ARCHIVE', 'coast': 'SHORTFORGE ORIGINAL'}
            (part / 'captions.ass').write_text(captions(
                shot, caption_words, width, height, episode.title if i == 0 and episode.version == 1 else None,
                brand['name'].upper() if brand else chapter.get(episode.setting, 'SHORTFORGE ORIGINAL'),
                anime=bool(episode.anime)), encoding='utf-8')
            with progress_lock:
                done_count += 1
                progress(f'Encoding · shot {i + 1}/{total_shots} ({done_count}/{total_shots})')
            clock = time.perf_counter()
            amf = ['-c:v', 'h264_amf', '-quality', 'quality', '-rc', 'cqp', '-qp_i', '19', '-qp_p', '21']
            cpu = ['-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-threads', '6']
            image_filter = 'scale=in_range=full:out_range=limited'
            if shot.blocking and shot.blocking.transition == 'memory':
                image_filter += ',fade=in:0:5:color=white'
            plans = (episode.anime or {}).get('shot_direction') or []
            if i < len(plans):
                image_filter += anime_cut(plans[i], int(frames), i == 0)
            command([ff, '-hide_banner', '-v', 'error', '-y', '-framerate', '30', '-start_number', '1', '-i',
                     'frame-%04d.jpg', '-frames:v', frames,
                     '-vf', image_filter + ',ass=captions.ass', '-an',
                     *(amf if encoder == 'amf' else cpu), '-pix_fmt', 'yuv420p',
                     '-color_range', 'tv',
                     '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                     'picture.pending.mp4'], limits, cwd=part)
            (part / 'picture.pending.mp4').replace(clip)
            clocks.update(encode_seconds=elapsed(clock), picture_ready=ENCODE_VERSION, subtitle_text=subtitle_text)
            save_json(metadata, clocks)
        return timeline['timing'], caption_words, frames / FPS, {
            key: clocks[key] for key in ('voice_seconds', 'blender_seconds', 'strict_blender_seconds', 'encode_seconds') if key in clocks
        } | {'frames': frames, 'cache_hit': bool(cached)}

    # Strict Blender shots are isolated processes with per-shot folders; overlapping two keeps the GPU busy
    # while the other process builds its scene on the CPU (the old single-instance limit was for Godot).
    workers = 1 if len(episode.shots) <= 1 else render_workers()
    if workers <= 1:
        results = [render_one(i, shot, audio) for i, (shot, audio) in enumerate(zip(episode.shots, ready_audio))]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(render_one, i, shot, audio)
                       for i, (shot, audio) in enumerate(zip(episode.shots, ready_audio))]
            results = [fut.result() for fut in futures]
    for timing, caption_words, dur, stage in results:
        alignments[timing] += 1
        words.append(caption_words)
        durations.append(dur)
        stages.append(stage)

    progress('Assembling and mastering')
    clock = time.perf_counter()
    parts = [folder / f'shot-{i + 1:02}' for i in range(len(episode.shots))]
    (folder / 'picture.txt').write_text(''.join(
        f"file '{p.name}/picture.mp4'\nduration {duration:.9f}\n"
        for p, duration in zip(parts, durations)
    ), encoding='ascii')
    plans = (episode.anime or {}).get('shot_direction') or []
    with wave.open(str(folder / 'dialogue.wav'), 'wb') as merged:
        for i, part in enumerate(parts):
            with wave.open(str(part / 'mix.wav'), 'rb') as audio:
                if i == 0:
                    merged.setparams(audio.getparams())
                samples = audio.readframes(audio.getnframes())
                if i < len(plans):  # anime: storyboard sound effects on top of the voice and bed
                    staged = read_json(part / 'events.json') if (part / 'events.json').is_file() else None
                    samples = anime_sfx(samples, plans[i], episode.seed + i, i == 0, staged)
                merged.writeframes(samples)
    master = folder / 'episode.pending.mp4'
    soundtrack = HOME / 'music/background.mp3'
    total = sum(durations)
    inputs, filters, soundtrack_info = master_audio(soundtrack, total)
    command([ff, '-hide_banner', '-v', 'error', '-y', '-f', 'concat', '-safe', '1', '-i', 'picture.txt',
             '-i', 'dialogue.wav', *inputs, '-map', '0:v:0', *filters, '-c:v', 'copy', '-c:a', 'aac',
             '-b:a', '128k', '-ac', '2', '-movflags', '+faststart', master.name], limits, cwd=folder)
    export_srt(folder / 'captions.srt', words, durations)
    validated = master
    if brand:
        progress('Adding the Plot Misprint watermark')
        validated = folder / 'episode.branded.pending.mp4'
        watermark_video(master, validated, brand['profile_image'], width, limits, encoder)
    compose = elapsed(clock)
    progress('Technical QA')
    clock = time.perf_counter()
    report = verify(validated, probe, ff, limits, width, height, sum(durations), words, durations)
    report['caption_alignment'] = dict(alignments)
    if episode.staging is not None:
        report['render_backend'] = 'blender_strict'
        geometric_issues = []
        sync=read_json(folder/'sync-report.json')
        for i,part in enumerate(parts):
            path = part / 'strict-diagnostics.json'
            diagnostics=read_json(path) if path.is_file() else None
            sync['shots'][i]['geometry_diagnostics']=diagnostics
            if diagnostics is not None:
                geometric_issues.extend(dict(issue,shot=part.name,beat=episode.staging.beats[i].id) for issue in diagnostics.get('issues', []))
            else:
                geometric_issues.append({'code': 'missing_diagnostics', 'shot': part.name})
        save_json(folder/'sync-report.json',sync)
        report['strict_geometry_warnings'] = geometric_issues
        if geometric_issues:
            report['warnings'].append(f'{len(geometric_issues)} geometric warnings: check QA and rendered motion.')
        report['warnings'].append('Strict Blender manifest render: review sync-report.json and verify the actual motion before approval.')
    report['soundtrack'] = soundtrack_info
    if brand:
        report['watermark'] = {'channel': brand['name'], 'sha256': brand['sha256']}
    report['performance'] = {'elapsed_seconds': elapsed(start), 'qa_seconds': elapsed(clock),
                             'composition_seconds': compose, 'per_shot': stages,
                             'working_bytes': sum(f.stat().st_size for f in folder.rglob('*') if f.is_file())}
    save_json(folder / 'qa.json', report)
    if report['errors']:
        raise RuntimeError('Technical QA failed: ' + ', '.join(report['errors']))
    if brand:
        master.replace(folder / 'episode.unbranded.mp4')
    validated.replace(folder / 'episode.mp4')
    contact_sheet(folder, parts, durations, limits)
    return report


def channel_brand():
    root = HOME / 'brand'
    pfp, banner = root / 'Plot_Misprint_PFP.png', root / 'Plot_Misprint_Banner.png'
    if not (pfp.is_file() and banner.is_file()):
        return None
    with pfp.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'name': 'Plot Misprint', 'handle': '@PlotMisprint', 'sha256': digest,
            'profile_image': pfp, 'banner': banner}


def watermark_video(source, destination, profile, width, limits, encoder='cpu'):
    size = round(width * .118)
    inset = round(width * .055)
    top = round(width * .103)
    alpha = "if(lte((X-W/2)*(X-W/2)+(Y-H/2)*(Y-H/2),0.237*W*W),216,0)"
    graph = (f"[1:v]scale={size}:{size},format=rgba,geq="
             f"r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='{alpha}'[mark];"
             f"[0:v][mark]overlay=main_w-overlay_w-{inset}:{top}:format=yuv420[out]")
    codec = (['-c:v', 'h264_amf', '-quality', 'quality', '-rc', 'cqp', '-qp_i', '18', '-qp_p', '20']
             if encoder == 'amf' else ['-c:v', 'libx264', '-preset', 'fast', '-crf', '17', '-threads', '6'])
    command([tool('ffmpeg'), '-hide_banner', '-v', 'error', '-y', '-filter_complex_threads', '2',
             '-i', source, '-i', profile, '-filter_complex', graph, '-map', '[out]', '-map', '0:a:0',
             *codec, '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-colorspace', 'bt709',
             '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'copy', '-movflags', '+faststart',
             destination], limits)


def master_audio(soundtrack, duration):
    master = 'loudnorm=I=-15:TP=-1.5:LRA=8,aresample=48000'
    settings = soundtrack.with_suffix('.json')
    if not soundtrack.is_file():
        if settings.is_file():
            raise FileNotFoundError('The configured background MP3 is missing. Restore it in Models & accounts.')
        return [], ['-map', '1:a:0', '-af', master], None
    with soundtrack.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    info = read_json(settings) if settings.is_file() else {}
    if info and info['sha256'] != digest:
        raise ValueError('The background MP3 changed. Select the intended file in Models & accounts.')
    fade = min(1.4, duration * .2)
    graph = (
        '[1:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[dialogue][trigger];'
        f'[2:a]atrim=duration={duration:.5f},asetpts=PTS-STARTPTS,aresample=48000,'
        f'aformat=channel_layouts=stereo,volume=0.31,afade=t=in:d=0.35,'
        f'afade=t=out:st={duration - fade:.5f}:d={fade:.5f}[music];'
        '[music][trigger]sidechaincompress=threshold=0.04:ratio=4:attack=16:release=360[ducked];'
        f'[dialogue][ducked]amix=inputs=2:duration=first:normalize=0,{master}[master]'
    )
    return ['-stream_loop', '-1', '-i', soundtrack], ['-filter_complex', graph, '-map', '[master]'], {
        'asset': soundtrack.name, 'source_name': info.get('source_name', soundtrack.name), 'sha256': digest,
        'mix': 'dialogue-triggered ducking',
        'publication_clearance': 'attribution required' if info.get('attribution') else 'unverified',
        'attribution': info.get('attribution'),
    }


def configure_soundtrack(source, attribution=None):
    source = source.resolve(strict=True)
    raw = command([tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                   'stream=codec_name', '-of', 'json', source], Limits(15))
    streams = json.loads(raw).get('streams', [])
    if not streams or streams[0].get('codec_name') != 'mp3':
        raise ValueError('Choose a local MP3 file for the draft soundtrack')
    target = HOME / 'music/background.mp3'
    target.parent.mkdir(parents=True, exist_ok=True)
    if source != target.resolve():
        pending = target.with_suffix('.pending')
        shutil.copyfile(source, pending)
        pending.replace(target)
    with target.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    metadata = {'source_name': source.name, 'sha256': digest}
    if attribution:
        metadata['attribution'] = attribution
    save_json(target.with_suffix('.json'), metadata)
    return target


def export_srt(path, words, durations):
    def stamp(value):
        seconds, ms = divmod(round(value * 1000), 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f'{hours:02}:{minutes:02}:{seconds:02},{ms:03}'

    chunks = []
    offset = 0.0
    for part, length in zip(words, durations):
        for group in caption_groups(part):
            start, end = offset + group[0][1], offset + group[-1][2]
            if end > start:
                chunks.append(f'{len(chunks) + 1}\n{stamp(start)} --> {stamp(end)}\n'
                              + ' '.join(word[0] for word in group))
        offset += length
    path.write_text('\n\n'.join(chunks) + '\n', encoding='utf-8')


def verify(path, probe, ff, limits, width, height, expected, words, durations):
    data = json.loads(command([probe, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path], limits))
    video = next((item for item in data['streams'] if item['codec_type'] == 'video'), {})
    audio = next((item for item in data['streams'] if item['codec_type'] == 'audio'), {})
    length = float(data['format']['duration'])
    errors, warnings = [], []
    if (video.get('width'), video.get('height'), video.get('avg_frame_rate'), video.get('codec_name'),
        video.get('pix_fmt')) != (width, height, '30/1', 'h264', 'yuv420p'):
        errors.append('Unexpected resolution, frame rate, or video format')
    if audio.get('codec_name') != 'aac' or abs(float(audio.get('duration', 0)) - expected) > .10:
        errors.append('Missing or unsynchronized AAC audio')
    if abs(length - expected) > .10:
        errors.append('Unexpected container duration')
    if not MIN_SECONDS <= length <= MAX_SECONDS:
        warnings.append(f'Duration falls outside the {MIN_SECONDS}–{MAX_SECONDS} second production range')
    for part, duration in zip(words, durations):
        if not all(0 <= start <= end <= duration for _, start, end in part):
            errors.append('Missing or out-of-range caption timing')
            break
    scans = command([ff, '-hide_banner', '-nostats', '-xerror', '-i', path,
                     '-vf', 'blackdetect=d=0.20:pix_th=0.10,freezedetect=n=-70dB:d=2.0',
                     '-af', 'silencedetect=n=-46dB:d=1.3,volumedetect', '-f', 'null', '-'], limits)
    black = re.findall(r'black_duration:([\d.]+)', scans)
    frozen = re.findall(r'freeze_start: ([\d.]+)', scans)
    silences = re.findall(r'silence_duration: ([\d.]+)', scans)
    peak = re.search(r'max_volume: (-?[\d.]+) dB', scans)
    mean = re.search(r'mean_volume: (-?[\d.]+) dB', scans)
    if black:
        errors.append('Black interval detected')
    if not peak or float(peak[1]) >= -.3 or not mean or float(mean[1]) < -32:
        errors.append('Audio peak or average level failed')
    if frozen:
        warnings.append('Possible frozen segment requires visual review')
    if silences:
        warnings.append('Long silence requires editorial review')
    return {'passed': not errors, 'errors': errors, 'warnings': warnings, 'duration_seconds': length,
            'width': width, 'height': height, 'fps': FPS, 'video_codec': video.get('codec_name'),
            'audio_codec': audio.get('codec_name'), 'black_intervals': len(black), 'freeze_starts': frozen,
            'silence_durations': silences, 'peak_dbfs': float(peak[1]) if peak else None,
            'mean_dbfs': float(mean[1]) if mean else None, 'bytes': path.stat().st_size}


def preview_episode(episode, folder, limits, at=.45, size=(540, 960), samples=16, shots=None, progress=print):
    """One still per shot, rendered in a single Blender session, on a sheet with each shot's narration.

    For judging the look and whether each frame shows its line, in minutes instead of a full render. No voice:
    shot length is estimated from the words at the measured narration pace.
    """
    from PIL import Image, ImageDraw, ImageFont

    folder.mkdir(parents=True, exist_ok=True)
    picks = [i for i in range(len(episode.shots)) if shots is None or i + 1 in shots]
    jobs, stills = [], []
    if not picks:
        raise ValueError('No shots selected for preview')
    for i in picks:
        shot = episode.shots[i]
        frames = max(45, round(len(shot.text.split()) / 3.72 * FPS) + round(shot.blocking.hold * FPS if shot.blocking
                                                                             else 0))
        frame = max(1, round(frames * at))
        part = folder / f'shot-{i + 1:02}'
        part.mkdir(exist_ok=True)
        for stale in part.glob('frame-*.jpg'):
            stale.unlink()
        if episode.staging is not None:
            from shot_manifest import TimedBeat, Word
            from render_backend import prepared_beat, validate_blender_manifest
            from asset_library import ids_for_shot, resolve
            validate_blender_manifest(episode.staging)
            beat = episode.staging.beats[i]
            tokens = beat.text.split()
            # Synthetic timing is deliberately isolated from production audio/QA.
            duration = frames / FPS
            words = [Word(text=w, start=k*duration/len(tokens), end=(k+.90)*duration/len(tokens))
                     for k,w in enumerate(tokens)]
            timed = TimedBeat(beat=beat,start_frame=0,end_frame=frames,words=words)
            jobs.append({'strict':True,'manifest':episode.staging.model_dump(mode='json'),
                         'timed':prepared_beat(episode.staging,timed),
                         'assets':resolve(ids_for_shot(episode.staging,beat)),
                         'width':size[0],'height':size[1],'samples':samples,'start':frame,'end':frame,'output':str(part)})
            stills.append((i,part/f'frame-{frame:04}.jpg'))
            continue
        jobs.append({'width': size[0], 'height': size[1], 'samples': samples, 'start': frame, 'end': frame,
                     'frames': frames, 'energy': [0.0] * frames, 'setting': episode.setting, 'output': str(part),
                     'seed': episode.seed, 'first': i == 0, 'shot': shot.model_dump(),
                     'detailed_look': episode.version == 2,
                     'design': episode.design.model_dump() if episode.design else None,
                     'cast_look': episode.cast_look.model_dump() if episode.cast_look else None,
                     'rule': episode.rule.model_dump() if episode.rule else None,
                     'sets': [item.model_dump() for item in episode.sets] if episode.sets else None,
                     'creature': episode.creature.model_dump() if episode.creature else None,
                     'index': i, 'mode': episode.mode, **({'anime': episode.anime} if episode.anime else {})})
        stills.append((i, part / f'frame-{frame:04}.jpg'))
    save_json(folder / 'jobs.json', jobs)
    progress(f'Rendering {len(jobs)} preview stills')
    clock = time.perf_counter()

    def _on_preview_line(line):
        hit = re.match(r'\s*PREVIEW\s+(\d+)/(\d+)', line)
        if hit:
            progress(f'Preview still {hit[1]}/{hit[2]}')

    command([tool('blender'), *gpu_args(), '-b', '-t', '8', '--python-exit-code', '1', '-P', str(ROOT / 'blender/preview.py'),
             '--', folder / 'jobs.json'], limits, logfile=folder / 'render.log', on_line=_on_preview_line)
    columns, w, h, text_h = 4, 270, 480, 92
    sheet = Image.new('RGB', (columns * w, math.ceil(len(stills) / columns) * (h + text_h)), '#101518')
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype('arial.ttf', 13)
    except OSError:
        font = ImageFont.load_default()
    for n, (i, still) in enumerate(stills):
        x, y = n % columns * w, n // columns * (h + text_h)
        with Image.open(still) as image:
            sheet.paste(image.resize((w, h)), (x, y))
        shot = episode.shots[i]
        if episode.staging is not None:
            beat=episode.staging.beats[i]
            head=f'{i+1:02} {beat.camera.shot_type} {beat.set_id}'
        else:
            head = f'{i + 1:02} {shot.camera} {shot.action} {shot.blocking.location if shot.blocking else ""}'
        lines, line = [head], ''
        for word in shot.text.split():
            if len(line) + len(word) > 40:
                lines.append(line)
                line = ''
            line = f'{line} {word}'.strip()
        lines.append(line)
        draw.multiline_text((x + 6, y + h + 4), '\n'.join(lines[:6]), fill='#dbdfdc', font=font, spacing=1)
    sheet.save(folder / 'preview.jpg', quality=90)
    return folder / 'preview.jpg', round(time.perf_counter() - clock, 1)


def contact_sheet(folder, parts, durations, limits):
    from PIL import Image, ImageDraw

    columns, w, h = min(4, len(parts)), 180, 320
    sheet = Image.new('RGB', (columns * w, math.ceil(len(parts) / columns) * (h + 24)), '#101518')
    draw = ImageDraw.Draw(sheet)
    offset = 0
    for i, (part, duration) in enumerate(zip(parts, durations)):
        limits.check()
        frame = part / f'frame-{max(1, round(duration * FPS * .59)):04}.jpg'
        x, y = i % columns * w, i // columns * (h + 24)
        with Image.open(frame) as image:
            sheet.paste(image.resize((w, h)), (x, y))
        draw.text((x + 7, y + h + 5), f'{i + 1:02}   {offset:05.2f}s', fill='#dbdfdc')
        offset += duration
    sheet.save(folder / 'contact.jpg', quality=91)

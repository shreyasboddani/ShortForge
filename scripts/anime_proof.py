"""Short, isolated anime proof cuts from saved cloud sources: recompile with today's code, render chosen shots, mux.

Reads a saved job's cloud-source.json read-only, compiles it in memory (anime_drama, 120 s, no local art, empty
history), then voices, renders and encodes only the chosen shots into --out. Never touches the live jobs, queue,
approvals or uploads. Example:
  python scripts/anime_proof.py --job a268fb259d52 --shots 18,33 --out %TEMP%/proof/volley
  python scripts/anime_proof.py --job a268fb259d52 --shots 33 --out ... --still 0.3,0.6,0.9   # frames only
  python scripts/anime_proof.py ... --patch '{"33": {"event": {"mirror": true, "shift": 8}}}'
"""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import wave

ROOT = Path(__file__).resolve().parents[1]
REAL_HOME = Path(os.getenv('LOCALAPPDATA', Path.home())) / 'ShortForge'


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--job', required=True, help='saved job id under the real jobs folder (read only), or a path to '
                    'one anime-1 story JSON with anime.universe_id (a new story that was never imported)')
    ap.add_argument('--shots', required=True, help='1-based shot numbers, comma separated')
    ap.add_argument('--out', required=True, help='new folder for this proof; must not be inside the live home')
    ap.add_argument('--width', type=int, default=540)
    ap.add_argument('--height', type=int, default=960)
    ap.add_argument('--samples', type=int, default=16)
    ap.add_argument('--still', help='render only these fractions of each shot (e.g. 0.3,0.6) as JPEGs')
    ap.add_argument('--patch', help='JSON {"shot": {"events": [...] or "event": {...}}} applied to the plan')
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if REAL_HOME.resolve() in (out, *out.parents):
        sys.exit('--out must be outside the live ShortForge home')
    out.mkdir(parents=True, exist_ok=True)
    os.environ['SHORTFORGE_HOME'] = str(out / 'home')  # before any ShortForge import: nothing writes the live home
    (out / 'home').mkdir(exist_ok=True)
    for name in ('ffmpeg', 'ffprobe'):
        found = sorted((REAL_HOME / 'tools').glob(f'*/*/{name}.exe'), reverse=True)
        if found and not os.getenv(f'SHORTFORGE_{name.upper()}'):
            os.environ[f'SHORTFORGE_{name.upper()}'] = str(found[0])
    sys.path.insert(0, str(ROOT))
    import anime_cloud as A
    import anime_universe as U
    import media
    from sound import Voice, anime_sfx, captions

    if args.job.endswith('.json'):
        source = json.loads(Path(args.job).read_text(encoding='utf-8'))
        universe = source['anime']['universe_id']
    else:
        job_dir = REAL_HOME / 'jobs' / args.job
        source = json.loads((job_dir / 'cloud-source.json').read_text(encoding='utf-8'))
        universe = json.loads((job_dir / 'episode.json').read_text(encoding='utf-8'))['anime']['universe_id']
    profile = U.load_profile(universe)
    story = A.inherit(A.AnimePackage.model_validate(
        {'contract': 'anime-1', 'universe_id': universe, 'stories': [source]}).stories[0], profile)
    clock = time.perf_counter()
    episode, _ = A.C.compile_cloud_story(story, mode='anime_drama', seconds=120, use_local_art=False,
                                         anime=A.snapshot(story, profile))
    compile_seconds = round(time.perf_counter() - clock, 2)
    plans = episode.anime.get('shot_direction') or []
    for number, change in json.loads(args.patch or '{}').items():
        row = plans[int(number) - 1]
        for e in row.get('events', []):  # "event" tweaks the planned events in place (mirror, shift, count...)
            e.update(change.get('event', {}))
        row.update({k: v for k, v in change.items() if k != 'event'})
    (out / 'episode.json').write_text(episode.model_dump_json(indent=1), encoding='utf-8')
    git = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout.strip())
    blender, ff = media.tool('blender'), media.tool('ffmpeg')
    meta = {'job': args.job, 'universe': universe, 'git': git + ('+dirty' if dirty else ''), 'seed': episode.seed,
            'size': [args.width, args.height], 'samples': args.samples, 'python': platform.python_version(),
            'blender': subprocess.run([blender, '-v'], capture_output=True, text=True).stdout.split('\n')[0],
            'compile_seconds': compile_seconds, 'patch': args.patch, 'shots': {}}
    voice = None
    limits = media.Limits(None, disk_gb=1)
    clips = []
    for number in map(int, args.shots.split(',')):
        i = number - 1
        shot = episode.shots[i]
        part = out / f'shot-{number:02}'
        part.mkdir(exist_ok=True)
        timing = part / 'timeline.json'
        if timing.is_file():  # resume: the voice for identical text is reused
            timeline = json.loads(timing.read_text(encoding='utf-8'))
        else:
            voice = voice or Voice(REAL_HOME)  # read-only models; writes only into part
            clock = time.perf_counter()
            timeline = voice.synthesize(shot, part, episode.seed + i, i == 0, i == len(episode.shots) - 1)
            timeline['voice_seconds'] = round(time.perf_counter() - clock, 2)
            timing.write_text(json.dumps(timeline), encoding='utf-8')
        frames = timeline['frames']
        payload = {
            'width': args.width, 'height': args.height, 'samples': args.samples, 'start': 1, 'frames': frames,
            'energy': timeline['energy'], 'setting': episode.setting, 'words': timeline.get('words', []),
            'output': str(part), 'seed': episode.seed, 'first': i == 0, 'shot': shot.model_dump(),
            'detailed_look': episode.version == 2, 'design': episode.design.model_dump() if episode.design else None,
            'cast_look': episode.cast_look.model_dump() if episode.cast_look else None,
            'rule': episode.rule.model_dump() if episode.rule else None,
            'sets': [s.model_dump() for s in episode.sets] if episode.sets else None,
            'creature': episode.creature.model_dump() if episode.creature else None,
            'index': i, 'mode': episode.mode, 'anime': episode.anime}
        jobs = [payload]
        if args.still:
            jobs = [dict(payload, start=f, end=f, output=str(part / f'still-{f:04}'))
                    for f in sorted({max(1, min(frames, round(float(x) * frames))) for x in args.still.split(',')})]
        (part / 'blender.json').write_text(json.dumps(jobs if args.still else payload), encoding='utf-8')
        for stale in part.glob('frame-????.jpg'):
            stale.unlink()
        clock = time.perf_counter()
        script = ROOT / ('blender/preview.py' if args.still else 'blender/journey.py')
        with open(part / 'render.log', 'w', encoding='utf-8') as log:
            done = subprocess.run([blender, *media.gpu_args(), '-b', '-t', '8', '--python-exit-code', '1', '-P',
                                   str(script), '--', str(part / 'blender.json')], stdout=log, stderr=subprocess.STDOUT)
        meta['shots'][number] = {'frames': frames, 'text': shot.text, 'action': shot.action,
                                 'camera': shot.camera, 'events': (plans[i] if i < len(plans) else {}).get('events'),
                                 'blender_seconds': round(time.perf_counter() - clock, 2),
                                 'voice_seconds': timeline.get('voice_seconds'), 'exit': done.returncode}
        if done.returncode:
            sys.exit(f'Blender failed on shot {number}; see {part / "render.log"}')
        if args.still:
            continue
        (part / 'captions.ass').write_text(captions(shot, timeline['words'], args.width, args.height, None,
                                                    'SHORTFORGE ORIGINAL', anime=True), encoding='utf-8')
        cut = media.anime_cut(plans[i], int(frames), i == 0) if i < len(plans) else ''
        with wave.open(str(part / 'mix.wav'), 'rb') as src, wave.open(str(part / 'sfx.wav'), 'wb') as dst:
            dst.setparams(src.getparams())  # storyboard effects and the staged events' sounds, as the real cut mixes them
            staged = json.loads((part / 'events.json').read_text(encoding='utf-8')) if (part / 'events.json').is_file() else None
            raw = src.readframes(src.getnframes())
            dst.writeframes(anime_sfx(raw, plans[i], episode.seed + i, i == 0, staged) if i < len(plans) else raw)
        subprocess.run([ff, '-hide_banner', '-v', 'error', '-y', '-framerate', '30', '-i', 'frame-%04d.jpg',
                        '-i', 'sfx.wav', '-frames:v', str(frames), '-vf',
                        'scale=in_range=full:out_range=limited' + cut + ',ass=captions.ass',
                        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-b:a', '128k', '-shortest', 'clip.mp4'], cwd=part, check=True)
        clips.append(part / 'clip.mp4')
    if clips:
        (out / 'clips.txt').write_text(''.join(f"file '{c.as_posix()}'\n" for c in clips), encoding='utf-8')
        subprocess.run([ff, '-hide_banner', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'clips.txt',
                        '-c', 'copy', 'picture.mp4'], cwd=out, check=True)
        with wave.open(str(out / 'dialogue.wav'), 'wb') as merged:  # the real cut's mix: dialogue + ducked music
            for i, clip in enumerate(clips):
                with wave.open(str(clip.parent / 'sfx.wav'), 'rb') as part:
                    if i == 0:
                        merged.setparams(part.getparams())
                    merged.writeframes(part.readframes(part.getnframes()))
        total = float(subprocess.run([media.tool('ffprobe'), '-v', 'error', '-show_entries', 'format=duration',
                                      '-of', 'csv=p=0', 'picture.mp4'], cwd=out, check=True, capture_output=True,
                                     text=True).stdout)
        inputs, filters, meta['soundtrack'] = media.master_audio(REAL_HOME / 'music/background.mp3', total)
        subprocess.run([ff, '-hide_banner', '-v', 'error', '-y', '-i', 'picture.mp4', '-i', 'dialogue.wav', *inputs,
                        '-map', '0:v:0', *filters, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-ac', '2',
                        '-movflags', '+faststart', 'proof.mp4'], cwd=out, check=True)
    (out / 'meta.json').write_text(json.dumps(meta, indent=1), encoding='utf-8')
    print(json.dumps({k: meta[k] for k in ('git', 'compile_seconds')} |
                     {'shots': {n: {k: v for k, v in s.items() if k != 'events'} for n, s in meta['shots'].items()}}))


if __name__ == '__main__':
    main()

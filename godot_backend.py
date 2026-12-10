"""Godot manifest adapter. Legacy Shot records carry audio only; never visual inference."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from shot_manifest import CloudManifestV2, TimedBeat, Word
from motion_plan import prepare_motion
from lip_sync import compile_mouth, acoustic_mouth
from asset_library import ids_for_shot, resolve


def compile_cloud_manifest(manifest, mode, seconds, history, world):
    from story import Episode, Shot, originality
    # Legacy UI, voice and publishing read Shot.text. Godot never reads these
    # compatibility fields to pick a scene, character, action or camera.
    lead = next(actor for actor in manifest.cast if actor.id == manifest.narrator_id)
    other = next((actor for actor in manifest.cast if actor.id != lead.id), lead)
    shots = [Shot(camera='wide', speaker='narrator', actor='left', action='idle',
                  expression='neutral', prop='none', sign='STORY', text=beat.text)
             for beat in manifest.beats]
    digest = hashlib.blake2s(manifest.script.encode(), digest_size=4).digest()
    ep = Episode(version=3, title=manifest.title, logline=manifest.logline, mode=mode,
                 setting=world, seed=int.from_bytes(digest, 'big') & 0x7fffffff,
                 left=lead.name, right=other.name, shots=shots, staging=manifest)
    report = originality(ep, history)
    report.update(writer='chatgpt-cloud', writer_path='strict-godot-v2',
                  script=manifest.script, target_seconds=seconds, render_backend='godot')
    return ep, report


def timed_shot(beat, timeline):
    if timeline['timing'] != 'whisper':
        raise ValueError(f'{beat.id}: strict staging requires measured Whisper word times')
    words = [Word(text=w, start=a, end=b) for w, a, b in timeline['words']]
    if [w.text for w in words] != beat.text.split():
        raise ValueError(f'{beat.id}: alignment differs from manifest')
    frames = timeline['frames']
    if not words or frames < 1 or words[-1].end > frames / 30:
        raise ValueError(f'{beat.id}: invalid shot audio duration')
    if any(a.end > b.start for a, b in zip(words, words[1:])):
        raise ValueError(f'{beat.id}: word timings overlap')
    return TimedBeat(beat=beat, start_frame=0, end_frame=frames, words=words)


def write_sync_report(manifest, timelines, folder, limits=None):
    from media import save_json
    if len(manifest.beats) != len(timelines):
        raise ValueError('Missing audio for manifest beats')
    offset = 0
    rows = []
    for index, (beat, timeline) in enumerate(zip(manifest.beats, timelines)):
        timed = timed_shot(beat, timeline)
        # Preflight all routes and registered assets before any GPU shots start.
        plan = prepare_motion(manifest, timed)
        if limits is not None and beat.speech:
            timeline['acoustic_mouth'] = acoustic_mouth(timed, folder / f'shot-{index+1:02}', index == 0, limits)
        mouth = compile_mouth(timed, timeline.get('energy'), timeline.get('acoustic_mouth'))
        registered_assets = resolve(ids_for_shot(manifest,beat))
        rows.append(dict(id=beat.id, line=beat.text, start_frame=offset,
                         end_frame=offset + timed.end_frame, set=beat.set_id,
                         words=[{'text': w.text, 'start': round(w.start + offset / 30, 4),
                                 'end': round(w.end + offset / 30, 4)} for w in timed.words],
                         actions=[{'actor': a.actor_id, 'description': a.description,
                                   'target': a.target_id,
                                   'frames': [offset + f for f in timed.event_frames(a.word_start, a.word_end)]}
                                  for a in beat.actions],
                         expected=beat.model_dump(mode='json'),
                         motion_plan={k: {'start_frame': offset+v['start'], 'frames': len(v['frames'])} for k,v in plan.items()},
                         lip_sync={'mode': ('rhubarb acoustic visemes + measured word timing' if timeline.get('acoustic_mouth') is not None else 'word-aligned approximate visemes + voice energy') if beat.speech else 'voiceover; no visible speaker',
                                   'speakers': list(mouth), 'active_frames': {k: sum(bool(c[2]) for c in cues) for k,cues in mouth.items()}},
                         assets={k: {'sha256': v['sha256'], 'license': v['license'], 'source': v['source']} for k,v in registered_assets.items()}))
        offset += timed.end_frame
    save_json(folder / 'sync-report.json', {'fps': 30, 'total_frames': offset,
                                           'shots': rows, 'visual_accuracy': None,
                                           'status': 'not yet visually verified'})


def prepared_beat(manifest, timed, energy=None, acoustic_cues=None):
    payload = timed.model_dump(mode='json')
    payload['motion_frames'] = prepare_motion(manifest, timed)
    payload['mouth_frames'] = compile_mouth(timed, energy, acoustic_cues)
    return payload


def render_shot_frames(manifest, index, timeline, part, width, height, limits):
    from PIL import Image
    from media import ROOT, command, save_json, tool
    timed = timed_shot(manifest.beats[index], timeline)
    limits.space()
    # Keep every runtime file outside the repo and remove temporary lossless frames.
    with TemporaryDirectory(prefix='godot-frames-', dir=part) as temp:
        tmp = Path(temp)
        job = part / 'godot.json'
        save_json(job, {'manifest': manifest.model_dump(mode='json'),
                        'timeline': [prepared_beat(manifest, timed, timeline.get('energy'), timeline.get('acoustic_mouth'))],
                        'assets': resolve(ids_for_shot(manifest,timed.beat))})
        diagnostics = part / 'godot-diagnostics.json'
        diagnostics.unlink(missing_ok=True)
        log = part / 'render.log'
        command([tool('godot'), '--path', ROOT / 'godot', '--resolution', '1080x1920',
                 '--write-movie', tmp / 'frame.png', '--fixed-fps', '30', '--disable-vsync',
                 '--quit-after', str(timed.end_frame), '--', job.resolve()], limits, logfile=log)
        log_text = log.read_text(encoding='utf-8', errors='replace')
        if any(marker in log_text for marker in ('SCRIPT ERROR', 'Parse Error', 'ERROR: Failed to load script', 'Shader compilation failed')):
            raise RuntimeError(f'Godot script failure: {log}')
        if not diagnostics.is_file():
            raise RuntimeError(f'Missing Godot frame diagnostics. See {log}')
        info = json.loads(diagnostics.read_text(encoding='utf-8'))
        if info.get('frames') != timed.end_frame:
            raise RuntimeError(f'Godot diagnostic frame count mismatch. See {log}')
        frames = sorted(tmp.glob('frame[0-9]*.png'))
        if len(frames) != timed.end_frame:
            raise RuntimeError(f'Godot wrote {len(frames)} frames, expected {timed.end_frame}. See {log}')
        for i, frame in enumerate(frames):
            limits.check()
            if frame.name != f'frame{i:08}.png':
                raise RuntimeError(f'Unexpected frame order: {frame.name}')
            with Image.open(frame) as image:
                if image.size != (1080, 1920):
                    raise RuntimeError(f'Godot rendered {image.size}, expected (1080, 1920)')
                if image.size != (width, height):
                    image = image.resize((width, height), Image.Resampling.LANCZOS)
                target = part / f'frame-{i + 1:04}.jpg'
                pending = target.with_suffix('.tmp')
                image.convert('RGB').save(pending, format='JPEG', quality=95, subsampling=0)
                pending.replace(target)

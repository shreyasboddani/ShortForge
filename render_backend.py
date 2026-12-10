"""Shared strict staging and Blender adapter. Legacy Shot records carry audio only; never visual inference."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from shot_manifest import CloudManifestV2, TimedBeat, Word
from motion_plan import prepare_motion
from lip_sync import compile_mouth, acoustic_mouth
from asset_library import ids_for_shot, resolve


def validate_blender_manifest(manifest):
    groups = [s.pieces for s in manifest.sets]
    for avatar in manifest.cast:
        groups.extend([avatar.hair, avatar.face_details, avatar.accessories])
    for prop in manifest.props:
        groups.extend(prop.states.values())
    for beat in manifest.beats:
        groups.extend(e.pieces for e in beat.effects)
    if any(p.shape == 'roblox_asset' for group in groups for p in group):
        raise ValueError('Roblox Studio templates cannot render in Blender. Use approved GLB or native Blender kit geometry.')


_ESTIMATED_WORD_SECONDS = .28  # import-time estimate only; renders still use measured Whisper times
_TIMING_DEPENDENT = ('not enough word-timed frames', 'unresolved character collision', 'at least two frames')


def _estimated_timed(beat):
    words = [Word(text=w, start=round(i * _ESTIMATED_WORD_SECONDS, 3), end=round((i + 1) * _ESTIMATED_WORD_SECONDS, 3))
             for i, w in enumerate(beat.text.split())]
    return TimedBeat(beat=beat, start_frame=0, end_frame=int(len(words) * _ESTIMATED_WORD_SECONDS * 30) + 9, words=words)


def _repair_walk(manifest, beat):
    """Move a blocked walk destination the smallest distance that clears every route; None if impossible."""
    data = beat.model_dump(mode='json')
    origins = {a['cast_id']: a['position'] for a in data['actors']}
    for index, action in enumerate(data['actions']):
        if action.get('motion') not in ('walk', 'run'):
            continue
        sx, sy, sz = origins[action['actor_id']]
        ex, _, ez = action['end_position']
        length = ((ex - sx) ** 2 + (ez - sz) ** 2) ** .5
        candidates = []
        for step in range(1, 25):  # first pull back toward the start, then try small sideways shifts
            back = .05 * step
            if length and back < length * .85:
                candidates.append((ex + (sx - ex) * back / length, ez + (sz - ez) * back / length))
        for step in range(1, 13):
            for dx, dz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                candidates.append((ex + dx * .05 * step, ez + dz * .05 * step))
        for x, z in candidates:
            trial = json.loads(json.dumps(data))
            trial['actions'][index]['end_position'] = [round(x, 3), sy, round(z, 3)]
            try:
                fixed = type(beat).model_validate(trial)
                prepare_motion(manifest, _estimated_timed(fixed))
            except ValueError as error:
                if 'endpoint intersects' in str(error) or 'no clear route' in str(error):
                    continue
                if any(key in str(error) for key in _TIMING_DEPENDENT):
                    return fixed, trial['actions'][index]['end_position']
                continue
            return fixed, trial['actions'][index]['end_position']
    return None


def preflight_manifest(manifest):
    """Run every timing-independent staging check at import, so a bad file fails in seconds, not mid-render.

    Walk destinations that overlap another actor or solid furniture are moved the smallest safe distance
    (recorded as repairs). Unknown registered assets, impossible routes and other staging errors raise.
    """
    beats, repairs, warnings, errors = [], [], [], []
    for beat in manifest.beats:
        try:
            resolve(ids_for_shot(manifest, beat))
            prepare_motion(manifest, _estimated_timed(beat))
        except ValueError as error:
            message = str(error)
            if any(key in message for key in _TIMING_DEPENDENT):
                warnings.append(f'{beat.id}: {message} (checked again with real voice timing)')
            elif 'endpoint intersects' in message or 'no clear route' in message:
                fixed = _repair_walk(manifest, beat)
                if fixed is None:
                    errors.append(f'{beat.id}: {message}')
                else:
                    beat, end = fixed
                    repairs.append(f'{beat.id}: walk destination moved to {end} to clear {message.split(": ", 1)[-1]}')
            else:
                errors.append(f'{beat.id}: {message}')
        beats.append(beat)
    if errors:
        raise ValueError(f'"{manifest.title}" has staging errors ChatGPT must fix: ' + ' | '.join(errors[:6]))
    if repairs:
        data = manifest.model_dump(mode='json')
        data['beats'] = [b.model_dump(mode='json') for b in beats]
        manifest = CloudManifestV2.model_validate(data)
    return manifest, repairs, warnings


def compile_cloud_manifest(manifest, mode, seconds, history, world):
    validate_blender_manifest(manifest)
    manifest, repairs, warnings = preflight_manifest(manifest)
    from story import Episode, Shot, originality
    # Legacy UI, voice and publishing read Shot.text. Strict renderers never read these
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
    report.update(writer='chatgpt-cloud', writer_path='strict-blender-v2',
                  script=manifest.script, target_seconds=seconds, render_backend='blender_strict',
                  staging_repairs=repairs, staging_warnings=warnings)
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
    validate_blender_manifest(manifest)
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


def render_shot_frames(manifest, index, timeline, part, width, height, limits, samples=32, start=1):
    from media import ROOT, command, save_json, tool, gpu_args
    timed = timed_shot(manifest.beats[index], timeline)
    limits.space()
    payload = {'manifest': manifest.model_dump(mode='json'),
               'timed': prepared_beat(manifest,timed,timeline.get('energy'),timeline.get('acoustic_mouth')),
               'assets': resolve(ids_for_shot(manifest,timed.beat)),
               'width':width,'height':height,'samples':samples,'start':start,'output':str(part)}
    job=part/'strict-blender.json'
    diagnostics=part/'strict-diagnostics.json'
    diagnostics.unlink(missing_ok=True)
    save_json(job,payload)
    command([tool('blender'), *gpu_args(), '-b','-t','8','--python-exit-code','1',
             '-P',ROOT/'blender/strict.py','--',job],limits,logfile=part/'render.log')
    if not diagnostics.is_file():
        raise RuntimeError('Missing strict Blender diagnostics; check render.log')
    info=json.loads(diagnostics.read_text(encoding='utf-8'))
    if info.get('frames')!=timed.end_frame:
        raise RuntimeError('Strict Blender frame count mismatch')
    from PIL import Image
    for i in range(1,timed.end_frame+1):
        limits.check()
        path=part/f'frame-{i:04}.jpg'
        with Image.open(path) as img:
            if img.size!=(width,height):
                raise RuntimeError(f'Incorrect frame dimensions: {path}')
            img.verify()

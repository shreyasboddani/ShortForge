"""Isolated, local-only Godot manifest render spike (no publishing or queue writes)."""
import argparse
import json
import subprocess
from pathlib import Path

from shot_manifest import CloudManifestV2, Word, compile_timeline


def main():
    from media import HOME, ROOT, tool
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--timing', type=Path, help='JSON object with measured words and audio_seconds (fixture is synthetic)')
    mode.add_argument('--voice', action='store_true', help='Use real TTS, strict Whisper alignment, captions and technical QA')
    parser.add_argument('--audio', type=Path, help='Optional matching WAV')
    parser.add_argument('--vision', action='store_true', help='With --voice, also run local per-shot vision review')
    parser.add_argument('--godot', required=True, help='Godot 4 executable path')
    args = parser.parse_args()
    manifest = CloudManifestV2.model_validate_json(args.manifest.read_text(encoding='utf-8'))
    if args.voice:
        import os
        from tempfile import mkdtemp
        from godot_backend import compile_cloud_manifest
        from media import Limits, render_episode
        os.environ['SHORTFORGE_GODOT'] = str(Path(args.godot).resolve())
        parent = HOME / 'render-spikes'
        parent.mkdir(parents=True, exist_ok=True)
        out = Path(mkdtemp(prefix='godot-voice-', dir=parent))
        episode, _ = compile_cloud_manifest(manifest, 'block_story', 120, (), 'coast')
        render_episode(episode, out, 'balanced', 'cpu', Limits(1800), print)
        if args.vision:
            from checks import check_manifest_stills, _unload_vision_model
            from studio import local_writer
            limits = Limits(900)
            with local_writer(limits):
                try:
                    checked, _ = check_manifest_stills(manifest, out, limits, print)
                    print(f"Still-match estimate: {checked['visual_accuracy']}%")
                finally:
                    _unload_vision_model()
        print(out / 'episode.mp4')
        return
    if args.vision:
        parser.error('--vision requires --voice')
    alignment = json.loads(args.timing.read_text(encoding='utf-8'))
    words = [Word.model_validate(w) for w in alignment['words']]
    timed = compile_timeline(manifest, words, audio_seconds=alignment['audio_seconds'])
    if args.audio and not args.audio.is_file():
        raise FileNotFoundError(args.audio)
    from tempfile import mkdtemp
    parent = HOME / 'render-spikes'
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix='godot-', dir=parent))
    payload = out / 'timeline.json'
    from godot_backend import prepared_beat
    from asset_library import ids_for_shot, resolve
    assets = resolve({asset for b in timed for asset in ids_for_shot(manifest,b.beat)})
    payload.write_text(json.dumps({'manifest': manifest.model_dump(mode='json'),
                                   'timeline': [prepared_beat(manifest, b) for b in timed], 'assets': assets},
                                  indent=2), encoding='utf-8')
    frame_count = timed[-1].end_frame
    with (out / 'godot.log').open('w', encoding='utf-8') as log:
        subprocess.run([str(Path(args.godot).resolve()), '--path', str(ROOT / 'godot'),
                        '--resolution', '1080x1920', '--write-movie', str(out / 'frame.png'), '--fixed-fps', '30',
                        '--disable-vsync', '--quit-after', str(frame_count), '--', str(payload)],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
    if any(marker in (out / 'godot.log').read_text(encoding='utf-8', errors='replace') for marker in ('SCRIPT ERROR', 'Parse Error', 'ERROR: Failed to load script')):
        raise RuntimeError(f'Godot script error: {out / "godot.log"}')
    diagnostics = out / 'godot-diagnostics.json'
    if not diagnostics.is_file() or json.loads(diagnostics.read_text(encoding='utf-8')).get('frames') != frame_count:
        raise RuntimeError(f'Godot diagnostics missing or frame count mismatch: {out}')
    frames = sorted(out.glob('frame[0-9]*.png'))
    if len(frames) != frame_count:
        raise RuntimeError(f'Expected {frame_count} frames, found {len(frames)} in {out}')
    cmd = [tool('ffmpeg'), '-hide_banner', '-v', 'error', '-framerate', '30',
           '-start_number', str(int(frames[0].stem[5:])), '-i', str(out / 'frame%08d.png')]
    if args.audio:
        cmd += ['-i', str(args.audio.resolve()), '-map', '0:v:0', '-map', '1:a:0',
                '-c:a', 'aac', '-af', 'apad', '-shortest']
    cmd += ['-frames:v', str(frame_count), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
            str(out / 'preview.mp4')]
    subprocess.run(cmd, check=True, timeout=1800)
    print(out / 'preview.mp4')


if __name__ == '__main__':
    main()

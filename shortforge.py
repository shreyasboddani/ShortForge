"""Command-line entry point for offline ShortForge Studio."""

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from media import HOME, PRESETS, configure_soundtrack, read_json, tool
from story import BATCH_SIZES, DEFAULT_MODEL, DEFAULT_SECONDS, MODES, WORLDS, Episode, ollama
from studio import (
    adopt_pilots, brand_drafts, enqueue, export, get_job, jobs, pause, review, revise, run_batch, running_worker,
    worker_lock,
)


def doctor():
    print(f'ShortForge data directory: {HOME}')
    print(f'{platform.platform()} · Python {platform.python_version()} · {os.cpu_count()} logical CPU threads')
    for name in ('blender', 'ffmpeg', 'ffprobe', 'ollama'):
        try:
            executable = tool(name)
            process = subprocess.run([executable, '--version' if name in ('blender', 'ollama') else '-version'],
                                     capture_output=True, text=True, timeout=20, encoding='utf-8', errors='replace')
            lines = (process.stdout or process.stderr).splitlines()
            print(f'{name}: {lines[0] if lines else "unavailable"}')
        except (OSError, subprocess.SubprocessError) as error:
            print(f'{name}: {error}')
    for portable in ('voices/kokoro-v1.0.int8.onnx', 'voices/voices-v1.0.bin', 'voice-alignment/model.bin'):
        print(f'{portable}: {"ready" if (HOME / portable).is_file() else "missing"}')
    try:
        models = ollama('/api/tags').get('models', [])
        print('Ollama local models: ' + (', '.join(model['name'] for model in models) or 'none installed'))
    except OSError:
        print('Ollama is stopped. ShortForge starts it as needed for local story generation.')
    if os.name == 'nt':
        query = ('$cpu=(Get-CimInstance Win32_Processor).Name; '
                 '$gpu=(Get-CimInstance Win32_VideoController).Name -join ", "; '
                 '$ram=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB; '
                 '"$cpu | $gpu | $([Math]::Round($ram,1)) GiB usable RAM"')
        try:
            machine = subprocess.run(['powershell.exe', '-NoProfile', '-Command', query], capture_output=True,
                                     text=True, timeout=15, check=True)
            print(machine.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            print('Windows hardware counters unavailable.')


def drain_cloud_queue(wait_active=False, notify=print):
    """Wait for any currently running production worker, then sequentially run queued Cloud JSON batches."""
    import time

    from cloud_story import enqueue_cloud_batch
    from publishing import prepare_batch

    queue_file = HOME / 'cloud_batches' / 'pending_queue.json'
    active_batch = None
    execution_state = None
    if os.name == 'nt':
        from ctypes import windll

        execution_state = windll.kernel32.SetThreadExecutionState
        execution_state(0x80000001)
    try:
        if wait_active:
            seen = running_worker()
            if seen:
                active_batch = seen.get('batch')
                notify(f'Waiting for active batch {active_batch or ""} to finish before starting queued Cloud batches...'.strip())
                while running_worker() is not None:
                    time.sleep(5)
                time.sleep(3)
                if active_batch:
                    remaining = jobs(active_batch)
                    if any(row['status'] == 'paused' for row in remaining):
                        notify(f'Active batch {active_batch} was paused; leaving pending Cloud queue untouched.')
                        return 0
                    if any(row['status'] in ('queued', 'ready') for row in remaining):
                        notify(f'Finishing remaining slots in batch {active_batch}...')
                        res = run_batch(active_batch, notify=notify)
                        fin = [row['id'] for row in res if row['status'] in ('review', 'approved')]
                        if fin:
                            prepare_batch(active_batch, fin)
        while queue_file.is_file():
            try:
                data = json.loads(queue_file.read_text(encoding='utf-8-sig'))
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                break
            items = [item for item in (data.get('items') or []) if isinstance(item, dict) and item.get('raw')] if isinstance(data, dict) else []
            if not items or not bool(data.get('armed', True)):
                break
            entry = items.pop(0)
            if items:
                temp = queue_file.with_suffix('.tmp')
                temp.write_text(json.dumps({'armed': True, 'items': items}, ensure_ascii=False, indent=2), encoding='utf-8')
                temp.replace(queue_file)
            else:
                queue_file.unlink(missing_ok=True)
            notify(f'Auto-starting queued Cloud batch ({entry.get("count", "?")} videos: {entry.get("first_title", "")})')
            batch, count = enqueue_cloud_batch(
                entry['raw'],
                mode='block_story',
                preset=entry.get('preset') or 'balanced',
                seconds=int(entry.get('seconds') or DEFAULT_SECONDS),
                encoder=entry.get('encoder') or 'amf',
                notify=notify,
            )
            result = run_batch(batch, max_minutes=entry.get('minutes') or None, notify=notify)
            finished = [row['id'] for row in result if row['status'] in ('review', 'approved')]
            if finished:
                prepare_batch(batch, finished)
            notify(f'Finished queued Cloud batch {batch} ({len(finished)}/{count} ready for review)')
    finally:
        if execution_state:
            execution_state(0x80000000)
    return 0


def verify_cut(folder):
    """Re-check an isolated render without enrolling it in the Studio queue."""
    from media import FPS, Limits, verify
    qa = read_json(folder / 'qa.json')
    count = len(qa['performance']['per_shot'])
    if not count:
        raise ValueError('Missing shot timelines')
    parts = [read_json(folder / f'shot-{i:02}' / 'stage.json')['sound'] for i in range(1, count+1)]
    durations = [part['frames']/FPS for part in parts]
    return verify(folder/'episode.mp4', tool('ffprobe'), tool('ffmpeg'), Limits(),
                  qa['width'], qa['height'], sum(durations), [part['words'] for part in parts], durations)


def main():
    parser = argparse.ArgumentParser(prog='shortforge')
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('doctor', help='Check local dependencies')
    check = sub.add_parser('verify-cut', help='Repeat technical QA on a rendered folder without touching jobs')
    check.add_argument('folder', type=Path)
    sub.add_parser('status', help='List production jobs')
    sub.add_parser('studio', help='Open the native desktop studio')
    sub.add_parser('import-pilots', help='Import completed local production benchmarks')
    bench = sub.add_parser('benchmark', help='Run local model or rendering benchmarks', add_help=False)
    bench.add_argument('options', nargs=argparse.REMAINDER)
    references = sub.add_parser('references', help='Analyze local reference videos')
    references.add_argument('videos', type=Path, nargs='+')
    music = sub.add_parser('soundtrack', help='Set the local MP3 used for new drafts')
    music.add_argument('--attribution', help='Required music credit for both publishing destinations')
    music.add_argument('mp3', type=Path)
    remix_parser = sub.add_parser('remix', help='Replace the music on a finished cut and create a new review copy')
    remix_parser.add_argument('job')
    remix_parser.add_argument('--soundtrack', type=Path, help='Use a different local track for this review copy')
    branding = sub.add_parser('watermark', help='Add Plot Misprint branding to finished drafts')
    branding.add_argument('jobs', nargs='+')
    connect = sub.add_parser('connect', help='Authorize an existing posting account')
    connect.add_argument('platform', choices=('youtube', 'instagram', 'tiktok'))
    connect.add_argument('--credentials', type=Path, help='Downloaded Google Desktop OAuth client JSON')
    connect.add_argument('--profile-id', help='Instagram professional account ID')
    publish_cmd = sub.add_parser('publish', help='Upload approved jobs to connected platforms')
    publish_cmd.add_argument('--platforms', nargs='+', choices=('youtube', 'instagram', 'tiktok'), required=True)
    publish_cmd.add_argument('--jobs', nargs='+', required=True, help='Approved job IDs to upload')
    publish_cmd.add_argument('--youtube-visibility', choices=('private', 'unlisted', 'public'), default='private')
    publish_cmd.add_argument('--made-for-kids', action='store_true')
    publish_cmd.add_argument('--tiktok-privacy',
                             choices=('SELF_ONLY', 'MUTUAL_FOLLOW_FRIENDS', 'FOLLOWER_OF_CREATOR', 'PUBLIC_TO_EVERYONE'),
                             default='SELF_ONLY')
    publish_cmd.add_argument('--soundtrack-cleared', action='store_true')
    publish_cmd.add_argument('--realistic-ai', action='store_true')

    run = sub.add_parser('run', help='Write and render a finite batch')
    run.add_argument('--count', type=int, choices=BATCH_SIZES, default=1)
    run.add_argument('--mode', choices=MODES, default='block_story')
    run.add_argument('--idea', default='')
    run.add_argument('--script-file', type=Path)
    run.add_argument('--seconds', type=int, default=DEFAULT_SECONDS)
    run.add_argument('--model', default=DEFAULT_MODEL)
    run.add_argument('--world', choices=tuple(WORLDS), help='Choose the first story world')
    run.add_argument('--dry-run', action='store_true')
    run.add_argument('--write-only', action='store_true', help='Save validated stories for review before rendering')
    render = sub.add_parser('render', help='Render one or more validated local manifests')
    render.add_argument('manifest', type=Path, nargs='+')
    resume = sub.add_parser('resume', help='Resume a previous batch')
    resume.add_argument('batch')
    resume.add_argument('--model', help='Use an installed local model for unfinished scripts in this batch')
    stop = sub.add_parser('pause', help='Pause a running batch')
    stop.add_argument('batch')
    for arg in (run, render):
        arg.add_argument('--preset', choices=tuple(PRESETS), default='balanced')
        arg.add_argument('--encoder', choices=('cpu', 'amf'), default='amf')
    for arg in (run, render, resume):
        arg.add_argument('--max-minutes', type=float)

    cloud = sub.add_parser('cloud', help='Fetch or import ChatGPT Cloud stories and render locally')
    cloud.add_argument('--file', type=Path, help='Import a ChatGPT .json file directly instead of driving Chrome')
    cloud.add_argument('--count', type=int, default=5)
    cloud.add_argument('--chat', default='ShortForge Content Generator')
    cloud.add_argument('--seconds', type=int, default=DEFAULT_SECONDS)
    cloud.add_argument('--theme', default='')
    cloud.add_argument('--port', type=int, default=9222)
    cloud.add_argument('--profile', default='Work', help='Chrome profile name/dir (e.g. Work, Shreyas(Work), Profile 3)')
    cloud.add_argument('--preset', choices=tuple(PRESETS), default='balanced')
    cloud.add_argument('--encoder', choices=('cpu', 'amf'), default='amf')
    cloud.add_argument('--render', action='store_true', help='Start RX 9070 XT rendering right after import')
    restore = sub.add_parser('recover-cloud', help='Match an interrupted Classic batch to the original file for next resume')
    restore.add_argument('batch')
    restore.add_argument('file', type=Path)
    cqueue = sub.add_parser('run-cloud-queue', help='Run queued Cloud JSON batches sequentially after any active batch')
    cqueue.add_argument('--wait-active', action='store_true', help='Wait for the active worker to finish first')

    look = sub.add_parser('preview', help='Render one still per shot of a saved plan, with its narration, fast')
    look.add_argument('job')
    look.add_argument('--shots', type=int, nargs='+', help='Only these shot numbers')
    look.add_argument('--at', type=float, default=.45, help='Where in each shot to take the still, 0 to 1')
    look.add_argument('--samples', type=int, default=16)
    restage_parser = sub.add_parser('restage', help='Re-stage a saved story with the current staging code')
    restage_parser.add_argument('job')
    inspect = sub.add_parser('show', help='Show a job and its technical QA')
    inspect.add_argument('job')
    decision = sub.add_parser('review', help='Record a manual review decision')
    decision.add_argument('job')
    decision.add_argument('decision', choices=('approved', 'rejected'))
    revision = sub.add_parser('revise', help='Regenerate one shot')
    revision.add_argument('job')
    revision.add_argument('shot', type=int)
    source = revision.add_mutually_exclusive_group()
    source.add_argument('--shot-file', type=Path)
    source.add_argument('--caption')
    revision.add_argument('--max-minutes', type=float)
    delivery = sub.add_parser('export', help='Export an approved draft')
    delivery.add_argument('job')
    delivery.add_argument('--destination', type=Path, default=HOME / 'exports')
    delivery.add_argument('--dry-run', action='store_true')

    args = parser.parse_args()
    try:
        if args.action == 'doctor':
            doctor()
        elif args.action == 'verify-cut':
            result = verify_cut(args.folder)
            print(json.dumps(result, indent=2))
            return int(not result['passed'])
        elif args.action == 'recover-cloud':
            from cloud_story import prepare_recovery
            path, count = prepare_recovery(args.batch, args.file)
            print(f'{count} failed stories matched for the next resume. {path}')
        elif args.action == 'studio':
            from desktop import launch

            return launch()
        elif args.action == 'status':
            for row in jobs():
                print(row['batch'], row['id'], row['status'], row['title'] or row['stage'], row['error'] or '')
        elif args.action == 'show':
            from studio import job_folder

            row = get_job(args.job)
            folder = job_folder(row['id'])
            row['files'] = str(folder)
            if (folder / 'qa.json').is_file():
                row['qa'] = read_json(folder / 'qa.json')
            print(json.dumps(row, indent=2, ensure_ascii=False))
        elif args.action == 'preview':
            from media import Limits, preview_episode
            from studio import job_folder

            folder = job_folder(get_job(args.job)['id'])
            episode = Episode.model_validate(read_json(folder / 'episode.json'))
            sheet, seconds = preview_episode(episode, folder / 'preview', Limits(), at=args.at,
                                             samples=args.samples, shots=args.shots)
            print(f'{sheet} ({seconds}s)')
        elif args.action == 'restage':
            import shutil

            from media import Limits, save_json
            from studio import history, job_folder, local_writer
            from writer import restage

            row = get_job(args.job)
            folder = job_folder(row['id'])
            report = read_json(folder / 'originality.json')
            old = Episode.model_validate(read_json(folder / 'episode.json'))
            if old.staging is not None:
                raise ValueError('Re-import the corrected strict manifest; legacy restaging cannot edit a strict Blender draft')
            limits = Limits(40 * 60)
            with worker_lock(), local_writer(limits):
                episode = restage(row['config']['model'], report, old.mode, row['config']['seconds'],
                                  history(skip=row['id']),
                                  limits.check, old.setting, print)
            shutil.copy(folder / 'episode.json', folder / 'episode.before-restage.json')
            episode = episode.model_copy(update={'seed': old.seed})
            save_json(folder / 'episode.json', episode.model_dump())
            print(f'{episode.title}: {len(episode.shots)} shots re-staged. Preview with: shortforge.py preview {row["id"]}')
        elif args.action == 'cloud':
            from cloud_browser import fetch_stories_from_chatgpt
            from cloud_story import enqueue_cloud_batch

            source = args.file if args.file else fetch_stories_from_chatgpt(
                count=args.count, chat_title=args.chat, seconds=args.seconds, theme=args.theme,
                port=args.port, profile=args.profile,
            )
            batch, count = enqueue_cloud_batch(source, preset=args.preset, seconds=args.seconds,
                                               encoder=args.encoder, notify=print)
            print(f'Batch {batch} staged ({count} cloud stories)')
            if args.render:
                result = run_batch(batch, notify=print)
                return int(any(row['status'] == 'failed' for row in result))
        elif args.action == 'run-cloud-queue':
            return drain_cloud_queue(wait_active=args.wait_active, notify=print)
        elif args.action == 'pause':
            pause(args.batch)
        elif args.action == 'review':
            review(args.job, args.decision)
        elif args.action == 'export':
            print(export(args.job, args.destination, args.dry_run))
        elif args.action == 'import-pilots':
            adopt_pilots()
        elif args.action == 'benchmark':
            import benchmark

            sys.argv = [sys.argv[0], *args.options]
            benchmark.main()
        elif args.action == 'references':
            from media import ROOT

            return subprocess.call([sys.executable, str(ROOT / 'scripts/references.py'),
                                    *(str(path) for path in args.videos)])
        elif args.action == 'soundtrack':
            with worker_lock():
                print(configure_soundtrack(args.mp3, args.attribution))
        elif args.action == 'remix':
            from studio import remix

            print(remix(args.job, args.soundtrack))
        elif args.action == 'watermark':
            brand_drafts(args.jobs)
        elif args.action == 'connect':
            from getpass import getpass

            from publishing import (
                check_instagram, check_tiktok, connect, instagram_profiles, meta_app, save_meta_app,
                save_tiktok_app, tiktok_app,
            )

            if args.platform == 'instagram':
                # Hidden prompts: the secret and token go straight to the OS credential store, never on screen.
                if not meta_app():
                    save_meta_app(input('Meta App ID: '), getpass('Meta App Secret (hidden, App settings > Basic): '))
                profiles = instagram_profiles(getpass('Meta User Token from Graph API Explorer (hidden): '))
                chosen = next((p for p in profiles if p['id'] == args.profile_id), None) or (
                    profiles[0] if len(profiles) == 1 else None)
                if not chosen:
                    raise ValueError('Several profiles found; rerun with --profile-id: ' +
                                     ', '.join(f'{p["name"]} {p["id"]}' for p in profiles))
                with worker_lock():
                    account = connect('instagram', profile_id=chosen['id'], page_token=chosen['page_token'])
                print(f'Connected Instagram account {account["name"]}.')
                print(f'Meta verified publishing access for {check_instagram()}')
            elif args.platform == 'tiktok':
                if not tiktok_app():
                    save_tiktok_app(input('TikTok Client Key: '),
                                    getpass('TikTok Client Secret (hidden, leave blank if public PKCE): '))
                with worker_lock():
                    account = connect('tiktok')
                print(f'Connected TikTok account {account["name"]}.')
                print(f'TikTok verified publishing access for {check_tiktok()}')
            else:
                with worker_lock():
                    account = connect(args.platform, credentials_file=args.credentials, profile_id=args.profile_id)
                print(f'Connected {args.platform.title()} account {account["name"]}.')
        elif args.action == 'publish':
            from publishing import ReleaseOptions, upload_batch

            opts = ReleaseOptions(
                made_for_kids=args.made_for_kids, youtube_visibility=args.youtube_visibility,
                realistic_ai=args.realistic_ai, soundtrack_cleared=args.soundtrack_cleared,
                tiktok_privacy=args.tiktok_privacy,
            )
            by_batch = {}
            for job_id in dict.fromkeys(args.jobs):
                by_batch.setdefault(get_job(job_id)['batch'], []).append(job_id)
            total = 0
            for batch_id, ids in by_batch.items():
                total += upload_batch(batch_id, ids, tuple(args.platforms), opts, notify=print)
            print(f'Confirmed {total} deliveries across {len(args.jobs)} jobs.')
        else:
            if args.action == 'run':
                script = args.script_file.read_text(encoding='utf-8-sig') if args.script_file else ''
                if args.dry_run:
                    print(json.dumps(dict(count=args.count, mode=args.mode, preset=args.preset,
                                          model=args.model, target_seconds=args.seconds, encoder=args.encoder,
                                          max_minutes=args.max_minutes), indent=2))
                    return 0
                batch = enqueue(args.count, args.mode, args.preset, args.model, args.idea,
                                script, args.seconds, args.encoder, lead_world=args.world)
            elif args.action == 'render':
                batch = enqueue(preset=args.preset, encoder=args.encoder, manifests=tuple(
                    Episode.model_validate(read_json(path)) for path in args.manifest
                ))
            elif args.action == 'revise':
                batch = revise(args.job, args.shot, args.shot_file, args.caption)
            else:
                batch = args.batch
            print(f'Batch {batch}', flush=True)
            result = run_batch(batch, args.max_minutes, write_only=getattr(args, 'write_only', False),
                               model_override=args.model if args.action == 'resume' else None)
            for row in result:
                print(row['id'], row['status'], row['title'] or '', row['error'] or '')
            return int(any(row['status'] == 'failed' for row in result))
    except (ValueError, OSError, RuntimeError) as error:
        print(f'ShortForge: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

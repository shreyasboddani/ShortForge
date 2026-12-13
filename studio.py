"""Persistent local production queue shared by the CLI and Review Studio."""

from base64 import b64encode
from contextlib import contextmanager, nullcontext
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import threading
import time
from uuid import uuid4

import abort
from media import (
    HOME, PRESETS, Limits, Paused, StoryDurationError, channel_brand, command, master_audio, read_json, render_episode, save_json,
    tool, verify, watermark_video,
)
from story import (
    ART_MODEL, BATCH_SIZES, DEFAULT_MODEL, DEFAULT_SECONDS, MAX_SECONDS, MIN_SECONDS, MODES, WORLDS,
    Episode, Shot, StoryValidationError, coverage_preflight, generate, local_model_tag, ollama, originality,
    review_rendered_frames, visual_preflight,
)


JOB_STATES = ('queued', 'writing', 'ready', 'rendering', 'paused', 'failed', 'review', 'approved', 'rejected')
STORY_DIRECTIONS = {
    'coast': 'Start with an intriguing misdelivery or choice. Pay it off through a specific clue and visible handoff.',
    'alpine': 'Use the isolation, falling snow and elevation to make a personal decision harder. Stage an action and its result.',
    'metro': 'Use the pressure of a shared timetable or city etiquette. Let one small lie escalate in public before a specific payoff.',
    'garden': 'Lead with a visual rule that belongs to a living place. Give the protagonist an unexpected personal reason to change it.',
    'orbital': 'Build a personal conflict around a simple fictional rule tied to the view of space. Make the final answer visible. Show no floating people.',
}
STORY_SPARKS = (
    'Tone spark: eerie psychological dread or supernatural suspense that clicks into place on the last line.',
    'Tone spark: razor-sharp ironic comedy where a scheme, brag, or misunderstanding backfires spectacularly.',
    'Tone spark: high-stakes sci-fi or surreal mystery where an everyday town habit hides a shocking physical truth.',
    'Tone spark: bittersweet, quiet emotional gut-punch that makes the viewer rethink every clue from line one.',
    'Tone spark: tense cat-and-mouse thriller or survival riddle with a ticking deadline and zero wasted motion.',
    'Tone spark: dark fairytale or urban legend atmosphere in an unforgettable original setting nobody has seen before.',
)
STORY_ARCS = (
    ('discovery', 'Open on a contradiction. Let two pieces of evidence change the original explanation and reveal the real cause.'),
    ('relationship', 'Start with an act that strains a relationship. A costly gesture should reveal what the lead values.'),
    ('comedy of errors', 'Let two people pursue incompatible goals. Escalate through mistakes and end on a visual gag or reveal.'),
    ('ticking clock', 'Give the lead a tangible deadline. Each setback should change the plan and force a decision under pressure.'),
    ('reversal', 'Give the lead an early win with an unintended consequence. Use the final choice to change what the win means.'),
    ('perspective shift', 'Make the lead certain about somebody else. Show an event that reverses their judgment and changes what they do.'),
    ('heist', 'Establish a clear harmless goal, a simple plan, and obstacles. Pay off a small setup with a clever physical action.'),
    ('moral dilemma', 'Set up two imperfect outcomes. Let the lead decide, show the consequence, and leave the cost visible.'),
)
BACKUP_WRITER = 'qwen3.5:9b'
STORY_ATTEMPTS = 3
REQUEUE_ROUNDS = 2
RENDER_ATTEMPTS = 3


@contextmanager
def database():
    HOME.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(HOME / 'studio.sqlite3', timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('''CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, batch TEXT NOT NULL, created INTEGER NOT NULL,
            status TEXT NOT NULL, stage TEXT NOT NULL, config TEXT NOT NULL,
            title TEXT, error TEXT, reviewed_at INTEGER
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS jobs_by_batch ON jobs(batch, status)')
        with conn:
            yield conn
    finally:
        conn.close()


def _try_lock(handle):
    """Take the worker lock without waiting. Returns False when another worker holds it."""
    handle.seek(0)
    try:
        if os.name == 'nt':
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(handle):
    handle.seek(0)
    if os.name == 'nt':
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_UN)


@contextmanager
def worker_lock(batch=None):
    """One production worker at a time, from any window or the command line.

    The holder also writes worker.json so the desktop app can show what is running even when the batch was
    started somewhere else.
    """
    HOME.mkdir(parents=True, exist_ok=True)
    note = HOME / 'worker.json'
    with (HOME / 'worker.lock').open('a+b') as lock:
        for attempt in range(6):  # a status check may hold the lock for an instant
            if _try_lock(lock):
                break
            time.sleep(.1)
        else:
            raise RuntimeError('A ShortForge production worker is already running')
        note.write_text(json.dumps({'pid': os.getpid(), 'batch': batch, 'started': time.time()}), encoding='utf-8')
        try:
            yield
        finally:
            note.unlink(missing_ok=True)
            _unlock(lock)


def running_worker():
    """What the production worker is doing right now, or None when no worker holds the lock."""
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / 'worker.lock').open('a+b') as lock:
        if _try_lock(lock):
            _unlock(lock)
            return None
    try:
        return json.loads((HOME / 'worker.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def set_job(job_id, status, stage, error=None, title=None):
    if status not in JOB_STATES:
        raise ValueError('Invalid job state')
    with database() as conn:
        conn.execute('''UPDATE jobs SET status=?, stage=?, error=?, title=COALESCE(?, title),
                     reviewed_at=CASE WHEN ? IN ('approved','rejected') THEN ? ELSE NULL END WHERE id=?''',
                     (status, stage, error, title, status, int(time.time()), job_id))


def jobs(batch=None):
    with database() as conn:
        if batch:
            rows = conn.execute('SELECT * FROM jobs WHERE batch=? ORDER BY rowid', (batch,))
        else:
            rows = conn.execute('SELECT * FROM jobs ORDER BY rowid DESC')
        return [dict(row) | {'config': json.loads(row['config'])} for row in rows]


def get_job(job_id):
    with database() as conn:
        row = conn.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
    if row is None:
        raise ValueError('Unknown job')
    return dict(row) | {'config': json.loads(row['config'])}


def job_folder(job_id):
    # Every id is minted internally and checked again before filesystem use.
    if len(job_id) != 12 or any(c not in '0123456789abcdef' for c in job_id):
        raise ValueError('Invalid job identifier')
    return HOME / 'jobs' / job_id


def enqueue(count=1, mode='block_story', preset='balanced', model=DEFAULT_MODEL, idea='',
            script='', seconds=DEFAULT_SECONDS, encoder='cpu', manifests=(), lead_world=None,
            cloud_sources=(), cloud_batch_id=None):
    # Imported Cloud files may hold any number of stories; menu-driven batches keep the fixed sizes.
    size_ok = 1 <= len(manifests or cloud_sources) <= max(BATCH_SIZES) if manifests or cloud_sources else count in BATCH_SIZES
    if manifests:
        count = len(manifests)
    if not size_ok or mode not in MODES or preset not in PRESETS:
        raise ValueError('Unsupported batch size, mode, or render preset')
    if not MIN_SECONDS <= seconds <= MAX_SECONDS or encoder not in ('cpu', 'amf'):
        raise ValueError('Target duration or encoder is outside the supported range')
    if len(idea) > 900 or len(script) > 3400 or len(model) > 120 or not model.strip():
        raise ValueError('Model, idea or script exceeds the supported input size')
    if lead_world is not None and lead_world not in WORLDS:
        raise ValueError('Choose an available story world')
    if cloud_sources and (model != 'chatgpt-cloud' or manifests or len(cloud_sources) != count):
        raise ValueError('Each cloud job needs exactly one original story')
    if cloud_batch_id is not None and (not cloud_sources or not re.fullmatch('[0-9a-f]{12}', cloud_batch_id)):
        raise ValueError('Invalid cloud batch ID')
    batch = cloud_batch_id or uuid4().hex[:12]
    worlds = tuple(WORLDS)
    start = worlds.index(lead_world) if lead_world else (int(batch, 16) % len(worlds) if count > 1 else 0)
    opening_arc = (int(batch, 16) // len(worlds)) % len(STORY_ARCS)
    config = dict(mode=mode, preset=preset, model=model, idea=idea, script=script,
                  seconds=seconds, encoder=encoder)
    with database() as conn:
        for i in range(count):
            job_id = uuid4().hex[:12]
            if manifests:
                episode = manifests[i]
                folder = job_folder(job_id)
                folder.mkdir(parents=True)
                save_json(folder / 'episode.json', episode.model_dump())
                title, stage, status = episode.title, 'Manifest supplied', 'ready'
            elif cloud_sources:
                folder = job_folder(job_id)
                folder.mkdir(parents=True)
                source = cloud_sources[i]
                # Commit the source before the job is visible, even if Studio closes during art generation.
                save_json(folder / 'cloud-source.json', source.model_dump(exclude_unset=True, mode='json'))
                title, stage, status = source.title, 'Cloud story saved for staging', 'queued'
            else:
                title, stage, status = None, 'Waiting for local writer', 'queued'
            options = config | ({'mode': episode.mode, 'world': episode.setting} if manifests else
                                {'world': worlds[(start + i) % len(worlds)],
                                 'arc': STORY_ARCS[(opening_arc + i) % len(STORY_ARCS)][0]})
            conn.execute('INSERT INTO jobs(id,batch,created,status,stage,config,title) VALUES(?,?,?,?,?,?,?)',
                         (job_id, batch, int(time.time()), status, stage, json.dumps(options), title))
    return batch


@contextmanager
def local_writer(limits):
    process = None
    log = None
    try:
        try:
            ollama('/api/version', timeout=min(2, limits.check()))
        except OSError:
            env = os.environ.copy()
            env.update(OLLAMA_HOST='127.0.0.1:11434', OLLAMA_NO_CLOUD='1', OLLAMA_VULKAN='1',
                       OLLAMA_MODELS=str(HOME / 'models'), OLLAMA_NUM_PARALLEL='1',
                       OLLAMA_MAX_LOADED_MODELS='1',
                       # Halves the context cache so more of a large writer fits in VRAM instead of spilling into
                       # shared system memory, which the GPU reads over PCIe far slower than its own memory.
                       OLLAMA_FLASH_ATTENTION='1', OLLAMA_KV_CACHE_TYPE='q8_0')
            log = (HOME / 'ollama.log').open('w', encoding='utf-8')
            process = subprocess.Popen([tool('ollama'), 'serve'], env=env, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            until = time.monotonic() + 35
            while True:
                limits.check()
                if process.poll() is not None or time.monotonic() > until:
                    raise RuntimeError('Local Ollama could not start. See ollama.log.')
                try:
                    ollama('/api/version', timeout=min(1, limits.check()))
                    break
                except OSError:
                    time.sleep(.25)
        yield
    finally:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if log:
            log.close()


def history(skip=None):
    past = []
    for row in jobs():
        if row['id'] != skip:
            path = job_folder(row['id']) / 'episode.json'
            if path.exists():
                past.append(Episode.model_validate(read_json(path)))
    return list(reversed(past))


SERIOUS_FRAME_NOTE = re.compile(
    r'crop|cut off|missing|not visible|not present|unreadable|illegible|wrong (?:prop|object|character|person|place)|'
    r'blank|black frame|artifact|floating|hidden|blocked|obscured|unavailable', re.I)


def serious_frame_notes(notes):
    """Rendered-frame notes that name a real defect. The vision model also comments on camera height or framing
    taste ("eye level rather than overhead", "No issues found"); those stay on the Review page but hold nothing."""
    return [note for note in notes or [] if SERIOUS_FRAME_NOTE.search(note) and not re.search(r'\bno issues\b', note, re.I)]


def review_video(episode, folder, limits):
    from PIL import Image

    with local_writer(limits):
        available = {model['name'] for model in ollama('/api/tags', timeout=min(10, limits.check())).get('models', [])}
        model = next((tag for tag in (ART_MODEL, DEFAULT_MODEL) if tag in available and local_model_tag(tag)
                      and 'vision' in ollama('/api/show', {'model': tag}, min(10, limits.check())).get('capabilities', [])), None)
        if model is None:
            raise ValueError('No installed Ollama vision model was available for this check')

        # Include the frames before and after the decisive action, as well as the opening and clue.
        center = len(episode.shots) // 2
        clue = min((i for i, shot in enumerate(episode.shots[1:-1], 1) if shot.camera == 'insert'),
                   key=lambda i: abs(i - center), default=center)
        action = next((i for i in range(len(episode.shots) - 2, 0, -1)
                       if episode.shots[i].action in ('give', 'press', 'open', 'close', 'sit', 'rise')),
                      None)
        samples = list(dict.fromkeys(((0, .40), (1, .57), (clue, .59), (len(episode.shots) - 1, .59))))
        if action is not None:
            samples.extend(((action, .22), (action, .84)))
        # Arrivals at new places and performances are where bad staging shows. Spread a few more checks across them.
        arrivals = [i for i, shot in enumerate(episode.shots[1:-1], 1)
                    if shot.blocking and (shot.blocking.location != episode.shots[i - 1].blocking.location
                                          or shot.blocking.gesture in ('play_drums', 'piano', 'chess', 'pull_chair',
                                                                       'swing_door', 'readout', 'bow', 'deposit', 'pin'))]
        taken = {index for index, _ in samples}
        extra = [i for i in arrivals if i not in taken]
        samples.extend((i, .55) for i in extra[::max(1, len(extra) // 5)][:5])
        samples = list(dict.fromkeys(samples))
        samples.sort()
        props = {p.slot: p.name for p in episode.design.props} if episode.design else {}
        shots, images = [], []
        for index, moment in samples:
            shot = episode.shots[index]
            part = folder / f'shot-{index + 1:02}'
            frames = read_json(part / 'stage.json')['sound']['frames']
            frame = part / f'frame-{max(1, round(frames * moment)):04}.jpg'
            with Image.open(frame) as image, BytesIO() as encoded:
                image.thumbnail((384, 640))
                image.save(encoded, format='JPEG', quality=85)
                images.append(b64encode(encoded.getvalue()).decode('ascii'))
            shots.append({'shot': index + 1, 'time_in_shot': moment, 'line': shot.text,
                          'camera': shot.camera, 'action': shot.action, 'actor': shot.actor,
                          'cast': shot.blocking.cast, 'location': shot.blocking.location,
                          'object': props.get(shot.blocking.object, shot.blocking.object)})
        return review_rendered_frames(model, shots, images, limits.check), {index + 1 for index, _ in samples}


def reframe_shot(episode, number, camera, seconds):
    """The same plan with one shot's camera changed, or None when that plan would break a rule."""
    plan = episode.model_dump()
    if not 1 <= number <= len(plan['shots']):
        return None
    shot = plan['shots'][number - 1]
    if camera == shot['camera'] or (camera == 'insert' and shot['blocking']['object'] == 'none'):
        return None
    shot['camera'] = camera
    try:
        revised = Episode.model_validate(plan)
        coverage_preflight(revised, seconds)
        return None if visual_preflight(revised) else revised
    except ValueError:
        return None


def reframe_reviewed_shot(episode, check, sampled, seconds):
    if check.reframe_shot not in sampled or not check.camera or not check.notes:
        return episode
    return reframe_shot(episode, check.reframe_shot, check.camera, seconds) or episode


def defect_fixes(note, shot):
    """Cameras worth trying for a named defect, best first. Framing is the only fix applied automatically."""
    low = note.lower()
    both = shot.blocking.cast == 'both'
    if re.search(r'prop|clue|object|unreadable|illegible|hand', low) and shot.blocking.object != 'none':
        order = ('insert', 'two' if both else shot.actor, 'wide')
    elif re.search(r'missing|not visible|not present|hidden|blocked|obscured', low):
        order = ('two', 'wide', 'overhead') if both else ('wide', shot.actor, 'two')
    else:  # cropped, cut off, floating or an artifact near the frame edge: pull back
        order = ('wide', 'two' if both else shot.actor, 'overhead')
    return [camera for camera in order if camera in ('insert', 'left', 'right', 'two', 'wide', 'overhead')]


def improve_render(episode, folder, limits, render, save, seconds, progress, rounds=3):
    """Review rendered frames and re-render the worst defective shot with a new camera, up to `rounds` times.

    Only the changed shot is rendered again; every other shot reuses its cached frames. Returns the final plan,
    the latest notes and whether any serious defect is still visible.
    """
    tried = {}
    for attempt in range(rounds + 1):
        checked, sampled = review_video(episode, folder, limits)
        serious = serious_frame_notes(checked.notes)
        if not serious or attempt == rounds:
            return episode, checked.notes, bool(serious)
        named = [int(m[1]) for note in serious for m in [re.search(r'\bshot (\d+)', note, re.I)] if m]
        targets = list(dict.fromkeys(([checked.reframe_shot] if checked.reframe_shot else []) + named))
        revised = None
        for number in (n for n in targets if n in sampled):
            note = next((n for n in serious if re.search(rf'\bshot {number}\b', n, re.I)), serious[0])
            options = ([checked.camera] if checked.camera and number == checked.reframe_shot else []) + \
                defect_fixes(note, episode.shots[number - 1])
            for camera in dict.fromkeys(options):
                if camera in tried.setdefault(number, {episode.shots[number - 1].camera}):
                    continue
                tried[number].add(camera)
                revised = reframe_shot(episode, number, camera, seconds)
                if revised:
                    progress(f'Re-rendering shot {number} with a {camera} camera ({attempt + 1}/{rounds}): {note[:90]}')
                    break
            if revised:
                break
        if revised is None:
            return episode, checked.notes, True
        episode = revised
        save(episode)
        render(episode)
    return episode, checked.notes, True


def write_draft(job, brief, past, limits, update, attempt, problem):
    writer = job['model']
    with local_writer(limits):
        if attempt > 2 or (attempt > 1 and job['seconds'] < 90):
            models = ollama('/api/tags', timeout=min(10, limits.check())).get('models', [])
            installed = {model['name'] for model in models}
            priority = (writer, DEFAULT_MODEL, ART_MODEL, BACKUP_WRITER) if job['seconds'] < 90 else (
                writer, DEFAULT_MODEL, ART_MODEL)
            writers = [name for name in dict.fromkeys(priority) if name in installed and local_model_tag(name)]
            if writers:
                writer = writers[(attempt - 2) % len(writers)]
        if problem:
            brief += f'\nFix the actual problem from the previous attempt: {problem}'
            if 'art pass' in problem.casefold():
                brief += ('\nGive the clue a name with a real object in it, such as a tag, card, tile, ticket, '
                          'badge or token. Describe its shape, color and one readable mark.')
            if 'spoken cut' in problem.casefold():
                brief += ('\nDevelop the shorter scenes with a reaction, obstacle or choice that moves the plot. '
                          'Use a few more spoken words per beat to reach the original duration.')
        legacy_hints = job["seconds"] < 90 or os.getenv("SHORTFORGE_WRITER") == "legacy"
        if legacy_hints and (attempt >= 3 or problem):
            brief += ('\nKeep the world and the requested tone. Use one simple visible rule, two people, one '
                      'clue and one consequence the viewer can see. Rebuild the premise if it depends on '
                      'something Blender cannot show. Introduce the leads and immediate stakes up front. '
                      'Use the same recognizable clue from setup to payoff and explain why each move is necessary.')
        if legacy_hints and (attempt >= 3 or problem):
            brief += ('\nRecover with a strange but simple town custom people carry out themselves. Make the '
                      'exception an unexpected public choice, and the stakes personal between the two leads. '
                      'Use an ordinary handheld clue with a readable mark. Resolve it through a choice and '
                      'a handoff the renderer can show. Avoid magic cures, hidden mechanisms and unseen crowds.')
        update('writing', f'Writing attempt {attempt}/{STORY_ATTEMPTS} with local {writer}')
        episode, report = generate(writer, job['mode'], brief, job['script'], job['seconds'], past,
                                   limits.check, job.get('world', 'coast'), lambda stage: update('writing', stage))
    issues = visual_preflight(episode)
    if issues:
        raise StoryValidationError(issues[0])
    return episode, report | {'writer': writer, 'target_seconds': job['seconds']}


def render_with_retries(episode, folder, settings, limits, progress, captions, target):
    encoder = settings['encoder']
    for attempt in range(1, RENDER_ATTEMPTS + 1):
        try:
            return render_episode(episode, folder, settings['preset'], encoder, limits, progress,
                                  captions, target_seconds=target)
        except StoryDurationError:
            raise
        except (ValueError, KeyError, OSError, RuntimeError) as error:
            limits.check()
            missing_tool = isinstance(error, FileNotFoundError) and 'is required.' in str(error)
            if attempt == RENDER_ATTEMPTS or missing_tool:
                raise
            progress(f'Retrying render {attempt + 1}/{RENDER_ATTEMPTS} · {str(error)[:155]}')
            if encoder == 'amf' and ('ffmpeg' in str(error).casefold() or attempt == RENDER_ATTEMPTS - 1):
                encoder = 'cpu'


def run_batch(batch, max_minutes=None, notify=print, minimum_disk_gb=3, write_only=False, model_override=None):
    if max_minutes is not None and max_minutes <= 0:
        raise ValueError('Runtime budget must be positive')
    if not jobs(batch):
        raise ValueError('Unknown batch')
    stop = HOME / f'pause-{batch}'
    limits = Limits(max_minutes * 60 if max_minutes else None, stop, minimum_disk_gb)
    current = None
    problem = ''
    requeues = {}  # bounded repair rounds behind remaining slots so stubborn slots retry without blocking a 20-vid run

    def update(status, stage, **kwargs):
        if problem and status in ('writing', 'paused'):
            kwargs.setdefault('error', problem[:900])
        set_job(current, status, stage, **kwargs)
        notify(f'{current}  {stage}')

    finished = threading.Event()
    with worker_lock(batch):
        stop.unlink(missing_ok=True)
        abort.watch(stop, finished)
        rows = jobs(batch)
        pending = [row for row in rows if row['status'] not in ('review', 'approved', 'rejected')]
        if any(row['config'].get('model') == 'chatgpt-cloud' and row['status'] == 'failed' for row in pending):
            from cloud_story import restore_pending
            try:
                restore_pending(batch, pending, notify, limits)
            except (Paused,KeyboardInterrupt):
                stop.unlink(missing_ok=True)
                notify(f'Batch {batch} paused during recovery. Resume to continue.')
                return jobs(batch)
        prepared = [row for row in pending if (job_folder(row['id']) / 'episode.json').is_file()
                    and not (job_folder(row['id']) / 'story-repair.json').is_file()]
        to_write = [row for row in pending if row not in prepared]
        to_write.sort(key=lambda row: row['stage'] == 'Story repair queued after the other slots')
        try:
            if model_override and any(row['config'].get('model') != 'chatgpt-cloud' for row in to_write):
                with local_writer(limits):
                    installed = {model['name'] for model in ollama('/api/tags', timeout=limits.check()).get('models', [])}
                if not local_model_tag(model_override) or model_override not in installed:
                    raise ValueError(f'Install {model_override} locally before changing the batch writer')
                with database() as conn:
                    for row in to_write:
                        if row['config'].get('model') == 'chatgpt-cloud':
                            continue
                        row['config']['model'] = model_override
                        conn.execute('UPDATE jobs SET config=? WHERE id=?', (json.dumps(row['config']), row['id']))
            pending = [*prepared, *to_write]
            while pending:
                row = pending.pop(0)
                current = row['id']
                problem = row['error'] or ''
                limits.check()
                folder = job_folder(current)
                manifest = folder / 'episode.json'
                original = folder / 'originality.json'
                repair = folder / 'story-repair.json'
                settings = row['config']
                world = settings.get('world', 'coast')
                brief = settings['idea']
                if not settings['script'] and settings['mode'] != 'anime_drama' and (len(rows) > 1 or not brief.strip()):
                    if settings.get('seconds', 120) >= 90 and os.getenv('SHORTFORGE_WRITER') != 'legacy':
                        idx = rows.index(row) if row in rows else 0
                        spark = STORY_SPARKS[idx % len(STORY_SPARKS)]
                        brief = (f'{brief}\n{spark}\nInvent any completely original setting, genre, visual premise, '
                                 'and character dynamic — never copy canned plots or stock towns.').strip()
                    else:
                        direction = STORY_DIRECTIONS.get(world, '')
                        arc = dict(STORY_ARCS).get(settings.get('arc'), '')
                        brief = f'{brief}\nDistinct direction for this episode: {direction}\nStory structure: {arc}'
                past = None
                needs_story = not manifest.is_file() or repair.is_file()
                if repair.is_file():
                    problem = read_json(repair)['problem']
                if settings.get('model') == 'chatgpt-cloud' and needs_story:
                    source = folder / 'cloud-source.json'
                    if not source.is_file():
                        update('failed', 'Restore the original Cloud JSON', error=(problem or 'Missing cloud manifest and source')[:900])
                        continue
                    from cloud_story import CloudStory, stage_cloud_job
                    try:
                        update('writing', 'Recovering this story from its saved cloud source')
                        raw_source = read_json(source)
                        if settings['mode'] == 'anime_drama' and 'anime' in raw_source:
                            from anime_cloud import AnimeStory
                            item = AnimeStory.model_validate(raw_source)
                        else:
                            item = CloudStory.model_validate(raw_source)
                        with local_writer(limits):
                            stage_cloud_job(row, item, history(current), notify, use_local_art=True)
                        repair.unlink(missing_ok=True)
                        needs_story = False
                        problem = ''
                    except (Paused, KeyboardInterrupt):
                        raise
                    except Exception as error:
                        limits.check()
                        if requeues.get(current, 0) < REQUEUE_ROUNDS:
                            requeues[current] = requeues.get(current, 0) + 1
                            update('queued', 'Retrying saved cloud story after other jobs', error=str(error)[:900])
                            pending.append(get_job(current))
                        else:
                            update('failed', 'Cloud recovery needs attention', error=str(error)[:900])
                        continue
                attempts = 1 if requeues.get(current, 0) else STORY_ATTEMPTS
                for attempt in range(1, attempts + 1):
                    limits.check()
                    if needs_story:
                        try:
                            if past is None:
                                past = history(current)
                            episode, production = write_draft(settings, brief, past, limits, update, attempt, problem)
                            folder.mkdir(parents=True, exist_ok=True)
                            save_json(original, production)
                            save_json(manifest, episode.model_dump())
                            repair.unlink(missing_ok=True)
                            stage = 'Story plan saved' if write_only else 'Story validated. Starting video render'
                            update('ready', stage, title=episode.title)
                        except (Paused, KeyboardInterrupt):
                            raise
                        except Exception as error:
                            limits.check()
                            problem = str(error) or type(error).__name__
                            if repair.is_file():
                                save_json(repair, {'problem': problem})
                            if attempt == attempts:
                                recoverable = (isinstance(error, (StoryValidationError, ValueError, KeyError, TypeError,
                                                                  RuntimeError, OSError))
                                               and not isinstance(error, FileNotFoundError))
                                if recoverable and not write_only and requeues.get(current, 0) < REQUEUE_ROUNDS:
                                    requeues[current] = requeues.get(current, 0) + 1
                                    update('queued', 'Story repair queued after the other slots', error=problem[:900])
                                    pending.append(get_job(current))
                                else:
                                    update('failed', f'Writing needs attention after {attempt} attempts', error=problem[:900])
                            else:
                                update('writing', f'Repairing this draft · {problem[:155]}', error=problem[:900])
                            continue
                    if write_only:
                        break
                    try:
                        episode = Episode.model_validate(read_json(manifest))
                        if not original.exists():
                            save_json(original, originality(episode, history(current)))
                        production = read_json(original)
                        visual_issues = visual_preflight(episode)
                        if visual_issues:
                            production['visual_preflight'] = visual_issues
                            save_json(original, production)
                            if production.get('writer'):
                                raise StoryValidationError(visual_issues[0])
                            update('ready', 'Story plan needs visual revision', error=visual_issues[0])
                            break
                        override = folder / 'caption-edits.json'
                        target = production.get('target_seconds')
                        captions = read_json(override) if override.is_file() else None
                        progress = lambda stage: update('rendering', stage)
                        if episode.version == 2 and production.get('writer') and 'stills_check' not in production:
                            try:  # check 3: preview stills against their lines with local vision, before the render
                                from checks import check_stills

                                progress('Checking preview stills with local vision')
                                episode, notes = check_stills(episode, folder / 'stills-check', limits, progress,
                                                              local_ctx=lambda: local_writer(limits))
                                save_json(manifest, episode.model_dump())
                                production['stills_check'] = notes or ['Every preview still matched its line']
                                save_json(original, production)
                            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                                limits.check()
                                production['stills_check'] = [f'Stills check unavailable · {str(error)[:140]}']
                                save_json(original, production)
                        render_with_retries(episode, folder, settings, limits, progress, captions, target)
                        frame_notes = []
                        if episode.staging is not None:
                            try:
                                from checks import check_manifest_stills, _unload_vision_model
                                with local_writer(limits):
                                    try:
                                        checked, retry = check_manifest_stills(episode.staging, folder, limits, progress)
                                    finally:
                                        _unload_vision_model()
                                if retry:
                                    plan = episode.model_dump(mode='json')
                                    for index in retry:
                                        beat = plan['staging']['beats'][index]
                                        beat['camera'], beat['retry_camera'] = beat['retry_camera'], None
                                    episode = Episode.model_validate(plan)
                                    save_json(manifest, episode.model_dump())
                                    progress(f'Rendering {len(retry)} explicitly authored alternate cameras')
                                    render_with_retries(episode, folder, settings, limits, progress, captions, target)
                                    with local_writer(limits):
                                        try:
                                            checked, _ = check_manifest_stills(episode.staging, folder, limits, progress)
                                        finally:
                                            _unload_vision_model()
                                frame_notes = [f"Local still-match estimate: {checked['visual_accuracy']:.1f}% "
                                               f"({checked['passed_shots']} passed, {checked['failed_shots']} failed, "
                                               f"{checked['uncertain_shots']} unverified). See sync-report.json; inspect motion manually."]
                            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                                limits.check()
                                frame_notes = [f'Strict Blender visual review unavailable: {str(error)[:180]}']
                            production['render_review'] = frame_notes
                            save_json(original, production)
                        still_bad = False
                        if episode.version == 2 and production.get('writer'):
                            try:
                                progress('Checking rendered clue, cast, and payoff with local vision')
                                episode, frame_notes, still_bad = improve_render(
                                    episode, folder, limits,
                                    lambda plan: render_with_retries(plan, folder, settings, limits, progress, captions, target),
                                    lambda plan: save_json(manifest, plan.model_dump()),
                                    target or settings['seconds'], progress)
                            except (ValueError, KeyError, OSError, RuntimeError) as error:
                                limits.check()
                                frame_notes = [f'Rendered-frame review unavailable. {str(error)[:140]}']
                            production['render_review'] = frame_notes
                            save_json(original, production)
                        editorial = production.get('ending_review') or {}
                        context = production.get('viewer_context')
                        still_notes = [note for note in production.get('stills_check', []) if 'still visible' in note]
                        audit = [note for note in production.get('staging_audit') or [] if 'is never mentioned' not in note]  # unused props are harmless
                        cautions = (serious_frame_notes(frame_notes) or still_notes or audit or
                                    context is not None and not context.get('checked') or
                                    editorial.get('staging_issues') or editorial.get('clarity_issues') or
                                    not editorial.get('plot_resolves', True) or not editorial.get('result_is_staged', True))
                        stage = 'Review story and staging notes' if cautions else 'Ready for editorial review'
                        update('review', stage, title=episode.title)
                        try:  # opt-in per batch; never stops the queue
                            from autopost import after_render
                            # A defect that survived every re-render is held for the owner instead of posted.
                            after_render(batch, current, not still_bad, notify)
                        except Exception as error:  # noqa: BLE001
                            notify(f'{current}  Auto-upload skipped: {str(error)[:160]}')
                        break
                    except (StoryDurationError, StoryValidationError) as error:
                        if settings.get('model') == 'chatgpt-cloud' or (episode.staging is not None):
                            update('failed', 'Cloud manifest needs correction and re-import', error=str(error)[:900])
                            break
                        problem = (f'Keep the premise of {episode.title}: {episode.logline} '
                                   f'{error}')
                        save_json(repair, {'problem': problem})
                        if attempt == attempts:
                            if requeues.get(current, 0) >= REQUEUE_ROUNDS:
                                update('failed', 'Story still breaks the shot rules after repair rounds', error=problem[:900])
                            else:
                                requeues[current] = requeues.get(current, 0) + 1
                                update('queued', 'Story repair queued after the other slots', error=problem[:900])
                                pending.append(get_job(current))
                            break
                        else:
                            needs_story = True
                            update('writing', f'Repairing the story before rendering · {problem[:140]}', error=problem[:900])
                    except (Paused, KeyboardInterrupt):
                        raise
                    except Exception as error:
                        limits.check()
                        msg = (str(error) or type(error).__name__)[:900]
                        if not isinstance(error, FileNotFoundError) and requeues.get(current, 0) < REQUEUE_ROUNDS:
                            requeues[current] = requeues.get(current, 0) + 1
                            shutil.rmtree(folder / 'stills-check', ignore_errors=True)
                            update('queued', 'Render retry queued after the other slots', error=msg)
                            pending.append(get_job(current))
                        else:
                            update('failed', 'Render needs attention after retries', error=msg)
                        break
            return jobs(batch)
        except (Paused, KeyboardInterrupt) as error:
            if current:
                update('paused', str(error) or 'Interrupted')
            notify(f'Batch {batch} paused. Resume to use completed stages.')
            return jobs(batch)
        finally:
            finished.set()
            stop.unlink(missing_ok=True)


def remove_jobs(job_ids):
    """Drop unfinished or failed drafts from the queue. Their folders stay on disk."""
    removable = [row['id'] for row in jobs() if row['id'] in set(job_ids) and row['status'] != 'approved']
    with database() as conn:
        conn.executemany('DELETE FROM jobs WHERE id=?', [(id_,) for id_ in removable])
    return len(removable)


def pause(batch):
    if not jobs(batch):
        raise ValueError('Unknown batch')
    (HOME / f'pause-{batch}').touch()


def review(job_id, decision, *, lock=True):
    if decision not in ('approved', 'rejected'):
        raise ValueError('Unknown review decision')
    with worker_lock() if lock else nullcontext():  # auto-upload runs inside the render queue, which holds it
        row = get_job(job_id)
        folder = job_folder(job_id)
        if row['status'] not in ('review', 'approved', 'rejected') or not (folder / 'episode.mp4').is_file():
            raise ValueError('An episode must finish rendering before review')
        if decision == 'approved' and not read_json(folder / 'qa.json')['passed']:
            raise ValueError('Technical QA must pass before approval')
        if decision == 'approved' and (folder / 'captions.srt').is_file():
            from publishing import approval_snapshot

            save_json(folder / 'approval.json', approval_snapshot(folder))
        elif decision == 'rejected':
            (folder / 'approval.json').unlink(missing_ok=True)
        set_job(job_id, decision, 'Editorial approval recorded' if decision == 'approved' else 'Rejected in review')


def brand_drafts(job_ids, notify=print):
    brand = channel_brand()
    if not brand:
        raise ValueError('Put the Plot Misprint profile and banner images in the local brand folder')
    with worker_lock():
        for job_id in dict.fromkeys(job_ids):
            row = get_job(job_id)
            folder = job_folder(job_id)
            current = folder / 'episode.mp4'
            report_path = folder / 'qa.json'
            if row['status'] not in ('review', 'approved') or not current.is_file() or not report_path.is_file():
                raise ValueError('Choose a finished draft before adding the watermark')
            report = read_json(report_path)
            if (report.get('watermark') or {}).get('sha256') == brand['sha256']:
                continue
            if any(folder.glob('release-*.json')):
                raise ValueError(f'{row["title"]} has a publishing record. Keep that version as delivered.')
            unbranded = folder / 'episode.unbranded.mp4'
            if not unbranded.is_file():
                temporary = folder / 'episode.backup.pending.mp4'
                shutil.copyfile(current, temporary)
                temporary.replace(unbranded)
            notify(f'Adding the Plot Misprint watermark · {row["title"]}')
            pending = folder / 'episode.branded.pending.mp4'
            limits = Limits(300)
            watermark_video(unbranded, pending, brand['profile_image'], report['width'], limits)
            check = verify(pending, tool('ffprobe'), tool('ffmpeg'), limits, report['width'], report['height'],
                           report['duration_seconds'], [], [])
            if not check['passed']:
                raise RuntimeError(f'Watermarked draft failed QA. {row["title"]} remains available in its prior edit.')
            pending.replace(current)
            report.update(check, watermark={'channel': brand['name'], 'sha256': brand['sha256']})
            save_json(report_path, report)
            (folder / 'approval.json').unlink(missing_ok=True)
            set_job(job_id, 'review', 'Watermarked draft ready for editorial review')


def remix(job_id, soundtrack=None):
    row = get_job(job_id)
    source = job_folder(job_id)
    if row['status'] not in ('approved', 'review') or not (source / 'dialogue.wav').is_file():
        raise ValueError('Remixing needs a finished cut with a saved clean narration mix')
    qa = read_json(source / 'qa.json')
    if not qa['passed']:
        raise ValueError('Remixing needs a cut that passed technical QA')
    soundtrack = soundtrack or HOME / 'music/background.mp3'
    if not soundtrack.is_file():
        raise ValueError('Choose an existing local soundtrack for the remix')
    episode = Episode.model_validate(read_json(source / 'episode.json'))
    batch = enqueue(manifests=(episode,), preset=row['config']['preset'], encoder=row['config']['encoder'])
    new_id = jobs(batch)[0]['id']
    folder = job_folder(new_id)
    pending = folder / 'episode.pending.mp4'
    limit = Limits(300)
    set_job(new_id, 'rendering', 'Replacing soundtrack on existing cut')
    try:
        shutil.copyfile(source / 'dialogue.wav', folder / 'dialogue.wav')
        ff, probe = tool('ffmpeg'), tool('ffprobe')
        duration = qa['duration_seconds']
        inputs, filters, music = master_audio(soundtrack, duration)
        command([ff, '-hide_banner', '-v', 'error', '-y', '-i', source / 'episode.mp4',
                 '-i', folder / 'dialogue.wav', *inputs, '-map', '0:v:0', *filters, '-c:v', 'copy',
                 '-c:a', 'aac', '-b:a', '128k', '-ac', '2', '-movflags', '+faststart', pending], limit)
        report = verify(pending, probe, ff, limit, qa['width'], qa['height'], duration, [], [])
        if not report['passed']:
            raise RuntimeError('Soundtrack replacement failed QA: ' + ', '.join(report['errors']))
        for name in ('captions.srt', 'contact.jpg'):
            if (source / name).is_file():
                shutil.copyfile(source / name, folder / name)
        save_json(folder / 'qa.json', qa | report | {'soundtrack': music, 'performance': {'remixed_from': job_id}})
        pending.replace(folder / 'episode.mp4')
        set_job(new_id, 'review', 'Replacement soundtrack ready for review', title=episode.title)
    except (OSError, RuntimeError, ValueError) as error:
        set_job(new_id, 'failed', 'Soundtrack replacement failed', error=str(error))
        raise
    return new_id


def revise(job_id, shot_index, shot_file=None, caption=None):
    with worker_lock():
        row = get_job(job_id)
        folder = job_folder(job_id)
        if row['status'] not in ('review', 'approved', 'rejected', 'failed', 'paused', 'ready'):
            raise ValueError('Pause or finish the episode before revising')
        episode = Episode.model_validate(read_json(folder / 'episode.json'))
        if episode.staging is not None and shot_file is not None:
            raise ValueError('Strict Blender episodes use the full staging manifest; import a corrected manifest as a new draft')
        if not 1 <= shot_index <= len(episode.shots):
            raise ValueError('Shot number is out of range')
        if row['status'] == 'ready' and shot_file is None:
            raise ValueError('Supply the revised shot manifest before rendering')
        part = folder / f'shot-{shot_index:02}'
        edits_path = folder / 'caption-edits.json'
        edits = read_json(edits_path) if edits_path.exists() else {}
        if caption is not None:
            stage = read_json(part / 'stage.json')
            text = caption.strip()
            if len(text) > 188 or len(text.split()) != len(stage['sound']['words']):
                raise ValueError('Caption correction must preserve word count and fit within 188 characters')
            edits[str(shot_index)] = text
            save_json(edits_path, edits)
        elif shot_file is not None:
            episode.shots[shot_index - 1] = Shot.model_validate(read_json(shot_file))
            episode = Episode.model_validate(episode.model_dump())
            save_json(folder / 'episode.json', episode.model_dump())
            (folder / 'originality.json').unlink(missing_ok=True)
            if edits.pop(str(shot_index), None) is not None:
                save_json(edits_path, edits)
        (part / 'picture.mp4').unlink(missing_ok=True)
        if caption is None:
            (part / 'frames.key').unlink(missing_ok=True)
        set_job(job_id, 'ready', f'Shot {shot_index} queued for revision')
    return row['batch']


def export(job_id, destination, dry_run=False):
    with worker_lock():
        row = get_job(job_id)
        folder = job_folder(job_id)
        if row['status'] != 'approved' or not read_json(folder / 'qa.json')['passed']:
            raise ValueError('Editorial approval and passing QA are required for export')
        episode = Episode.model_validate(read_json(folder / 'episode.json'))
        destination = Path(destination).resolve()
        destination.mkdir(parents=True, exist_ok=True)
        slug = ''.join(c.lower() if c.isalnum() else '-' for c in episode.title).strip('-') or 'episode'
        stem = f'{slug}-{job_id}'
        if dry_run:
            report = {'title': episode.title, 'description': episode.logline,
                      'hashtags': ['shortfilm', 'animation'], 'audience_classification': None,
                      'editorial_approval': row['reviewed_at'], 'synthetic_animation': True,
                      'platform_disclosure_decision': None, 'schedule': None,
                      'source': str(folder / 'episode.mp4'), 'operation': 'local dry run',
                      'soundtrack': read_json(folder / 'qa.json').get('soundtrack')}
            path = destination / f'{stem}.publish.json'
            save_json(path, report)
            return path
        for source, extension in (('episode.mp4', 'mp4'), ('captions.srt', 'srt'), ('qa.json', 'qa.json')):
            path = destination / f'{stem}.{extension}'
            temp = path.with_suffix('.pending')
            shutil.copyfile(folder / source, temp)
            temp.replace(path)
        return destination / f'{stem}.mp4'


def adopt_pilots():
    folders = sorted((HOME / 'pilots').glob('*'))
    existing = {row['title'] for row in jobs()}
    for folder in folders:
        if not all((folder / name).is_file() for name in ('episode.mp4', 'episode.json', 'qa.json')):
            continue
        episode = Episode.model_validate(read_json(folder / 'episode.json'))
        if episode.title in existing:
            continue
        preset = 'balanced' if read_json(folder / 'qa.json')['width'] == 1080 else 'preview'
        batch = enqueue(manifests=(episode,), preset=preset)
        row = jobs(batch)[0]
        destination = job_folder(row['id'])
        shutil.copytree(folder, destination, dirs_exist_ok=True)
        save_json(destination / 'originality.json', originality(episode, history(row['id'])))
        set_job(row['id'], 'review', 'Ready for editorial review')
        existing.add(episode.title)

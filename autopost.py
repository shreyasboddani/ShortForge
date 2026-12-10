"""Auto-upload finished cloud videos to YouTube, released public one at a time on a spaced schedule.

A batch opts in when it is imported (the "Auto-upload to YouTube" checkbox). As each video finishes rendering and
passes every check, it is approved and uploaded right away; YouTube then releases it public at its own slot, so the
schedule keeps running even if this PC sleeps or the app closes. Slots are spaced (3 hours by default) and fall only
inside the daytime window, because a Short first shown to a sleeping audience gets a weak start. Videos with QA
failures or staging notes are held for manual review instead of being posted.
"""
import json
import time
from datetime import datetime, timedelta, timezone

from media import HOME

STATE = HOME / 'autopost.json'
DEFAULT_SPACING_HOURS = 3
WINDOW = (9, 21)  # first and last local hour a video may go public
IMMEDIATE_MINUTES = 20  # a slot this close is released public now instead of scheduled (upload takes a few minutes)


def load():
    try:
        data = json.loads(STATE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}
    data.setdefault('batches', {})
    data.setdefault('slots', [])
    return data


def save(data):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(STATE)


def enable(batch, *, made_for_kids, soundtrack_cleared, spacing_hours=DEFAULT_SPACING_HOURS, realistic_ai=False,
           youtube_cover=False, window=WINDOW):
    if made_for_kids not in (True, False):
        raise ValueError('Publish one video to YouTube from Review first so ShortForge knows the audience setting')
    if not 1 <= int(spacing_hours) <= 24:
        raise ValueError('Space auto-uploads 1 to 24 hours apart')
    data = load()
    data['batches'][batch] = {
        'enabled': True, 'spacing_hours': int(spacing_hours), 'window': list(window),
        'made_for_kids': made_for_kids, 'soundtrack_cleared': bool(soundtrack_cleared),
        'realistic_ai': bool(realistic_ai), 'youtube_cover': bool(youtube_cover),
        'enabled_at': time.time(), 'jobs': {},
    }
    save(data)


def next_slot(now, taken, spacing_hours, window=WINDOW):
    """The first release time at least spacing_hours after every taken slot, inside the daytime window.

    now is timezone-aware local time; taken holds aware datetimes. Returns an aware local datetime.
    """
    start_hour, end_hour = window
    candidate = now + timedelta(minutes=10)
    if taken:
        candidate = max(candidate, max(taken).astimezone(now.tzinfo) + timedelta(hours=spacing_hours))
    for _ in range(3):
        opens = candidate.replace(hour=start_hour, minute=0, second=0, microsecond=0)
        closes = candidate.replace(hour=end_hour, minute=0, second=0, microsecond=0)
        if candidate < opens:
            candidate = opens
        elif candidate > closes:
            candidate = opens + timedelta(days=1)
        else:
            break
    return candidate


def plan_release(data, spacing_hours, window, now=None):
    """(slot, release_now) for the next video. Every batch shares one timeline so two batches never stack."""
    now = now or datetime.now().astimezone()
    taken = [datetime.fromisoformat(slot) for slot in data['slots']]
    slot = next_slot(now, taken, spacing_hours, tuple(window))
    return slot, slot - now <= timedelta(minutes=IMMEDIATE_MINUTES)


def after_render(batch, job_id, ready, notify=print):
    """Called by the render queue when a video reaches review. Never raises: a failed upload must not stop rendering."""
    data = load()
    config = data['batches'].get(batch)
    if not config or not config.get('enabled'):
        return None
    record = config['jobs'].setdefault(job_id, {})
    if record.get('status') == 'uploaded':
        return record
    if not ready:
        record.update(status='held', note='QA or staging notes need your review; not auto-posted')
        save(data)
        notify(f'{job_id}  Auto-upload held: review the staging notes, then publish it yourself')
        return record
    try:
        from publishing import ReleaseOptions, upload_batch
        from studio import review

        slot, release_now = plan_release(data, config['spacing_hours'], config['window'])
        options = ReleaseOptions(
            made_for_kids=config['made_for_kids'],
            youtube_visibility='public' if release_now else 'private',  # YouTube needs private + publishAt to schedule
            realistic_ai=config['realistic_ai'], soundtrack_cleared=config['soundtrack_cleared'],
            youtube_start=None if release_now else int(slot.timestamp()), youtube_spacing_hours=1,
            youtube_cover=config['youtube_cover'],
        )
        review(job_id, 'approved')
        notify(f'{job_id}  Auto-uploading to YouTube · '
               + ('public now' if release_now else f'goes public {slot:%a %I:%M %p}'))
        upload_batch(batch, [job_id], ('youtube',), options, notify=notify, lock=False)
    except Exception as error:  # noqa: BLE001 - reported on the job and in the log, rendering continues
        record.update(status='failed', note=str(error)[:300], at=time.time())
        save(data)
        notify(f'{job_id}  Auto-upload failed: {str(error)[:160]} · publish it from Review')
        return record
    data = load()  # the upload may have taken minutes; keep any concurrent changes
    data['slots'].append(slot.astimezone(timezone.utc).isoformat(timespec='seconds'))
    data['batches'][batch]['jobs'][job_id] = {'status': 'uploaded', 'release': slot.isoformat(timespec='minutes'),
                                              'public_now': release_now, 'at': time.time()}
    save(data)
    return data['batches'][batch]['jobs'][job_id]


def describe(batch):
    """A short line for the batch's status: what was posted, scheduled, held or failed."""
    config = load()['batches'].get(batch)
    if not config:
        return ''
    jobs = config['jobs'].values()
    count = lambda status: sum(job.get('status') == status for job in jobs)
    return (f'YouTube auto-upload: {count("uploaded")} uploaded, {count("held")} held for review, '
            f'{count("failed")} failed · every {config["spacing_hours"]} h, {config["window"][0]}:00-{config["window"][1]}:00')

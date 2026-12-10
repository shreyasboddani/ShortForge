"""Auto-upload finished cloud videos to YouTube, public, as soon as each one finishes rendering.

A batch opts in when it is imported (the "Auto-upload to YouTube" checkbox). As each video finishes rendering and
passes every check, it is approved and uploaded to YouTube only, public right away; rendering time spaces the posts
out naturally. Videos with QA failures or staging notes are held for manual review instead of being posted.
"""
import json
import time

from media import HOME

STATE = HOME / 'autopost.json'


def load():
    try:
        data = json.loads(STATE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}
    data.setdefault('batches', {})
    return data


def save(data):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(STATE)


def enable(batch, *, soundtrack_cleared, made_for_kids=False, realistic_ai=False, youtube_cover=False):
    """Opt a batch in. Auto-posts are general audience (not made for kids) and public."""
    if made_for_kids is not False:
        raise ValueError('Auto-upload posts for a general audience only')
    data = load()
    data['batches'][batch] = {
        'enabled': True, 'made_for_kids': made_for_kids, 'soundtrack_cleared': bool(soundtrack_cleared),
        'realistic_ai': bool(realistic_ai), 'youtube_cover': bool(youtube_cover),
        'enabled_at': time.time(), 'jobs': {},
    }
    save(data)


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

        options = ReleaseOptions(
            made_for_kids=config['made_for_kids'], youtube_visibility='public',
            realistic_ai=config['realistic_ai'], soundtrack_cleared=config['soundtrack_cleared'],
            youtube_start=None, youtube_cover=config['youtube_cover'],
        )
        review(job_id, 'approved', lock=False)
        notify(f'{job_id}  Auto-uploading to YouTube · public now')
        upload_batch(batch, [job_id], ('youtube',), options, notify=notify, lock=False)
    except Exception as error:  # noqa: BLE001 - reported on the job and in the log, rendering continues
        record.update(status='failed', note=str(error)[:300], at=time.time())
        save(data)
        notify(f'{job_id}  Auto-upload failed: {str(error)[:160]} · publish it from Review')
        return record
    data = load()  # the upload may have taken minutes; keep any concurrent changes
    data['batches'][batch]['jobs'][job_id] = {'status': 'uploaded', 'at': time.time()}
    save(data)
    return data['batches'][batch]['jobs'][job_id]


def describe(batch):
    """A short line for the batch's status: what was posted, held or failed."""
    config = load()['batches'].get(batch)
    if not config:
        return ''
    jobs = config['jobs'].values()
    count = lambda status: sum(job.get('status') == status for job in jobs)
    return (f'YouTube auto-upload: {count("uploaded")} posted, {count("held")} held for review, '
            f'{count("failed")} failed')

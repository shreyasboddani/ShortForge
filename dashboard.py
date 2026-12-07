"""Local-only review and production interface."""

from datetime import date, datetime
import re
import secrets
import shutil
from threading import Lock, Thread
import webbrowser

from flask import Flask, abort, flash, redirect, render_template, request, send_file, url_for
from werkzeug.serving import make_server

from media import HOME, PRESETS, read_json
from story import BATCH_SIZES, DEFAULT_MODEL, ollama
from studio import enqueue, export, get_job, job_folder, jobs, pause, review, revise, run_batch


LABELS = {'block_story': 'Block-world story', 'comedy': 'Animated comedy'}
REVIEWABLE = ('review', 'approved', 'rejected')
ACTIVE = ('queued', 'writing', 'ready', 'rendering', 'paused', 'failed')
ASSETS = {'video': 'episode.mp4', 'contact': 'contact.jpg',
          'poster': 'shot-01/frame-0030.jpg', 'captions': 'captions.srt'}


def create_app(host='127.0.0.1:8765'):
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    app.config.update(MAX_CONTENT_LENGTH=24_000, SESSION_COOKIE_SAMESITE='Strict')
    csrf = secrets.token_urlsafe(32)
    gate = Lock()
    worker = None
    current_batch = None

    @app.before_request
    def local_only():
        if request.host != host:
            abort(403)
        if request.method == 'POST' and (request.headers.get('Origin') not in (None, f'http://{host}')
                                         or request.form.get('csrf') != csrf):
            abort(403)

    @app.after_request
    def response_headers(response):
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; img-src 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        )
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    def background(batch, minutes, write_only):
        nonlocal current_batch
        try:
            run_batch(batch, minutes, lambda _: None, write_only=write_only)
        except (OSError, RuntimeError, ValueError) as error:
            app.logger.error('Worker: %s', error)
        finally:
            with gate:
                current_batch = None

    def start(batch, minutes=None, write_only=False):
        nonlocal worker, current_batch
        if current_batch:
            raise ValueError('Pause or finish the current batch before starting a new one')
        current_batch = batch
        worker = Thread(target=background, args=(batch, minutes, write_only), name='shortforge-worker')
        worker.start()

    @app.context_processor
    def common():
        return dict(csrf=csrf, formats=LABELS, presets=PRESETS, sizes=BATCH_SIZES,
                    active_batch=current_batch, default_model=DEFAULT_MODEL)

    def details(row):
        folder = job_folder(row['id'])
        values = {}
        for key, name in [('episode', 'episode.json'), ('qa', 'qa.json'),
                          ('originality', 'originality.json'), ('edits', 'caption-edits.json')]:
            path = folder / name
            values[key] = read_json(path) if path.is_file() else None
        return row | values

    @app.get('/')
    def library():
        rows = jobs()
        archive = request.args.get('archive') == '1'
        draft_rows = []
        archived = 0
        for row in rows:
            if row['status'] not in REVIEWABLE:
                continue
            manifest = job_folder(row['id']) / 'episode.json'
            if manifest.is_file() and read_json(manifest).get('version') == 2:
                if not archive:
                    draft_rows.append(row)
            else:
                archived += 1
                if archive:
                    draft_rows.append(row)
        requested = request.args.get('q', '').casefold().strip()
        mode = request.args.get('mode', '')
        state = request.args.get('state', '')
        day = request.args.get('date', '')
        available = [row for row in draft_rows
                     if (not requested or requested in (row['title'] or '').casefold())
                     and (not mode or mode == row['config']['mode'])
                     and (not state or state == row['status'])
                     and (not day or day == datetime.fromtimestamp(row['created']).date().isoformat())]
        today = sum(datetime.fromtimestamp(row['created']).date() == date.today() for row in rows)
        return render_template('studio.html', tab='library', drafts=available,
                               selected=details(available[0]) if available else None, all_drafts=len(draft_rows),
                               today=today, awaiting=sum(row['status'] == 'review' for row in draft_rows),
                               archive=archive, archived=archived)

    @app.get('/episode/<job_id>')
    def episode(job_id):
        try:
            selected = details(get_job(job_id))
        except ValueError:
            abort(404)
        return render_template('studio.html', tab='episode', selected=selected)

    @app.get('/episode/<job_id>/<asset>')
    def get_asset(job_id, asset):
        try:
            row = get_job(job_id)
            path = job_folder(job_id) / ASSETS[asset]
        except (ValueError, KeyError):
            abort(404)
        if row['status'] not in REVIEWABLE or not path.is_file():
            abort(404)
        return send_file(path, conditional=True, max_age=0)

    @app.get('/create')
    def create():
        try:
            models = [item['name'] for item in ollama('/api/tags', timeout=.6)['models']
                      if not item['name'].endswith('-cloud')]
        except (OSError, ValueError, KeyError):
            manifests = HOME / 'models/manifests/registry.ollama.ai/library'
            models = sorted(f'{file.parent.name}:{file.name}' for file in manifests.glob('*/*') if file.is_file())
        return render_template('studio.html', tab='create', models=models)

    @app.get('/queue')
    def queue():
        return render_template('studio.html', tab='queue', rows=jobs())

    @app.get('/settings')
    def settings():
        paths = HOME / 'benchmarks/models.json'
        result = read_json(paths) if paths.is_file() else {}
        metrics = {
            model: [task['generation_tps'] for task in entry['tasks'] if task.get('generation_tps')]
            for model, entry in result.items()
        }
        usage = shutil.disk_usage(HOME)
        return render_template('studio.html', tab='settings', free_gb=round(usage.free / 1024 ** 3),
                               metrics=metrics, home=str(HOME))

    @app.get('/queue/status')
    def queue_status():
        values = []
        for row in jobs():
            stage = row['stage']
            if row['status'] == 'rendering' and stage.startswith('Blender'):
                try:
                    shot = int(stage.split('shot ')[1].split('/')[0])
                    log = job_folder(row['id']) / f'shot-{shot:02}' / 'render.log'
                    with log.open('rb') as handle:
                        handle.seek(max(0, log.stat().st_size - 1400))
                        data = handle.read().decode(errors='replace')
                    numbers = re.findall(r'frame-(\d+)\.jpg', data)
                    if numbers:
                        stage = stage.rsplit('frame ', 1)[0] + f'frame {int(numbers[-1])}/' + stage.rsplit('/', 1)[1]
                except (OSError, ValueError, IndexError):
                    pass
            values.append({key: row[key] for key in ('id', 'status', 'title', 'error')} | {'stage': stage})
        return {'rows': values, 'active': current_batch}

    @app.get('/favicon.ico')
    def favicon():
        return '', 204

    @app.post('/action/<operation>')
    def action(operation):
        form = request.form
        job_id = form.get('job', '')
        back = 'episode' if job_id else 'queue'
        try:
            if operation == 'create':
                back = 'create'
                minutes = float(form['minutes']) if form.get('minutes') else None
                if minutes is not None and not .1 <= minutes <= 1440:
                    raise ValueError('Runtime budget must be between 0.1 and 1440 minutes')
                with gate:
                    if current_batch:
                        raise ValueError('A production batch is already running')
                    batch = enqueue(int(form['count']), form['mode'], form['preset'], form['model'],
                                    form.get('idea', ''), form.get('script', ''), int(form['seconds']),
                                    form.get('encoder', 'cpu'))
                    start(batch, minutes, form.get('write_only') == 'on')
                back = 'queue'
            elif operation == 'pause':
                pause(form['batch'])
                flash('Pause requested.')
            elif operation == 'resume':
                with gate:
                    start(form['batch'])
            elif operation in ('approved', 'rejected'):
                review(job_id, operation)
                flash('Editorial decision saved.')
            elif operation == 'revise':
                with gate:
                    if current_batch:
                        raise ValueError('Pause or finish the active batch before revising')
                    batch = revise(job_id, int(form['shot']), caption=form.get('caption') or None)
                    start(batch)
                back = 'queue'
            elif operation in ('export', 'publish-preview'):
                path = export(job_id, HOME / 'exports', dry_run=operation == 'publish-preview')
                flash(f'Saved {path.name} in the local exports folder.')
            else:
                abort(404)
        except (OSError, RuntimeError, ValueError, KeyError) as error:
            flash(str(error), 'error')
        return redirect(url_for(back, job_id=job_id) if back == 'episode' else url_for(back))

    def stop_worker():
        if current_batch:
            pause(current_batch)
        if worker and worker.is_alive():
            worker.join()

    return app, stop_worker


def launch(open_browser=True):
    host = '127.0.0.1:8765'
    app, stop_worker = create_app(host)
    server = make_server('127.0.0.1', 8765, app, threaded=True)
    print(f'ShortForge Studio · http://{host}', flush=True)
    try:
        if open_browser:
            webbrowser.open(f'http://{host}')
        server.serve_forever()
    finally:
        stop_worker()
        server.server_close()

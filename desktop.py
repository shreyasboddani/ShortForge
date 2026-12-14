"""Native Windows ShortForge workstation. The UI does not run a web server."""

from collections import deque
from dataclasses import replace
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import threading
import time
from urllib.request import Request

from PySide6.QtCore import QDateTime, QObject, Qt, QRect, QSettings, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QImage, QPainter, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QFormLayout, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSlider, QSpinBox, QSplitter, QStackedWidget,
    QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from media import HOME, PRESETS, ROOT, Limits, Paused, channel_brand, configure_soundtrack, master_audio, read_json, tool
from publishing import (
    YOUTUBE_CLIENT, ReleaseOptions, batch_items, check_instagram, check_tiktok, connect, connected_accounts,
    disconnect, instagram_profiles, meta_app, save_meta_app, save_tiktok_app, store_secret, tiktok_app,
    load_secret, prepare_batch, selected_items, upload_batch, youtube_project,
)
from sound import ELEVENLABS_ADAM_ID, VOICE_PRESETS, load_voice_settings, save_voice_settings, synthesize_preview
from story import (
    ART_MODEL, BATCH_SIZES, DEFAULT_MODEL, DEFAULT_SECONDS, LOCAL_DIRECT, MAX_SECONDS, MIN_SECONDS, OLLAMA,
    PRODUCTION_MODEL, direct_batch, local_model_tag,
)
from studio import (
    BACKUP_WRITER, brand_drafts, enqueue, export, get_job, job_folder, jobs, local_writer, pause, remix, remove_jobs,
    review, revise, run_batch, running_worker, worker_lock,
)


MODEL_CATALOG = {
    PRODUCTION_MODEL: 'Qwen 3.6 35B · 23 GB · judges, plans and stages stories (fastest on 16 GB GPU)',
    'qwen4:35b-a3b': 'Qwen 4 35B A3B · 37 GB · experimental (2x slower on 16 GB GPU due to 20B host n-gram table)',
    'hf.co/unsloth/gemma-4-31B-it-GGUF:Q3_K_S': 'Gemma 4 31B Q3 · 13 GB · invents and writes the stories (fits the GPU)',
    'gemma4:31b': 'Gemma 4 31B · 20 GB · full-size story writer (spills off a 16 GB GPU, 2x slower)',
    'gemma4:26b-a4b-it-qat': 'Gemma 4 26B QAT · 16 GB · art direction and frame checks',
    'gemma4:12b': 'Gemma 4 12B · 8 GB · balanced',
    'qwen3.5:9b': 'Qwen 3.5 9B · 6.6 GB · fast backup writer',
    'qwen3.8:27b': 'Qwen 3.8 27B · 18 GB · mixed CPU/GPU',
    'inkling-2-mini:26b-a5b-iq4_NL': 'Inkling 2 Mini IQ4 · 19 GB · mixed CPU/GPU',
}
PLATFORM_NAMES = {'youtube': 'YouTube', 'instagram': 'Instagram', 'tiktok': 'TikTok'}
MODES = {'block_story': 'Cinematic story', 'comedy': 'Animated comedy'}
HELP = ROOT / 'docs/PUBLISHING.md'
SOUNDTRACK = HOME / 'music/background.mp3'
TERMS = 'https://www.youtube.com/t/terms'
PRIVACY = 'https://policies.google.com/privacy'
REVIEWABLE = ('review', 'approved', 'rejected')
OPEN_STATES = ('queued', 'writing', 'ready', 'rendering', 'paused')
STATUS_NAMES = {
    'queued': 'Queued', 'writing': 'Writing', 'ready': 'Story ready', 'rendering': 'Rendering', 'paused': 'Paused',
    'failed': 'Failed', 'review': 'To review', 'approved': 'Approved', 'rejected': 'Rejected',
}
STATUS_COLORS = {
    'queued': '#b0b6cd', 'writing': '#8fc7ff', 'ready': '#c9b3ff', 'rendering': '#8fc7ff', 'paused': '#f5be78',
    'failed': '#ff8f80', 'review': '#7fe0a8', 'approved': '#5fd38d', 'rejected': '#8d8f9c',
}
WRITER_ENGINES = {
    'story': 'Story-first · pitch, outline, critique, then shots (recommended)',
    'legacy': 'Legacy · scene-by-scene writer',
}

STYLE = """
QWidget { background: #11131b; color: #f0eff7; font: 14px 'Segoe UI'; }
QWidget#sidebar { background: #191c27; border-right: 1px solid #292e41; }
QLabel#brand { color: #f5be78; font-size: 23px; font-weight: 750; }
QWidget#sidebar QLabel { background: transparent; }
QLabel#title { font-size: 29px; font-weight: 700; }
QLabel#subtitle { font-size: 18px; font-weight: 650; }
QLabel#muted { color: #b0b6cd; }
QLabel#hint { color: #8d93ab; font-size: 12px; }
QFrame#card { background: #191d29; border: 1px solid #2f3549; border-radius: 14px; }
QFrame#card QLabel, QFrame#card QCheckBox { background: transparent; }
QCheckBox { spacing: 9px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 2px solid #8d93ab; border-radius: 4px; background: #11131b; }
QCheckBox::indicator:hover { border-color: #f5be78; }
QCheckBox::indicator:checked { background: #f5be78; border-color: #f5be78; }
QLabel#cardTitle { font-size: 17px; font-weight: 700; color: #f5d9b4; }
QLabel#chipOk, QLabel#chipWarn, QLabel#chipBad { border-radius: 11px; padding: 4px 11px; font-size: 13px; }
QLabel#chipOk { background: #17301f; color: #8be0aa; border: 1px solid #2c5b3b; }
QLabel#chipWarn { background: #33291a; color: #f5c98a; border: 1px solid #66502d; }
QLabel#chipBad { background: #3a1d1d; color: #ff9d90; border: 1px solid #6e3434; }
QPushButton { background: #232838; border: 1px solid #3b4259; padding: 8px 13px; border-radius: 8px; }
QPushButton:hover { background: #303750; }
QPushButton:disabled { color: #81879e; }
QPushButton#primary { background: #f5be78; color: #21160f; font-weight: 700; border-color: #f5be78; }
QPushButton#primary:hover { background: #fcd39e; }
QPushButton#primary:disabled { background: #695b53; color: #dccebd; border-color: #695b53; }
QPushButton#danger { color: #ffb0a5; border-color: #5e3535; }
QPushButton#danger:hover { background: #3a2226; }
QPushButton[nav="true"] { text-align: left; background: transparent; border: 0; padding: 11px 12px; font-size: 15px; }
QPushButton[nav="true"]:checked { background: #2e354b; color: #ffcf92; }
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextBrowser, QListWidget, QTableWidget, QTreeWidget, QDateTimeEdit {
    background: #141823; border: 1px solid #353d54; border-radius: 8px; padding: 6px;
    selection-background-color: #434e71;
}
QListWidget::item, QTreeWidget::item { padding: 5px 3px; }
QHeaderView::section { background: #252b3d; color: #dfe2f0; border: 0; padding: 7px; }
QProgressBar { background: #232838; border: 1px solid #353d54; border-radius: 7px; min-height: 16px; max-height: 16px;
               text-align: center; color: #f0eff7; font-size: 11px; }
QProgressBar::chunk { background: #f5be78; border-radius: 6px; }
QTabWidget::pane { border: 1px solid #353d54; border-radius: 8px; top: -1px; }
QTabBar::tab { background: #191d29; padding: 7px 15px; border: 1px solid #353d54; border-bottom: 0;
               border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 3px; color: #b0b6cd; }
QTabBar::tab:selected { background: #2e354b; color: #ffcf92; }
QToolTip { background: #282e43; color: #f0eff7; border: 1px solid #454f6c; }
QScrollArea { border: 0; }
QSplitter::handle { background: #1d2130; }
"""


from PySide6.QtCore import QAbstractListModel, QModelIndex


class UniverseList(QAbstractListModel):
    def __init__(self, rows, history, parent=None):
        super().__init__(parent)
        self.all=self.rows=rows
        self.used={x['universe_id']:x['date'] for x in history}

    def rowCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self,index,role=Qt.DisplayRole):
        from datetime import date
        if index.isValid() and role in (Qt.DisplayRole, Qt.ToolTipRole):
            r=self.rows[index.row()]
            day=self.used.get(r['id'])
            age=f'{(date.today()-date.fromisoformat(day)).days} days ago' if day else 'Unused'
            return f"{r['title']}\n{', '.join(r['subgenres'])}\n{r['status'].upper()} · {r['depth_score']} · {age}"

    def filter(self,query,genre,status,lru):
        self.beginResetModel()
        self.rows=[r for r in self.all if (not genre or genre in r['subgenres'])
                   and (not status or (status=='draft')==(r['status']=='draft'))
                   and query.strip().casefold() in ' '.join([r['title'],r['system_name'],r['id'],*r['aliases']]).casefold()]
        if lru:
            self.rows.sort(key=lambda r:self.used.get(r['id'],''))
        self.endResetModel()



class WorkerEvents(QObject):
    anime_report=Signal(str)
    anime_text=Signal(str)
    text = Signal(str)
    done = Signal(str, bool)
    direction = Signal(object)
    instagram = Signal(object)
    health = Signal(object)
    preview = Signal(str, str)


class VideoPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(230, 325)
        self.poster = QImage()
        self.frame = QImage()
        self.sink = QVideoSink(self)
        self.sink.videoFrameChanged.connect(self.new_frame)

    def new_frame(self, frame):
        if frame.isValid():
            self.frame = frame.toImage()
            self.update()

    def show_poster(self, path):
        self.poster = QImage(str(path)) if path and path.is_file() else QImage()
        self.frame = QImage()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#10150f'))
        image = self.poster if self.frame.isNull() else self.frame
        if image.isNull():
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        size = image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        area = QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                     size.width(), size.height())
        painter.drawImage(area, image)



def model_inventory():
    registry = HOME / 'models/manifests/registry.ollama.ai/library'
    installed = (f'{path.parent.name}:{path.name}' for path in registry.glob('*/*') if path.is_file())
    return sorted(name for name in installed if local_model_tag(name))


def model_sizes():
    sizes = {}
    for path in (HOME / 'models/manifests/registry.ollama.ai/library').glob('*/*'):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        sizes[f'{path.parent.name}:{path.name}'] = (sum(layer.get('size', 0) for layer in data.get('layers', []))
                                                     + (data.get('config') or {}).get('size', 0))
    return sizes


def pull_local_model(name, notify, cancelled):
    if name not in MODEL_CATALOG:
        raise ValueError('Choose a model from the supported local catalog')
    limits = Limits(3600, disk_gb=30 if name == PRODUCTION_MODEL else 24 if any(
        tag in name for tag in ('inkling', '26b', '27b')) else 10)
    with local_writer(limits):
        limits.space()
        data = json.dumps({'model': name, 'stream': True}).encode()
        req = Request(OLLAMA + '/api/pull', data, {'Content-Type': 'application/json'})
        last = ''
        with LOCAL_DIRECT.open(req, timeout=45) as reply:
            for line in reply:
                limits.check()
                if cancelled.is_set():
                    raise Paused('Model download paused')
                item = json.loads(line)
                if item.get('error'):
                    raise RuntimeError('Ollama could not download the model. Check the local Ollama log.')
                progress = item.get('status', '')
                if item.get('total') and 'completed' in item:
                    progress = f'Downloading model · {item["completed"] * 100 // item["total"]}% of current file'
                if progress != last:
                    notify(progress)
                    last = progress
                if item.get('status') == 'success':
                    return
        raise RuntimeError('Model download ended before Ollama confirmed it')


def remove_local_model(name):
    if name not in model_inventory():
        raise ValueError(f'{name} is not installed')
    limits = Limits(120)
    with local_writer(limits):
        req = Request(OLLAMA + '/api/delete', json.dumps({'model': name}).encode(),
                      {'Content-Type': 'application/json'}, method='DELETE')
        with LOCAL_DIRECT.open(req, timeout=60):
            pass
    return f'Removed {name}'


def system_health():
    """Quick, read-only checks. Each item is (name, state, detail) with state ok, warn or bad."""
    items = []
    try:
        with LOCAL_DIRECT.open(OLLAMA + '/api/version', timeout=1.5) as reply:
            items.append(('Ollama', 'ok', f'Running · version {json.load(reply).get("version", "?")}'))
    except (OSError, ValueError):
        items.append(('Ollama', 'ok', 'Idle · starts automatically when a story is written'))
    writers = model_inventory()
    items.append(('Models', 'ok' if writers else 'bad',
                  f'{len(writers)} local model{"s" if len(writers) != 1 else ""} installed' if writers
                  else 'Download a story writer below'))
    for name in ('blender', 'ffmpeg'):
        try:
            path = Path(tool(name))
            items.append((name.title() if name == 'blender' else 'FFmpeg', 'ok', str(path)))
        except (FileNotFoundError, OSError):
            items.append((name.title() if name == 'blender' else 'FFmpeg', 'bad', 'Not found. Run setup.ps1.'))
    try:
        free = shutil.disk_usage(HOME).free / 1e9
        items.append(('Disk', 'ok' if free > 25 else 'warn' if free > 6 else 'bad', f'{free:.0f} GB free for renders'))
    except OSError:
        items.append(('Disk', 'warn', 'Could not read free space'))
    items.append(('Music', 'ok' if SOUNDTRACK.is_file() else 'bad',
                  'Background MP3 ready' if SOUNDTRACK.is_file() else 'Select a background MP3 below'))
    try:
        accounts = connected_accounts()
    except (OSError, RuntimeError, ValueError, ImportError):
        accounts = {}
    for platform, display in PLATFORM_NAMES.items():
        identity = accounts.get(platform)
        items.append((display, 'ok' if identity else 'warn',
                      f'Connected · {identity["name"]}' if identity else 'Not connected (only needed to publish)'))
    return items


def apply_writer_engine(engine):
    if engine == 'legacy':
        os.environ['SHORTFORGE_WRITER'] = 'legacy'
    else:
        os.environ.pop('SHORTFORGE_WRITER', None)


def button(text, slot, primary=False, kind=''):
    control = QPushButton(text.replace('&', '&&'))
    if primary or kind:
        control.setObjectName('primary' if primary else kind)
    control.clicked.connect(slot)
    return control


def label(text='', style=''):
    control = QLabel(text)
    control.setTextFormat(Qt.TextFormat.PlainText)
    control.setWordWrap(True)
    if style:
        control.setObjectName(style)
    return control


def combo(items):
    control = QComboBox()
    for title, value in items:
        control.addItem(title, value)
    return control


def layout_buttons(*controls):
    row = QHBoxLayout()
    for control in controls:
        row.addWidget(control)
    row.addStretch(1)
    return row


def multiline(value='', *, placeholder='', height=92, read_only=False):
    box = QPlainTextEdit(value)
    box.setPlaceholderText(placeholder)
    box.setMinimumHeight(height)
    box.setReadOnly(read_only)
    return box


def card(title=''):
    frame = QFrame()
    frame.setObjectName('card')
    box = QVBoxLayout(frame)
    box.setContentsMargins(18, 14, 18, 16)
    box.setSpacing(9)
    if title:
        box.addWidget(label(title, 'cardTitle'))
    return frame, box


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()


def chip(name, state, detail):
    control = QLabel(f'{"●" if state == "ok" else "▲" if state == "warn" else "✕"}  {name}')
    control.setObjectName({'ok': 'chipOk', 'warn': 'chipWarn'}.get(state, 'chipBad'))
    control.setToolTip(detail)
    return control


def clock(milliseconds):
    seconds = max(0, milliseconds // 1000)
    return f'{seconds // 60}:{seconds % 60:02}'


def when(epoch):
    return QDateTime.fromSecsSinceEpoch(int(epoch)).toString('MMM d · h:mm AP') if epoch else ''


def gigabytes(size):
    return f'{size / 1e9:.1f} GB' if size else ''


class StudioWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('ShortForge Studio')
        self.setMinimumSize(1040, 700)
        self.resize(1380, 900)
        self.events = WorkerEvents(self)
        self.events.text.connect(self.note_activity)
        self.events.done.connect(self.finished)
        self.events.direction.connect(self.accept_direction)
        self.events.instagram.connect(self.pick_instagram)
        self.events.health.connect(self.show_health)
        self.events.preview.connect(self._finish_voice_preview)
        self.worker = None
        self.outside = None  # a production worker started by another window or the command line
        self.active_batch = None
        self.work_title = ''
        self.work_started = None
        self.closing = False
        self.cancel_download = threading.Event()
        self.pause_requested = False
        self.settings = QSettings('ShortForge', 'Studio')
        apply_writer_engine(self.settings.value('writerEngine', 'story'))
        os.environ['SHORTFORGE_CLOUD_SCHEMA'] = self.settings.value('cloudRenderSchema', os.getenv('SHORTFORGE_CLOUD_SCHEMA', 'legacy'))

        self.director_notes = json.loads(self.settings.value('directorNotes', '{}'))
        self.chat_turns = json.loads(self.settings.value('directorChat', '[]'))
        self.inflight_direction = ''
        self.release_cache = {}
        self.loaded_release_batch = None
        self.activity = deque(maxlen=400)
        self.titles = {}
        self.queue_signature = None
        self.queue_expanded = None
        self.waiting_batch = None
        self.latest_batch = None
        self.pending_cloud = self._load_pending_cloud()
        self.queue_armed = getattr(self, '_loaded_armed', False)
        self.navigation = []
        self.pages = QStackedWidget()
        body = QWidget()
        columns = QHBoxLayout(body)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(0)
        rail = QWidget()
        rail.setObjectName('sidebar')
        rail.setFixedWidth(190)
        nav = QVBoxLayout(rail)
        nav.setContentsMargins(14, 24, 14, 18)
        nav.addWidget(label('ShortForge', 'brand'))
        nav.addSpacing(15)
        for name, build in (
            ('Create', self.build_create), ('Queue', self.build_queue),
            ('Videos', self.build_review), ('Publish', self.build_publish),
            ('Setup', self.build_settings),
        ):
            index = self.pages.count()
            control = button(name, lambda checked=False, i=index: self.go(i))
            control.setCheckable(True)
            control.setProperty('nav', True)
            control.setProperty('base', name)
            nav.addWidget(control)
            self.navigation.append(control)
            self.pages.addWidget(build())
        anime_index = self.pages.count()
        anime_nav = button('Anime Universe Studio', lambda checked=False, i=anime_index: self.go(i))
        anime_nav.setCheckable(True)
        anime_nav.setProperty('nav', True)
        anime_nav.setProperty('base', 'Anime Universe Studio')
        anime_nav.setToolTip('Create anime-inspired power stories, separate from the main batch flow')
        nav.insertWidget(nav.indexOf(self.navigation[0]) + 1, anime_nav)
        self.navigation.append(anime_nav)
        self.pages.addWidget(QWidget())  # reserved legacy nav slot, Cloud stays at 6
        cloud_index = self.pages.count()
        cloud_nav = button('Cloud + Local', lambda checked=False, i=cloud_index: self.go(i))
        cloud_nav.setCheckable(True)
        cloud_nav.setProperty('nav', True)
        cloud_nav.setProperty('base', 'Cloud + Local')
        cloud_nav.setToolTip('Generate stories in ChatGPT Chrome chat and render locally on RX 9070 XT GPU')
        nav.insertWidget(nav.indexOf(anime_nav) + 1, cloud_nav)
        self.navigation.append(cloud_nav)
        self.pages.addWidget(self.build_cloud())
        self.pages.addWidget(self.build_anime())
        anime_nav.setStyleSheet("font-size:12px;padding:4px")
        nav.addStretch(1)
        self.worker_badge = label('Idle', 'muted')
        nav.addWidget(self.worker_badge)
        nav.addWidget(label('Everything runs on this PC', 'hint'))
        columns.addWidget(rail)
        columns.addWidget(self.pages, 1)
        self.setCentralWidget(body)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(2000)
        self.health_timer = QTimer(self)
        self.health_timer.timeout.connect(self.check_health)
        self.health_timer.start(60000)
        self.refresh_models()
        self.check_health()
        self.update_home()
        self.go(0)
        self.tick()
        self.statusBar().showMessage('Ready')

    def page(self, title, note):
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(12)
        root.addWidget(label(title, 'title'))
        root.addWidget(label(note, 'muted'))
        return widget, root

    def busy(self):
        """A task started from this window is running."""
        return bool(self.worker and self.worker.is_alive())

    def producing(self):
        """Any production worker is running, here, in another window, or from the command line."""
        return self.busy() or self.outside is not None

    def running_batch(self):
        return self.active_batch or (self.outside or {}).get('batch')

    def look_outside(self, rows):
        """Notice batches that run outside this window so they show as running, not interrupted."""
        if self.busy():
            self.outside = None
            return
        try:
            found = running_worker()
        except OSError:
            found = None
        if found is not None and not found.get('batch'):
            live = [row for row in rows if row['status'] in ('writing', 'rendering')]
            found = {**found, 'batch': max(live, key=lambda row: row['created'])['batch'] if live else None}
        self.outside = found

    def go(self, index):
        if self.pages.currentIndex() == 3:
            self.remember_release()
        self.pages.setCurrentIndex(self.pages.count()-1 if index==5 else index)
        for i, control in enumerate(self.navigation):
            control.setChecked(index == i)
        if index != 2:
            self.player.pause()
        if index == 1:
            self.refresh_queue(force=True)
        elif index == 2:
            self.refresh_library()
        elif index == 3:
            self.refresh_batches()
        elif index == 4:
            self.refresh_connections()
            self.refresh_models()
            self.check_health()
        elif index == 0:
            self.update_home()

    def error(self, message):
        QMessageBox.warning(self, 'ShortForge Studio', str(message))

    def work(self, title, operation, batch=None):
        if self.busy():
            self.error('A task is already running. Check the Queue page.')
            return
        self.active_batch = batch
        self.work_title = title
        self.work_started = time.monotonic()
        self.cancel_download.clear()
        self.note_activity(title)

        def run():
            execution_state = None
            if os.name == 'nt':
                from ctypes import windll

                execution_state = windll.kernel32.SetThreadExecutionState
                execution_state(0x80000001)
            try:
                result = operation()
            except (OSError, ValueError, RuntimeError, KeyError, ImportError, Paused) as error:
                self.events.done.emit(str(error), False)
            except Exception as error:
                self.events.done.emit(f'{title} failed ({type(error).__name__}). Check the account or local configuration.', False)
            else:
                self.events.done.emit(str(result) if result is not None else 'Finished', True)
            finally:
                if execution_state:
                    execution_state(0x80000000)

        self.worker = threading.Thread(target=run, name='shortforge-desktop-worker')
        self.worker.start()
        self.tick()

    def note_activity(self, message):
        text = str(message)
        if match := re.match(r'^([0-9a-f]{12})  (.*)$', text, re.S):
            title = self.titles.get(match[1]) or f'Draft {match[1][:6]}'
            text = f'{title} · {match[2]}'
        self.statusBar().showMessage(text.splitlines()[0][:220] if text else '')
        line = f'{time.strftime("%H:%M:%S")}  {text}'
        self.activity.append(line)
        self.activity_log.appendPlainText(line)
        if self.busy():
            self.now_stage.setText(text[:400])
        if text.startswith(('Downloading', 'pulling', 'verifying', 'writing manifest', 'success')):
            self.download_status.setText(text)

    def finished(self, message, okay):
        batch = self.active_batch
        self.active_batch = None
        self.work_title = ''
        self.work_started = None
        self.note_activity(message)
        if self.closing:
            QTimer.singleShot(150, self.close)
            return
        self.refresh_models()
        self.refresh_queue(force=True)
        self.refresh_connections()
        self.refresh_soundtrack()
        self.check_health()
        self.update_home()
        self.tick()
        if self.pages.currentIndex() == 2:
            self.refresh_library()
        if self.pages.currentIndex() == 3:
            self.refresh_batches()
        if okay and batch and self.pages.currentIndex() == 1:
            rows = jobs(batch)
            if rows and all(row['status'] in REVIEWABLE for row in rows):
                self.go(3)
                self.batches.setCurrentIndex(self.batches.findData(batch))
                self.select_release(True)
        if not okay:
            self.queue_armed = False
            self._save_pending_cloud()
            self._update_cloud_queue_ui()
            self.error(message)
        QTimer.singleShot(150, self.update_home)
        if okay and self.queue_armed and self.pending_cloud and not self.closing:
            QTimer.singleShot(250, self.start_next_queued_cloud_batch)
        elif okay and self.settings.value('pendingDirection', ''):
            QTimer.singleShot(180, self.send_direction)

    def closeEvent(self, event):
        if self.busy():
            self.closing = True
            self.cancel_download.set()
            if self.active_batch:
                pause(self.active_batch)
            self.statusBar().showMessage('Stopping the active task. Completed stages are saved.')
            event.ignore()
        else:
            self.player.stop()
            event.accept()

    def tick(self):
        rows = jobs()
        self.titles = {row['id']: row['title'] for row in rows if row['title']}
        was_outside = self.outside is not None
        self.look_outside(rows)
        # go(1) refreshes on entry. Avoid rebuilding a hidden tree on every staging update.
        if self.pages.currentIndex() == 1:
            self.refresh_queue(rows)
        self.update_progress(rows)
        to_review = sum(row['status'] == 'review' for row in rows)
        active = sum(row['status'] in ('writing', 'rendering') for row in rows) if self.producing() else 0
        waiting = sum(row['status'] in OPEN_STATES for row in rows)
        pending = len(self.pending_cloud)
        q_badge = f'{active} running' if active else f'{waiting} waiting' if waiting else ''
        if pending:
            q_badge = f'{q_badge} · +{pending} next' if q_badge else f'{pending} queued'
        badges = {1: q_badge,
                  2: f'{to_review} new' if to_review else ''}
        for i, control in enumerate(self.navigation):
            extra = badges.get(i)
            control.setText(f'{control.property("base")}  ·  {extra}' if extra else control.property('base'))
        if was_outside and not self.producing() and self.queue_armed and self.pending_cloud and not self.closing:
            QTimer.singleShot(250, self.start_next_queued_cloud_batch)

    def check_health(self):
        def probe():
            items = system_health()
            try:
                self.events.health.emit(items)
            except RuntimeError:
                pass  # the window closed while the check was running

        threading.Thread(target=probe, daemon=True, name='shortforge-health').start()

    def show_health(self, items):
        clear_layout(self.health_row)
        for name, state, detail in items:
            if name in ('Ollama',):
                continue
            control = chip(name, state, detail)
            control.mousePressEvent = lambda event: self.go(4)
            control.setCursor(Qt.CursorShape.PointingHandCursor)
            self.health_row.addWidget(control)
        self.health_row.addStretch(1)
        clear_layout(self.health_grid)
        for row, (name, state, detail) in enumerate(items):
            self.health_grid.addWidget(chip(name, state, detail), row, 0)
            self.health_grid.addWidget(label(detail, 'muted'), row, 1)
        self.health_grid.setColumnStretch(1, 1)

    # Create page -------------------------------------------------------------------------------------------

    def build_create(self):
        widget, root = self.page('Create', 'Write and render new story videos on this PC. Pick how many, how long, '
                                           'and which local model writes them.')
        self.health_row = QHBoxLayout()
        self.health_row.setSpacing(8)
        root.addLayout(self.health_row)
        top = QHBoxLayout()
        top.setSpacing(16)

        brand = channel_brand()
        batch_card, body = card(f'New batch for {brand["name"]}' if brand else 'New batch')
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(5)
        self.count = combo([(f'{n} video{"s" if n != 1 else ""}', n) for n in BATCH_SIZES])
        self.count.setCurrentIndex(self.count.findData(5))
        self.seconds = QSpinBox()
        self.seconds.setRange(MIN_SECONDS, MAX_SECONDS)
        self.seconds.setSingleStep(10)
        self.seconds.setSuffix(' seconds')
        self.seconds.setValue(DEFAULT_SECONDS)
        self.model = combo([])
        self.model.setToolTip('The local model that writes every story. Manage models in Setup.')
        self.model.currentIndexChanged.connect(self.remember_writer)
        for column, (title, control) in enumerate((('How many', self.count), ('Length', self.seconds),
                                                   ('Story writer model', self.model))):
            grid.addWidget(label(title, 'muted'), 0, column)
            grid.addWidget(control, 1, column)
        grid.setColumnStretch(2, 2)
        body.addLayout(grid)
        self.model_hint = label('', 'hint')
        body.addWidget(self.model_hint)
        body.addWidget(label('Story idea (optional)', 'muted'))
        self.idea = multiline(placeholder='Leave empty for fresh original stories, or give a premise, e.g. '
                                          '“In this town, everyone’s shadow shows what they did yesterday.”', height=62)
        self.idea.setMaximumHeight(84)
        body.addWidget(self.idea)
        self.create_button = button('Create 5 videos', self.create_batch, True)
        self.create_button.setMinimumHeight(44)
        self.create_button.setMinimumWidth(180)
        self.write_only = QCheckBox('Stop after the story plans')
        self.write_only.setToolTip('Write and check the stories first. Render them later from the Queue.')
        self.advanced_button = button('More options', self.toggle_advanced)
        body.addLayout(layout_buttons(self.create_button, self.write_only, self.advanced_button))
        self.batch_note = label('', 'hint')
        body.addWidget(self.batch_note)

        self.advanced = QWidget()
        form = QFormLayout(self.advanced)
        form.setContentsMargins(0, 4, 0, 0)
        form.setVerticalSpacing(8)
        self.mode = combo([(name, key) for key, name in MODES.items()])
        self.preset = combo([(name.title(), name) for name in PRESETS])
        self.preset.setCurrentIndex(self.preset.findData('balanced'))
        self.encoder = combo([('CPU · x264', 'cpu'), ('AMD AMF', 'amf')])
        self.minutes = QSpinBox()
        self.minutes.setRange(0, 1440)
        self.minutes.setSuffix(' minutes')
        self.minutes.setSpecialValueText('No limit')
        self.script = multiline(placeholder='Optional: your own narration or story beats', height=70)
        self.script.setMaximumHeight(100)
        for title, control in (('Content format', self.mode), ('Render quality', self.preset), ('Encoder', self.encoder),
                               ('Time limit', self.minutes), ('Your script', self.script)):
            form.addRow(title, control)
        self.advanced.hide()
        body.addWidget(self.advanced)
        body.addStretch(1)
        top.addWidget(batch_card, 3)

        run_card, run = card('Now running')
        self.now_title = label('Nothing is running', 'subtitle')
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.now_stage = label('', 'muted')
        self.now_stage.setMinimumHeight(40)
        self.now_time = label('', 'hint')
        self.pause_button = button('Pause', self.pause_active)
        self.start_waiting = button('Start waiting batch', self.start_waiting_batch, True)
        self.latest_button = button('Review latest batch', self.open_latest_batch)
        run.addWidget(self.now_title)
        run.addWidget(self.progress)
        run.addWidget(self.now_stage)
        run.addWidget(self.now_time)
        run.addStretch(1)
        run.addLayout(layout_buttons(self.start_waiting, self.pause_button, button('Open queue', lambda: self.go(1))))
        run.addLayout(layout_buttons(self.latest_button))
        self.home_status = label('', 'hint')
        run.addWidget(self.home_status)
        top.addWidget(run_card, 2)
        root.addLayout(top)

        chat_card, chat = card('Director chat')
        chat.addWidget(label('Tell the local director what to change for the next batch: tone, pacing, length or a '
                             'story world.', 'hint'))
        self.chat = QTextBrowser()
        self.chat.setMinimumHeight(90)
        self.chat.setOpenLinks(False)
        chat.addWidget(self.chat, 1)
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText('Try “Make the next batch spookier and give the main character something to lose.”')
        self.chat_input.setMaxLength(600)
        self.chat_input.setMinimumHeight(40)
        self.chat_input.returnPressed.connect(self.send_direction)
        self.chat_send = button('Send', self.send_direction)
        composer = QHBoxLayout()
        composer.addWidget(self.chat_input, 1)
        composer.addWidget(self.chat_send)
        chat.addLayout(composer)
        self.direction_note = label('', 'hint')
        chat.addWidget(self.direction_note)
        root.addWidget(chat_card, 1)
        self.count.currentIndexChanged.connect(self.update_batch_label)
        self.seconds.valueChanged.connect(self.update_batch_label)
        self.update_batch_label()
        self.update_chat()
        return widget

    def build_anime(self):
        import anime_cloud as ac
        from PySide6.QtWidgets import QBoxLayout, QListView, QSizePolicy
        widget, root = self.page('Anime Universe Studio', 'ChatGPT writes the story and directs each shot. Blender renders it on this PC.')
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.NoFrame)
        self.anime_advanced=QCheckBox('Show universe library and manual controls')
        root.addWidget(self.anime_advanced)
        root.addWidget(scroller)
        inner = QWidget()
        scroller.setWidget(inner)
        columns = QBoxLayout(QBoxLayout.LeftToRight,inner)
        self.anime_columns = columns
        library, left = card('Universes')
        detail, middle = card('World guide')
        controls, main = card('Cloud writer')
        manual=QWidget()
        right=QVBoxLayout(manual)
        main.addWidget(manual)
        quick=QWidget()
        simple=QVBoxLayout(quick)
        simple.setContentsMargins(0,0,0,0)
        self.anime_quick_title=label('','muted')
        simple.addWidget(self.anime_quick_title)
        simple.addLayout(layout_buttons(button('Suggest another world',self.suggest_anime),
                                        button('Copy writer update',lambda:self.anime_copy('setup'))))
        main.addWidget(quick)
        for part, weight in ((library, 3),(detail,4),(controls,4)):
            part.setMinimumWidth(214)
            columns.addWidget(part,weight)
        prefs = self.settings
        def bind(key, control, signal, get):
            signal.connect(lambda *_: prefs.setValue('anime/'+key,get()))
            return control
        def choose(key, entries):
            obj = combo(entries)
            obj.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            obj.setMinimumContentsLength(5)
            obj.setCurrentIndex(max(0,obj.findData(prefs.value('anime/'+key))))
            return bind(key,obj,obj.currentIndexChanged,obj.currentData)
        def check(key,caption,default=False):
            obj=QCheckBox(caption)
            obj.setChecked(prefs.value('anime/'+key,default,type=bool))
            return bind(key,obj,obj.toggled,obj.isChecked)
        self.anime_search = search = QLineEdit(prefs.value('anime/search',''))
        bind('search',search,search.textChanged,search.text)
        search.setPlaceholderText('Search title, alias or system')
        left.addWidget(search)
        genres = ac.U.UniverseProfile.model_fields['subgenres'].annotation.__args__[0].__args__
        self.anime_genre=choose('genre',[('All genres','')]+[(x.replace('_',' ').title(),x) for x in genres])
        self.anime_status=choose('status',[('All profiles',''),('Reviewed+','reviewed'),('Drafts','draft')])
        self.anime_lru=check('lru','Least recently used')
        self.anime_model=UniverseList(ac.U.index_rows(),ac.history(),self)
        self.anime_view=QListView()
        self.anime_view.setModel(self.anime_model)
        self.anime_view.setMinimumHeight(250)
        self.anime_view.setSpacing(4)
        for ctrl in (self.anime_genre,self.anime_status,self.anime_lru,self.anime_view,
                     button('Suggest a universe',self.suggest_anime)):
            left.addWidget(ctrl)
        self.anime_title=label('','heading')
        self.anime_banner=label('','muted')
        middle.addWidget(self.anime_title)
        middle.addWidget(self.anime_banner)
        self.anime_tabs=tabs=QTabWidget()
        tabs.setMinimumHeight(335)
        tabs.setUsesScrollButtons(True)
        middle.addWidget(tabs)
        for name in ('Power','World','Look','Rules','Packet'):
            tabs.addTab(QTextBrowser(),name)
        tabs.setCurrentIndex(prefs.value('anime/tab',0,type=int))
        bind('tab',tabs,tabs.currentChanged,tabs.currentIndex)
        middle.addWidget(button('Copy universe packet',lambda:self.anime_copy('packet')))
        self.anime_choices={}
        grid=QGridLayout()
        right.addLayout(grid)
        for i,(key,caption,values) in enumerate([
            ('story_shape','Story shape',()),('power_category','Power',()),('start_tier','Starting tier',()),
            ('threat','Threat',()),('other_person_role','Other lead',ac.ROLES),('tone','Tone',ac.TONES)]):
            obj=choose(key,[('Auto','auto')]+[(v.title(),v) for v in values])
            self.anime_choices[key]=obj
            grid.addWidget(label(caption,'muted'),i//2*2,i%2)
            grid.addWidget(obj,i//2*2+1,i%2)
        self.anime_count=choose('count',[(f'{n} video(s)',n) for n in (1,3,5,10)])
        self.anime_seconds=QSpinBox()
        self.anime_seconds.setRange(90,MAX_SECONDS)
        self.anime_seconds.setSuffix(' seconds')
        self.anime_seconds.setValue(prefs.value('anime/seconds',120,type=int))
        bind('seconds',self.anime_seconds,self.anime_seconds.valueChanged,self.anime_seconds.value)
        grid.addWidget(self.anime_count,6,0)
        grid.addWidget(self.anime_seconds,6,1)
        self.anime_anchors=QListWidget()
        self.anime_anchors.setFixedHeight(78)
        self.anime_anchors.itemChanged.connect(self.anime_anchor_changed)
        right.addWidget(label('Setting anchors · choose up to three','muted'))
        right.addWidget(self.anime_anchors)
        self.anime_idea=spin=QLineEdit(prefs.value('anime/spin',''))
        spin.setMaxLength(400)
        spin.setPlaceholderText('Optional story direction')
        bind('spin',spin,spin.textChanged,spin.text)
        self.anime_avoid=check('avoid','Avoid recent premises',True)
        self.anime_write_only=check('plans','Stop after the story plans')
        self.anime_writer=choose('writer',[('Cloud writer · ChatGPT anime branch','cloud'),('Local writer · Ollama','local')])
        for ctrl in (spin,self.anime_avoid,self.anime_write_only,self.anime_writer):
            right.addWidget(ctrl)
        self.anime_cloud_panel=panel=QWidget()
        box=QVBoxLayout(panel)
        box.setContentsMargins(0,0,0,0)
        right.addLayout(layout_buttons(button('Copy setup',lambda:self.anime_copy('setup')),
                                     button('Copy update',lambda:self.anime_copy('update'))))
        box.addWidget(button('Save all-worlds packet · 10 stories',self.anime_export_all,True))
        box.addWidget(button('Copy single-world prompt',lambda:self.anime_copy('batch')))
        box.addWidget(button('Fetch from ChatGPT',lambda:self.anime_task('fetch')))
        self.anime_raw=multiline(placeholder='Open one mixed-world JSON or paste the reply. Each story uses its own universe.',height=105)
        box.addWidget(self.anime_raw)
        box.addLayout(layout_buttons(button('Open JSON',self.anime_open),button('Check',lambda:self.anime_task('check'))))
        self.anime_auto=check('auto','Auto-upload · public YouTube')
        self.anime_draft_auto=QCheckBox('Auto-upload · public YouTube · include draft worlds for this batch')
        self.anime_draft_auto.setToolTip('Draft lore is unverified. Only videos passing render QA and staging checks can post.')
        self.anime_draft_auto.hide()
        self.anime_raw.textChanged.connect(lambda: self.anime_draft_auto.setChecked(False))
        self.anime_raw.textChanged.connect(self.anime_import_summary)
        box.addWidget(self.anime_auto)
        box.addWidget(self.anime_draft_auto)
        box.addWidget(button('Stage && render'.replace('&&','&'),lambda:self.anime_task('stage'),True))
        main.addWidget(panel)
        self.anime_button=button('Write locally',self.create_anime,True)
        right.addWidget(self.anime_button)
        self.anime_report=multiline(read_only=True,height=76,placeholder='Story checks and import results')
        main.addWidget(self.anime_report)
        main.addStretch()
        def switch():
            detailed=self.anime_advanced.isChecked()
            for w in (library,detail,manual):
                w.setVisible(detailed)
            quick.setVisible(not detailed)
            cloud=not detailed or self.anime_writer.currentData()=='cloud'
            panel.setVisible(cloud)
            self.anime_button.setVisible(not cloud)
        self.anime_advanced.toggled.connect(switch)
        self.anime_writer.currentIndexChanged.connect(switch)
        switch()
        self.events.anime_text.connect(self.anime_raw.setPlainText)
        self.events.anime_report.connect(self.anime_report.setPlainText)
        self.anime_view.selectionModel().currentChanged.connect(self.anime_select)
        self.anime_timer=QTimer(self,interval=150,singleShot=True)
        self.anime_timer.timeout.connect(self.anime_filter)
        search.textChanged.connect(lambda *_:self.anime_timer.start())
        for obj in (self.anime_genre,self.anime_status):
            obj.currentIndexChanged.connect(self.anime_filter)
        self.anime_lru.toggled.connect(self.anime_filter)
        self.anime_filter()
        if not self.anime_view.currentIndex().isValid():
            self.anime_search.clear()
            self.anime_genre.setCurrentIndex(0)
            self.anime_status.setCurrentIndex(0)
            self.anime_filter()
        return widget

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'anime_columns'):
            from PySide6.QtWidgets import QBoxLayout
            self.anime_columns.setDirection(QBoxLayout.TopToBottom if self.width()<1220 else QBoxLayout.LeftToRight)

    def anime_filter(self,*_):
        import anime_universe as u
        model=self.anime_model
        saved=self.settings.value('anime/universe','') or u.resolve(self.settings.value('animeSource','')) or 'black_clover'
        model.filter(self.anime_search.text(),self.anime_genre.currentData(),self.anime_status.currentData(),self.anime_lru.isChecked())
        row=next((i for i,x in enumerate(model.rows) if x['id']==saved),0)
        if model.rows:
            self.anime_view.setCurrentIndex(model.index(row))
        else:
            self.anime_banner.setText('No matches. Clear the search or filters.')

    def suggest_anime(self):
        import anime_cloud as ac
        from datetime import date
        recent=[r['universe_id'] for r in ac.history() if (date.today()-date.fromisoformat(r['date'])).days<14]
        rows=[r for r in self.anime_model.all if r['status']!='draft']
        if len(rows)>1 and hasattr(self,'anime_profile'):
            rows=[r for r in rows if r['id']!=self.anime_profile.id]
        if not rows:
            return self.error('No reviewed profiles available')
        uid=min(rows,key=lambda r:(recent.count(r['id']),self.anime_model.used.get(r['id'],'')))['id']
        self.anime_search.clear()
        self.anime_genre.setCurrentIndex(0)
        self.anime_status.setCurrentIndex(1)
        self.settings.setValue('anime/universe',uid)
        self.anime_filter()

    def anime_select(self,index,*_):
        import anime_universe as u
        if not index.isValid():
            return
        p=self.anime_profile=u.load_profile(self.anime_model.rows[index.row()]['id'])
        self.settings.setValue('anime/universe',p.id)
        ps=p.power_system
        self.anime_title.setText(p.title)
        self.anime_banner.setText(('Draft profile: facts not verified' if p.status=='draft' else p.status.title())+
                                  f'  ·  v{p.version}  ·  {u.estimate(u.universe_packet(p))} tokens')
        self.anime_import_summary()
        for k,rows in [('story_shape',p.story_shapes),('power_category',ps.categories),
                       ('start_tier',sorted(ps.tiers,key=lambda t:t.order)[:3]),('threat',p.threats)]:
            obj=self.anime_choices[k]
            obj.blockSignals(True)
            obj.clear()
            obj.addItem('Auto','auto')
            for x in rows:
                obj.addItem(x.id.replace('_',' ').title(),x.id)
            obj.setCurrentIndex(max(0,obj.findData(self.settings.value('anime/'+k))))
            obj.blockSignals(False)
        self.anime_anchors.blockSignals(True)
        self.anime_anchors.clear()
        saved=self.settings.value('anime/anchors/'+p.id,'').split(',')
        for env in p.world.environments:
            item=QListWidgetItem(env.name,self.anime_anchors)
            item.setData(Qt.UserRole,env.id)
            item.setCheckState(Qt.Checked if env.id in saved else Qt.Unchecked)
        self.anime_anchors.blockSignals(False)
        def guide(data):
            if isinstance(data,dict):
                return ''.join('<p><b>'+escape(k.replace('_',' ').title())+'</b><br>'+guide(v)+'</p>' for k,v in data.items())
            if isinstance(data,list):
                return '<br>'.join(guide(v) for v in data)
            return escape(str(data))
        swatches=' '.join(f'<span style="color:{x.color}">●</span> {escape(x.name)}' for x in ps.categories)
        for i,data in enumerate([ps.model_dump(),p.world.model_dump(),
                                dict(art=p.visual_dna.model_dump(),render=p.render_map.model_dump(),wardrobe=p.character_design.model_dump()),
                                dict(hard_rules=[x.text for x in ps.rules if x.kind=='hard'],never_break=p.guardrails.never_break,
                                     blocked_names=len(p.guardrails.canon_characters),sources=[s.title for s in p.sources])]):
            self.anime_tabs.widget(i).setHtml((swatches if i==0 else '')+guide(data))
        self.anime_tabs.widget(4).setPlainText(u.universe_packet(p))

    def anime_anchor_changed(self,item):
        ids=self.anime_builder()['setting_anchors']
        if len(ids)>3:
            item.setCheckState(Qt.Unchecked)
            return
        self.settings.setValue('anime/anchors/'+self.anime_profile.id,','.join(ids))

    def anime_builder(self):
        if not self.anime_advanced.isChecked():
            return dict(count=5,seconds=120,avoid=True)
        anchors=[self.anime_anchors.item(i) for i in range(self.anime_anchors.count())]
        return dict(count=self.anime_count.currentData(),seconds=self.anime_seconds.value(),spin=self.anime_idea.text(),
                    avoid=self.anime_avoid.isChecked(),setting_anchors=[x.data(Qt.UserRole) for x in anchors if x.checkState()==Qt.Checked],
                    **{k:v.currentData() for k,v in self.anime_choices.items()})

    def anime_copy(self,key):
        import anime_cloud as ac
        if not self.anime_view.currentIndex().isValid():
            return self.error('Select a universe')
        data={'setup':ac.ANIME_SETUP_PROMPT,'update':ac.ANIME_UPDATE_PROMPT,
              'packet':ac.U.universe_packet(self.anime_profile)}
        text=data[key] if key in data else ac.build_anime_batch_prompt(self.anime_profile,self.anime_builder(),ac.history())
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage(f'Copied {key} · approximately {ac.U.estimate(text)} tokens')

    def anime_import_summary(self):
        if not hasattr(self,'anime_profile'):
            return
        p=self.anime_profile
        self.anime_quick_title.setText(f'Single world · {p.title} · {p.status.title()} · 5 stories · 120 seconds')
        text=self.anime_raw.toPlainText()
        import anime_cloud as ac
        self.anime_draft_auto.hide()
        self.anime_auto.show()
        self.anime_auto.setEnabled(False)
        try:
            data=json.loads(ac.C.extract_json_text(text)) if text.strip() else {}
            if not isinstance(data,dict):
                raise ValueError()
            mixed=data.get('contract')=='anime-batch-1'
            if mixed:
                batch=ac.AnimeBatch.model_validate(data)
                ids={s.anime.universe_id for s in batch.stories}
            else:
                ids={str(data.get('universe_id',p.id))}
        except ValueError:
            self.anime_quick_title.setText('Check JSON for errors')
            return
        statuses={r['id']:r['status'] for r in self.anime_model.all}
        if not ids.issubset(statuses):
            self.anime_quick_title.setText('Unknown universe · Check JSON')
            return
        drafts=sum(statuses[uid]=='draft' for uid in ids)
        self.anime_auto.setVisible(not drafts)
        self.anime_auto.setEnabled(not drafts)
        self.anime_draft_auto.setVisible(bool(drafts))
        if mixed:
            self.anime_quick_title.setText(f'{len(batch.stories)} stories · {len(ids)} worlds'
                                           + (f' · {drafts} with unverified lore' if drafts else ''))

    def anime_export_all(self):
        import anime_cloud as ac
        path,_=QFileDialog.getSaveFileName(self,'Save writer packet','ShortForge-Auto-All-100-Anime.txt','Text (*.txt)')
        if path:
            try:
                Path(path).write_text(ac.all_world_packet(),encoding='utf8')
                self.anime_report.setPlainText('Attach the packet to ChatGPT, then open its single JSON reply here.')
            except (OSError,ValueError) as e:
                self.error(e)

    def anime_open(self):
        import anime_cloud as ac
        paths,_=QFileDialog.getOpenFileNames(self,'Anime Writer batch','','Anime batches (*.json *.zip)')
        if paths:
            try:
                self.anime_raw.setPlainText(ac.read_packages(paths))
            except (OSError,ValueError) as e:
                self.error(e)

    def anime_task(self,action):
        import anime_cloud as ac
        if self.producing() or not self.anime_view.currentIndex().isValid():
            return self.error('Select a universe and finish the active job first.')
        p=self.anime_profile
        raw=self.anime_raw.toPlainText()
        if action!='fetch' and not self.anime_advanced.isChecked():
            try:
                data=json.loads(ac.C.extract_json_text(raw))
                uid=data.get('universe_id') if isinstance(data,dict) else None
                if uid and uid!=p.id and data.get('contract')!='anime-batch-1':
                    if uid not in {row['id'] for row in self.anime_model.all}:
                        raise ValueError('Unknown universe_id')
                    self.anime_search.clear()
                    self.anime_genre.setCurrentIndex(0)
                    self.anime_status.setCurrentIndex(0)
                    self.settings.setValue('anime/universe',uid)
                    self.anime_filter()
                    p=self.anime_profile
            except (ValueError,TypeError) as e:
                return self.error(e)
        config=self.anime_builder()
        seconds=config['seconds']
        preset,encoder=self.preset.currentData(),self.encoder.currentData()
        plans=self.anime_advanced.isChecked() and self.anime_write_only.isChecked()
        draft_opt_in=not self.anime_draft_auto.isHidden() and self.anime_draft_auto.isChecked()
        auto=None
        if action=='stage' and not plans:
            try:
                self.check_music()
                if draft_opt_in:
                    auto=self._auto_youtube_choice(self.anime_draft_auto)
                elif self.anime_auto.isEnabled():
                    auto=self._auto_youtube_choice(self.anime_auto)
            except (OSError,ValueError) as e:
                return self.error(e)
        def task():
            try:
                if action=='fetch':
                    from cloud_browser import fetch_stories_from_chatgpt
                    dest=fetch_stories_from_chatgpt(config['count'],chat_title=ac.CHAT,seconds=seconds,
                        mode='anime_drama',anime_request=(ac.build_anime_batch_prompt(p,config,ac.history()),p),
                        say=self.events.text.emit,cancel_check=self.cancel_download.is_set)
                    self.events.anime_text.emit(Path(dest).read_text('utf8'))
                    result='Fetched and checked. Inspect before staging.'
                elif action=='check':
                    pkg=ac.parse_batch(raw,p,seconds=seconds)
                    result='\n'.join(f'{i}. {s.title} · {s.anime.universe_id} · passed' for i,s in enumerate(pkg.stories,1))
                else:
                    batch,n=ac.enqueue_anime(raw,p,seconds,preset=preset,encoder=encoder,use_local_writer=False,
                                             notify=self.events.text.emit,auto_youtube=auto,draft_opt_in=draft_opt_in)
                    if plans:
                        result=f'{batch} · staged {n} plans. Check Queue for status.'
                    else:
                        rows=run_batch(batch,notify=self.events.text.emit)
                        result='\n'.join(f"{r['title']} · {r['status']}" for r in rows)
                self.events.anime_report.emit(result)
                return result
            except Exception as e:
                self.events.anime_report.emit(str(e))
                raise
        self.work('Anime Universe Studio · '+action,task)

    def create_anime(self):
        if self.producing() or not self.anime_view.currentIndex().isValid():
            return self.error('Select a universe and finish any active job first.')
        plans=self.anime_write_only.isChecked()
        try:
            if not plans:
                self.check_music()
            idea='Anime: '+self.anime_profile.id+'\n'+json.dumps(self.anime_builder(),ensure_ascii=False)
            batch=enqueue(self.anime_count.currentData(),'anime_drama',self.preset.currentData(),
                          self.model.currentData(),idea,'',self.anime_seconds.value(),self.encoder.currentData())
            self.start_render(batch,self.minutes.value() or None,plans)
        except (ValueError,OSError) as e:
            self.error(e)


    def build_cloud(self):
        from cloud_browser import DEFAULT_CHAT, DEFAULT_PORT, discover_chrome_profiles

        widget, root = self.page(
            'Cloud + Local Generation',
            'Generate deeper, grounded stories in Chrome ChatGPT ("ShortForge Content Generator") '
            'and render all 30+ 3D sets locally on your RX 9070 XT GPU.',
        )
        columns = QHBoxLayout()
        columns.setSpacing(16)

        chrome_card, left = card('1 · Fetch from ChatGPT in Chrome')
        left.addWidget(label('Chrome profile (logged-in session)', 'muted'))
        self.cloud_profile = combo([(lbl, key) for key, lbl in discover_chrome_profiles()])
        saved_prof = self.settings.value('cloudProfile', '')
        if saved_prof and (idx := self.cloud_profile.findData(saved_prof)) >= 0:
            self.cloud_profile.setCurrentIndex(idx)
        left.addWidget(self.cloud_profile)
        left.addWidget(label('ChatGPT conversation title', 'muted'))
        self.cloud_chat = QLineEdit(self.settings.value('cloudChat', DEFAULT_CHAT))
        self.cloud_chat.setPlaceholderText(DEFAULT_CHAT)
        self.cloud_chat.setMinimumHeight(36)
        left.addWidget(self.cloud_chat)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)
        self.cloud_count = combo([(f'{n} video{"s" if n != 1 else ""}', n) for n in BATCH_SIZES])
        self.cloud_count.setCurrentIndex(self.cloud_count.findData(5))
        self.cloud_seconds = QSpinBox()
        self.cloud_seconds.setRange(MIN_SECONDS, MAX_SECONDS)
        self.cloud_seconds.setSingleStep(10)
        self.cloud_seconds.setSuffix(' seconds')
        self.cloud_seconds.setValue(DEFAULT_SECONDS)
        self.cloud_port = QSpinBox()
        self.cloud_port.setRange(1024, 65535)
        self.cloud_port.setValue(int(self.settings.value('cloudPort', DEFAULT_PORT)))
        for col, (title, ctl) in enumerate((('Videos', self.cloud_count), ('Length', self.cloud_seconds),
                                            ('Chrome port', self.cloud_port))):
            grid.addWidget(label(title, 'muted'), 0, col)
            grid.addWidget(ctl, 1, col)
        left.addLayout(grid)

        left.addWidget(label('Theme / custom instructions for this batch (optional)', 'muted'))
        self.cloud_theme = multiline(placeholder='e.g. Focus on school bus, cafeteria, and bakery stories with a heartbreaking family twist.', height=64)
        self.cloud_theme.setMaximumHeight(82)
        left.addWidget(self.cloud_theme)

        self.cloud_render_check = QCheckBox('Render locally right after Chrome fetch')
        self.cloud_render_check.setChecked(True)
        self.cloud_fetch_btn = button('Fetch from Chrome & Render', self.run_cloud_chrome, True)
        self.cloud_fetch_btn.setMinimumHeight(42)
        left.addLayout(layout_buttons(self.cloud_fetch_btn, self.cloud_render_check))
        left.addLayout(layout_buttons(
            button('Copy Setup Prompt (New / Branch Chat)', self.copy_cloud_setup_prompt),
            button('Copy Update Prompt (Existing Chat)', self.copy_cloud_update_prompt),
            button('Copy Batch Prompt', self.copy_cloud_batch_prompt),
        ))
        left.addWidget(label('Tip: When your ChatGPT thread gets long, branch & rename the new branch to '
                             f'"{DEFAULT_CHAT}" and paste the Setup Prompt.', 'hint'))
        left.addStretch(1)

        import_card, right = card('2 · Upload or Paste ChatGPT JSON Output')
        self.auto_youtube = QCheckBox('Auto-upload to YouTube as each video finishes (public, general audience)')
        self.auto_youtube.setToolTip(
            'Each video that renders and passes every check is posted to YouTube only, public, as soon as it '
            'finishes. Videos with staging notes are held for you to review.')
        self.auto_youtube.setChecked(self.settings.value('autoYouTube', False, type=bool))
        self.auto_youtube.toggled.connect(lambda on: self.settings.setValue('autoYouTube', on))
        right.addWidget(self.auto_youtube)
        self.cloud_stage_btn = button('Stage & Render Now', self.import_cloud_paste_and_render, True)
        self.cloud_queue_btn = button('Queue After Current', self.queue_cloud_paste)
        self.cloud_queue_btn.setToolTip(
            'Validate this Cloud JSON and queue it to run automatically right after the current batch finishes.')
        self.cloud_start_queue_btn = button('Start Queued Batch', self.start_next_queued_cloud_batch)
        self.cloud_start_queue_btn.setVisible(False)
        self.cloud_clear_queue_btn = button('Clear Queued', self.clear_queued_cloud_batches)
        self.cloud_clear_queue_btn.setVisible(False)
        right.addLayout(layout_buttons(
            button('Upload .json File from ChatGPT...', self.pick_cloud_json_file),
            self.cloud_stage_btn,
            self.cloud_queue_btn,
        ))
        right.addWidget(label('Or paste the ChatGPT JSON output / code block directly below:', 'muted'))
        self.cloud_json_box = multiline(placeholder='{\n  "stories": [\n    {\n      "title": "...",\n      "rule": "In this town, ...",\n      "script": "..."\n    }\n  ]\n}', height=220)
        right.addWidget(self.cloud_json_box, 1)
        self.cloud_status = label('Ready for ChatGPT Chrome fetch or JSON upload.', 'hint')
        right.addWidget(self.cloud_status)
        self.cloud_queue_label = label('', 'hint')
        self.cloud_queue_label.setVisible(False)
        right.addWidget(self.cloud_queue_label)
        right.addLayout(layout_buttons(self.cloud_start_queue_btn, self.cloud_clear_queue_btn))

        columns.addWidget(chrome_card, 1)
        columns.addWidget(import_card, 1)
        root.addLayout(columns)
        self._update_cloud_queue_ui()
        return widget

    def copy_cloud_setup_prompt(self):
        from cloud_story import selected_setup_prompt

        QApplication.clipboard().setText(selected_setup_prompt())
        self.cloud_status.setText('Copied master setup prompt to clipboard.')
        self.note_activity('Copied Cloud + Local master setup prompt to clipboard')

    def copy_cloud_update_prompt(self):
        from cloud_story import selected_update_prompt

        QApplication.clipboard().setText(selected_update_prompt())
        self.cloud_status.setText('Copied existing-chat update prompt to clipboard.')
        self.note_activity('Copied Cloud + Local update prompt to clipboard')

    def copy_cloud_batch_prompt(self):
        from cloud_story import build_batch_prompt, recent_cloud_ideas
        from manifest_prompt import strict_cloud_enabled

        recent = {} if strict_cloud_enabled() else recent_cloud_ideas(job_folder(row['id']) for row in jobs()[:100])
        prompt = build_batch_prompt(
            recent=recent,
            count=self.cloud_count.currentData(),
            seconds=self.cloud_seconds.value(),
            theme=self.cloud_theme.toPlainText().strip(),
        )
        QApplication.clipboard().setText(prompt)
        self.cloud_status.setText(f'Copied prompt for {self.cloud_count.currentData()} videos. '
                                  f'Included {len(recent)} recent titles and premises to avoid.')
        self.note_activity('Copied Cloud batch prompt to clipboard')

    def pick_cloud_json_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Select ChatGPT Story JSON File',
                                              str(HOME / 'cloud_batches'), 'JSON Files (*.json);;All Files (*)')
        if path:
            self.cloud_json_box.setPlainText(Path(path).read_text(encoding='utf-8-sig'))
            self.cloud_status.setText(f'Loaded {Path(path).name}. Click Stage & Render Now.')

    def _pending_queue_file(self):
        return HOME / 'cloud_batches' / 'pending_queue.json'

    def _load_pending_cloud(self):
        path = self._pending_queue_file()
        self._loaded_armed = False
        if not path.is_file():
            return []
        try:
            data = json.loads(path.read_text(encoding='utf-8-sig'))
            items = data.get('items', []) if isinstance(data, dict) else []
            cleaned = [item for item in items if isinstance(item, dict) and item.get('raw')]
            self._loaded_armed = bool(data.get('armed', True)) if cleaned else False
            return cleaned
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return []

    def _save_pending_cloud(self):
        path = self._pending_queue_file()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not self.pending_cloud:
                path.unlink(missing_ok=True)
                return
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps({
                'armed': bool(self.queue_armed),
                'items': self.pending_cloud,
            }, ensure_ascii=False, indent=2), encoding='utf-8')
            temp.replace(path)
        except OSError:
            pass

    def _update_cloud_queue_ui(self):
        busy = self.producing()
        if hasattr(self, 'cloud_stage_btn'):
            self.cloud_stage_btn.setEnabled(not busy)
        if hasattr(self, 'cloud_queue_btn'):
            self.cloud_queue_btn.setText('Queue After Current' if busy else 'Add to Batch Queue')
        if not hasattr(self, 'cloud_queue_label'):
            return
        pending = self.pending_cloud
        has_pending = bool(pending)
        self.cloud_queue_label.setVisible(has_pending)
        self.cloud_clear_queue_btn.setVisible(has_pending)
        self.cloud_start_queue_btn.setVisible(has_pending and not busy)
        if has_pending:
            summary = ', '.join(
                f'{entry["count"]}v ({entry.get("first_title") or "Cloud"})'
                for entry in pending[:3]
            )
            if len(pending) > 3:
                summary += f', +{len(pending) - 3} more'
            tail = 'runs automatically when current batch finishes.' if (busy and self.queue_armed) else 'ready — click Start Queued Batch.'
            self.cloud_queue_label.setText(f'Queued next ({len(pending)}): {summary} · {tail}')

    def _auto_youtube_choice(self, box=None):
        """The batch's auto-upload settings from the checkbox and the last Publish choices, or None when off."""
        box = box if box is not None else getattr(self, 'auto_youtube', None)
        if box is None or not box.isChecked():
            return None
        music = HOME / 'music/background.json'
        cleared = not music.is_file() or self.settings.value('clearedSoundtrack', '') == read_json(music)['sha256']
        if not cleared:
            raise ValueError('Confirm the soundtrack rights once in the Publish dialog before using auto-upload.')
        return {'made_for_kids': False, 'soundtrack_cleared': True}  # general audience, never made for kids

    def _collect_cloud_entry(self):
        raw = self.cloud_json_box.toPlainText().strip()
        if not raw:
            self.error('Paste ChatGPT JSON output or upload a .json file first.')
            return None
        try:
            self.check_music()
            from cloud_story import parse_cloud_payload

            parsed = parse_cloud_payload(raw)
            from manifest_prompt import strict_cloud_enabled
            from shot_manifest import CloudManifestV2
            if strict_cloud_enabled() and not all(isinstance(item, CloudManifestV2) for item in parsed):
                raise ValueError('Strict Blender selected: use the strict setup prompt and regenerate the JSON, or explicitly select Blender for legacy JSON.')
            auto_youtube = self._auto_youtube_choice()
        except Exception as error:
            self.error(error)
            return None
        return {
            'auto_youtube': auto_youtube,
            'raw': raw,
            'preset': self.preset.currentData(),
            'seconds': self.cloud_seconds.value(),
            'encoder': self.encoder.currentData(),
            'minutes': self.minutes.value() or None,
            'count': len(parsed),
            'first_title': getattr(parsed[0], 'title', '') or 'Cloud story',
            'queued_at': time.strftime('%H:%M:%S'),
        }

    def _run_cloud_entry(self, entry):
        raw = entry['raw']
        preset = entry['preset']
        seconds = entry['seconds']
        encoder = entry['encoder']
        minutes = entry['minutes']
        count = entry['count']
        self.cloud_status.setText(f'Staging {count} Cloud stor{"ies" if count != 1 else "y"} + Gemma 26B 3D assets in background...')

        def task():
            from cloud_story import enqueue_cloud_batch

            batch, n = enqueue_cloud_batch(
                raw, mode='block_story', preset=preset, seconds=seconds, encoder=encoder,
                notify=lambda msg: self.events.text.emit(msg), auto_youtube=entry.get('auto_youtube'),
            )
            result = run_batch(batch, max_minutes=minutes, notify=lambda msg: self.events.text.emit(msg))
            finished = [row['id'] for row in result if row['status'] in ('review', 'approved')]
            planned = sum(row['status'] == 'ready' for row in result)
            failed = sum(row['status'] == 'failed' for row in result)
            if finished:
                prepare_batch(batch, finished)
            from autopost import describe
            posting = describe(batch)
            return (f'Completed Cloud + Local batch {batch} '
                    f'({n} video{"s" if n != 1 else ""}: {len(finished)} rendered, {planned} ready, {failed} failed)'
                    + (f' · {posting}' if posting else ''))

        self.work(f'Cloud + Local · {count} video{"s" if count != 1 else ""}', task)

    def import_cloud_paste_and_render(self):
        if self.producing():
            self.error('A batch is already running — click "Queue After Current" to line this batch up next.')
            return
        entry = self._collect_cloud_entry()
        if entry is None:
            return
        self._run_cloud_entry(entry)

    def queue_cloud_paste(self):
        entry = self._collect_cloud_entry()
        if entry is None:
            return
        self.pending_cloud.append(entry)
        self.queue_armed = True
        self._save_pending_cloud()
        self.cloud_json_box.clear()
        if not self.producing():
            self.start_next_queued_cloud_batch()
            return
        n = len(self.pending_cloud)
        self.cloud_status.setText(
            f'Queued batch #{n} ({entry["count"]} stories starting with "{entry["first_title"]}"). '
            'It will start automatically once the current batch finishes.')
        self.note_activity(f'Queued Cloud batch #{n} ({entry["count"]} videos) after active batch')
        self._update_cloud_queue_ui()
        self.update_home()
        self.refresh_queue(force=True)

    def start_next_queued_cloud_batch(self):
        if self.closing or self.producing() or not self.pending_cloud:
            return False
        entry = self.pending_cloud.pop(0)
        self._save_pending_cloud()
        self.note_activity(f'Starting queued Cloud batch ({entry["count"]} videos: {entry.get("first_title", "")})')
        self._update_cloud_queue_ui()
        self.update_home()
        self.refresh_queue(force=True)
        self._run_cloud_entry(entry)
        return True

    def clear_queued_cloud_batches(self):
        if not self.pending_cloud:
            return
        count = len(self.pending_cloud)
        self.pending_cloud.clear()
        self.queue_armed = False
        self._save_pending_cloud()
        self._update_cloud_queue_ui()
        self.cloud_status.setText(f'Cleared {count} queued Cloud batch{"es" if count != 1 else ""}.')
        self.note_activity(f'Cleared {count} pending Cloud batch{"es" if count != 1 else ""}')
        self.update_home()
        self.refresh_queue(force=True)

    def run_cloud_chrome(self):
        if self.producing():
            self.error('Finish or pause the active task before starting Chrome fetch.')
            return
        chat_title = self.cloud_chat.text().strip() or 'ShortForge Content Generator'
        count = self.cloud_count.currentData()
        seconds = self.cloud_seconds.value()
        theme = self.cloud_theme.toPlainText().strip()
        port = self.cloud_port.value()
        profile = self.cloud_profile.currentData() or 'Work'
        preset = self.preset.currentData()
        encoder = self.encoder.currentData()
        render_now = self.cloud_render_check.isChecked()
        self.settings.setValue('cloudChat', chat_title)
        self.settings.setValue('cloudPort', port)
        self.settings.setValue('cloudProfile', profile)
        try:
            if render_now:
                self.check_music()
            auto_youtube = self._auto_youtube_choice() if render_now else None
        except ValueError as error:
            self.error(error)
            return

        def task():
            from cloud_browser import fetch_stories_from_chatgpt
            from cloud_story import enqueue_cloud_batch

            out_path = fetch_stories_from_chatgpt(
                count=count, chat_title=chat_title, seconds=seconds, theme=theme,
                port=port, profile=profile, say=lambda msg: self.events.text.emit(msg),
                cancel_check=self.cancel_download.is_set,
            )
            batch, n = enqueue_cloud_batch(out_path, mode='block_story', preset=preset,
                                           seconds=seconds, encoder=encoder,
                                           notify=lambda msg: self.events.text.emit(msg), auto_youtube=auto_youtube)
            if render_now:
                run_batch(batch, notify=lambda msg: self.events.text.emit(msg))
                return f'Completed Cloud + Local batch {batch} ({n} videos)'
            return f'Queued {n} Cloud stories in batch {batch} ({out_path.name})'

        self.work(f'Cloud + Local · {chat_title}', task)

    def toggle_advanced(self):
        expanded = self.advanced.isHidden()
        self.advanced.setVisible(expanded)
        self.advanced_button.setText('Fewer options' if expanded else 'More options')

    def update_batch_label(self):
        count = self.count.currentData()
        self.create_button.setText(f'Create {count} video{"s" if count != 1 else ""}')
        self.batch_note.setText(f'{count} original stor{"ies" if count != 1 else "y"} · about {self.seconds.value()} s each · '
                                'narration, music, captions and post copy included')

    def remember_writer(self):
        if name := self.model.currentData():
            self.settings.setValue('writer', name)
            self.model_hint.setText(MODEL_CATALOG.get(name, 'Installed local model') +
                                    ('' if name == PRODUCTION_MODEL else
                                     f' · {PRODUCTION_MODEL} usually writes the strongest stories'))
            if hasattr(self, 'model_table'):
                self.fill_model_table()

    def update_home(self):
        self.latest_batch = next((row['batch'] for row in jobs() if row['status'] in ('review', 'approved')), None)
        self.latest_button.setVisible(bool(self.latest_batch))
        self.latest_button.setEnabled(not self.running_batch())
        self.create_button.setEnabled(bool(self.model.count()) and not self.producing())
        if not self.model.count():
            self.home_status.setText('Download a story writer model in Setup first.')
        elif self.producing():
            tail = f' ({len(self.pending_cloud)} Cloud batch{"es" if len(self.pending_cloud) != 1 else ""} queued next)' if self.pending_cloud else ''
            self.home_status.setText(f'New batches can start when this task finishes.{tail}')
        elif self.pending_cloud:
            self.home_status.setText(f'{len(self.pending_cloud)} queued Cloud batch{"es" if len(self.pending_cloud) != 1 else ""} waiting in Cloud + Local.')
        else:
            self.home_status.setText('')

    def update_progress(self, rows):
        busy = self.producing()
        if not busy:
            self.pause_requested = False
        self.pause_button.setEnabled(busy and not self.pause_requested)
        self.pause_button.setText('Pausing…' if self.pause_requested else 'Pause')
        waiting = [row for row in rows if row['status'] in OPEN_STATES]
        self.waiting_batch = waiting[0]['batch'] if waiting else None
        self.start_waiting.setVisible(not busy and bool(self.waiting_batch))
        if self.waiting_batch:
            count = sum(row['batch'] == self.waiting_batch for row in waiting)
            self.start_waiting.setText(f'Resume waiting batch ({count} left)')
        self.create_button.setEnabled(bool(self.model.count()) and not busy)
        if hasattr(self, 'anime_button'):
            self.anime_button.setEnabled(bool(self.model.count()) and not busy)
        if hasattr(self, 'cloud_fetch_btn'):
            self.cloud_fetch_btn.setEnabled(not busy)
        self._update_cloud_queue_ui()
        elapsed = ''
        started = (time.monotonic() - self.work_started if self.work_started else
                   time.time() - self.outside['started'] if self.outside and self.outside.get('started') else None)
        if busy and started is not None:
            minutes, seconds = divmod(int(started), 60)
            elapsed = f'Running for {minutes // 60}h {minutes % 60:02}m' if minutes >= 60 else f'Running for {minutes}m {seconds:02}s'
        self.now_time.setText(elapsed)
        running = self.running_batch()
        if busy and running:
            members = [row for row in rows if row['batch'] == running]
            done = sum(row['status'] in (*REVIEWABLE, 'failed') for row in members)
            self.progress.setRange(0, max(1, len(members)))
            self.progress.setValue(done)
            self.progress.setFormat(f'{done} of {len(members)} finished')
            self.progress.setTextVisible(True)
            current = next((row for row in members if row['status'] in ('writing', 'rendering')), None)
            self.now_title.setText(f'Batch {running}' + ('' if self.busy() else '  ·  started outside this window'))
            if current and (not self.busy() or not self.now_stage.text()):
                self.now_stage.setText(f'{current["title"] or "New draft"} · {current["stage"]}')
            self.worker_badge.setText(f'● Working · {done}/{len(members)}')
        elif busy:
            self.progress.setRange(0, 0)
            self.progress.setTextVisible(False)
            self.now_title.setText(self.work_title or 'A production worker is running')
            self.worker_badge.setText('● Working')
        else:
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
            self.progress.setTextVisible(False)
            self.now_title.setText('Nothing is running')
            self.now_stage.setText(f'{len(waiting)} video{"s" if len(waiting) != 1 else ""} waiting in the queue. '
                                   'Resume to continue from the last saved stage.' if waiting else
                                   'Create a batch to start writing and rendering.')
            self.worker_badge.setText('Idle')

    def pause_active(self):
        self.queue_armed = False
        self._save_pending_cloud()
        self._update_cloud_queue_ui()
        if self.running_batch():
            try:
                pause(self.running_batch())
            except (ValueError, OSError) as error:
                return self.error(str(error))
            self.pause_requested = True
            self.pause_button.setEnabled(False)
            self.pause_button.setText('Pausing…')
            self.note_activity('Pause requested. Stopping now; finished stages are kept.')
        else:
            self.cancel_download.set()
            self.note_activity('Stopping the current task')

    def start_waiting_batch(self):
        if self.waiting_batch and not self.producing():
            self.start_render(self.waiting_batch, model_override=self.model.currentData())

    def open_latest_batch(self):
        if self.latest_batch:
            self.go(3)
            self.batches.setCurrentIndex(self.batches.findData(self.latest_batch))
            self.select_release(True)

    def update_chat(self):
        turns = self.chat_turns[-16:]
        lines = ['<p style="color:#8d93ab;">No direction yet. The next batch uses automatic story direction.</p>']
        if turns:
            lines = [f'<p style="margin:6px 2px; color:#e8e9f4;"><b style="color:#f5be78;">'
                     f'{escape(role)}</b> &nbsp;{escape(message)}</p>' for role, message in turns]
        self.chat.setHtml(''.join(lines))
        self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())
        pieces = [self.director_notes.get(key) for key in ('standing', 'next_batch') if self.director_notes.get(key)]
        if self.director_notes.get('duration'):
            pieces.append(f'{self.director_notes["duration"]} seconds')
        self.direction_note.setText('Next batch: ' + ' · '.join(pieces) if pieces else 'Automatic story direction')

    def log_chat(self, role, message):
        self.chat_turns = [*self.chat_turns, (role, message)][-16:]
        self.settings.setValue('directorChat', json.dumps(self.chat_turns, ensure_ascii=False))
        self.update_chat()

    def send_direction(self):
        value = self.chat_input.text().strip()
        if value:
            self.log_chat('You', value)
            pending = self.settings.value('pendingDirection', '')
            self.settings.setValue('pendingDirection', f'{pending}\n{value}'.strip()[-900:])
            self.chat_input.clear()
        text = self.settings.value('pendingDirection', '')
        if not text:
            return
        if self.busy():
            self.statusBar().showMessage('Direction saved. The local director will review it when the current task ends.')
            return
        if not self.model.currentData():
            self.error('Install a local writer in Setup first.')
            return
        self.inflight_direction = text
        model = self.model.currentData()
        previous = dict(self.director_notes)

        def apply():
            limits = Limits(100)
            with worker_lock(), local_writer(limits):
                result = direct_batch(model, text, previous, limits.check)
            self.events.direction.emit(result)
            return 'Next batch direction updated'

        self.work('Local director is thinking', apply)
        self.update_home()

    def accept_direction(self, result):
        pending = self.settings.value('pendingDirection', '')
        if pending.startswith(self.inflight_direction):
            self.settings.setValue('pendingDirection', pending.removeprefix(self.inflight_direction).strip())
        self.inflight_direction = ''
        self.director_notes = {key: value for key, value in result.items() if key != 'reply'}
        self.settings.setValue('directorNotes', json.dumps(self.director_notes, ensure_ascii=False))
        self.log_chat('Director', result['reply'])

    def refresh_models(self):
        saved = self.model.currentData() or self.settings.value('writer', DEFAULT_MODEL)
        self.model.blockSignals(True)
        self.model.clear()
        sizes = model_sizes()
        for name in model_inventory():
            display = next((text for key, text in MODEL_CATALOG.items() if key.lower() == name.lower()), None)
            self.model.addItem(display or f'{name} · {gigabytes(sizes.get(name, 0))}', name)
        index = self.model.findData(saved)
        if index < 0:
            index = self.model.findData(PRODUCTION_MODEL)
        self.model.setCurrentIndex(index if index >= 0 else 0)
        self.model.blockSignals(False)
        self.remember_writer()
        self.create_button.setEnabled(self.model.count() > 0 and not self.producing())
        self.fill_model_table()

    def create_batch(self):
        if self.producing():
            self.error('Finish the active task before creating another batch.')
            return
        try:
            if not self.write_only.isChecked():
                self.check_music()
            model = self.model.currentData()
            notes = self.director_notes
            idea = '\n'.join(value for value in (self.idea.toPlainText(), notes.get('next_batch'),
                                                   notes.get('standing')) if value)[:900]
            batch = enqueue(self.count.currentData(), notes.get('mode') or self.mode.currentData(),
                            self.preset.currentData(), model, idea, self.script.toPlainText(),
                            notes.get('duration') or self.seconds.value(), self.encoder.currentData(),
                            lead_world=notes.get('lead_world'))
        except (ValueError, OSError) as error:
            self.error(error)
            return
        self.settings.setValue('writer', model)
        self.director_notes = {'standing': notes.get('standing', '')}
        self.settings.setValue('directorNotes', json.dumps(self.director_notes, ensure_ascii=False))
        self.update_chat()
        self.start_render(batch, self.minutes.value() or None, self.write_only.isChecked())
        self.update_home()

    def start_render(self, batch, minutes=None, write_only=False, model_override=None):
        def render():
            if not write_only:
                self.check_music()
            result = run_batch(batch, minutes, self.events.text.emit, write_only=write_only, model_override=model_override)
            finished = [row['id'] for row in result if row['status'] in ('review', 'approved')]
            planned = sum(row['status'] == 'ready' for row in result)
            failed = sum(row['status'] == 'failed' for row in result)
            if finished and not write_only:
                prepare_batch(batch, finished)
            return f'{len(finished)} rendered · {planned} plans ready · {failed} need attention'

        self.now_stage.setText('')
        self.work(f'Producing batch {batch}', render, batch)
        self.go(0 if self.pages.currentIndex() == 0 else 1)

    def check_music(self):
        if not master_audio(SOUNDTRACK, 1)[2]:
            raise ValueError('Select the background MP3 in Setup before rendering.')

    # Queue page --------------------------------------------------------------------------------------------

    def build_queue(self):
        widget, root = self.page('Queue', 'Every batch, newest first. Resuming continues from the last saved stage; '
                                          'failed drafts are retried.')
        bar = QHBoxLayout()
        self.queue_filter = combo([('Active and recent', 'active'), ('Needs attention', 'attention'),
                                   ('Everything', 'all')])
        self.queue_filter.currentIndexChanged.connect(lambda *_: self.refresh_queue(force=True))
        bar.addWidget(label('Show', 'muted'))
        bar.addWidget(self.queue_filter)
        bar.addStretch(1)
        self.queue_summary = label('', 'muted')
        bar.addWidget(self.queue_summary)
        root.addLayout(bar)
        split = QSplitter(Qt.Orientation.Vertical)
        self.queue = QTreeWidget()
        self.queue.setColumnCount(4)
        self.queue.setHeaderLabels(['Video', 'Status', 'Stage', 'Created'])
        self.queue.setRootIsDecorated(True)
        self.queue.setUniformRowHeights(True)
        self.queue.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        header = self.queue.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.queue.setColumnWidth(0, 330)
        self.queue.setColumnWidth(1, 150)
        self.queue.setColumnWidth(3, 150)
        self.queue.itemDoubleClicked.connect(lambda *_: self.review_selected_job())
        self.queue.currentItemChanged.connect(lambda *_: self.show_queue_details())
        split.addWidget(self.queue)
        tabs = QTabWidget()
        self.queue_details = QTextBrowser()
        self.activity_log = multiline(read_only=True, height=80)
        self.activity_log.setMaximumBlockCount(400)
        tabs.addTab(self.queue_details, 'Details')
        tabs.addTab(self.activity_log, 'Activity log')
        split.addWidget(tabs)
        split.setSizes([520, 210])
        root.addWidget(split, 1)
        root.addLayout(layout_buttons(
            button('Start or resume batch', self.resume_batch, True), button('Pause batch', self.pause_batch),
            button('Watch video', self.review_selected_job), button('Open folder', self.open_queue_folder),
            button('Publish batch', self.open_posting_batch), button('Remove from queue', self.remove_selected, kind='danger'),
        ))
        return widget

    def refresh_queue(self, rows=None, force=False):
        rows = jobs() if rows is None else rows
        mode = self.queue_filter.currentData()
        running = self.running_batch()
        signature = (mode, running, self.producing(), tuple((row['id'], row['status'], row['stage'], row['title'], row['error'])
                                                    for row in rows))
        if signature == self.queue_signature and not force:
            return
        self.queue_signature = signature
        kind, selected = self.queue_selection()
        if self.queue.topLevelItemCount():
            self.queue_expanded = {self.queue.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole)[1]
                                   for i in range(self.queue.topLevelItemCount()) if self.queue.topLevelItem(i).isExpanded()}
        groups = {}
        for row in rows:
            groups.setdefault(row['batch'], []).append(row)
        now = time.time()
        bold = QFont()
        bold.setBold(True)
        # The list is rebuilt on every change (every few seconds while rendering); keep the scroll position and
        # selection signals quiet so it does not jump to the selected row or reset the details pane.
        bar, details_bar = self.queue.verticalScrollBar(), self.queue_details.verticalScrollBar()
        scroll, details_scroll = bar.value(), details_bar.value()
        self.queue.blockSignals(True)
        self.queue.clear()
        shown = 0
        current = None
        for batch, members in groups.items():
            members.reverse()
            statuses = [row['status'] for row in members]
            recent = now - max(row['created'] for row in members) < 3 * 86400
            if mode == 'active' and not (batch == running or any(s in OPEN_STATES for s in statuses)
                                         or recent and any(s in ('review', 'failed') for s in statuses)):
                continue
            if mode == 'attention' and not any(s in ('failed', 'paused', 'queued', 'ready') for s in statuses):
                continue
            counts = {}
            for status in statuses:
                counts[STATUS_NAMES[status]] = counts.get(STATUS_NAMES[status], 0) + 1
            summary = ' · '.join(f'{n} {name.lower()}' for name, n in counts.items())
            writer = members[0]['config'].get('model', '')
            seconds = members[0]['config'].get('seconds', '')
            parent = QTreeWidgetItem([f'Batch {batch}', f'{len(members)} video{"s" if len(members) != 1 else ""}',
                                      f'{summary}   ·   {writer} · {seconds} s', when(members[0]['created'])])
            for column in range(4):
                parent.setFont(column, bold)
            if batch == running:
                parent.setForeground(1, QColor('#8fc7ff'))
                parent.setText(1, f'Running · {len(members)}')
            parent.setData(0, Qt.ItemDataRole.UserRole, ('batch', batch))
            self.queue.addTopLevelItem(parent)
            for i, row in enumerate(members, 1):
                status = row['status']
                if status in ('writing', 'rendering') and batch != running and not (self.outside is not None and not running):
                    status_name = 'Interrupted'
                else:
                    status_name = STATUS_NAMES[status]
                stage = row['stage']
                if stage == 'Manifest validated':
                    stage = 'Story validated. Waiting for a render worker.'
                child = QTreeWidgetItem([row['title'] or f'Draft {i}', status_name, stage, ''])
                child.setForeground(1, QColor(STATUS_COLORS[status]))
                child.setToolTip(2, f'{stage}\n\n{row["error"]}' if row['error'] else stage)
                child.setData(0, Qt.ItemDataRole.UserRole, ('job', row['id']))
                parent.addChild(child)
                if kind == 'job' and row['id'] == selected:
                    current = child
            if kind == 'batch' and batch == selected:
                current = parent
            expand = (batch in self.queue_expanded) if self.queue_expanded is not None else shown < 2
            parent.setExpanded(expand or batch == running)
            shown += 1
        open_jobs = sum(row['status'] in OPEN_STATES and row['batch'] != running for row in rows)
        live = sum(row['status'] in ('writing', 'rendering') and row['batch'] == running for row in rows)
        failed = sum(row['status'] == 'failed' for row in rows)
        pending = len(self.pending_cloud)
        self.queue_summary.setText(f'{shown} batch{"es" if shown != 1 else ""} shown · '
                                   + (f'{live} running · ' if live else '') + f'{open_jobs} waiting · '
                                   + (f'{pending} cloud next · ' if pending else '')
                                   + f'{failed} failed overall')
        if current:
            self.queue.setCurrentItem(current)
        self.queue.blockSignals(False)
        self.show_queue_details()
        self.queue.doItemsLayout()  # the scroll range is stale until the rebuilt tree is laid out
        bar.setValue(scroll)
        details_bar.setValue(details_scroll)

    def queue_selection(self):
        item = self.queue.currentItem()
        data = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        return data if data else (None, None)

    def queue_job(self):
        kind, value = self.queue_selection()
        return value if kind == 'job' else None

    def queue_batch(self):
        kind, value = self.queue_selection()
        if kind == 'batch':
            return value
        return get_job(value)['batch'] if kind == 'job' else None

    def selected_queue_jobs(self):
        ids = []
        for item in self.queue.selectedItems():
            kind, value = item.data(0, Qt.ItemDataRole.UserRole)
            if kind == 'job':
                ids.append(value)
            else:
                ids.extend(row['id'] for row in jobs(value))
        return list(dict.fromkeys(ids))

    def show_queue_details(self):
        kind, value = self.queue_selection()
        if not kind:
            self.queue_details.clear()
            return
        try:
            if kind == 'batch':
                members = jobs(value)
                config = members[0]['config']
                lines = [f'<h3>Batch {escape(value)}</h3>',
                         f'<p>{len(members)} videos · writer <b>{escape(config.get("model", ""))}</b> · '
                         f'{config.get("seconds")} s · {escape(config.get("preset", ""))} quality · created {when(members[0]["created"])}</p>']
                if config.get('idea'):
                    lines.append(f'<p><b>Idea</b><br>{escape(config["idea"])}</p>')
                lines.append('<p style="color:#8d93ab;">Start or resume writes and renders anything not finished yet.</p>')
            else:
                row = get_job(value)
                config = row['config']
                lines = [f'<h3>{escape(row["title"] or "Untitled draft")}</h3>',
                         f'<p><b style="color:{STATUS_COLORS[row["status"]]};">{STATUS_NAMES[row["status"]]}</b> · '
                         f'{escape(row["stage"])}</p>',
                         f'<p>Writer {escape(config.get("model", ""))} · world {escape(config.get("world", ""))} · '
                         f'{config.get("seconds")} s · folder {escape(str(job_folder(value)))}</p>']
                if row['error']:
                    lines.append(f'<p><b>Last problem</b><br>{escape(row["error"])}</p>')
        except (ValueError, IndexError, OSError):
            lines = ['<p>This item is no longer in the queue.</p>']
        self.queue_details.setHtml(''.join(lines))

    def review_selected_job(self):
        id_ = self.queue_job()
        if id_:
            self.library_filter.setCurrentIndex(self.library_filter.findData('all'))
            self.pages.setCurrentIndex(2)
            for i, control in enumerate(self.navigation):
                control.setChecked(i == 2)
            self.refresh_library(id_)

    def pause_batch(self):
        self.queue_armed = False
        self._save_pending_cloud()
        self._update_cloud_queue_ui()
        batch = self.running_batch() or self.queue_batch()
        if batch:
            try:
                pause(batch)
            except (ValueError, OSError) as error:
                return self.error(str(error))
            self.pause_requested = True
            self.note_activity(f'Pause requested for batch {batch}. Stopping now; finished stages are kept.')

    def resume_batch(self):
        if self.producing():
            self.error(f'Batch {self.running_batch() or ""} is already running. Pause it first, or wait for it to '
                       'finish.'.replace('Batch  is', 'A batch is'))
        elif batch := self.queue_batch():
            self.start_render(batch, model_override=self.model.currentData())
        else:
            self.error('Select a batch or video in the list first.')

    def open_queue_folder(self):
        if id_ := self.queue_job():
            folder = job_folder(id_)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder if folder.exists() else HOME / 'jobs')))

    def open_posting_batch(self):
        batch = self.queue_batch()
        self.go(3)
        if batch and (index := self.batches.findData(batch)) >= 0:
            self.batches.setCurrentIndex(index)

    def remove_selected(self):
        ids = self.selected_queue_jobs()
        running = self.running_batch()
        busy = {row['id'] for row in jobs(running)} if running else set()
        ids = [id_ for id_ in ids if id_ not in busy]
        if not ids:
            self.error('Select batches or videos that are not running.')
            return
        if QMessageBox.question(
            self, 'Remove from queue',
            f'Remove {len(ids)} item{"s" if len(ids) != 1 else ""} from the queue and video list? Approved videos are '
            f'kept. Files stay on disk in {HOME / "jobs"}.',
        ) != QMessageBox.StandardButton.Yes:
            return
        self.note_activity(f'Removed {remove_jobs(ids)} items from the queue')
        self.refresh_queue(force=True)
        self.tick()

    def build_review(self):
        widget, root = self.page('Videos', 'Watch each video, read its story and shot list, then approve it or fix a shot.')
        split = QSplitter()
        left = QWidget()
        side = QVBoxLayout(left)
        side.setContentsMargins(0, 0, 6, 0)
        self.library_search = QLineEdit()
        self.library_search.setPlaceholderText('Search titles')
        self.library_search.textChanged.connect(lambda *_: self.refresh_library())
        self.library_filter = combo([('All videos', 'all'), ('To review', 'review'), ('Approved', 'approved'),
                                     ('Rejected', 'rejected'), ('Story plans only', 'ready')])
        self.library_filter.currentIndexChanged.connect(lambda *_: self.refresh_library())
        self.library = QListWidget()
        self.library.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.library.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.library.currentItemChanged.connect(lambda *_: self.show_review())
        self.archive = QCheckBox('Include early tests')
        self.archive.toggled.connect(lambda *_: self.refresh_library())
        self.library_count = label('', 'hint')
        side.addWidget(self.library_search)
        side.addWidget(self.library_filter)
        side.addWidget(self.library, 1)
        side.addWidget(self.library_count)
        side.addWidget(self.archive)
        left.setMinimumWidth(230)
        left.setMaximumWidth(340)
        split.addWidget(left)
        middle = QWidget()
        media_layout = QVBoxLayout(middle)
        media_layout.setContentsMargins(6, 0, 6, 0)
        self.video = VideoPreview()
        self.audio = QAudioOutput(self)
        self.audio.setVolume(.72)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoSink(self.video.sink)
        self.player.errorOccurred.connect(lambda error, message: self.statusBar().showMessage(message))
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.durationChanged.connect(lambda duration: self.seek.setRange(0, duration))
        self.player.positionChanged.connect(self.seek.setValue)
        self.player.positionChanged.connect(self.update_clock)
        self.player.playbackStateChanged.connect(self.update_play_button)
        self.play_button = button('Play', self.toggle_play, True)
        self.play_button.setMinimumWidth(90)
        self.time_label = label('0:00 / 0:00', 'muted')
        media_layout.addWidget(self.video, 1)
        media_layout.addWidget(self.seek)
        media_layout.addLayout(layout_buttons(self.play_button, button('Restart', self.restart_video), self.time_label))
        split.addWidget(middle)
        self.review_tabs = QTabWidget()
        self.story_view = QTextBrowser()
        self.story_view.setOpenLinks(False)
        self.shot_table = QTableWidget(0, 5)
        self.shot_table.setHorizontalHeaderLabels(['#', 'Place', 'Camera', 'Action', 'Narration'])
        self.shot_table.verticalHeader().hide()
        self.shot_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.shot_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.shot_table.setWordWrap(True)
        self.shot_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((34, 120, 70, 90)):
            self.shot_table.setColumnWidth(column, width)
        self.review_details = multiline(read_only=True)
        frames = QScrollArea()
        frames.setWidgetResizable(True)
        self.contact = label()
        self.contact.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        frames.setWidget(self.contact)
        self.review_tabs.addTab(self.story_view, 'Story')
        self.review_tabs.addTab(self.shot_table, 'Shots')
        self.review_tabs.addTab(self.review_details, 'Checks')
        self.review_tabs.addTab(frames, 'Frames')
        split.addWidget(self.review_tabs)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 1)
        split.setSizes([260, 420, 520])
        root.addWidget(split, 1)
        root.addLayout(layout_buttons(
            button('Approve', lambda: self.review_action('approved'), True),
            button('Reject', lambda: self.review_action('rejected')), button('Revise a shot', self.revise_video),
            button('Replace music', self.remix_video), button('Export files', self.export_video),
            button('Open folder', self.open_review_folder),
        ))
        return widget

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def restart_video(self):
        self.player.setPosition(0)
        self.player.play()

    def update_play_button(self, state):
        self.play_button.setText('Pause' if state == QMediaPlayer.PlaybackState.PlayingState else 'Play')

    def update_clock(self, position):
        self.time_label.setText(f'{clock(position)} / {clock(self.player.duration())}')

    def review_id(self):
        item = self.library.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def remix_video(self):
        if id_ := self.review_id():
            choice = QMessageBox(self)
            choice.setWindowTitle('Replace background music')
            choice.setText('Make a new review copy with the current music or audition a different MP3.')
            current = choice.addButton('Use current music', QMessageBox.ButtonRole.AcceptRole)
            pick = choice.addButton('Choose MP3', QMessageBox.ButtonRole.ActionRole)
            choice.addButton(QMessageBox.StandardButton.Cancel)
            choice.exec()
            soundtrack = None
            if choice.clickedButton() is pick:
                path, _ = QFileDialog.getOpenFileName(self, 'Choose music for this review copy',
                                                      str(HOME / 'music'), 'MP3 audio (*.mp3)')
                if not path:
                    return
                soundtrack = Path(path)
            elif choice.clickedButton() is not current:
                return
            self.work('Making a review copy with the selected music', lambda: f'Remixed video · {remix(id_, soundtrack)}')

    def refresh_library(self, requested=None):
        selected = requested or self.review_id()
        wanted = self.library_filter.currentData()
        search = self.library_search.text().strip().casefold()
        self.library.blockSignals(True)
        self.library.clear()
        total = 0
        for row in jobs():
            folder = job_folder(row['id'])
            manifest = folder / 'episode.json'
            if not manifest.is_file() or row['status'] not in (*REVIEWABLE, 'ready'):
                continue
            if wanted != 'all' and row['status'] != wanted and row['id'] != selected:
                continue
            try:
                version = read_json(manifest).get('version')
            except (OSError, ValueError):
                continue
            if version == 1 and not self.archive.isChecked() and selected != row['id']:
                continue
            title = row['title'] or row['id']
            if search and search not in title.casefold() and row['id'] != selected:
                continue
            qa = folder / 'qa.json'
            if qa.is_file() and row['stage'] == 'Replacement soundtrack ready for review':
                name = (read_json(qa).get('soundtrack') or {}).get('source_name')
                if name:
                    title += f' · {Path(name).stem}'
            item = QListWidgetItem(f'●  {title}')
            item.setForeground(QColor(STATUS_COLORS[row['status']]))
            item.setToolTip(f'{STATUS_NAMES[row["status"]]} · {when(row["created"])}\n{row["stage"]}')
            item.setData(Qt.ItemDataRole.UserRole, row['id'])
            self.library.addItem(item)
            total += 1
            if row['id'] == selected:
                self.library.setCurrentItem(item)
        if not self.library.currentItem() and self.library.count():
            self.library.setCurrentRow(0)
        self.library_count.setText(f'{total} item{"s" if total != 1 else ""} · ● green to review · ● purple story only')
        self.library.blockSignals(False)
        self.show_review()

    def show_review(self):
        self.player.stop()
        self.contact.clear()
        self.review_details.clear()
        self.story_view.clear()
        self.shot_table.setRowCount(0)
        self.time_label.setText('0:00 / 0:00')
        id_ = self.review_id()
        if not id_:
            self.player.setSource(QUrl())
            self.video.show_poster(None)
            return
        folder = job_folder(id_)
        row = get_job(id_)
        episode = read_json(folder / 'episode.json')
        issues = folder / 'originality.json'
        qa_path = folder / 'qa.json'
        report = read_json(issues) if issues.is_file() else {}
        content = [f'{STATUS_NAMES[row["status"]]} · {row["stage"]}']
        if episode['version'] == 2:
            world = f'World · {episode["setting"].title()}'
            if arc := row['config'].get('arc'):
                world += f' · {arc.capitalize()}'
            content.append(world)
        prop_names = {item['slot']: item['name'] for item in (episode.get('design') or {}).get('props', [])}
        set_names = {item['slot']: item['name'] for item in episode.get('sets') or []}
        if prop_names:
            content.append('Story-specific props · ' + ', '.join(prop_names.values()))
        if set_names:
            content.append('Story-specific sets · ' + ', '.join(set_names.values()))
        if qa_path.is_file():
            qa = read_json(qa_path)
            content.append(f'QA {"passed" if qa["passed"] else "failed"} · {qa["duration_seconds"]:.1f} s')
            if qa.get('watermark'):
                content.append(f'Watermark · {qa["watermark"]["channel"]}')
            soundtrack = qa.get('soundtrack') or {}
            if soundtrack.get('source_name'):
                content.append(f'Music · {soundtrack["source_name"]}')
            content.extend(qa.get('warnings', []))
        if report:
            if report.get('writer'):
                content.append(f'Local writer · {report["writer"]}')
            if report.get('writer_path'):
                content.append(f'Writing method · {report["writer_path"]}')
            checked = report.get('library_size')
            if checked is not None:
                content.append(f'Compared against {checked} local story plans')
            comparison = report.get('story_comparison') or {}
            if comparison.get('closest_title') and comparison.get('reason'):
                content.append(comparison['reason'])
            if comparison.get('status'):
                content.append(comparison['status'].capitalize())
            for match in report.get('earlier_plot_matches', []):
                content.append(f'Rewrote a draft similar to {match["closest_title"]}. {match["reason"]}')
            ending = report.get('ending_review') or {}
            if ending.get('note'):
                content.append(ending['note'])
            content.extend(ending.get('clarity_issues', []))
            content.extend(ending.get('staging_issues', []))
            if (context := report.get('viewer_context')) is not None and not context.get('checked'):
                content.append('The local first-viewer context check could not finish.')
            content.extend(f'Import check: {note}' for note in report.get('staging_audit', []))
            content.extend(note for note in report.get('stills_check', []) if not note.startswith('Every preview'))
            content.extend(report.get('render_review', []))
            content.extend(report.get('direction_adjustments', []))
            content.extend(report.get('visual_preflight', []))
            for round_, notes in enumerate(report.get('viewer_notes') or [], 1):
                content.append(f'First-viewer read {round_} fixed: ' + '; '.join(str(note) for note in notes))
        self.review_details.setPlainText('\n\n'.join(str(line) for line in content))
        story = [f'<h2 style="margin-bottom:2px;">{escape(episode["title"])}</h2>',
                 f'<p style="color:#b0b6cd;">{escape(episode["logline"])}</p>']
        premise = report.get('premise')
        if isinstance(premise, dict):
            for key, name in (('rule', 'The rule'), ('my_exception', 'The exception'), ('other_person', 'The other person'),
                              ('twist', 'The twist'), ('ending', 'The ending')):
                if premise.get(key):
                    story.append(f'<p><b style="color:#f5be78;">{name}</b><br>{escape(premise[key])}</p>')
        narration = report.get('script') or ' '.join(shot['text'] for shot in episode['shots'] if shot['text'])
        story.append(f'<p><b style="color:#f5be78;">Narration</b> · {len(narration.split())} words</p>')
        story.append(f'<p style="line-height:140%;">{escape(narration)}</p>')
        self.story_view.setHtml(''.join(story))
        shots = episode['shots']
        staging = episode.get('staging')
        explicit_sets = {s['id']: s['place'] for s in staging['sets']} if staging else {}
        self.shot_table.setRowCount(len(shots))
        for i, shot in enumerate(shots):
            stage = shot.get('blocking') or {}
            location = stage.get('location', episode['setting'])
            place = set_names.get(location, location.replace('_', ' '))
            prop = prop_names.get(stage.get('object'), stage.get('object', 'none').replace('_', ' '))
            action = shot['action'].replace('_', ' ') + (f' · {prop}' if prop != 'none' else '')
            camera = shot['camera']
            if staging:
                beat = staging['beats'][i]
                place = explicit_sets[beat['set_id']]
                camera = beat['camera']['shot_type']
                action = '; '.join(a['description'] for a in beat['actions']) or 'Authored still'
            for column, value in enumerate((str(i + 1), place, camera, action, shot['text'] or 'Silent beat')):
                self.shot_table.setItem(i, column, QTableWidgetItem(value))
        self.shot_table.resizeRowsToContents()
        clip = folder / 'episode.mp4'
        self.player.setSource(QUrl.fromLocalFile(str(clip)) if clip.is_file() and row['status'] in REVIEWABLE else QUrl())
        self.video.show_poster(folder / 'shot-01/frame-0030.jpg')
        sheet = folder / 'contact.jpg'
        if sheet.is_file():
            self.contact.setPixmap(QPixmap(str(sheet)).scaledToWidth(min(900, max(360, self.review_tabs.width() - 40)),
                                                                     Qt.TransformationMode.SmoothTransformation))
        else:
            self.contact.setText('Frames appear here after the video renders.')

    def review_action(self, decision):
        if id_ := self.review_id():
            try:
                review(id_, decision)
                self.refresh_library(id_)
                self.tick()
            except (OSError, ValueError, RuntimeError) as error:
                self.error(error)

    def export_video(self):
        id_ = self.review_id()
        if id_:
            if folder := QFileDialog.getExistingDirectory(self, 'Export MP4 and captions', str(HOME)):
                self.work('Exporting files', lambda: export(id_, Path(folder)))

    def open_review_folder(self):
        if id_ := self.review_id():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(job_folder(id_))))

    def revise_video(self):
        id_ = self.review_id()
        if not id_:
            return
        episode = read_json(job_folder(id_) / 'episode.json')
        start = max(1, self.shot_table.currentRow() + 1)
        shot, okay = QInputDialog.getInt(self, 'Revise a shot', 'Shot number', start, 1, len(episode['shots']))
        if not okay:
            return
        method, okay = QInputDialog.getItem(self, 'Revise a shot', 'Change',
                                            ['Render again', 'Correct caption', 'Load revised shot JSON'], editable=False)
        if not okay:
            return
        source = caption = None
        if method == 'Load revised shot JSON':
            path, _ = QFileDialog.getOpenFileName(self, 'Revised shot', str(HOME), 'JSON files (*.json)')
            if not path:
                return
            source = Path(path)
        elif method == 'Correct caption':
            caption, okay = QInputDialog.getText(self, 'Correct caption', 'Keep the same word count',
                                                 text=episode['shots'][shot - 1]['text'])
            if not okay:
                return
        self.player.setSource(QUrl())
        try:
            batch = revise(id_, shot, shot_file=source, caption=caption)
            self.start_render(batch)
        except (OSError, ValueError, RuntimeError) as error:
            self.error(error)

    def build_publish(self):
        widget, root = self.page('Publish a batch', 'Review the generated post copy and choose which accounts receive the videos.')
        self.batches = combo([])
        self.batches.currentIndexChanged.connect(lambda *_: self.load_release())
        root.addWidget(self.batches)
        self.release = QTableWidget(0, 5)
        self.release.setHorizontalHeaderLabels(['Select video', 'YouTube title', 'YouTube description',
                                                'Instagram caption', 'TikTok caption'])
        self.release.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.release.setWordWrap(True)
        root.addWidget(self.release, 1)
        root.addLayout(layout_buttons(button('Watch highlighted video', self.watch_release),
                                      button('Select all', lambda: self.select_release(True)),
                                      button('Clear selection', lambda: self.select_release(False)),
                                      button('Edit selected copy', self.edit_release)))
        self.deliver_to = {name: QCheckBox(PLATFORM_NAMES[name]) for name in ('youtube', 'instagram', 'tiktok')}
        for destination in self.deliver_to.values():
            destination.toggled.connect(self.update_upload_label)
        self.visibility = combo([(name.title(), name) for name in ('private', 'unlisted', 'public')])
        self.tiktok_privacy = combo([('Private (Only me)', 'SELF_ONLY'), ('Friends', 'MUTUAL_FOLLOW_FRIENDS'),
                                     ('Followers', 'FOLLOWER_OF_CREATOR'), ('Public (Everyone)', 'PUBLIC_TO_EVERYONE')])
        self.audience = combo([('Choose an audience', None), ('General audience', False), ('Made for kids', True)])
        saved_audience = self.settings.value('youtubeAudience', '')
        if saved_audience in ('general', 'kids'):
            self.audience.setCurrentIndex(self.audience.findData(saved_audience == 'kids'))
        self.youtube_cover = QCheckBox('Use the opening shot as the YouTube cover')
        self.schedule_youtube = QCheckBox('Schedule YouTube releases')
        self.youtube_start = QDateTimeEdit(QDateTime.currentDateTime().addDays(1))
        self.youtube_start.setCalendarPopup(True)
        self.youtube_start.setDisplayFormat('MMM d, yyyy  h:mm AP')
        self.youtube_spacing = QSpinBox()
        self.youtube_spacing.setRange(1, 720)
        self.youtube_spacing.setValue(24)
        self.youtube_spacing.setSuffix(' hours apart')
        self.youtube_start.setEnabled(False)
        self.youtube_spacing.setEnabled(False)
        self.schedule_youtube.toggled.connect(self.set_youtube_schedule)
        self.synthetic = QCheckBox('Disclose realistic altered or synthetic content on YouTube')
        self.rights = QCheckBox('I have permission to publish the soundtrack in the selected videos')
        self.rights.clicked.connect(lambda checked: None if checked else self.settings.remove('clearedSoundtrack'))
        root.addLayout(layout_buttons(*self.deliver_to.values()))
        form = QFormLayout()
        form.addRow('YouTube visibility', self.visibility)
        form.addRow('YouTube audience', self.audience)
        form.addRow('TikTok privacy', self.tiktok_privacy)
        root.addLayout(form)
        extras = QWidget()
        extras_layout = QFormLayout(extras)
        extras_layout.setContentsMargins(3, 3, 3, 3)
        extras_layout.addRow(self.schedule_youtube, layout_buttons(self.youtube_start, self.youtube_spacing))
        extras_layout.addRow(layout_buttons(self.youtube_cover, self.synthetic,
                                            button('Add watermark to older drafts', self.watermark_batch)))
        extras.hide()
        root.addLayout(layout_buttons(button('Optional upload settings', lambda: extras.setVisible(extras.isHidden()))))
        root.addWidget(extras)
        root.addWidget(self.rights)
        root.addWidget(label('Approve only after reviewing the selected videos and captions. '
                             'Instagram posts immediately. YouTube uses the visibility shown.', 'muted'))
        self.upload_button = button('Approve and upload batch', self.publish_release, True)
        root.addLayout(layout_buttons(button('Save local preview', self.preview_release), self.upload_button))
        self.update_upload_label()
        return widget

    def update_upload_label(self):
        selected = [PLATFORM_NAMES[name] for name, control in self.deliver_to.items() if control.isChecked()]
        self.upload_button.setText('Approve and upload to ' + ' and '.join(selected) if selected else 'Choose an upload destination')

    def set_youtube_schedule(self, checked):
        self.youtube_start.setEnabled(checked)
        self.youtube_spacing.setEnabled(checked)
        self.visibility.setEnabled(not checked)
        if checked:
            self.visibility.setCurrentIndex(self.visibility.findData('private'))

    def refresh_batches(self):
        chosen = self.batches.currentData()
        self.batches.blockSignals(True)
        self.batches.clear()
        batches = {}
        for row in jobs():
            if row['status'] in ('review', 'approved'):
                batches[row['batch']] = batches.get(row['batch'], 0) + 1
        for id_, count in batches.items():
            self.batches.addItem(f'{count} finished · {id_}', id_)
        index = self.batches.findData(chosen)
        self.batches.setCurrentIndex(index if index >= 0 else 0)
        self.batches.blockSignals(False)
        self.refresh_connections()
        self.load_release()

    def load_release(self):
        batch = self.batches.currentData()
        self.remember_release()
        try:
            items = batch_items(batch) if batch else []
        except (OSError, ValueError) as error:
            self.error(error)
            return
        self.release.setRowCount(len(items))
        self.loaded_release_batch = batch
        cached = self.release_cache.get(batch, {})
        accounts = connected_accounts()
        for i, item in enumerate(items):
            states = []
            for platform, identity in accounts.items():
                receipt = item['folder'] / f'release-{platform}.json'
                if receipt.is_file() and (state := read_json(receipt).get(identity['id'])):
                    states.append(f'{platform.title()}: {state["stage"]}')
            resolution = 'Full HD' if item['qa']['width'] == 1080 else 'Preview render'
            name = ' · '.join([item['title'], resolution, *states])
            select = QTableWidgetItem(name)
            select.setFlags((select.flags() | Qt.ItemFlag.ItemIsUserCheckable) & ~Qt.ItemFlag.ItemIsEditable)
            saved = cached.get(item['id'])
            select.setCheckState(saved[0] if saved else Qt.CheckState.Unchecked)
            select.setData(Qt.ItemDataRole.UserRole, item['id'])
            self.release.setItem(i, 0, select)
            for column, key in enumerate(('title', 'youtube_description', 'instagram_caption', 'tiktok_caption'), 1):
                self.release.setItem(i, column, QTableWidgetItem(saved[column] if saved else item[key]))
        for i in range(self.release.rowCount()):
            self.release.setRowHeight(i, 70)
        track = SOUNDTRACK.with_suffix('.json')
        current = read_json(track).get('sha256') if track.is_file() else None
        self.rights.setChecked(bool(current and current == self.settings.value('clearedSoundtrack', '')))

    def remember_release(self):
        if self.loaded_release_batch is None:
            return
        table = self.release
        self.release_cache[self.loaded_release_batch] = {
            table.item(row, 0).data(Qt.ItemDataRole.UserRole): (
                table.item(row, 0).checkState(), *(table.item(row, col).text() for col in range(1, 5)))
            for row in range(table.rowCount())
        }

    def watch_release(self):
        row = self.release.currentRow()
        if row < 0:
            self.error('Highlight a video in the table first.')
            return
        job = self.release.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.go(2)
        self.refresh_library(job)
        self.player.play()

    def watermark_batch(self):
        batch, selected = self.release_selection()
        if not selected:
            self.error('Select the drafts to watermark.')
            return
        self.player.setSource(QUrl())
        self.work('Watermarking local drafts', lambda: brand_drafts(selected, self.events.text.emit), batch)

    def select_release(self, checked):
        for row in range(self.release.rowCount()):
            self.release.item(row, 0).setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

    def edit_release(self):
        cell = self.release.currentItem()
        if not cell or cell.column() == 0:
            return
        text, okay = QInputDialog.getMultiLineText(self, 'Edit post copy', 'Text sent to the platform', cell.text())
        if okay:
            cell.setText(text)

    def release_selection(self):
        selected = {}
        keys = ('title', 'youtube_description', 'instagram_caption', 'tiktok_caption')
        for row in range(self.release.rowCount()):
            cell = self.release.item(row, 0)
            if cell.checkState() == Qt.CheckState.Checked:
                selected[cell.data(Qt.ItemDataRole.UserRole)] = {
                    key: self.release.item(row, col).text() for col, key in enumerate(keys, 1)
                }
        return self.batches.currentData(), selected

    def preview_release(self):
        batch, selected = self.release_selection()
        if not batch or not selected:
            self.error('Select the videos to prepare.')
            return
        try:
            self.statusBar().showMessage(f'Saved {prepare_batch(batch, selected, selected)}')
        except (OSError, ValueError) as error:
            self.error(error)

    def publish_release(self):
        batch, selected = self.release_selection()
        platforms = tuple(name for name, control in self.deliver_to.items() if control.isChecked())
        if not batch or not selected or not platforms:
            self.error('Select videos and at least one account.')
            return
        if 'youtube' in platforms and self.audience.currentData() is None:
            self.error('Choose the YouTube audience.')
            return
        start = None
        if 'youtube' in platforms and self.schedule_youtube.isChecked():
            start = self.youtube_start.dateTime().toSecsSinceEpoch()
            if start <= QDateTime.currentSecsSinceEpoch() + 300:
                self.error('Choose a YouTube release time at least five minutes from now.')
                return
        options = ReleaseOptions(
            made_for_kids=self.audience.currentData(), youtube_visibility=self.visibility.currentData(),
            realistic_ai=self.synthetic.isChecked(), soundtrack_cleared=self.rights.isChecked(),
            youtube_start=start, youtube_spacing_hours=self.youtube_spacing.value(),
            youtube_cover=self.youtube_cover.isChecked(),
            tiktok_privacy=self.tiktok_privacy.currentData(),
        )
        try:
            items = selected_items(batch, selected)
            brand = channel_brand()
            for item in items:
                if (item['qa']['width'], item['qa']['height']) != (1080, 1920):
                    raise ValueError(f'{item["title"]} needs a full-resolution release render.')
                if item['qa'].get('soundtrack') and not options.soundtrack_cleared:
                    raise ValueError(f'Confirm publishing rights for the soundtrack in {item["title"]}.')
                if brand and (item['qa'].get('watermark') or {}).get('sha256') != brand['sha256']:
                    raise ValueError(f'Add the watermark to {item["title"]} using Optional upload settings.')
        except (OSError, ValueError) as error:
            self.error(error)
            return
        rights_file = SOUNDTRACK.with_suffix('.json')
        if self.rights.isChecked() and rights_file.is_file():
            self.settings.setValue('clearedSoundtrack', read_json(rights_file)['sha256'])
        else:
            self.settings.remove('clearedSoundtrack')
        if 'youtube' in platforms:
            self.settings.setValue('youtubeAudience', 'kids' if options.made_for_kids else 'general')

        def run():
            for id_ in selected:
                review(id_, 'approved')
            results = []
            failed = False
            for name in platforms:
                display = PLATFORM_NAMES[name]
                settings = options if name == 'youtube' else replace(options, youtube_start=None)
                try:
                    count = upload_batch(batch, selected, (name,), settings, selected, notify=self.events.text.emit)
                except (OSError, ValueError, RuntimeError) as error:
                    failed = True
                    results.append(f'{display} · {error}')
                else:
                    results.append(f'{display} · {count} of {len(selected)} deliveries confirmed')
            message = '\n'.join(results)
            if failed:
                raise RuntimeError(message)
            return message

        self.work('Sending approved videos', run, batch)

    def build_settings(self):
        widget, root = self.page('Setup', 'Check this PC, choose the local AI models, and connect the accounts that '
                                          'receive finished videos.')
        system_card, system = card('System check')
        self.health_grid = QGridLayout()
        self.health_grid.setHorizontalSpacing(14)
        self.health_grid.setVerticalSpacing(6)
        system.addLayout(self.health_grid)
        system.addLayout(layout_buttons(button('Check again', self.check_health),
                                        button('Open ShortForge data', lambda: QDesktopServices.openUrl(
                                            QUrl.fromLocalFile(str(HOME))))))
        root.addWidget(system_card)

        render_card, render_box = card('Cloud render backend')
        render_box.addWidget(label('Strict Blender reuses the original detailed models, with explicit staging. '
                                   'Legacy drafts and local writer remain unchanged. Roblox Studio is a separate preview experiment.', 'muted'))
        self.render_choice = combo([('Blender · legacy cloud', 'legacy'), ('Blender · strict manifest v2', '2')])
        self.render_choice.setCurrentIndex(max(0, self.render_choice.findData(os.getenv('SHORTFORGE_CLOUD_SCHEMA', 'legacy'))))
        self.render_choice.currentIndexChanged.connect(self.save_render_choice)
        render_box.addWidget(self.render_choice)
        root.addWidget(render_card)

        models_card, models = card('Local AI models')
        models.addWidget(label('The story writer turns an idea into a full narrated story and shot plan. Bigger models '
                               'write better stories but take longer. Gemma 26B also designs props and checks frames.',
                               'muted'))
        self.model_table = QTableWidget(0, 3)
        self.model_table.setHorizontalHeaderLabels(['Model', 'Size', 'Used for'])
        self.model_table.verticalHeader().hide()
        self.model_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.model_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.model_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.model_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.model_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.model_table.setColumnWidth(1, 90)
        self.model_table.setMinimumHeight(215)
        self.model_table.cellDoubleClicked.connect(lambda *_: self.use_selected_model())
        models.addWidget(self.model_table)
        models.addLayout(layout_buttons(button('Use as story writer', self.use_selected_model, True),
                                        button('Remove model', self.remove_selected_model, kind='danger')))
        engine = QFormLayout()
        self.engine = combo([(text, key) for key, text in WRITER_ENGINES.items()])
        self.engine.setCurrentIndex(max(0, self.engine.findData(self.settings.value('writerEngine', 'story'))))
        self.engine.currentIndexChanged.connect(self.set_writer_engine)
        engine.addRow('Writing method', self.engine)
        models.addLayout(engine)
        models.addWidget(label('Download another model', 'muted'))
        self.download_model = combo([])
        self.download_status = label('', 'hint')
        download_row = QHBoxLayout()
        download_row.addWidget(self.download_model, 1)
        download_row.addWidget(button('Download', self.download))
        download_row.addWidget(button('Pause download', self.cancel_download.set))
        models.addLayout(download_row)
        models.addWidget(self.download_status)
        root.addWidget(models_card)

        music_card, music = card('Background music')
        self.soundtrack_status = label('', 'muted')
        self.refresh_soundtrack()
        music.addWidget(self.soundtrack_status)
        music.addLayout(layout_buttons(button('Select background MP3', self.pick_soundtrack)))
        root.addWidget(music_card)

        voice_card, voice_box = card('Narrator voice')
        voice_box.addWidget(label('Uses the free ElevenLabs-Adam-style neural storyteller by default, with automatic '
                                  'offline fallback so batches never fail.', 'muted'))
        voice_cfg = load_voice_settings(HOME)
        voice_form = QFormLayout()
        self.voice_preset = combo([(spec['label'], key) for key, spec in VOICE_PRESETS.items()])
        self.voice_preset.setCurrentIndex(max(0, self.voice_preset.findData(voice_cfg['preset'])))
        self.voice_preset.currentIndexChanged.connect(self.save_voice_choice)
        voice_form.addRow('Voice style', self.voice_preset)
        self.voice_preview_btn = button('Preview voice', self.preview_narrator_voice)
        self.voice_status = label('', 'hint')
        voice_box.addLayout(voice_form)
        self.elevenlabs_box = QWidget()
        el_form = QFormLayout(self.elevenlabs_box)
        el_form.setContentsMargins(0, 4, 0, 0)
        self.elevenlabs_key = QLineEdit()
        self.elevenlabs_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.elevenlabs_key.setPlaceholderText('Optional ElevenLabs xi-api-key (stored locally in Windows vault)')
        self.elevenlabs_voice_id = QLineEdit(voice_cfg.get('elevenlabs_voice_id') or ELEVENLABS_ADAM_ID)
        self.elevenlabs_voice_id.setPlaceholderText(ELEVENLABS_ADAM_ID)
        el_form.addRow('ElevenLabs API key', self.elevenlabs_key)
        el_form.addRow('Voice ID (Adam default)', self.elevenlabs_voice_id)
        el_form.addRow('', button('Save ElevenLabs key', self.save_elevenlabs_voice))
        voice_box.addWidget(self.elevenlabs_box)
        voice_box.addLayout(layout_buttons(self.voice_preview_btn))
        voice_box.addWidget(self.voice_status)
        self.voice_preview_player = QMediaPlayer(self)
        self.voice_preview_audio = QAudioOutput(self)
        self.voice_preview_audio.setVolume(.85)
        self.voice_preview_player.setAudioOutput(self.voice_preview_audio)
        self._sync_voice_ui()
        root.addWidget(voice_card)

        accounts_card, accounts = card('Publishing accounts')
        self.connection_labels = {}
        self.disconnect_buttons = {}
        for name, display in PLATFORM_NAMES.items():
            row = QHBoxLayout()
            self.connection_labels[name] = label()
            self.connection_labels[name].setMinimumWidth(260)
            row.addWidget(self.connection_labels[name], 1)
            row.addWidget(button(
                'Sign in with Google' if name == 'youtube' else 'Connect with Meta' if name == 'instagram' else 'Sign in with TikTok',
                lambda checked=False, n=name: self.connect_account(n)))
            remove = button('Disconnect', lambda checked=False, n=name: self.disconnect_account(n), kind='danger')
            self.disconnect_buttons[name] = remove
            row.addWidget(remove)
            accounts.addLayout(row)
        accounts.addLayout(layout_buttons(
            button('Check Instagram connection', lambda: self.work(
                'Checking Instagram access', lambda: f'Meta verified publishing access for {check_instagram()}')),
            button('Check TikTok connection', lambda: self.work(
                'Checking TikTok access', lambda: f'TikTok verified publishing access for {check_tiktok()}')),
            button('Change Google client', lambda: self.connect_account('youtube', replace_client=True)),
            button('Change TikTok app', lambda: self.connect_account('tiktok', replace_client=True)),
        ))
        if brand := channel_brand():
            accounts.addWidget(label(f'Channel · {brand["name"]} · {brand["handle"]}', 'muted'))
            accounts.addLayout(layout_buttons(button('Open channel artwork', lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(HOME / 'brand'))))))
        help_box = QWidget()
        help_layout = QVBoxLayout(help_box)
        help_layout.setContentsMargins(0, 0, 0, 0)
        help_layout.addLayout(layout_buttons(
            button('Instagram signup', lambda: open_url('https://www.instagram.com/accounts/emailsignup/')),
            button('Meta Developer signup', lambda: open_url('https://developers.facebook.com/async/registration')),
            button('YouTube channel setup', lambda: open_url('https://www.youtube.com/channel_switcher')),
            button('YouTube API setup', self.open_youtube_api),
        ))
        help_layout.addLayout(layout_buttons(
            button('Account setup and privacy', lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(HELP)))),
            button('YouTube Terms', lambda: open_url(TERMS)), button('Google Privacy Policy', lambda: open_url(PRIVACY)),
            button('Google app access', lambda: open_url('https://myaccount.google.com/connections')),
        ))
        help_box.hide()
        help_toggle = button('Setup help and links', lambda: help_box.setVisible(help_box.isHidden()))
        accounts.addLayout(layout_buttons(help_toggle))
        accounts.addWidget(help_box)
        root.addWidget(accounts_card)
        root.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        return scroll

    def save_render_choice(self):
        selected = self.render_choice.currentData()
        self.settings.setValue('cloudRenderSchema', selected)
        os.environ['SHORTFORGE_CLOUD_SCHEMA'] = selected

    def fill_model_table(self):
        if not hasattr(self, 'model_table'):
            return
        sizes = model_sizes()
        installed = model_inventory()
        writer = self.model.currentData()
        self.model_table.setRowCount(len(installed))
        for row, name in enumerate(installed):
            roles = []
            if name == writer:
                roles.append('★ Story writer')
            if name == ART_MODEL:
                roles.append('Props, art direction and frame checks')
            if name == BACKUP_WRITER:
                roles.append('Backup writer for short videos')
            description = MODEL_CATALOG.get(name, '').split(' · ')
            title = f'{description[0]}  ({name})' if description[0] else name
            for column, value in enumerate((title, gigabytes(sizes.get(name, 0)), ', '.join(roles) or 'Available')):
                cell = QTableWidgetItem(value)
                cell.setData(Qt.ItemDataRole.UserRole, name)
                if name == writer:
                    cell.setForeground(QColor('#ffcf92'))
                self.model_table.setItem(row, column, cell)
        current = self.download_model.currentData()
        self.download_model.clear()
        for tag, text in MODEL_CATALOG.items():
            if tag not in installed:
                self.download_model.addItem(text, tag)
        if not self.download_model.count():
            self.download_model.addItem('Every catalog model is installed', None)
        if (index := self.download_model.findData(current)) >= 0:
            self.download_model.setCurrentIndex(index)

    def selected_model(self):
        cell = self.model_table.item(self.model_table.currentRow(), 0)
        return cell.data(Qt.ItemDataRole.UserRole) if cell else None

    def use_selected_model(self):
        if (name := self.selected_model()) and (index := self.model.findData(name)) >= 0:
            self.model.setCurrentIndex(index)
            self.note_activity(f'Story writer set to {name}')

    def remove_selected_model(self):
        name = self.selected_model()
        if not name:
            self.error('Select a model in the table first.')
            return
        warning = ''
        if name == ART_MODEL:
            warning = ' ShortForge uses this model for props and frame checks, so new stories will fall back to simpler art.'
        elif name == self.model.currentData():
            warning = ' It is the current story writer, so pick another writer afterwards.'
        size = gigabytes(model_sizes().get(name, 0))
        if QMessageBox.question(self, 'Remove model', f'Delete {name} ({size}) from this PC?{warning} '
                                                       'You can download it again later.') != QMessageBox.StandardButton.Yes:
            return
        self.work(f'Removing {name}', lambda: remove_local_model(name))

    def set_writer_engine(self):
        engine = self.engine.currentData()
        self.settings.setValue('writerEngine', engine)
        apply_writer_engine(engine)
        self.note_activity(f'Writing method · {WRITER_ENGINES[engine]}')

    def _sync_voice_ui(self):
        preset = self.voice_preset.currentData()
        self.elevenlabs_box.setVisible(preset == 'elevenlabs')
        spec = VOICE_PRESETS.get(preset, {})
        self.voice_status.setText(f'Active · {spec.get("label", preset)}')

    def save_voice_choice(self):
        preset = self.voice_preset.currentData()
        voice_id = self.elevenlabs_voice_id.text().strip() if hasattr(self, 'elevenlabs_voice_id') else ELEVENLABS_ADAM_ID
        save_voice_settings(HOME, preset, voice_id or ELEVENLABS_ADAM_ID)
        self._sync_voice_ui()
        self.note_activity(f'Narrator voice set to {VOICE_PRESETS[preset]["label"]}')

    def save_elevenlabs_voice(self):
        key = self.elevenlabs_key.text().strip()
        if key:
            store_secret('elevenlabs_api_key', key)
            self.elevenlabs_key.clear()
        self.save_voice_choice()
        self.voice_status.setText('Saved ElevenLabs key to Windows credential vault.')

    def preview_narrator_voice(self):
        preset = self.voice_preset.currentData()
        self.voice_preview_btn.setEnabled(False)
        self.voice_status.setText('Generating voice preview...')
        out_path = HOME / 'voice_preview.wav'

        def gen():
            try:
                synthesize_preview(HOME, out_path, preset=preset)
                err = ''
            except Exception as exc:
                err = str(exc)
            try:
                self.events.preview.emit(str(out_path), err)
            except RuntimeError:
                pass

        threading.Thread(target=gen, daemon=True, name='shortforge-voice-preview').start()

    def _finish_voice_preview(self, path, err):
        self.voice_preview_btn.setEnabled(True)
        if err:
            self.voice_status.setText(f'Preview failed: {err}')
            return
        self.voice_preview_player.setSource(QUrl.fromLocalFile(path))
        self.voice_preview_player.play()
        self.voice_status.setText('Playing narrator preview...')

    def refresh_soundtrack(self):
        settings = SOUNDTRACK.with_suffix('.json')
        source = read_json(settings).get('source_name') if settings.is_file() and SOUNDTRACK.is_file() else None
        self.soundtrack_status.setText(f'Current track · {source}' if source else
                                       'Local background MP3 ready' if SOUNDTRACK.is_file() else
                                       'No music yet. Select the MP3 used under every video.')

    def pick_soundtrack(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Background music', str(HOME), 'MP3 audio (*.mp3)')
        if not path:
            return

        def store():
            with worker_lock():
                configure_soundtrack(Path(path))
            return 'Background music saved'

        self.work('Verifying background music', store)

    def refresh_connections(self):
        accounts = connected_accounts()
        for name, text in self.connection_labels.items():
            identity = accounts.get(name)
            display = identity['name'] if identity else 'Not connected'
            platform = PLATFORM_NAMES[name]
            text.setText(f'{"●" if identity else "○"}  {platform} · {display}')
            destination = self.deliver_to[name]
            destination.setEnabled(bool(identity))
            destination.setText(f'{platform} · {display}')
            self.disconnect_buttons[name].setEnabled(bool(identity))
            id_ = identity['id'] if identity else None
            if destination.property('accountId') != id_:
                destination.setProperty('accountId', id_)
                destination.setChecked(bool(identity))

    def download(self):
        tag = self.download_model.currentData()
        if not tag:
            return
        self.download_status.setText(f'Starting {tag}')
        self.work(f'Downloading {tag}', lambda: (pull_local_model(tag, self.events.text.emit, self.cancel_download),
                                                 f'{tag} installed')[-1])

    def open_youtube_api(self):
        try:
            project = youtube_project(json.loads(load_secret(YOUTUBE_CLIENT) or '{}'))
        except (OSError, RuntimeError, ValueError, ImportError):
            project = None
        page = 'https://console.cloud.google.com/apis/library/youtube.googleapis.com'
        open_url(f'{page}?project={project}' if project else page)

    def connect_account(self, platform, replace_client=False):
        if platform == 'youtube':
            if QMessageBox.question(
                self, 'YouTube authorization',
                'ShortForge uses YouTube API Services. By connecting, you agree to the YouTube Terms of Service '
                'and the ShortForge publishing privacy notice available in Models & accounts. Google signs you in '
                'on its own screen. Continue?',
            ) != QMessageBox.StandardButton.Yes:
                return
            path = None
            try:
                configuration = load_secret(YOUTUBE_CLIENT)
            except (OSError, RuntimeError, ImportError) as error:
                self.error(error)
                return
            if not configuration and not replace_client:
                choice = QMessageBox(self)
                choice.setWindowTitle('Set up Google sign-in')
                choice.setText('The first connection needs a Desktop OAuth client from your Google Cloud project.')
                console = choice.addButton('Open Google Cloud', QMessageBox.ButtonRole.ActionRole)
                pick = choice.addButton('Import downloaded JSON', QMessageBox.ButtonRole.AcceptRole)
                choice.addButton(QMessageBox.StandardButton.Cancel)
                choice.exec()
                if choice.clickedButton() is console:
                    open_url('https://console.cloud.google.com/auth/clients')
                    return
                if choice.clickedButton() is not pick:
                    return
            if not configuration or replace_client:
                path, _ = QFileDialog.getOpenFileName(self, 'Google Desktop OAuth client', str(Path.home() / 'Downloads'),
                                                      'JSON files (*.json)')
                if not path:
                    return
            self.work('Waiting for Google authorization',
                      lambda: f'Connected {connect("youtube", credentials_file=path)["name"]}')
        elif platform == 'tiktok':
            if not tiktok_app() or replace_client:
                if QMessageBox.question(
                    self, 'TikTok connection',
                    'ShortForge uses TikTok Login Kit (Desktop) and the Content Posting API. Register a Desktop app '
                    'at developers.tiktok.com with scopes user.info.basic and video.publish, and redirect URI '
                    'http://127.0.0.1:*/callback/. Continue to enter your Client Key?',
                ) != QMessageBox.StandardButton.Yes:
                    return
                key, okay = QInputDialog.getText(self, 'TikTok app', 'TikTok Client Key')
                if not okay or not key.strip():
                    return
                secret, okay = QInputDialog.getText(self, 'TikTok app', 'TikTok Client Secret (leave blank for PKCE public client)',
                                                    QLineEdit.EchoMode.Password)
                if not okay:
                    return
                try:
                    save_tiktok_app(key, secret)
                except ValueError as error:
                    QMessageBox.warning(self, 'TikTok app', str(error))
                    return
            self.work('Waiting for TikTok authorization',
                      lambda: f'Connected {connect("tiktok")["name"]}')
        else:
            choice = QMessageBox(self)
            choice.setWindowTitle('Connect Instagram through Meta')
            choice.setText('Authorize your Meta app in Graph API Explorer: select your app, choose User Token, add '
                           'instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement and '
                           'business_management, then Generate Access Token. ShortForge asks once for your App ID '
                           'and App Secret (App settings, Basic) so the connection does not expire.')
            browser = choice.addButton('Open Meta sign-in', QMessageBox.ButtonRole.ActionRole)
            paste = choice.addButton('Paste authorization', QMessageBox.ButtonRole.AcceptRole)
            choice.addButton(QMessageBox.StandardButton.Cancel)
            choice.exec()
            if choice.clickedButton() is browser:
                open_url('https://developers.facebook.com/tools/explorer/')
                return
            if choice.clickedButton() is not paste:
                return
            if not meta_app():
                app_id, okay = QInputDialog.getText(self, 'Instagram connection', 'Meta App ID')
                if not okay:
                    return
                secret, okay = QInputDialog.getText(self, 'Instagram connection', 'Meta App Secret',
                                                    QLineEdit.EchoMode.Password)
                if not okay:
                    return
                try:
                    save_meta_app(app_id, secret)
                except (ValueError, RuntimeError) as error:
                    QMessageBox.warning(self, 'Instagram connection', str(error))
                    return
            token, okay = QInputDialog.getText(self, 'Instagram connection', 'Meta User Token',
                                               QLineEdit.EchoMode.Password)
            if okay:
                def discover():
                    self.events.instagram.emit(instagram_profiles(token))
                    return 'Choose the Instagram profile to connect'

                self.work('Finding eligible Instagram profiles', discover)

    def pick_instagram(self, profiles):
        labels = [f'{profile["name"]} · {profile["id"]}' for profile in profiles]
        choice, okay = QInputDialog.getItem(self, 'Choose Instagram profile', 'Publish Reels to', labels, editable=False)
        if okay:
            selected = profiles[labels.index(choice)]

            def link():
                account = connect('instagram', profile_id=selected['id'], page_token=selected['page_token'])
                return f'Connected {account["name"]}'

            QTimer.singleShot(180, lambda: self.work('Connecting Instagram', link))

    def disconnect_account(self, platform):
        self.work(f'Disconnecting {platform.title()}', lambda: disconnect(platform))


def open_url(url):
    QDesktopServices.openUrl(QUrl(url))


def launch():
    HOME.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setApplicationName('ShortForge Studio')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    window.showNormal()  # a launcher's minimized start state must not hide the studio
    window.raise_()
    window.activateWindow()
    return app.exec()

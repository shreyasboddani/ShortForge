"""Approval-gated local publishing using the official platform APIs."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from getpass import getpass
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlparse
from uuid import uuid4
import webbrowser

from media import HOME, Limits, channel_brand, command, read_json, save_json, tool
from sound import FPS
from story import Episode
from studio import get_job, job_folder, jobs, worker_lock


PLATFORMS = ('youtube', 'instagram', 'tiktok')
YOUTUBE = 'https://youtube.googleapis.com/youtube/v3'
YT_UPLOAD = 'https://youtube.googleapis.com/upload/youtube/v3'
META_VERSION = 'v27.0'
META = f'https://graph.facebook.com/{META_VERSION}'
TIKTOK_AUTH = 'https://www.tiktok.com/v2/auth/authorize/'
TIKTOK = 'https://open.tiktokapis.com/v2'
CAPTION_TRACK = 'English (ShortForge)'
CREDENTIAL_STORE = 'ShortForge Studio publishing'
YOUTUBE_CLIENT = 'youtube-desktop-client'
META_APP = 'meta-app'  # the user's own Meta app ID and secret, kept in the OS credential store
TIKTOK_APP = 'tiktok-desktop-client'  # the user's own TikTok Developer app key/secret
YOUTUBE_SCOPE = 'https://www.googleapis.com/auth/youtube.force-ssl'
TIKTOK_SCOPES = 'user.info.basic,video.publish'
TIKTOK_PRIVACY = ('SELF_ONLY', 'MUTUAL_FOLLOW_FRIENDS', 'FOLLOWER_OF_CREATOR', 'PUBLIC_TO_EVERYONE')
TIKTOK_CHUNK = 10 * 1024 * 1024
TIKTOK_MAX_SINGLE = 64 * 1024 * 1024


@dataclass(frozen=True)
class ReleaseOptions:
    made_for_kids: bool | None = None
    youtube_visibility: str = 'private'
    realistic_ai: bool = False
    soundtrack_cleared: bool = False
    youtube_start: int | None = None
    youtube_spacing_hours: int = 24
    youtube_cover: bool = False
    tiktok_privacy: str = 'SELF_ONLY'


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def approval_snapshot(folder):
    return {name: digest(folder / name) for name in ('episode.mp4', 'captions.srt')}


def post_copy(episode):
    title = episode.title.replace('<', '').replace('>', '')
    hook = next((shot.text for shot in episode.shots if shot.text), episode.logline).replace('<', '').replace('>', '')
    summary = episode.logline.replace('<', '').replace('>', '')
    hashtags = ['PlotMisprint', 'AnimatedShort', 'ShortFilm' if episode.mode != 'comedy' else 'AnimatedComedy']
    topic = {'alpine': 'MountainStories', 'coast': 'CoastalStories', 'garden': 'GardenStories',
             'metro': 'UrbanStories', 'orbital': 'SpaceStories'}.get(episode.setting)
    if topic:
        hashtags.append(topic)
    return {
        'title': title,
        'youtube_description': f'{summary}\n\nAn AI-assisted animated story by Plot Misprint.\n\n'
                               + ' '.join(f'#{tag}' for tag in [*hashtags, 'Shorts']),
        'youtube_tags': ['Plot Misprint', 'animated short', 'fictional story', '3D animation'],
        'instagram_caption': f'{hook}\n\n{title} · A Plot Misprint short.\nAI-assisted animation.\n\n'
                             + ' '.join(f'#{tag}' for tag in hashtags),
        'tiktok_caption': f'{hook}\n\n{title} · A Plot Misprint short.\nAI-assisted animation.\n\n'
                          + ' '.join(f'#{tag}' for tag in hashtags),
    }


def add_soundtrack_credit(item, soundtrack):
    credit = (soundtrack or {}).get('attribution')
    if credit:
        for field in ('youtube_description', 'instagram_caption', 'tiktok_caption'):
            if field in item and credit not in item[field]:
                item[field] += f'\n\n{credit}'


def release_item(job_id, options=None):
    row = get_job(job_id)
    folder = job_folder(job_id)
    episode = Episode.model_validate(read_json(folder / 'episode.json'))
    qa = read_json(folder / 'qa.json')
    media, captions = folder / 'episode.mp4', folder / 'captions.srt'
    if row['status'] not in ('review', 'approved') or not qa.get('passed') or not media.is_file() or not captions.is_file():
        raise ValueError(f'{episode.title} must finish rendering and pass QA first')
    release = row | post_copy(episode) | {'folder': folder, 'qa': qa, 'media': media, 'captions': captions}
    add_soundtrack_credit(release, qa.get('soundtrack'))
    keyframes = sorted((folder / 'shot-01').glob('frame-*.jpg'))
    release['cover'] = keyframes[len(keyframes) // 2] if keyframes else None
    if options is not None:
        stamp = folder / 'approval.json'
        if row['status'] != 'approved' or not stamp.is_file() or read_json(stamp) != approval_snapshot(folder):
            raise ValueError(f'Approve the current edit of {episode.title} in Review Studio first')
        if (qa.get('width'), qa.get('height')) != (1080, 1920):
            raise ValueError(f'{episode.title} needs a full-resolution release render')
        music = HOME / 'music/background.json'
        if music.is_file() and (qa.get('soundtrack') or {}).get('sha256') != read_json(music)['sha256']:
            raise ValueError(f'Render {episode.title} with the configured background MP3 before uploading.')
        brand = channel_brand()
        if brand and (qa.get('watermark') or {}).get('sha256') != brand['sha256']:
            raise ValueError(f'Add the configured Plot Misprint watermark to {episode.title} before uploading.')
        if qa.get('soundtrack') and not options.soundtrack_cleared:
            raise ValueError(f'Confirm publishing rights for the soundtrack in {episode.title}')
    return release


def batch_items(batch):
    return [release_item(row['id']) for row in jobs(batch) if row['status'] in ('review', 'approved')]


def prepare_batch(batch, selection, overrides=None):
    items = selected_items(batch, selection)
    root = HOME / 'exports' / f'batch-{batch}'
    root.mkdir(parents=True, exist_ok=True)
    payload = []
    for item in items:
        data = {field: item[field] for field in (
            'id', 'title', 'youtube_description', 'youtube_tags', 'instagram_caption', 'tiktok_caption')}
        if overrides and item['id'] in overrides:
            edits = overrides[item['id']]
            data.update({key: edits[key] for key in (
                'title', 'youtube_description', 'instagram_caption', 'tiktok_caption') if key in edits})
        data.update(video=str(item['media']), captions=str(item['captions']), editorial_status=item['status'],
                    soundtrack=item['qa'].get('soundtrack'), cover=str(item['cover']) if item['cover'] else None)
        add_soundtrack_credit(data, data['soundtrack'])
        payload.append(data)
    path = root / 'publishing-preview.json'
    save_json(path, payload)
    return path


def selected_items(batch, selection, options=None):
    allowed = {row['id'] for row in jobs(batch)}
    ids = list(dict.fromkeys(selection))
    if not ids or not set(ids) <= allowed:
        raise ValueError('Select finished videos from this batch')
    return [release_item(id_, options) for id_ in ids]


def credential_backend():
    try:
        if os.name == 'nt':
            from keyring.backends.Windows import WinVaultKeyring

            return WinVaultKeyring()
        from keyring.backends.macOS import Keyring

        return Keyring()
    except ImportError as error:
        raise RuntimeError('Install the optional publishing dependencies to connect an account') from error


def load_secret(name):
    return credential_backend().get_password(CREDENTIAL_STORE, name)


def youtube_project(settings):
    project = settings.get('project_id')
    return project if isinstance(project, str) and re.fullmatch('[a-z0-9-]{1,64}', project) else None


def store_secret(name, value):
    credential_backend().set_password(CREDENTIAL_STORE, name, value)


def account_file(platform):
    if platform not in PLATFORMS:
        raise ValueError('Unknown publishing platform')
    return HOME / 'publishing' / f'{platform}.json'


def connected_accounts():
    return {platform: read_json(account_file(platform)) for platform in PLATFORMS if account_file(platform).is_file()}


class YouTubeError(RuntimeError):
    """A rejected YouTube request with platform-supplied reason codes only."""

    def __init__(self, reply):
        try:
            error = reply.json().get('error', {})
            reasons = [item.get('reason', '') for field in ('errors', 'details')
                       for item in error.get(field, []) if isinstance(item, dict)]
        except (AttributeError, TypeError, ValueError):
            reasons = []
        self.status = reply.status_code
        self.reasons = {reason for reason in reasons if isinstance(reason, str) and
                        re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', reason)}
        code = f' ({", ".join(sorted(self.reasons))})' if self.reasons else ''
        super().__init__(f'YouTube returned HTTP {self.status}{code}. Check the platform permissions or upload limits.')


def request(session, method, url, token, *, statuses=(200,), platform, **kwargs):
    import requests

    headers = {'Authorization': f'Bearer {token}'} | kwargs.pop('headers', {})
    try:
        reply = session.request(method, url, headers=headers, timeout=(8, 35), allow_redirects=False, **kwargs)
    except requests.RequestException as error:
        raise RuntimeError(f'{platform} connection interrupted. Resume the same batch to continue.') from error
    if reply.status_code not in statuses:
        if platform == 'YouTube':
            raise YouTubeError(reply)
        try:
            payload = reply.json()
            error = payload.get('error', {})
            debug = payload.get('debug_info', {})
            if debug.get('message'):
                try:
                    nested = json.loads(debug['message']).get('error', {})
                    if isinstance(nested, dict):
                        error = error | nested
                except (AttributeError, TypeError, ValueError):
                    pass
            codes = [str(value) for value in (error.get('code'), error.get('error_subcode')) if type(value) is int]
            kind = debug.get('type', '')
            if isinstance(kind, str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', kind):
                codes.append(kind)
        except (AttributeError, TypeError, ValueError):
            codes = []
        if reply.status_code == 401 or codes[:1] == ['190']:
            raise RuntimeError('Instagram authorization expired or was revoked. Reconnect @plotmisprint in Setup.')
        if 'ProcessingFailedError' in codes:
            note = str(error.get('message', '')).lower()
            hint = next((detail for key,detail in (
                ('unauthorized', 'Meta rejected the credential for file transfer.'),
                ('format', 'Meta rejected the video format.'), ('timeout', 'Meta timed out processing the transfer.'),
                ('size', 'Meta rejected the file size.'), ('offset', 'Meta rejected the upload offset.'),
            ) if key in note), '')
            raise InstagramTransferRejected(f'Instagram rejected the video transfer ({", ".join(codes)}). {hint}'.strip())
        if codes:
            raise RuntimeError(f'Instagram returned HTTP {reply.status_code} ({", ".join(codes)}).')
        raise RuntimeError(f'{platform} returned HTTP {reply.status_code}. Check the platform permissions or upload limits.')
    return reply


def session_for_platform():
    import requests

    session = requests.Session()
    session.trust_env = False
    return session


def youtube_account(session, token, project=None):
    try:
        response = request(session, 'GET', f'{YOUTUBE}/channels', token,
                           params={'part': 'snippet', 'mine': 'true'}, platform='YouTube').json()
    except YouTubeError as error:
        reasons = error.reasons
        project_label = f' in Google Cloud project {project}' if project else ' in the OAuth client’s Google Cloud project'
        if reasons & {'accessNotConfigured', 'SERVICE_DISABLED', 'API_DISABLED'}:
            detail = f'Enable YouTube Data API v3{project_label}, then retry sign-in.'
        elif reasons & {'ACCESS_TOKEN_SCOPE_INSUFFICIENT', 'insufficientPermissions', 'MISSING_SCOPE'}:
            detail = 'Sign in again and allow the YouTube permission on Google’s consent screen.'
        elif reasons & {'youtubeSignupRequired', 'channelNotFound', 'channelForbidden', 'forbiddenForNonChannelUsers'}:
            detail = 'Open YouTube Studio with the same Google account and confirm you can manage the channel.'
        elif reasons & {'quotaExceeded', 'dailyLimitExceeded', 'RATE_LIMIT_EXCEEDED'}:
            detail = f'Check the YouTube Data API quota{project_label} before trying again.'
        elif error.status == 401:
            detail = 'Sign in again to renew the channel authorization.'
        else:
            code = f' ({", ".join(sorted(reasons))})' if reasons else ''
            detail = f'Google rejected the channel lookup with HTTP {error.status}{code}. Check API access{project_label} and try opening YouTube Studio with the same account.'
        raise RuntimeError('Couldn’t verify your YouTube channel. ' + detail) from error
    rows = response.get('items', [])
    if not rows:
        raise ValueError('Google signed you in but returned no YouTube channel. Open YouTube Studio with that account and select or create your channel if eligible.')
    if len(rows) != 1:
        raise ValueError('Connect the Google account and YouTube channel you intend to use')
    return {'id': rows[0]['id'], 'name': rows[0]['snippet']['title']}


def youtube_token(secret):
    from google.auth.exceptions import RefreshError, TransportError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = Credentials(None, token_uri='https://oauth2.googleapis.com/token', **json.loads(secret))
    try:
        creds.refresh(Request(session=session_for_platform()))
    except (RefreshError, TransportError) as error:
        raise RuntimeError('YouTube authorization needs to be renewed for this channel') from error
    return creds.token


def save_meta_app(app_id, secret):
    """Keep the Meta app ID and secret so a pasted Graph API Explorer token can be made long-lived."""
    app_id, secret = app_id.strip(), secret.strip()
    if not re.fullmatch(r'[0-9]{5,30}', app_id):
        raise ValueError('The Meta App ID is the number at the top of your app dashboard.')
    if not re.fullmatch(r'[0-9a-f]{20,64}', secret):
        raise ValueError('The Meta App Secret is in App settings, Basic. Click Show and copy it.')
    store_secret(META_APP, json.dumps({'id': app_id, 'secret': secret}))


def meta_app():
    try:
        saved = load_secret(META_APP)
    except RuntimeError:
        return None
    try:
        app = json.loads(saved) if saved else None
    except ValueError:
        return None
    return app if isinstance(app, dict) and app.get('id') and app.get('secret') else None


def long_lived(session, token, app):
    """Swap a short Explorer user token (about an hour) for a 60-day one. Page tokens read with a long-lived
    user token do not expire, so uploads keep working until the user changes their password or removes the app."""
    if not app:
        return token
    import requests

    try:
        reply = session.get(f'{META}/oauth/access_token', timeout=(8, 35), allow_redirects=False, params={
            'grant_type': 'fb_exchange_token', 'client_id': app['id'], 'client_secret': app['secret'],
            'fb_exchange_token': token})
    except requests.RequestException as error:
        raise RuntimeError('Meta connection interrupted. Try connecting again.') from error
    if reply.status_code != 200:
        raise ValueError('Meta would not extend this authorization. In Graph API Explorer pick the same app as the '
                         'saved App ID, choose User Token, generate it and paste that.')
    return reply.json().get('access_token') or token


def token_expiry(session, token, app):
    """When the token stops working: 0 means never, None when Meta cannot tell us."""
    try:
        reply = session.get(f'{META}/debug_token', timeout=(8, 35), allow_redirects=False, params={
            'input_token': token, 'access_token': f'{app["id"]}|{app["secret"]}' if app else token})
        data = reply.json().get('data', {}) if reply.status_code == 200 else {}
    except Exception:  # noqa: BLE001 - this is only a hint for the setup page
        return None
    expires = data.get('expires_at')
    return expires if type(expires) is int else None


def describe_expiry(expires):
    if expires is None:
        return ''
    if expires == 0:
        return ' Its authorization does not expire.'
    when = datetime.fromtimestamp(expires, timezone.utc).astimezone()
    return f' Its authorization expires {when:%b %d at %H:%M}; reconnect with your App ID saved to make it permanent.'


def instagram_profiles(token):
    fields = 'instagram_business_account{id,username}'
    token = token.strip()
    if not token:
        raise ValueError('Paste the authorization from Meta first.')
    with session_for_platform() as session:
        token = long_lived(session, token, meta_app())
        try:
            page = request(session, 'GET', f'{META}/me', token, platform='Instagram',
                           params={'fields': fields}).json()
        except RuntimeError:
            page = {}
        found = page.get('instagram_business_account')
        if found and found.get('id') and found.get('username'):
            return [{'id': found['id'], 'name': '@' + found['username'], 'page_token': token}]
        rows = request(session, 'GET', f'{META}/me/accounts', token, platform='Instagram',
                       params={'fields': f'access_token,{fields}', 'limit': 100}).json().get('data', [])
    choices = {}
    for row in rows:
        profile = row.get('instagram_business_account') or {}
        if profile.get('id') and profile.get('username') and row.get('access_token'):
            choices[profile['id']] = {'id': profile['id'], 'name': '@' + profile['username'],
                                      'page_token': row['access_token']}
    if not choices and not rows:
        raise ValueError('Meta returned no Facebook Pages for this authorization. Select the Page you manage '
                         'when authorizing ShortForge and grant pages_show_list. The Page must be linked '
                         'to your professional Instagram profile.')
    if not choices:
        raise ValueError('Meta found Pages but no linked Instagram profile with publishing access. Check the '
                         'Page’s linked Instagram account and grant Instagram content publishing in Meta.')
    return list(choices.values())


def check_instagram():
    identity = connected_accounts().get('instagram')
    if not identity:
        raise ValueError('Connect Instagram in ShortForge first.')
    token = load_secret(f'instagram:{identity["id"]}')
    if not token:
        raise ValueError('Reconnect Instagram to restore its authorization.')
    with session_for_platform() as session:
        account = request(session, 'GET', f'{META}/{identity["id"]}', token,
                          params={'fields': 'username'}, platform='Instagram').json()
        if '@' + account.get('username', '') != identity['name']:
            raise ValueError('Meta returned a different Instagram profile.')
        request(session, 'GET', f'{META}/{identity["id"]}/content_publishing_limit', token,
                params={'fields': 'quota_usage'}, platform='Instagram')
        expires = token_expiry(session, token, meta_app())
    return identity['name'] + describe_expiry(expires)


def save_tiktok_app(client_key, client_secret=''):
    """Keep the TikTok Developer app client key and optional secret in the OS credential store."""
    client_key, client_secret = client_key.strip(), client_secret.strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{8,80}', client_key):
        raise ValueError('Enter the TikTok Client Key from your TikTok for Developers app.')
    if client_secret and not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', client_secret):
        raise ValueError('The TikTok Client Secret contains unexpected characters.')
    store_secret(TIKTOK_APP, json.dumps({'client_key': client_key, 'client_secret': client_secret}))


def tiktok_app():
    try:
        saved = load_secret(TIKTOK_APP)
    except RuntimeError:
        return None
    try:
        app = json.loads(saved) if saved else None
    except ValueError:
        return None
    return app if isinstance(app, dict) and app.get('client_key') else None


def tiktok_request(session, method, url, token=None, *, statuses=(200,), **kwargs):
    import requests

    headers = kwargs.pop('headers', {})
    if token:
        headers = {'Authorization': f'Bearer {token}'} | headers
    try:
        reply = session.request(method, url, headers=headers, timeout=(8, 35), allow_redirects=False, **kwargs)
    except requests.RequestException as error:
        raise RuntimeError('TikTok connection interrupted. Resume the same batch to continue.') from error
    try:
        payload = reply.json()
    except (AttributeError, TypeError, ValueError):
        payload = {}
    error = payload.get('error') if isinstance(payload.get('error'), dict) else {}
    code = error.get('code') or payload.get('error')
    if reply.status_code not in statuses or (isinstance(code, str) and code not in ('', 'ok')):
        if code == 'scope_not_authorized':  # TikTok sends this as a 401 too, so check it before the expiry case
            raise RuntimeError('TikTok did not grant a permission ShortForge needs. Reconnect and allow all requested access.')
        if reply.status_code == 401 or code in ('access_token_invalid', 'invalid_grant'):
            raise RuntimeError('TikTok authorization expired or was revoked. Reconnect TikTok in Setup.')
        if code == 'unaudited_client_can_only_post_to_private_accounts':
            raise RuntimeError('Until your TikTok Developer app passes audit, TikTok only accepts its posts on an account '
                               'set to Private, and only as Private (Only me) videos.')
        if code == 'spam_risk_too_many_posts':
            raise RuntimeError('TikTok daily posting limit reached. Resume the remaining videos later.')
        detail = f' ({code})' if isinstance(code, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', code) else ''
        raise RuntimeError(f'TikTok returned HTTP {reply.status_code}{detail}. Check your app settings or try again.')
    return payload


def tiktok_oauth_code(client_key, scopes=TIKTOK_SCOPES, timeout_seconds=180):
    verifier = secrets.token_urlsafe(48)
    # TikTok's desktop PKCE differs from RFC 7636: the S256 challenge is the hex SHA-256, not base64url.
    challenge = hashlib.sha256(verifier.encode('ascii')).hexdigest()
    state = secrets.token_urlsafe(24)
    result = {}
    done = threading.Event()

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib HTTP handler method
            query = parse_qs(urlparse(self.path).query)
            if query.get('state', [''])[0] != state:
                self.send_response(400)
                self.end_headers()
                return
            result['code'] = query.get('code', [''])[0]
            result['error'] = query.get('error', [''])[0]
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(b'<html><body><p>Return to ShortForge to finish connecting your TikTok account.</p></body></html>')
            done.set()

        def log_message(self, format, *args):  # noqa: A002 - silence stdlib server logs
            pass

    server = HTTPServer(('127.0.0.1', 0), Callback)
    server.timeout = 1
    redirect_uri = f'http://127.0.0.1:{server.server_port}/callback/'
    auth_url = TIKTOK_AUTH + '?' + urlencode({
        'client_key': client_key, 'response_type': 'code', 'scope': scopes,
        'redirect_uri': redirect_uri, 'state': state,
        'code_challenge': challenge, 'code_challenge_method': 'S256',
    })

    def serve():
        deadline = time.monotonic() + timeout_seconds
        while not done.is_set() and time.monotonic() < deadline:
            server.handle_request()

    worker = threading.Thread(target=serve, daemon=True)
    worker.start()
    try:
        webbrowser.open(auth_url)
        if not done.wait(timeout_seconds):
            raise RuntimeError('TikTok sign-in did not return to ShortForge. Complete it in your browser within three minutes.')
    finally:
        server.server_close()
        worker.join(timeout=2)
    if result.get('error'):
        raise RuntimeError(f'TikTok declined authorization ({result["error"]}).')
    if not result.get('code'):
        raise RuntimeError('TikTok did not return an authorization code.')
    return result['code'], redirect_uri, verifier


def tiktok_exchange(session, app, params):
    data = {'client_key': app['client_key'], **params}
    if app.get('client_secret'):
        data['client_secret'] = app['client_secret']
    payload = tiktok_request(session, 'POST', f'{TIKTOK}/oauth/token/', data=data,
                             headers={'Content-Type': 'application/x-www-form-urlencoded'})
    token = payload.get('access_token')
    if not token:
        raise RuntimeError('TikTok did not return an access token.')
    return payload


def tiktok_token(session, secret, account_id):
    creds = json.loads(secret)
    if creds.get('access_token') and creds.get('expires_at', 0) > time.time() + 120:
        return creds['access_token']
    if not creds.get('refresh_token'):
        raise RuntimeError('TikTok authorization needs to be renewed in Setup.')
    payload = tiktok_exchange(session, creds, {
        'grant_type': 'refresh_token', 'refresh_token': creds['refresh_token'],
    })
    updated = {
        'client_key': creds['client_key'], 'client_secret': creds.get('client_secret', ''),
        'access_token': payload['access_token'],
        'refresh_token': payload.get('refresh_token') or creds['refresh_token'],
        'expires_at': time.time() + int(payload.get('expires_in', 86400)),
    }
    store_secret(f'tiktok:{account_id}', json.dumps(updated))
    return updated['access_token']


def tiktok_account(session, token):
    payload = tiktok_request(session, 'GET', f'{TIKTOK}/user/info/', token,
                             params={'fields': 'open_id,display_name'})  # username needs user.info.profile
    user = (payload.get('data') or {}).get('user') or {}
    open_id = user.get('open_id', '')
    if not isinstance(open_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{5,128}', open_id):
        raise RuntimeError('TikTok did not return your account identifier.')
    return {'id': open_id, 'name': (user.get('display_name') or '').strip() or open_id}


def check_tiktok():
    identity = connected_accounts().get('tiktok')
    if not identity:
        raise ValueError('Connect TikTok in ShortForge first.')
    secret = load_secret(f'tiktok:{identity["id"]}')
    if not secret:
        raise ValueError('Reconnect TikTok to restore its authorization.')
    with session_for_platform() as session:
        token = tiktok_token(session, secret, identity['id'])
        account = tiktok_account(session, token)
        if account['id'] != identity['id']:
            raise ValueError('TikTok returned a different profile.')
        info = tiktok_request(session, 'POST', f'{TIKTOK}/post/publish/creator_info/query/', token,
                              json={}, headers={'Content-Type': 'application/json; charset=UTF-8'}).get('data') or {}
        options = info.get('privacy_level_options') or []
    note = f' · allowed privacy: {", ".join(options)}' if options else ''
    return account['name'] + note


def connect(platform, *, credentials_file=None, profile_id=None, page_token=None,
            client_key=None, client_secret=''):
    dest = account_file(platform)
    with session_for_platform() as session:
        if platform == 'youtube':
            from google_auth_oauthlib.flow import InstalledAppFlow
            from oauthlib.oauth2 import AccessDeniedError, OAuth2Error

            saved = load_secret(YOUTUBE_CLIENT) if not credentials_file else None
            if not credentials_file and not saved:
                raise ValueError('Provide the Desktop OAuth client JSON downloaded from Google Cloud')
            settings = (read_json(Path(credentials_file)).get('installed', {})
                        if credentials_file else json.loads(saved))
            if (settings.get('auth_uri') not in ('https://accounts.google.com/o/oauth2/auth',
                                                'https://accounts.google.com/o/oauth2/v2/auth')
                    or settings.get('token_uri') != 'https://oauth2.googleapis.com/token'
                    or not settings.get('client_id', '').endswith('.apps.googleusercontent.com')):
                raise ValueError('Choose an official Google Desktop OAuth client configuration')
            project = youtube_project(settings)
            if credentials_file:
                store_secret(YOUTUBE_CLIENT, json.dumps(settings))
            scopes = [YOUTUBE_SCOPE]
            flow = InstalledAppFlow.from_client_config({'installed': settings}, scopes, autogenerate_code_verifier=True)
            try:
                creds = flow.run_local_server(host='127.0.0.1', port=0, timeout_seconds=180,
                    authorization_prompt_message='', prompt='select_account consent',
                    success_message='Return to ShortForge to finish connecting your YouTube channel.')
            except AccessDeniedError as error:
                raise RuntimeError('Google declined authorization. Select the account that manages your channel and check whether it can grant YouTube access to this app.') from error
            except (AttributeError, TimeoutError) as error:
                raise RuntimeError('Google sign-in did not return to ShortForge. Try again and complete it in your browser within three minutes.') from error
            except (OAuth2Error, Warning) as error:
                raise RuntimeError('Google did not grant the permission ShortForge needs. Check the Desktop OAuth client and allow YouTube access on the consent screen.') from error
            if not creds.refresh_token:
                raise ValueError('The selected YouTube channel did not grant ongoing access')
            identity = youtube_account(session, creds.token, project)
            key = json.dumps({'refresh_token': creds.refresh_token, 'client_id': creds.client_id,
                              'client_secret': creds.client_secret, 'scopes': scopes})
        elif platform == 'tiktok':
            if client_key:
                save_tiktok_app(client_key, client_secret)
            app = tiktok_app()
            if not app:
                raise ValueError('Enter your TikTok Developer Client Key in Setup first.')
            code, redirect_uri, verifier = tiktok_oauth_code(app['client_key'])
            tokens = tiktok_exchange(session, app, {
                'code': code, 'grant_type': 'authorization_code',
                'redirect_uri': redirect_uri, 'code_verifier': verifier,
            })
            identity = tiktok_account(session, tokens['access_token'])
            key = json.dumps({
                'client_key': app['client_key'], 'client_secret': app.get('client_secret', ''),
                'access_token': tokens['access_token'], 'refresh_token': tokens.get('refresh_token', ''),
                'expires_at': time.time() + int(tokens.get('expires_in', 86400)),
            })
        else:
            key = (page_token if page_token is not None else getpass('Facebook Page access token (hidden): ')).strip()
            if not key:
                raise ValueError('The access token is required')
            if not profile_id:
                page = request(session, 'GET', f'{META}/me', key,
                               params={'fields': 'instagram_business_account'}, platform='Instagram').json()
                profile_id = (page.get('instagram_business_account') or {}).get('id')
            if not re.fullmatch(r'[0-9]{5,30}', profile_id or ''):
                raise ValueError('Meta did not find a linked professional account. Check the Page token or enter the Instagram ID.')
            profile = request(session, 'GET', f'{META}/{profile_id}', key,
                              params={'fields': 'id,username'}, platform='Instagram').json()
            if profile.get('id') != profile_id or not profile.get('username'):
                raise ValueError('Meta did not return the selected Instagram profile')
            identity = {'id': profile_id, 'name': '@' + profile['username']}
    store_secret(f'{platform}:{identity["id"]}', key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    save_json(dest, identity)
    return identity


def disconnect(platform):
    path = account_file(platform)
    if path.is_file():
        identity = read_json(path)
        key = f'{platform}:{identity["id"]}'
        backend = credential_backend()
        existing = backend.get_password(CREDENTIAL_STORE, key)
        if platform == 'youtube' and existing:
            import requests

            try:
                with session_for_platform() as session:
                    result = session.post('https://oauth2.googleapis.com/revoke',
                                          data={'token': json.loads(existing)['refresh_token']},
                                          timeout=(8, 15), allow_redirects=False)
                if result.status_code not in (200, 400):
                    raise RuntimeError('Google could not revoke access. Try again or revoke it in Google settings.')
            except requests.RequestException as error:
                raise RuntimeError('Could not reach Google to revoke access. Try again or use Google settings.') from error
        elif platform == 'tiktok' and existing:
            import requests

            try:
                creds = json.loads(existing)
                if creds.get('access_token'):
                    with session_for_platform() as session:
                        session.post(f'{TIKTOK}/oauth/revoke/', data={
                            'client_key': creds['client_key'], 'client_secret': creds.get('client_secret', ''),
                            'token': creds['access_token'],
                        }, timeout=(8, 15), allow_redirects=False)
            except (requests.RequestException, ValueError, KeyError):
                pass
        if existing is not None:
            backend.delete_password(CREDENTIAL_STORE, key)
        for row in jobs():
            record_file = job_folder(row['id']) / f'release-{platform}.json'
            if record_file.is_file():
                records = read_json(record_file)
                if records.pop(identity['id'], None) is not None:
                    save_json(record_file, records)
            if platform == 'youtube':
                upload_key = f'youtube-session:{identity["id"]}:{row["id"]}'
                if backend.get_password(CREDENTIAL_STORE, upload_key):
                    backend.delete_password(CREDENTIAL_STORE, upload_key)
        path.unlink()


def remote_id(data, platform):
    value = data.get('id')
    if not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{5,100}', value):
        raise RuntimeError(f'{platform} did not return a valid identifier. Reconcile the upload before retrying.')
    return value


def publish_youtube(session, token, item, options, record, persist, limits):
    size = item['media'].stat().st_size
    status = {'privacyStatus': 'private', 'selfDeclaredMadeForKids': options.made_for_kids,
              'containsSyntheticMedia': options.realistic_ai}
    name = f'youtube-session:{record["account"]}:{item["id"]}'
    yt = lambda method, url, **kwargs: request(session, method, url, token, platform='YouTube', **kwargs)
    if not record.get('remote_id'):
        location = load_secret(name)
        if not location:
            if record.get('upload_started'):
                raise RuntimeError('YouTube upload session unavailable. Reconcile it before starting another upload.')
            payload = {'snippet': {'title': item['title'], 'description': item['youtube_description'],
                                   'tags': item['youtube_tags'], 'categoryId': '1', 'defaultLanguage': 'en'},
                       'status': status}
            reply = yt('POST', f'{YT_UPLOAD}/videos', statuses=(200, 201), json=payload,
                       params={'part': 'snippet,status', 'uploadType': 'resumable', 'notifySubscribers': 'false'},
                       headers={'X-Upload-Content-Length': str(size), 'X-Upload-Content-Type': 'video/mp4'})
            location = reply.headers.get('Location', '')
            validate_youtube_session(location)
            store_secret(name, location)
            persist(upload_started=True)
        else:
            validate_youtube_session(location)
        result = yt('PUT', location, statuses=(200, 201, 308), headers={'Content-Range': f'bytes */{size}'})
        with item['media'].open('rb') as media:
            while result.status_code == 308:
                limits.check()
                observed = result.headers.get('Range', '')
                if observed and not re.fullmatch(r'bytes=0-[0-9]+', observed):
                    raise RuntimeError('YouTube returned an invalid upload offset')
                offset = int(observed.split('-')[1]) + 1 if observed else 0
                if offset >= size:
                    raise RuntimeError('YouTube has all bytes but has not confirmed the upload')
                media.seek(offset)
                data = media.read(8 * 1024 * 1024)
                result = yt('PUT', location, statuses=(200, 201, 308), data=data,
                            headers={'Content-Range': f'bytes {offset}-{offset + len(data) - 1}/{size}',
                                     'Content-Type': 'video/mp4'})
                if result.status_code == 308 and result.headers.get('Range', '') == observed:
                    raise RuntimeError('YouTube transfer stopped advancing. Resume the same batch.')
        persist(remote_id=remote_id(result.json(), 'YouTube'), stage='Uploaded privately')
    video_id = record['remote_id']
    if not record.get('caption_id'):
        limits.check()
        rows = yt('GET', f'{YOUTUBE}/captions', params={'part': 'snippet', 'videoId': video_id}).json()['items']
        previous = next((row for row in rows if row['snippet']['name'] == CAPTION_TRACK
                         and row['snippet']['language'] == 'en'), None)
        if previous is None:
            metadata = {'snippet': {'videoId': video_id, 'language': 'en', 'name': CAPTION_TRACK, 'isDraft': False}}
            boundary = uuid4().hex
            body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode()
                    + json.dumps(metadata).encode() + f'\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
                    + item['captions'].read_bytes() + f'\r\n--{boundary}--\r\n'.encode())
            previous = yt('POST', f'{YT_UPLOAD}/captions', params={'part': 'snippet', 'uploadType': 'multipart'},
                          headers={'Content-Type': f'multipart/related; boundary={boundary}'},
                          statuses=(200, 201), data=body).json()
        persist(caption_id=remote_id(previous, 'YouTube'), stage='Captions attached')
    if options.youtube_cover and not record.get('cover_uploaded'):
        persist(stage='Waiting for YouTube cover processing')
        for attempt in range(12):
            limits.check()
            response = yt('GET', f'{YOUTUBE}/videos', params={'part': 'processingDetails', 'id': video_id}).json()
            rows = response.get('items', [])
            processing = rows[0].get('processingDetails', {}).get('processingStatus') if rows else None
            if processing == 'succeeded':
                yt('POST', f'{YT_UPLOAD}/thumbnails/set', params={'videoId': video_id, 'uploadType': 'media'},
                   headers={'Content-Type': 'image/jpeg'}, data=item['cover'].read_bytes())
                persist(cover_uploaded=True, stage='Cover uploaded')
                break
            if processing != 'processing':
                raise RuntimeError('YouTube did not confirm video processing for the cover.')
            if attempt < 11:
                time.sleep(min(10, limits.check()))
        else:
            raise RuntimeError('YouTube is still processing this video. Resume this batch to set its cover.')
    limits.check()
    scheduled = item.get('youtube_publish_at')
    if scheduled:
        if datetime.fromisoformat(scheduled) <= datetime.now(timezone.utc):
            raise ValueError('The YouTube release time has passed. Choose a future time before uploading.')
        status['publishAt'] = scheduled
    if scheduled or options.youtube_visibility != 'private':
        yt('PUT', f'{YOUTUBE}/videos', params={'part': 'status'}, json={
            'id': video_id, 'status': status | {'privacyStatus': options.youtube_visibility, 'embeddable': True},
        })
    persist(stage='Complete', visibility=options.youtube_visibility, scheduled=scheduled)


def validate_youtube_session(location):
    parsed = urlparse(location)
    if (parsed.scheme, parsed.netloc, parsed.path) not in {
        ('https', 'youtube.googleapis.com', '/upload/youtube/v3/videos'),
        ('https', 'www.googleapis.com', '/upload/youtube/v3/videos'),
    }:
        raise RuntimeError('YouTube returned an unexpected upload address')


class InstagramTransferRejected(RuntimeError):
    pass


def instagram_upload_file(item, limits):
    source = item['media']
    # Keep a platform-ready copy alongside the approved master. The captions and audio mix stay intact.
    target = source.with_name('instagram-upload-v4.mp4')
    if target.exists() and target.stat().st_mtime_ns > source.stat().st_mtime_ns:
        return target
    pending = target.with_suffix('.pending.mp4')
    command([tool('ffmpeg'), '-v', 'error', '-y', '-i', source, '-map', '0:v:0', '-map', '0:a:0',
             '-vf', 'scale=720:1280',
             '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
             '-preset', 'fast', '-crf', '27', '-maxrate', '700k', '-bufsize', '1400k', '-g', '60', '-bf', '0',
             '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2',
             '-use_editlist', '0', '-movflags', '+faststart', pending], limits)
    pending.replace(target)
    return target


INSTAGRAM_CHUNK = 4 * 1024 * 1024
INSTAGRAM_ATTEMPTS = 4


class InstagramRetry(RuntimeError):
    """Meta dropped a transfer it never finished; a fresh container usually goes through."""


def publish_instagram(session, token, item, record, persist, limits):
    """Full-length Reels: Meta's upload server can give up after about 30 seconds of processing and leave the
    container stuck, even when the account and file are fine (seen December 7, 2026 on a 2-minute cut while
    60-second clips went through). Send the file in chunks and start over with a fresh container a few times."""
    for attempt in range(INSTAGRAM_ATTEMPTS):
        try:
            return instagram_attempt(session, token, item, record, persist, limits,
                                     last=attempt == INSTAGRAM_ATTEMPTS - 1)
        except InstagramRetry:
            persist(container=None, upload_uri=None, file_submitted=False, transfer_rejected=False,
                    stage=f'Retrying the Instagram transfer ({attempt + 2}/{INSTAGRAM_ATTEMPTS})')
    raise RuntimeError('Instagram did not confirm the transfer. Resume this batch to try a fresh upload.')


def instagram_attempt(session, token, item, record, persist, limits, last=True):
    ig = lambda method, url, **kwargs: request(session, method, url, token, platform='Instagram', **kwargs)
    account = record['account']
    if record.get('container'):
        previous = ig('GET', f'{META}/{record["container"]}', params={'fields': 'status_code'}).json()
        if previous.get('status_code') in ('EXPIRED', 'ERROR'):
            persist(container=None, upload_uri=None, file_submitted=False, transfer_rejected=False,
                    stage='Replacing failed Instagram container')
    if not record.get('container'):
        body = {'media_type': 'REELS', 'upload_type': 'resumable', 'caption': item['instagram_caption'],
                'is_ai_generated': 'true'}
        if item.get('cover'):
            frame = int(item['cover'].stem.rsplit('-', 1)[1])
            body['thumb_offset'] = str(round((frame - 1) * 1000 / FPS))
        result = ig('POST', f'{META}/{account}/media', data=body, statuses=(200, 201)).json()
        container = remote_id(result, 'Instagram')
        uri = result.get('uri') or f'https://rupload.facebook.com/ig-api-upload/{META_VERSION}/{container}'
        parts = urlparse(uri)
        if ((parts.scheme, parts.netloc, parts.path.rsplit('/', 1)[-1]) != ('https', 'rupload.facebook.com', container)
                or not parts.path.startswith('/ig-api-upload/') or parts.query or parts.fragment):
            raise RuntimeError('Meta returned an unexpected Instagram upload address')
        persist(container=container, upload_uri=uri, stage='Container created')
    container = record['container']
    if not record.get('file_submitted'):
        limits.check()
        media_path = instagram_upload_file(item, limits)
        # Record intent before sending any bytes so an interrupted request can be reconciled by container status.
        persist(file_submitted=True, stage='Sending video file')
        upload = record.get('upload_uri') or f'https://rupload.facebook.com/ig-api-upload/{META_VERSION}/{container}'
        size = media_path.stat().st_size
        with media_path.open('rb') as media:
            try:
                offset = 0
                while True:
                    part = media.read(INSTAGRAM_CHUNK)
                    final = offset + len(part) >= size
                    reply = ig('POST', upload, data=part, statuses=(200, 201) if final else (200, 201, 206),
                               headers={'Authorization': f'OAuth {token}', 'offset': str(offset),
                                        'file_size': str(size), 'Content-Type': 'application/octet-stream'})
                    offset += len(part)
                    if final:
                        response = reply.json()
                        break
            except InstagramTransferRejected:
                # Rupload can report a processing error before the same upload finishes successfully.
                persist(transfer_rejected=True, stage='Checking the video transfer with Meta')
            else:
                if response.get('success') is not True:
                    raise RuntimeError('Instagram did not confirm the video transfer. Resume to check container status.')
    rejected = record.get('transfer_rejected')
    checks, wait = (12, 15) if rejected else (5, 60)  # a dropped transfer either finishes soon or never
    for attempt in range(checks):
        limits.check()
        result = ig('GET', f'{META}/{container}', params={'fields': 'status_code'}).json()
        state = result.get('status_code')
        if state == 'PUBLISHED':
            persist(stage='Complete', visibility='published')
            return
        if state == 'FINISHED':
            if record.get('transfer_rejected'):
                persist(transfer_rejected=False, stage='Instagram confirmed the transfer')
            result = ig('POST', f'{META}/{account}/media_publish', data={'creation_id': container},
                        statuses=(200, 201)).json()
            persist(remote_id=remote_id(result, 'Instagram'), stage='Complete', visibility='published')
            return
        if state != 'IN_PROGRESS':
            raise RuntimeError(f'Instagram container is {state or "unknown"}. Check it in Meta before retrying.')
        persist(stage='Processing on Instagram')
        if attempt < checks - 1:
            until = time.monotonic() + wait
            while time.monotonic() < until:
                time.sleep(min(2, limits.check(), max(0, until - time.monotonic())))
    if record.get('transfer_rejected'):
        if not last:
            raise InstagramRetry()
        persist(container=None, upload_uri=None, file_submitted=False, transfer_rejected=False,
                stage='Instagram did not confirm the rejected transfer')
        raise RuntimeError('Instagram did not confirm the transfer. Resume this batch to try a fresh upload.')
    raise RuntimeError('Instagram is still processing the video. Resume this batch to check again.')


def validate_tiktok_upload(url):
    parsed = urlparse(url)
    # US accounts upload to open-upload.tiktokapis.us; everyone else to *.tiktokapis.com.
    if parsed.scheme != 'https' or not parsed.netloc.endswith(('.tiktokapis.com', '.tiktokapis.us')):
        raise RuntimeError('TikTok returned an unexpected upload address')


def publish_tiktok(session, token, item, options, record, persist, limits):
    import requests

    tt = lambda method, url, **kwargs: tiktok_request(session, method, url, token, **kwargs)
    if not record.get('remote_id'):
        creator = tt('POST', f'{TIKTOK}/post/publish/creator_info/query/', json={},
                     headers={'Content-Type': 'application/json; charset=UTF-8'}).get('data') or {}
        allowed = creator.get('privacy_level_options') or []
        if allowed and options.tiktok_privacy not in allowed:
            raise ValueError(f'TikTok allows only {", ".join(allowed)} for this account right now.')
        size = item['media'].stat().st_size
        chunk_size = size if size <= TIKTOK_MAX_SINGLE else TIKTOK_CHUNK
        total_chunks = max(1, size // chunk_size)
        post_info = {
            'title': item['tiktok_caption'][:2200],
            'privacy_level': options.tiktok_privacy,
            'disable_comment': bool(creator.get('comment_disabled')),
            'disable_duet': bool(creator.get('duet_disabled')),
            'disable_stitch': bool(creator.get('stitch_disabled')),
            'is_aigc': bool(options.realistic_ai),
        }
        if item.get('cover'):
            frame = int(item['cover'].stem.rsplit('-', 1)[1])
            post_info['video_cover_timestamp_ms'] = max(0, round((frame - 1) * 1000 / FPS))
        init = tt('POST', f'{TIKTOK}/post/publish/video/init/', json={
            'post_info': post_info,
            'source_info': {
                'source': 'FILE_UPLOAD', 'video_size': size,
                'chunk_size': chunk_size, 'total_chunk_count': total_chunks,
            },
        }, headers={'Content-Type': 'application/json; charset=UTF-8'}).get('data') or {}
        publish_id = init.get('publish_id', '')
        upload_url = init.get('upload_url', '')
        if not isinstance(publish_id, str) or not re.fullmatch(r'[A-Za-z0-9_~.-]{5,128}', publish_id):
            raise RuntimeError('TikTok did not return a valid publish identifier.')
        validate_tiktok_upload(upload_url)
        persist(remote_id=publish_id, upload_url=upload_url, chunk_size=chunk_size,
                total_chunks=total_chunks, stage='Upload initialized')
    publish_id = record['remote_id']
    if not record.get('file_submitted'):
        limits.check()
        upload_url = record.get('upload_url', '')
        validate_tiktok_upload(upload_url)
        size = item['media'].stat().st_size
        chunk_size = int(record.get('chunk_size') or (size if size <= TIKTOK_MAX_SINGLE else TIKTOK_CHUNK))
        total_chunks = int(record.get('total_chunks') or max(1, size // chunk_size))
        persist(file_submitted=True, stage='Sending video file')
        with item['media'].open('rb') as media:
            offset = 0
            for index in range(total_chunks):
                limits.check()
                part = media.read() if index == total_chunks - 1 else media.read(chunk_size)
                end = offset + len(part) - 1
                try:
                    reply = session.put(upload_url, data=part, timeout=(8, 120), allow_redirects=False, headers={
                        'Content-Type': 'video/mp4',
                        'Content-Range': f'bytes {offset}-{end}/{size}',
                    })
                except requests.RequestException as error:
                    raise RuntimeError('TikTok upload interrupted. Resume the same batch to check status.') from error
                if reply.status_code not in (200, 201, 204, 206):
                    raise RuntimeError(f'TikTok rejected the video upload (HTTP {reply.status_code}).')
                offset = end + 1
    for attempt in range(12):
        limits.check()
        status = tt('POST', f'{TIKTOK}/post/publish/status/fetch/', json={'publish_id': publish_id},
                    headers={'Content-Type': 'application/json; charset=UTF-8'}).get('data') or {}
        state = status.get('status')
        if state == 'PUBLISH_COMPLETE':
            posts = status.get('publicaly_available_post_id') or status.get('public_post_id') or []
            persist(stage='Complete', visibility=options.tiktok_privacy, post_ids=posts)
            return
        if state == 'FAILED':
            reason = status.get('fail_reason') or 'unknown error'
            raise RuntimeError(f'TikTok could not publish the video ({reason}).')
        persist(stage='Processing on TikTok')
        if attempt < 11:
            until = time.monotonic() + 10
            while time.monotonic() < until:
                time.sleep(min(2, limits.check(), max(0, until - time.monotonic())))
    raise RuntimeError('TikTok is still processing the video. Resume this batch to check again.')


def upload_batch(batch, selection, platforms, options, overrides=None, *, notify=None, lock=True):
    if not platforms or not set(platforms) <= set(PLATFORMS):
        raise ValueError('Choose YouTube, Instagram, or TikTok')
    if 'youtube' in platforms and (options.made_for_kids not in (True, False)
                                   or options.youtube_visibility not in ('private', 'unlisted', 'public')):
        raise ValueError('Choose the YouTube audience and visibility')
    if 'tiktok' in platforms and options.tiktok_privacy not in TIKTOK_PRIVACY:
        raise ValueError('Choose a TikTok privacy setting')
    if options.youtube_start is not None and ('youtube' not in platforms or
            options.youtube_visibility != 'private' or not 1 <= options.youtube_spacing_hours <= 720):
        raise ValueError('Scheduled YouTube videos must start as private and be spaced 1 to 720 hours apart')
    stop = HOME / f'pause-{batch}'
    from contextlib import nullcontext
    with worker_lock() if lock else nullcontext():  # the render queue holds it already during auto-upload
        items = selected_items(batch, selection, options)
        for index, item in enumerate(items):
            if overrides and item['id'] in overrides:
                edits = overrides[item['id']]
                item.update({key: edits[key] for key in (
                    'title', 'youtube_description', 'instagram_caption', 'tiktok_caption') if key in edits})
            add_soundtrack_credit(item, item['qa'].get('soundtrack'))
            if 'youtube' in platforms:
                if (not 1 <= len(item['title']) <= 100 or not item['title'].strip() or '<' in item['title']
                        or '>' in item['title'] or len(item['youtube_description'].encode('utf-8')) > 5000
                        or any(c in item['youtube_description'] for c in '<>')):
                    raise ValueError(f'Check the YouTube title and description for {item["title"]}')
                if options.youtube_cover and not item['cover']:
                    raise ValueError(f'Render {item["title"]} again to prepare a local cover frame')
                if options.youtube_start is not None:
                    start = datetime.fromtimestamp(options.youtube_start, timezone.utc)
                    scheduled = start + timedelta(hours=index * options.youtube_spacing_hours)
                    item['youtube_publish_at'] = scheduled.isoformat(timespec='seconds')
            if 'instagram' in platforms and len(item['instagram_caption']) > 2200:
                raise ValueError(f'The Instagram caption for {item["title"]} is too long')
            if 'tiktok' in platforms and len(item['tiktok_caption']) > 2200:
                raise ValueError(f'The TikTok caption for {item["title"]} is too long')
        identities = connected_accounts()
        secrets = {}
        for platform in platforms:
            if platform not in identities:
                raise ValueError(f'Connect {platform.title()} in ShortForge first')
            secrets[platform] = load_secret(f'{platform}:{identities[platform]["id"]}')
            if not secrets[platform]:
                raise ValueError(f'Reconnect {platform.title()} to restore its authorization')
        limits = Limits(seconds=3600, stop=stop)
        stop.unlink(missing_ok=True)
        count = 0
        try:
            with session_for_platform() as session:
                if 'youtube' in platforms:
                    secrets['youtube'] = youtube_token(secrets['youtube'])
                    if youtube_account(session, secrets['youtube'])['id'] != identities['youtube']['id']:
                        raise ValueError('Google authorization returned a different YouTube channel')
                if 'tiktok' in platforms:
                    secrets['tiktok'] = tiktok_token(session, secrets['tiktok'], identities['tiktok']['id'])
                    if tiktok_account(session, secrets['tiktok'])['id'] != identities['tiktok']['id']:
                        raise ValueError('TikTok authorization returned a different profile')
                for position, item in enumerate(items, 1):
                    for platform in dict.fromkeys(platforms):
                        limits.check()
                        folder = item['folder']
                        account = identities[platform]['id']
                        path = folder / f'release-{platform}.json'
                        data = read_json(path) if path.is_file() else {}
                        record = data.get(account, {})
                        content_hash = digest(item['media'])
                        if record and record['hash'] != content_hash:
                            raise ValueError('This episode has an upload record for an earlier edit')
                        if record.get('stage') == 'Complete':
                            if platform == 'youtube' and (record['visibility'] != options.youtube_visibility or
                                    record.get('scheduled') != item.get('youtube_publish_at')):
                                raise ValueError('This video is already on YouTube. Use YouTube Studio to change its release.')
                            count += 1
                            continue
                        if notify:
                            notify(f'{platform.title()} · {position}/{len(items)} · {item["title"]}')
                        record.update(account=account, hash=content_hash)
                        data[account] = record

                        def persist(**changes):
                            record.update(changes)
                            save_json(path, data)

                        if platform == 'youtube':
                            publish_youtube(session, secrets[platform], item, options, record, persist, limits)
                        elif platform == 'tiktok':
                            publish_tiktok(session, secrets[platform], item, options, record, persist, limits)
                        else:
                            publish_instagram(session, secrets[platform], item, record, persist, limits)
                        count += 1
        finally:
            stop.unlink(missing_ok=True)
        return count

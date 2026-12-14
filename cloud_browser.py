"""Standalone Chrome controller for Cloud + Local Generation via Chrome DevTools Protocol (CDP).

Connects to a persistent logged-in Chrome browser (zero Selenium/Playwright dependency), opens
ChatGPT, finds the dedicated conversation (default: "ShortForge Content Generator"), sends the
batch story prompt for N episodes, waits cleanly for completion, extracts the structured JSON
file, and optionally imports + renders it through ShortForge's RX 9070 XT GPU pipeline.

Note: If Cloudflare or a login / "Verify you are human" screen appears, the script pauses cleanly
and lets the user complete it in the visible Chrome window; it never bypasses anti-bot checks.
"""

import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request

from cloud_story import (
    selected_setup_prompt, build_batch_prompt, enqueue_cloud_batch, extract_json_text, save_cloud_package,
)
from media import HOME
from story import DEFAULT_SECONDS


CHROME_PROFILE = HOME / 'chrome-cloud-profile'
CHROME_USER_DATA = Path(os.environ.get('LOCALAPPDATA', '')) / 'Google/Chrome/User Data'
DEFAULT_CHAT = 'ShortForge Content Generator'
DEFAULT_PROFILE = 'Work'
DEFAULT_PORT = 9222


def discover_chrome_profiles():
    """Return available real Chrome profiles as [(dir_name, display_label), ...] from Chrome's Local State."""
    ls = CHROME_USER_DATA / 'Local State'
    if not ls.is_file():
        return [('Default', 'Default')]
    try:
        info = json.loads(ls.read_text(encoding='utf-8')).get('profile', {}).get('info_cache', {})
    except (OSError, ValueError):
        return [('Default', 'Default')]
    out = []
    for key, val in info.items():
        name = val.get('shortcut_name') or val.get('name') or key
        user = val.get('user_name') or val.get('gaia_name') or ''
        label = f'{name} ({user}) [{key}]' if user else f'{name} [{key}]'
        out.append((key, label, name, user))
    # Prefer matching 'Work' first if present so desktop UI defaults to the user's Work profile cleanly
    out.sort(key=lambda item: (0 if 'work' in f'{item[1]} {item[2]}'.casefold() else 1, item[0]))
    return [(item[0], item[1]) for item in out] or [('Default', 'Default')]


def resolve_chrome_profile(profile_hint=DEFAULT_PROFILE):
    """Resolve a hint like 'Work', 'Shreyas(Work)', or 'Profile 3' to the real Chrome profile directory name."""
    hint = str(profile_hint or DEFAULT_PROFILE).strip()
    profiles = discover_chrome_profiles()
    low = hint.casefold()
    # Direct dir match (e.g. 'Profile 3')
    for key, _ in profiles:
        if key.casefold() == low:
            return key
    # Substring match across label/tokens (e.g. 'Work' inside 'Shreyas(Work)')
    tokens = [t for t in re.split(r'[^a-z0-9]+', low) if len(t) >= 3]
    for key, label in profiles:
        llow = label.casefold()
        if low in llow or (tokens and any(t in llow for t in tokens)):
            return key
    return profiles[0][0] if profiles else 'Default'


def _seed_cloud_profile(profile_dir_name, say=print):
    """Best-effort seed of Local State + target profile session into ShortForge's isolated CDP Chrome profile dir."""
    dst_root = CHROME_PROFILE
    dst_prof = dst_root / profile_dir_name
    if (dst_prof / 'Preferences').is_file():
        return
    src_prof = CHROME_USER_DATA / profile_dir_name
    if not src_prof.is_dir():
        return
    dst_root.mkdir(parents=True, exist_ok=True)
    dst_prof.mkdir(parents=True, exist_ok=True)
    ls = CHROME_USER_DATA / 'Local State'
    if ls.is_file():
        try:
            shutil.copy2(ls, dst_root / 'Local State')
        except OSError:
            pass
    say(f'Seeding Chrome "{profile_dir_name}" profile data into {dst_prof}...')
    for rel in ('Preferences', 'Secure Preferences', 'Network/Cookies', 'Local Storage', 'Session Storage'):
        src = src_prof / rel
        dst = dst_prof / rel
        if not src.exists():
            continue
        try:
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True, ignore_errors=True if 'ignore_errors' in shutil.copytree.__code__.co_varnames else None)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        except OSError:
            pass


def find_chrome():
    for candidate in (
        os.getenv('SHORTFORGE_CHROME', ''),
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
        shutil.which('chrome') or '',
        shutil.which('google-chrome') or '',
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError('Google Chrome executable not found. Install Chrome or set SHORTFORGE_CHROME.')


class _CDPClient:
    """Minimal RFC6455 WebSocket client speaking Chrome DevTools Protocol using only Python stdlib."""

    def __init__(self, ws_url, timeout=30):
        # ws://127.0.0.1:9222/devtools/page/<id>
        rest = ws_url.split('://', 1)[1]
        host_port, path = rest.split('/', 1)
        host, port = host_port.split(':')
        self.sock = socket.create_connection((host, int(port)), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode('ascii')
        req = (f'GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\n'
               f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n')
        self.sock.sendall(req.encode('ascii'))
        buf = b''
        while b'\r\n\r\n' not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError('CDP handshake failed')
            buf += chunk
        self._id = 0

    def _send_frame(self, text):
        data = text.encode('utf-8')
        header = bytearray([0x81])
        mask = os.urandom(4)
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack('!H', n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack('!Q', n))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _recv_exact(self, n):
        out = bytearray()
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise ConnectionError('CDP socket closed')
            out.extend(chunk)
        return bytes(out)

    def _recv_frame(self):
        while True:
            b1, b2 = self._recv_exact(2)
            opcode = b1 & 0x0F
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack('!H', self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack('!Q', self._recv_exact(8))[0]
            if b2 & 0x80:
                mask = self._recv_exact(4)
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(self._recv_exact(length)))
            else:
                payload = self._recv_exact(length)
            if opcode == 0x8:
                raise ConnectionError('CDP closed')
            if opcode == 0x9:
                # pong
                continue
            return payload.decode('utf-8', errors='replace')

    def call(self, method, **params):
        self._id += 1
        cid = self._id
        self._send_frame(json.dumps({'id': cid, 'method': method, 'params': params}))
        while True:
            msg = json.loads(self._recv_frame())
            if msg.get('id') == cid:
                if 'error' in msg:
                    raise RuntimeError(f"CDP {method} failed: {msg['error']}")
                return msg.get('result', {})

    def eval_js(self, expr):
        res = self.call('Runtime.evaluate', expression=expr, returnByValue=True, awaitPromise=True)
        exc = res.get('exceptionDetails')
        if exc:
            raise RuntimeError(exc.get('text', 'JS error'))
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def _cdp_targets(port=DEFAULT_PORT):
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list', timeout=2) as resp:
        return json.loads(resp.read().decode('utf-8'))


def ensure_chrome(port=DEFAULT_PORT, url='https://chatgpt.com/', profile=DEFAULT_PROFILE, say=print):
    prof_dir = resolve_chrome_profile(profile)
    try:
        targets = _cdp_targets(port)
    except OSError:
        chrome = find_chrome()
        CHROME_PROFILE.mkdir(parents=True, exist_ok=True)
        _seed_cloud_profile(prof_dir, say=say)
        say(f'Launching Chrome profile "{prof_dir}" with persistent profile at {CHROME_PROFILE} (port {port})')
        subprocess.Popen([
            chrome, f'--remote-debugging-port={port}',
            f'--user-data-dir={CHROME_PROFILE}',
            f'--profile-directory={prof_dir}',
            '--no-first-run', '--no-default-browser-check', url,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            time.sleep(0.5)
            try:
                targets = _cdp_targets(port)
                break
            except OSError:
                continue
        else:
            raise RuntimeError(f'Chrome did not open DevTools debugging port {port}. Close extra Chrome instances or run with --port.')
    page = next((t for t in targets if t.get('type') == 'page' and 'chatgpt.com' in t.get('url', '')), None)
    if not page:
        page = next((t for t in targets if t.get('type') == 'page'), None)
    if not page:
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        conn.request('PUT', f'/json/new?{url}')
        page = json.loads(conn.getresponse().read().decode('utf-8'))
    return _CDPClient(page['webSocketDebuggerUrl'], timeout=45)


def fetch_stories_from_chatgpt(count=5, chat_title=DEFAULT_CHAT, seconds=DEFAULT_SECONDS, theme='',
                               mode='block_story', port=DEFAULT_PORT, profile=DEFAULT_PROFILE,
                               include_setup=False, timeout_seconds=420, say=print, cancel_check=None, anime_request=None,
                               profile_request=None):
    """Drive ChatGPT inside the user's Chrome window (selected profile, e.g. Work / Profile 3) cleanly."""
    cdp = ensure_chrome(port=port, profile=profile, say=say)
    try:
        cdp.call('Page.enable')
        cdp.call('Runtime.enable')
        current_url = cdp.eval_js('window.location.href') or ''
        if 'chatgpt.com' not in current_url:
            cdp.call('Page.navigate', url='https://chatgpt.com/')
            time.sleep(2.5)

        # Wait cleanly for login / human check / composer readiness without bypassing security gates
        deadline = time.monotonic() + timeout_seconds
        wait_notified = False
        while time.monotonic() < deadline:
            if cancel_check and cancel_check():
                raise InterruptedError('Cancelled by user')
            state = cdp.eval_js("""(() => {
                const body = (document.body && document.body.innerText) || '';
                const hasChallenge = /verify you are human|just a moment|checking your browser/i.test(body)
                    || !!document.querySelector('iframe[src*="turnstile"], iframe[src*="challenge"]');
                const needsLogin = !!document.querySelector('[data-testid="login-button"]') && !document.querySelector('#prompt-textarea');
                const composer = !!document.querySelector('#prompt-textarea, div.ProseMirror[contenteditable="true"]');
                return {hasChallenge, needsLogin, composer, title: document.title};
            })()""") or {}
            if state.get('composer'):
                break
            if not wait_notified and (state.get('hasChallenge') or state.get('needsLogin')):
                say('Chrome needs your action: complete ChatGPT login / human check manually in the open browser window...')
                wait_notified = True
            time.sleep(2.0)
        else:
            raise TimeoutError('Timed out waiting for ChatGPT composer to become ready in Chrome')

        # Open target chat via ChatGPT sidebar / search if not already inside it
        if chat_title:
            say(f'Searching Chrome ChatGPT for chat "{chat_title}"...')
            cdp.eval_js(f"""(async () => {{
                const title = {json.dumps(chat_title)};
                const findLink = () => Array.from(document.querySelectorAll('nav a, aside a')).find(
                    a => (a.innerText || '').trim().toLowerCase() === title.toLowerCase()
                );
                let link = findLink();
                if (!link) {{
                    const searchBtn = document.querySelector('[data-testid="search-chat-button"], button[aria-label*="Search"]');
                    if (searchBtn) {{ searchBtn.click(); await new Promise(r => setTimeout(r, 450)); }}
                    const searchBox = document.querySelector('input[placeholder*="Search"], input[type="search"]');
                    if (searchBox) {{
                        searchBox.focus();
                        document.execCommand('insertText', false, title);
                        await new Promise(r => setTimeout(r, 900));
                        const match = Array.from(document.querySelectorAll('[role="dialog"] a, [role="listbox"] [role="option"], [role="dialog"] button'))
                            .find(el => (el.innerText || '').toLowerCase().includes(title.toLowerCase()));
                        if (match) match.click();
                    }}
                }} else {{
                    link.click();
                }}
            }})()""")
            time.sleep(1.8)

        baseline_count = cdp.eval_js("document.querySelectorAll('[data-message-author-role=\"assistant\"]').length") or 0
        if anime_request:
            import anime_cloud as ac
            if chat_title != ac.CHAT or not cdp.eval_js("""Array.from(document.querySelectorAll('nav a,aside a')).some(
                a => a.innerText.trim() === 'ShortForge Anime Writer' && a.pathname === location.pathname)"""):
                raise ValueError('Could not confirm the selected ShortForge Anime Writer chat. No request sent.')
            batch_prompt, profile = anime_request
        elif profile_request:  # (setup text, request text, output path) for universe profiles
            setup_text, batch_prompt, profile_out = profile_request
        else:
            batch_prompt = build_batch_prompt(count=count, seconds=seconds, theme=theme, mode=mode)
        # If this ChatGPT thread is blank/new (0 replies yet) or caller requested setup, include the Master Prompt automatically
        if baseline_count == 0 or include_setup:
            prompt = f'{setup_text if profile_request else ac.ANIME_SETUP_PROMPT if anime_request else selected_setup_prompt()}\n\n---\nFIRST BATCH REQUEST:\n{batch_prompt}'
            say(f'Thread has no prior context — sending Master Setup Prompt + batch request ({count} stories)...')
        else:
            prompt = batch_prompt
            say(f'Sending batch prompt for {count} story{"s" if count != 1 else ""} to "{chat_title}"...')
        ok = cdp.eval_js(f"""(async () => {{
            const ed = document.querySelector('#prompt-textarea, div.ProseMirror[contenteditable="true"]');
            if (!ed) return false;
            ed.focus();
            if (ed.tagName === 'TEXTAREA') {{
                const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
                setter.call(ed, {json.dumps(prompt)});
                ed.dispatchEvent(new Event('input', {{bubbles: true}}));
            }} else {{
                ed.innerHTML = '';
                document.execCommand('insertText', false, {json.dumps(prompt)});
                ed.dispatchEvent(new InputEvent('input', {{bubbles: true, inputType: 'insertText'}}));
            }}
            await new Promise(r => setTimeout(r, 400));
            const send = document.querySelector('[data-testid="send-button"], button[aria-label*="Send"]');
            if (send && !send.disabled) {{ send.click(); return true; }}
            ed.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', bubbles: true}}));
            return true;
        }})()""")
        if not ok:
            raise RuntimeError('Could not type into the ChatGPT message box')

        say('Waiting for ChatGPT to finish generating stories...')
        raw_reply = ''
        saw_streaming = False
        while time.monotonic() < deadline:
            if cancel_check and cancel_check():
                raise InterruptedError('Cancelled by user')
            snap = cdp.eval_js(f"""(() => {{
                const msgs = Array.from(document.querySelectorAll('[data-message-author-role="assistant"]'));
                const streaming = !!document.querySelector('[data-testid="stop-button"], button[aria-label*="Stop"]');
                const latest = msgs.length > {baseline_count} ? msgs[msgs.length - 1] : null;
                const code = latest ? Array.from(latest.querySelectorAll('pre code')).map(c => c.innerText).join('\\n') : '';
                const dl = latest ? Array.from(latest.querySelectorAll('a[download], a[href*="sandbox"]')).map(a => a.href) : [];
                return {{
                    count: msgs.length,
                    streaming,
                    code,
                    text: latest ? (latest.innerText || '') : '',
                    downloads: dl,
                }};
            }})()""") or {}
            if snap.get('streaming'):
                saw_streaming = True
            if snap.get('count', 0) > baseline_count and not snap.get('streaming') and (saw_streaming or len(snap.get('text', '')) > 150):
                raw_reply = snap.get('code') or snap.get('text') or ''
                break
            time.sleep(2.0)
        if not raw_reply:
            raise TimeoutError('Timed out waiting for ChatGPT story generation to complete')

        clean_json = extract_json_text(raw_reply)
        if profile_request:
            Path(profile_out).write_text(clean_json, 'utf8')
            return profile_out
        from cloud_story import parse_cloud_payload
        from manifest_prompt import strict_cloud_enabled
        from shot_manifest import CloudManifestV2
        parsed = ac.parse_batch(clean_json, profile, seconds=seconds).stories if anime_request else parse_cloud_payload(clean_json)
        if not anime_request and strict_cloud_enabled() and not all(isinstance(item, CloudManifestV2) for item in parsed):
            raise ValueError('Strict Blender strict mode requires schema_version 2 JSON; use the strict setup prompt.')
        out_path = save_cloud_package(clean_json, label=chat_title)
        say(f'Saved verified ChatGPT batch to {out_path}')
        return out_path
    finally:
        cdp.close()


def main():
    p = argparse.ArgumentParser(description='Control Chrome ChatGPT chat for ShortForge Cloud + Local Generation')
    p.add_argument('--count', type=int, default=5, help='Number of stories to ask ChatGPT for')
    p.add_argument('--chat', default=DEFAULT_CHAT, help='Saved ChatGPT conversation name')
    p.add_argument('--seconds', type=int, default=DEFAULT_SECONDS)
    p.add_argument('--theme', default='', help='Optional theme or creative note')
    p.add_argument('--mode', choices=('block_story', 'anime_drama'), default='block_story')
    p.add_argument('--port', type=int, default=DEFAULT_PORT)
    p.add_argument('--profile', default=DEFAULT_PROFILE, help='Chrome profile name/dir (e.g. Work, Shreyas(Work), Profile 3)')
    p.add_argument('--enqueue', action='store_true', help='Stage and add to ShortForge Queue')
    p.add_argument('--render', action='store_true', help='Stage, add to Queue, and render immediately on RX 9070 XT')
    p.add_argument('--encoder', choices=('cpu', 'amf'), default='amf')
    p.add_argument('--preset', default='balanced')
    args = p.parse_args()

    out = fetch_stories_from_chatgpt(count=args.count, chat_title=args.chat, seconds=args.seconds,
                                     theme=args.theme, mode=args.mode, port=args.port, profile=args.profile)
    if args.enqueue or args.render:
        batch, n = enqueue_cloud_batch(out, mode=args.mode, preset=args.preset, seconds=args.seconds,
                                       encoder=args.encoder, notify=print)
        print(f'Queued Cloud + Local batch {batch} ({n} videos)')
        if args.render:
            from studio import run_batch
            run_batch(batch, notify=print)


if __name__ == '__main__':
    main()

"""Instant pause: track every child process and local HTTP socket so a pause can cut them off at once."""
import os
import socket
import subprocess
import threading
from http.client import HTTPConnection
from urllib.request import HTTPHandler

_lock = threading.Lock()
_processes = set()
_sockets = set()


class TrackedConnection(HTTPConnection):
    def connect(self):
        super().connect()
        with _lock:
            _sockets.add(self.sock)

    def close(self):
        with _lock:
            _sockets.discard(self.sock)
        super().close()


class TrackedHandler(HTTPHandler):
    def http_open(self, request):
        return self.do_open(TrackedConnection, request)


def track(process):
    with _lock:
        _processes.add(process)
    return process


def untrack(process):
    with _lock:
        _processes.discard(process)


def abort_all():
    """Kill every tracked child process (with its children) and shut every tracked socket."""
    with _lock:
        processes, sockets = list(_processes), list(_sockets)
    for process in processes:
        if process.poll() is None:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            process.kill()
    for sock in sockets:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        # On Windows only closing the handle wakes a thread blocked in recv. Detach first: a buffered reader
        # (http.client's makefile) keeps a plain close() pending.
        try:
            socket.close(sock.detach())
        except OSError:
            pass
    return len(processes) + len(sockets)


def watch(stop, done):
    """While a batch runs, cut everything off the moment its pause file appears."""
    def loop():
        while not done.wait(.2):
            if stop.exists():
                abort_all()

    threading.Thread(target=loop, daemon=True, name='pause-watch').start()

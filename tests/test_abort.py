import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import abort
from media import Limits, Paused, command


class InstantPauseTests(unittest.TestCase):
    def test_pause_file_kills_a_running_command_at_once(self):
        with tempfile.TemporaryDirectory() as folder:
            stop = Path(folder) / 'pause'
            done = threading.Event()
            abort.watch(stop, done)
            threading.Timer(.5, stop.touch).start()
            started = time.monotonic()
            with self.assertRaises(Paused):
                command([sys.executable, '-c', 'import time; time.sleep(60)'], Limits(120, stop))
            done.set()
            self.assertLess(time.monotonic() - started, 6)

    def test_abort_wakes_a_blocked_socket_read(self):
        server = socket.socket()
        server.bind(('127.0.0.1', 0))
        server.listen(1)
        connection = abort.TrackedConnection('127.0.0.1', server.getsockname()[1], timeout=60)
        connection.connect()
        threading.Timer(.4, abort.abort_all).start()
        started = time.monotonic()
        connection.sock.settimeout(60)
        try:
            self.assertEqual(connection.sock.recv(10), b'')
        except OSError:
            pass
        self.assertLess(time.monotonic() - started, 5)
        connection.close()
        server.close()


if __name__ == '__main__':
    unittest.main()

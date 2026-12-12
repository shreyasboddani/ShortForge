import socket
import threading
import time
import unittest

import abort
from story import LOCAL_DIRECT


class InstantHttpPauseTests(unittest.TestCase):
    def test_abort_wakes_a_request_waiting_for_the_model(self):
        server = socket.socket()
        server.bind(('127.0.0.1', 0))
        server.listen(1)
        kept = []
        threading.Thread(target=lambda: (kept.append(server.accept()), time.sleep(8)), daemon=True).start()
        threading.Timer(.5, abort.abort_all).start()
        started = time.monotonic()
        with self.assertRaises(OSError):
            LOCAL_DIRECT.open(f'http://127.0.0.1:{server.getsockname()[1]}/slow', timeout=20)
        self.assertLess(time.monotonic() - started, 4)
        server.close()


if __name__ == '__main__':
    unittest.main()

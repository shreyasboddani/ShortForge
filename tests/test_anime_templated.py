import subprocess
import sys
import unittest
from pathlib import Path

import anime_universe as u

ROOT = Path(__file__).resolve().parents[1]


class TemplatedGate(unittest.TestCase):
    def test_library_has_no_templated_profiles(self):
        profiles = [u.read_profile(p) for p in sorted(u.DIRECTORY.glob('*.json'))]
        self.assertEqual(list(u.templated(profiles)), [])

    def test_fill_in_copy_is_flagged(self):
        a = u.load_profile('naruto')
        self.assertTrue(list(u.templated([a, a.model_copy(update={'id': 'copy_of_naruto'})])))

    def test_check_command_runs_the_gate(self):
        run = subprocess.run([sys.executable, 'tools/anime_profiles.py', 'check'], cwd=ROOT,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == '__main__':
    unittest.main()

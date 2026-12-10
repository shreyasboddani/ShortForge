import json
import unittest
from pathlib import Path
from pydantic import ValidationError
from shot_manifest import CloudManifestV2, Word, compile_timeline

FIXTURE = Path(__file__).parent / 'fixtures' / 'manifest-v2-porch.json'


class ManifestTests(unittest.TestCase):
    def load(self):
        return CloudManifestV2.model_validate_json(FIXTURE.read_text(encoding='utf-8'))

    def reject(self, edit):
        data = json.loads(FIXTURE.read_text(encoding='utf-8'))
        edit(data)
        with self.assertRaises(ValidationError):
            CloudManifestV2.model_validate_json(json.dumps(data))

    def test_manifest(self):
        scene = self.load()
        self.assertEqual(scene.beats[0].set_id, 'porch')
        self.assertEqual(scene.cast[0].name, 'Mira')

    def test_unknown_field(self):
        self.reject(lambda d: d['beats'][0].update(random_camera=True))

    def test_unknown_actor(self):
        self.reject(lambda d: d['beats'][0]['actors'][0].update(cast_id='sam'))

    def test_unknown_set(self):
        self.reject(lambda d: d['beats'][0].update(set_id='park'))

    def test_unknown_prop(self):
        self.reject(lambda d: d['beats'][0]['objects'][0].update(object_id='unknown'))

    def test_missing_narration(self):
        self.reject(lambda d: d['beats'].pop())

    def test_invalid_label_target(self):
        self.reject(lambda d: d['beats'][0]['labels'].append({
            'cast_id': 'sam', 'text': '0', 'color': '#ffffff',
            'word_start': 0, 'word_end': 1}))

    def test_timing(self):
        m = self.load()
        words = [Word(text=w, start=i * .25, end=i * .25 + .2)
                 for i, w in enumerate(m.script.split())]
        timed = compile_timeline(m, words, audio_seconds=3.2)
        self.assertEqual(timed[0].start_frame, 0)
        self.assertEqual(timed[0].end_frame, 53)
        self.assertEqual(timed[1].start_frame, 53)
        self.assertEqual(timed[-1].end_frame, 96)
        self.assertEqual(timed[1].event_frames(1, 4), (60, 89))

    def test_timing_requires_exact_tokens(self):
        m = self.load()
        with self.assertRaisesRegex(ValueError, 'exactly match'):
            compile_timeline(m, [], audio_seconds=1)


if __name__ == '__main__':
    unittest.main()

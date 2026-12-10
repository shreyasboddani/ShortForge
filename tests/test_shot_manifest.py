import json
import unittest
from pathlib import Path
from unittest.mock import patch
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

    def test_round_trip_through_queue_episode(self):
        from cloud_story import compile_cloud_story, parse_cloud_payload
        from story import Episode
        raw = FIXTURE.read_text(encoding='utf-8')
        with patch.dict('os.environ', {'SHORTFORGE_CLOUD_SCHEMA': 'legacy'}):
            with self.assertRaisesRegex(ValueError, 'legacy'):
                parse_cloud_payload(raw)
        with patch.dict('os.environ', {'SHORTFORGE_CLOUD_SCHEMA': '2'}):
            parsed = parse_cloud_payload(raw)
        self.assertEqual(len(parsed), 1)
        episode, report = compile_cloud_story(parsed[0], seconds=120)
        self.assertEqual(episode.version, 3)
        self.assertEqual(episode.staging, self.load())
        self.assertEqual(report['render_backend'], 'blender_strict')
        self.assertEqual(episode, Episode.model_validate_json(episode.model_dump_json()))
        self.assertEqual(episode, Episode.model_validate(json.loads(episode.model_dump_json())))

    def test_malformed_manifest_not_legacy(self):
        from cloud_story import parse_cloud_payload
        data = json.loads(FIXTURE.read_text(encoding='utf-8'))
        data.pop('schema_version')
        with patch.dict('os.environ', {'SHORTFORGE_CLOUD_SCHEMA': '2'}), self.assertRaises(ValidationError):
            parse_cloud_payload(json.dumps(data))

    def test_timing_rejects_estimates(self):
        from render_backend import timed_shot
        with self.assertRaisesRegex(ValueError, 'measured'):
            timed_shot(self.load().beats[0], {'timing': 'estimated'})

    def test_strict_prompt_is_opt_in(self):
        from unittest.mock import patch
        from cloud_story import build_batch_prompt
        from manifest_prompt import strict_cloud_enabled
        with patch.dict('os.environ', {'SHORTFORGE_CLOUD_SCHEMA': '2'}):
            self.assertTrue(strict_cloud_enabled())
            prompt = build_batch_prompt(3, 120)
            self.assertIn('schema_version', prompt)
            self.assertIn('retry_camera', prompt)
            self.assertIn('50–70', prompt)
        with patch.dict('os.environ', {'SHORTFORGE_CLOUD_SCHEMA': 'legacy'}):
            self.assertIn('hero_prop_edit_looks_like', build_batch_prompt(3, 120))

    def test_conflicting_actions_rejected(self):
        self.reject(lambda d: d['beats'][1]['actions'].append(dict(d['beats'][1]['actions'][0])))

    def test_camera_crosses_target(self):
        def edit(d):
            camera = d['beats'][0]['camera']
            camera.update(position=[-1,1,0],look_at=[0,1,0],end_position=[1,1,0])
        self.reject(edit)

    def test_measured_alignment_joins_and_splits_within_measured_spans(self):
        from sound import align_strict
        words, timing = align_strict("lunchbox now", [('lunch',0,.2),('box',.2,.4),('now',.4,.7)], .8)
        self.assertEqual(words[0],['lunchbox',0,.4])
        self.assertEqual(timing,'whisper')
        words, _ = align_strict('lunch box',[('lunchbox',0,.4)],.5)
        self.assertEqual([words[0][1], words[-1][2]], [0, .4])
        self.assertLess(words[0][2], words[1][2])

    def test_measured_alignment_tolerates_mishearing_but_rejects_wrong_lines(self):
        from sound import align_strict
        heard = [('I',0,.1),('turn',.1,.3),('around',.3,.6),('and',.6,.7),('point',.7,.9),('it',.9,1.),('norazero',1.,1.6)]
        words, _ = align_strict('I turn around and point at Nora\u2019s zero.', heard, 1.8)
        self.assertEqual([w[0] for w in words][5:], ['at', 'Nora\u2019s', 'zero.'])
        self.assertEqual([words[5][1], words[7][2]], [.9, 1.6])
        self.assertTrue(all(type(v) is float for w in words for v in w[1:]))
        with self.assertRaises(ValueError):
            align_strict('I pass the stand.', [('we',0,.2),('left',.2,.4),('the',.4,.5),('house',.5,.8)], 1.)
        with self.assertRaises(ValueError):
            align_strict('I pass the stand.', heard[:0] + [('I',0,.1),('pass',.1,.3),('the',.3,.4),('stand',.4,.6),
                         ('you',.6,.7),('know',.7,.8),('what',.8,.9),('im',.9,1.)], 1.2)

    def test_measured_alignment_accepts_spoken_digits(self):
        from sound import align_strict
        words, _ = align_strict('My five, his twenty-one.', [('My',0,.2),('5,',.2,.4),('his',.4,.6),('21.',.6,.9)], 1.)
        self.assertEqual([w[0] for w in words], ['My','five,','his','twenty-one.'])
        with self.assertRaises(ValueError):
            align_strict('My five', [('My',0,.2),('6',.2,.4)], .5)

    def test_import_preflight_repairs_blocked_walk_and_rejects_impossible_one(self):
        import json
        from render_backend import preflight_manifest
        data = json.loads((Path(__file__).parent / 'fixtures' / 'manifest-v2-motion.json').read_text(encoding='utf-8'))
        leo = dict(data['beats'][3]['actors'][-1], position=[0.5, 0.45, -1.3])
        data['beats'][0]['actors'].append(leo)
        manifest, repairs, _ = preflight_manifest(CloudManifestV2.model_validate(data))
        self.assertEqual(len(repairs), 1)
        end = manifest.beats[0].actions[0].end_position
        self.assertGreater(end[2], -0.55)
        data['beats'][0]['actors'][-1] = dict(leo, position=[-0.4, 0.45, 0.6])
        with self.assertRaises(ValueError):
            preflight_manifest(CloudManifestV2.model_validate(data))

    def test_reach_requires_explicit_point(self):
        self.reject(lambda d: d['beats'][1]['actions'][0].update(reach_point=None))

    def test_prop_motion_unknown_object(self):
        self.reject(lambda d: d['beats'][1].update(prop_moves=[{
            'object_id':'missing','word_start':0,'word_end':1,
            'end_position':[1,1,1],'end_rotation_degrees':[0,90,0]}]))

    def test_timing_requires_exact_tokens(self):
        m = self.load()
        with self.assertRaisesRegex(ValueError, 'exactly match'):
            compile_timeline(m, [], audio_seconds=1)


if __name__ == '__main__':
    unittest.main()

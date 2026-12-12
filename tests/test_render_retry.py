import unittest
from types import SimpleNamespace
from unittest import mock

import cloud_story
import studio


def example_episode():
    raw = cloud_story.CHAT_SETUP_PROMPT[cloud_story.CHAT_SETUP_PROMPT.index('{\n  "stories"'):]
    story = cloud_story.parse_cloud_payload(raw)[0]
    with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
        episode, _ = cloud_story.compile_cloud_story(story, seconds=120, use_local_art=False)
    return episode


class RenderRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.episode = example_episode()

    def run_loop(self, reviews, rounds=3):
        renders, saves = [], []
        with mock.patch.object(studio, 'review_video', side_effect=reviews):
            result = studio.improve_render(self.episode, None, None, renders.append, saves.append, 120,
                                           lambda _msg: None, rounds=rounds)
        return result, renders, saves

    def test_cropped_shot_is_rerendered_until_clean(self):
        number = next(i for i, shot in enumerate(self.episode.shots, 1) if shot.camera != 'wide')
        bad = SimpleNamespace(notes=[f'Shot {number}: the character is cropped at the head'], reframe_shot=None, camera=None)
        good = SimpleNamespace(notes=[], reframe_shot=None, camera=None)
        (episode, notes, still_bad), renders, saves = self.run_loop([(bad, {number}), (good, {number})])
        self.assertFalse(still_bad)
        self.assertEqual(len(renders), 1)
        self.assertNotEqual(episode.shots[number - 1].camera, self.episode.shots[number - 1].camera)
        self.assertEqual(renders[0], saves[0])

    def test_defect_that_survives_every_round_is_reported(self):
        number = next(i for i, shot in enumerate(self.episode.shots, 1) if shot.blocking.cast == 'both') if any(
            shot.blocking.cast == 'both' for shot in self.episode.shots) else 1
        bad = SimpleNamespace(notes=[f'Shot {number}: the other character is missing'], reframe_shot=None, camera=None)
        (episode, notes, still_bad), renders, _ = self.run_loop([(bad, {number})] * 4)
        self.assertTrue(still_bad)
        cameras = {plan.shots[number - 1].camera for plan in renders}
        self.assertEqual(len(cameras), len(renders))  # never re-renders the same framing twice
        self.assertLessEqual(len(renders), 3)

    def test_taste_notes_do_not_trigger_rerenders(self):
        taste = SimpleNamespace(notes=['Shot 2: eye level rather than overhead'], reframe_shot=None, camera=None)
        (_, _, still_bad), renders, _ = self.run_loop([(taste, {2})])
        self.assertFalse(still_bad)
        self.assertEqual(renders, [])


class StrictGeometryTests(unittest.TestCase):
    piece = dict(shape='box', size=[.4, .3, .2], color='navy')

    def test_piled_geometry_rejects_the_import_with_its_story_named(self):
        raw = cloud_story.CHAT_SETUP_PROMPT[cloud_story.CHAT_SETUP_PROMPT.index('{\n  "stories"'):]
        import json
        data = json.loads(cloud_story.extract_json_text(raw))
        data['stories'][0]['hero_geometry'] = {'pieces': [dict(self.piece, position=[0, 0, .1])] * 6}
        with self.assertRaisesRegex(ValueError, r'Story 1 in ".+": hero_geometry is invalid'):
            cloud_story.parse_cloud_payload(json.dumps(data))

    def test_authored_geometry_replaces_local_art(self):
        raw = cloud_story.CHAT_SETUP_PROMPT[cloud_story.CHAT_SETUP_PROMPT.index('{\n  "stories"'):]
        import json
        data = json.loads(cloud_story.extract_json_text(raw))
        pieces = [dict(self.piece, position=[x * .3, 0, .1], color=c)
                  for x, c in zip(range(-2, 4), ('navy', 'gold', 'red', 'navy', 'white', 'teal'))]
        data['stories'][0]['hero_geometry'] = {'pieces': pieces}
        story = cloud_story.parse_cloud_payload(json.dumps(data))[0]
        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            episode, _ = cloud_story.compile_cloud_story(story, seconds=120, use_local_art=False)
        hero = episode.design.props[0]
        self.assertEqual([p.position for p in hero.pieces[:6]], [p['position'] for p in pieces])


if __name__ == '__main__':
    unittest.main()

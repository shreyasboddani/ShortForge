import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cloud_browser
import cloud_story
import media
import writer


SAMPLE_STORY = (
    'In this town, your shadow detaches when you skip doing something you hate. '
    'At the crosswalk, a banker walks fast while his shadow sits on the curb. '
    'On the sidewalk outside, joggers pass with empty cement behind their shoes. '
    'At the bakery, the clerk hands out bread while his shadow counts coins outside. '
    'My older brother Leo rides the morning bus with me every day. '
    'He sits across the aisle holding an old yellow bus pass with a red punch hole. '
    'The yellow bus rumbles past the corner market while I stare at the floor. '
    'Everyone says my shadow never leaves because I am too selfish to let go. '
    'Later in the school cafeteria, a kid laughs at my glued dark outline. '
    'The lunchroom trays clatter around us while I stare down at my milk carton. '
    'Leo steps beside me and slides the yellow bus pass across the table. '
    'After school we walk to the kitchen where tea boils on the stove. '
    'When we climb the harbor dock at dusk, the cold wind hits our jackets. '
    'Boats creak beside the timber pilings as gulls circle above the dark water. '
    'Inside the old lighthouse stairwell, Leo points down at my dark heels. '
    '"Your shadow never left because you keep showing up for everyone else," he says. '
    'I stare at the worn stairs beneath us and finally let my breath out. '
    'I grip the torn bus pass and step down the stairs ahead of him.'
)


class CloudHybridTest(unittest.TestCase):
    def test_extract_and_parse_cloud_payload(self):
        payload = json.dumps({
            'stories': [{
                'title': 'The Yellow Bus Pass',
                'rule': 'In this town, your shadow detaches when you skip doing something you hate.',
                'mark': 'shadow detaches',
                'mark_kind': 'aura',
                'left_mark': 'STILL',
                'left_color': 'cyan',
                'right_mark': 'GONE',
                'right_color': 'gold',
                'other_person': 'Leo, my older brother',
                'hero_prop': 'yellow bus pass',
                'places': ['Crosswalk', 'School Bus', 'Corner Bakery', 'School Cafeteria', 'Harbor Dock', 'Lighthouse Stairwell'],
                'script': SAMPLE_STORY,
            }]
        })
        wrapped = f'Here is the batch:\n```json\n{payload}\n```\nReady to download.'
        stories = cloud_story.parse_cloud_payload(wrapped)
        self.assertEqual(len(stories), 1)
        self.assertEqual(stories[0].title, 'The Yellow Bus Pass')

        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            episode, report = cloud_story.compile_cloud_story(stories[0], seconds=90)
        self.assertEqual(report['writer'], 'chatgpt-cloud')
        self.assertGreaterEqual(len(episode.sets), 15)
        place_names = ' '.join(s.name.lower() for s in episode.sets)
        self.assertIn('bus', place_names)
        self.assertIn('cafeteria', place_names)
        all_pieces = {p.kind for s in episode.sets for p in s.pieces}
        self.assertTrue({'bus_seat_row', 'cafeteria_table'} & all_pieces)

    def test_cloud_prompt_and_gpu_helpers(self):
        prompt = cloud_story.build_batch_prompt(count=10, seconds=120, theme='bakery and bus')
        self.assertIn('10', prompt)
        self.assertIn('bakery and bus', prompt)
        self.assertIn('JSON', prompt)
        self.assertGreaterEqual(media.render_workers(), 1)
        self.assertIsInstance(media.gpu_args(), tuple)
        self.assertIn('ShortForge Content Generator', cloud_browser.DEFAULT_CHAT)
        for phrase in ('@PlotMisprint', 'Zero Mark', 'Footsteps', 'Upside-Down Town', '415 to 465',
                       '"stories"', 'School Bus', 'School Cafeteria', '1.20x', 'ANTI-COLLISION',
                       'STRICTLY BANNED WORDS'):
            self.assertIn(phrase, cloud_story.CHAT_SETUP_PROMPT)
        # Verify the embedded gold-standard JSON example inside CHAT_SETUP_PROMPT parses & compiles cleanly
        ex_json = cloud_story.CHAT_SETUP_PROMPT[cloud_story.CHAT_SETUP_PROMPT.index('{\n  "stories"'):]
        example_stories = cloud_story.parse_cloud_payload(ex_json)
        self.assertEqual(len(example_stories), 1)
        self.assertGreaterEqual(len(example_stories[0].script.split()), 410)
        self.assertLessEqual(len(example_stories[0].script.split()), 470)
        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            ex_ep, ex_rep = cloud_story.compile_cloud_story(example_stories[0], seconds=120)
        self.assertEqual(ex_rep['writer'], 'chatgpt-cloud')
        self.assertGreaterEqual(len(ex_ep.sets), 20)
        doc_md = (Path(__file__).resolve().parents[1] / 'docs' / 'CLOUD_MASTER_PROMPT.md').read_text(encoding='utf-8')
        self.assertIn(cloud_story.CHAT_SETUP_PROMPT, doc_md)
        self.assertIn('bus', writer.place_words('School Bus'))
        self.assertIn('gym', writer.place_words('School Gym'))
        with mock.patch.object(cloud_browser, 'discover_chrome_profiles',
                               return_value=[('Profile 3', 'Work [Profile 3]'), ('Default', 'Your Chrome [Default]')]):
            self.assertEqual(cloud_browser.resolve_chrome_profile('Shreyas(Work)'), 'Profile 3')
            self.assertEqual(cloud_browser.resolve_chrome_profile('Work'), 'Profile 3')


if __name__ == '__main__':
    unittest.main()

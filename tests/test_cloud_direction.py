import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cloud_direction import lighting, sync_marks
from cloud_story import CloudBeat, CloudPlace, _align_cloud_beats, split_prop_exchanges
from story import RuleLook, design_any_prop, design_unseen_props_and_sets


def timeline(lines, hints=None):
    rule = RuleLook(kind='label', left={'text': '48', 'color': 'red'}, right={'text': '6', 'color': 'blue'},
                    crowd={'text': '1', 'color': 'white'}, changed={'text': '50', 'color': 'red'}, changed_side='left')
    shots = [dict(text=line, blocking={'cast': 'left', 'marks': []}, actor='left', action='look', camera='wide') for line in lines]
    sync_marks(shots, _align_cloud_beats(lines, hints or []), SimpleNamespace(rule=rule, other='Ava'))
    return [[(c['side'], c['text'], c['word']) for c in s['blocking']['marks']] for s in shots]


class CloudDirectionTests(unittest.TestCase):
    def test_prompt_memory_is_bounded_and_omits_script(self):
        import json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from cloud_story import recent_cloud_ideas, build_batch_prompt

        with TemporaryDirectory() as d:
            folders = [Path(d) / str(i) for i in range(5)]
            for folder, title in zip(folders, ('First', 'First', 'Next', 'Last')):
                folder.mkdir()
                (folder / 'episode.json').write_text(json.dumps(dict(
                    version=2, title=title, logline='Visible premise', shots=['Secret script'])))
            recent = recent_cloud_ideas([folders[4], *folders], limit=2)
            self.assertEqual(list(recent), ['First', 'Next'])
            with patch('manifest_prompt.strict_cloud_enabled', return_value=False):
                prompt = build_batch_prompt(recent=recent)
                self.assertIn('Visible premise', prompt)
                self.assertNotIn('Secret script', prompt)
                self.assertIn('"mark_word":', prompt)

    def test_scores_advance_independently_at_the_spoken_word(self):
        frames = timeline(['I find six ticket numbers.', 'My number changes to forty-nine.',
                           "Above Mom's head, six changes to twelve.", 'I see six seats.',
                           'Forty-nine turns into fifty.', 'I leave.'])
        self.assertEqual(frames[0], [('left', '48', 0), ('right', '6', 0)])
        self.assertIn(('left', '49', 5), frames[1])
        self.assertIn(('right', '12', 7), frames[2])
        self.assertEqual(frames[3], [('left', '49', 0), ('right', '12', 0)])
        self.assertIn(('left', '50', 4), frames[4])
        self.assertEqual(frames[5], [('left', '50', 0), ('right', '12', 0)])

    def test_no_count_from_inventory_or_unrelated_numbers(self):
        self.assertEqual(timeline(['I have two pens.', 'I wait five days.', 'I count six bags.']), [[], [], []])
        self.assertIn(('left', '7', 5), timeline(['My number turns to seven.'])[0])
        self.assertIn(('left', '1', 7), timeline(['My zero turns into a gold one.'])[0])

    def test_manual_word_cues_and_false_actor(self):
        line = 'I see a new tag, BIRD.'
        cues = timeline([line], [CloudBeat(line=line, right_mark='BIRD', mark_word='BIRD')])
        self.assertIn(('right', 'BIRD', 6), cues[0])

    def test_combined_sentence_favors_exchange(self):
        a = CloudBeat(line='Ava waits by the last stall.', action='point')
        b = CloudBeat(line='She hands me my eraser.', action='give', actor='right')
        self.assertEqual(_align_cloud_beats([a.line + ' ' + b.line], [a, b]), [(b, True)])

    def test_two_props_get_two_images(self):
        line = 'I set my flashlight down and hold up a paper shape.'
        beat = CloudBeat(line=line, extra_prop='paper rabbit')
        lines = [line]
        split_prop_exchanges(lines, [beat], 'mini flashlight')
        self.assertEqual(' '.join(lines), line)
        self.assertEqual(_align_cloud_beats(lines, [beat]), [(beat, True), (beat, False)])

    def test_lighting_from_written_brief(self):
        for phrase, phase in [('Moonlit steps', 'night'), ('Sunny light from the east', 'day'), ('Sunset', 'dawn')]:
            self.assertEqual(lighting(CloudPlace(name='Pier', lighting=phrase)), phase)

    def test_bad_sculpt_and_named_secondary(self):
        bad = design_any_prop('toy', 'red toy')
        for piece in bad.props[0].pieces:
            piece.position = [.5, .5, .5]
        with patch('story.design_episode', return_value=bad):
            art = design_unseen_props_and_sets('fake', 'purple eraser', 'cloud shape', '', {},
                                                [{'name': 'wooden ruler', 'looks_like': 'long wood ruler'}])
        self.assertEqual([p.name for p in art.props], ['purple eraser', 'wooden ruler'])
        self.assertEqual({p.color for p in art.props[0].pieces}, {'purple'})
        self.assertGreater(len({tuple(p.position) for p in art.props[0].pieces}), 1)

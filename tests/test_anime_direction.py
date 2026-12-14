import json
import unittest

import anime_cloud as ac
import anime_direction as d


def shot(action, place='set_1', text=''):
    return {'action': action, 'text': text, 'blocking': {'location': place}}


class Beat:
    def __init__(self, line, place=''): self.line, self.place = line, place


class Direction(unittest.TestCase):
    def test_defaults_hook_powers_place_changes_and_reveal(self):
        shots = [shot('look'), shot('cast'), shot('nod', 'set_2'), shot('ponder', 'set_2', 'It pushes air, not heat.'),
                 shot('celebrate', 'set_2')]
        beats = [(Beat('a', 'hall'), True), (Beat('b', 'hall'), True), (Beat('c', 'yard'), True), (None, False)]
        plan = d.plan(shots, beats, {}, 'It pushes air, not heat.')
        self.assertEqual(len(plan), 5)
        self.assertEqual(plan[1]['transition'], 'cut')
        self.assertEqual((plan[0]['move'], plan[0]['transition'], plan[0]['intensity']), ('crash_zoom', 'flash', 5))
        self.assertIn('shockwave', plan[1]['fx'])
        self.assertIn('charge', plan[1]['sfx'])
        self.assertEqual(plan[2]['transition'], 'whip')
        self.assertEqual((plan[3]['move'], plan[3]['intensity']), ('push_in', 5))
        self.assertIn('swell', plan[4]['sfx'])
        for item in plan:
            self.assertIn(item['move'], d.MOVES)
            self.assertTrue(set(item['fx']) <= set(d.FX) and set(item['sfx']) <= set(d.SFX))
            self.assertLessEqual(max(len(item['fx']), len(item['sfx'])), 3)

    def test_writer_direction_wins_on_its_beats_first_shot_only(self):
        told = {'Go.': dict(move='orbit', fx=['petals'], sfx=[], transition='', intensity=0)}
        plan = d.plan([shot('look')] * 3, [(Beat('Go.'), True), (Beat('Go.'), False), (None, False)], told)
        self.assertEqual((plan[0]['move'], plan[0]['fx'], plan[0]['transition']), ('orbit', ['petals'], 'flash'))
        self.assertEqual((plan[1]['move'], plan[1]['fx']), ('push_in', []))  # the auto default, not the writer's

    def test_gold_storyboard_validates_and_bad_values_reject(self):
        story = ac.AnimePackage.model_validate(ac.GOLD).stories[0]
        self.assertTrue(all(b.move and b.intensity for b in story.beats))
        bad = json.loads(json.dumps(ac.GOLD))
        bad['stories'][0]['beats'][0]['move'] = 'zoom_fast'
        with self.assertRaises(Exception):
            ac.AnimePackage.model_validate(bad)


if __name__ == '__main__':
    unittest.main()

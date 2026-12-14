"""Anime threats and villains reach the screen: forms from the profile, villains from the script, staged shots."""
import unittest

import anime_cloud as A
import anime_direction as D
import anime_universe as U


def shot(text, camera='left', cast='left'):
    return {'text': text, 'camera': camera, 'actor': 'left', 'action': 'look',
            'blocking': {'cast': cast, 'creature': 'none', 'object': 'none'}}


class Hint:
    def __init__(self, line, place):
        self.line, self.place = line, place


class ThreatTest(unittest.TestCase):
    def test_forms_and_people(self):
        self.assertEqual(D.form_for("a noble's runaway spell"), 'vortex')
        self.assertEqual(D.form_for('magic beast from a dungeon'), 'beast')
        self.assertEqual(D.form_for('entrance exam'), 'none')
        self.assertTrue(D.is_person('rival gang'))
        self.assertFalse(D.is_person("a noble's runaway spell"))  # a thing a person made, not the person
        self.assertEqual(D.find_villain(["A noble's cleaning spell is sucking everything in."], ['spell']),
                         ('the noble', 'spell'))
        self.assertEqual(D.find_villain(['The dragon roars.'], ['dragon']), (None, None))

    def test_gold_story_stages_the_bubble_and_the_noble(self):
        p = U.load_profile(A.GOLD['universe_id'])
        s = A.inherit(A.AnimePackage.model_validate(A.GOLD).stories[0], p)
        snap = A.snapshot(s, p)
        self.assertEqual(snap['threat_look']['shape'], 'vortex')
        self.assertIn('bubble', snap['threat_look']['words'])
        self.assertEqual(snap['villain']['name'], 'the noble')

    def test_profile_form_wins_over_the_classic_word_guess(self):
        from unittest import mock
        p = U.load_profile(A.GOLD['universe_id'])
        s = A.inherit(A.AnimePackage.model_validate(A.GOLD).stories[0], p)
        snap = A.snapshot(s, p)
        guess = {'name': 'the monster', 'shape': 'blob', 'color': 'black'}  # "black magic beast" read as a blob
        with mock.patch.object(A.C.W, 'show_threat', return_value=guess):
            ep, _ = A.C.compile_cloud_story(s, mode='anime_drama', anime=snap, use_local_art=False)
        self.assertEqual(ep.creature.shape, snap['threat_look']['shape'])

    def test_stage_shows_threat_until_beaten_and_lets_the_villain_act(self):
        lines = ['We walk to the plaza.', "A noble's spell makes a huge bubble.", 'Everything slides toward it.',
                 'I aim at the stitching.', 'The noble stops his spell.', 'We walk home.']
        places = ['Road', 'Plaza', 'Plaza', 'Plaza', 'Plaza', 'Road']
        shots = [shot(t) for t in lines]
        plan = [{} for _ in shots]
        anime = {'threat_look': {'name': 'Wash Spin', 'shape': 'vortex', 'color': 'purple', 'words': 'bubble',
                                 'later': 'spell'},
                 'villain': {'name': 'the noble', 'aura': 'purple'}}
        self.assertTrue(D.stage(shots, [(Hint(t, p), True) for t, p in zip(lines, places)], plan, anime))
        self.assertEqual([s['blocking']['creature'] for s in shots],
                         ['none', 'attack', 'attack', 'attack', 'still', 'none'])
        self.assertEqual(shots[1]['camera'], 'two')     # a named threat opens a close shot up
        self.assertEqual(shots[3]['camera'], 'left')    # it stays on screen without stealing the close-up
        self.assertEqual((shots[4]['actor'], shots[4]['blocking']['featured']), ('right', 'VIOLET'))
        self.assertEqual(plan[5].get('on_screen'), [])

    def test_name_modifiers_do_not_summon_it_and_it_can_leave(self):
        lines = ['In this kingdom, every magic attribute casts spells.', 'I cast a bright dot.',
                 'We hurry into the ancient dungeon hall.', 'A black magic beast bursts across the doorway.',
                 'I crouch as the water retreats.', 'The beast flies into the clouds.', 'We walk home.']
        places = ['Hall', 'Hall', 'Dungeon', 'Dungeon', 'Dungeon', 'Dungeon', 'Road']
        shots = [shot(t) for t in lines]
        anime = {'threat_look': {'name': 'magic beast from a dungeon', 'shape': 'beast', 'color': 'black',
                                 'words': 'beast|monster', 'later': ''}}
        self.assertTrue(D.stage(shots, [(Hint(t, p), True) for t, p in zip(lines, places)], [{} for _ in shots], anime))
        self.assertEqual([s['blocking']['creature'] for s in shots],
                         ['none', 'none', 'none', 'attack', 'attack', 'still', 'none'])

    def test_head_tags_pop_in_only_where_the_story_is_about_them(self):
        lines = ['In this gym, every player wears a tag.', 'Riku points at my cabbage.', 'My rank drops to C4.',
                 'We walk home.', 'The maid waits.', 'I smile.']
        shots = [shot(t) for t in lines]
        shots[4]['blocking']['featured'] = 'RANK'
        shots[5]['blocking']['rule'] = 'changed'
        rule = {'kind': 'label', 'left': {'text': 'L7'}, 'right': {'text': 'C4'}, 'crowd': {'text': 'MAID'}}
        D.tags(shots, rule)
        self.assertEqual([s['blocking'].get('rule', 'shown') for s in shots],
                         ['shown', 'hidden', 'shown', 'hidden', 'shown', 'changed'])
        villain = [shot('The rival grins.')]
        villain[0]['blocking']['featured'] = 'VIOLET'
        D.tags(villain, rule, {'name': 'the rival'})
        self.assertEqual(villain[0]['blocking']['featured'], 'RIVAL')  # not the glow colour as a tag
        self.assertTrue(D.acts('the rival', 'I mount my bike as the rival challenges our Sprinter.'))
        self.assertTrue(D.acts('the noble', 'The noble stops his spell.'))
        self.assertFalse(D.acts('the rival', 'We finish well behind the rival.'))
        self.assertFalse(D.acts('the rival', "I pass the rival's bike."))
        aura = [shot('x')]
        D.tags(aura, {'kind': 'aura'})
        self.assertNotIn('rule', aura[0]['blocking'])  # Classic-style aura and trail worlds are untouched


if __name__ == '__main__':
    unittest.main()

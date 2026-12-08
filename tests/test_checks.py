import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import checks  # noqa: E402
import writer  # noqa: E402
from test_writer import production  # noqa: E402


def shot(text, actor='left', cast='left', camera='wide', action='look', obj='none'):
    return {'camera': camera, 'speaker': 'narrator', 'actor': actor, 'action': action, 'expression': 'neutral',
            'prop': 'none', 'sign': 'NONE', 'text': text,
            'blocking': {'location': 'set_1', 'light': 'night', 'cast': cast, 'object': obj, 'state': 'rest',
                         'sound': 'wind', 'hold': .06, 'seated': None, 'transition': 'cut', 'crowd': 0,
                         'rule': 'shown'}}


class ChecksTest(unittest.TestCase):
    def setUp(self):
        self.prod = writer.Production.model_validate(writer.sanitize_production(production()))

    def test_the_monster_is_on_screen_until_it_is_beaten(self):
        shots = [shot('In this town, everyone glows.'), shot('I run to the square where the Mercury Shadow crashes in.'),
                 shot('The monster beats Theo aside.', camera='right'), shot('It pools around his boots.'),
                 shot('I press my palm on it and it turns into a rusted statue.'), shot('I go home.')]
        look = writer.show_threat(shots, self.prod)
        self.assertEqual(look, {'name': 'Mercury Shadow', 'shape': 'blob', 'color': 'silver'})
        self.assertEqual([s['blocking'].get('creature', 'none') for s in shots],
                         ['none', 'attack', 'attack', 'attack', 'still', 'none'])
        self.assertIn(shots[2]['camera'], ('low', 'wide'))  # never a close-up that leaves the monster out
        self.assertIsNone(writer.show_threat([shot('I felt like a monster.'), shot('I go home.')], self.prod))

    def test_places_get_their_own_horizon_and_pieces(self):
        self.assertEqual(writer.backdrop_for('scrapyard corner'), 'yard')
        self.assertEqual(writer.backdrop_for('town square battle spot'), 'ruins')
        self.assertEqual(writer.backdrop_for('academy training yard'), 'walls')
        self.assertEqual(writer.backdrop_for('maple street'), 'houses')
        self.assertNotEqual(writer.backdrop_for('the old quarry'), 'houses')
        sets = writer.sanitize_sets([
            {'name': 'Scrapyard Corner', 'kind': 'exterior', 'floor': 'dirt', 'walls': 'gray', 'backdrop': 'houses',
             'mood': 'gloomy', 'pieces': [{'kind': 'house', 'spot': 'center', 'color': 'wood', 'text': ''},
                                          {'kind': 'mailbox', 'spot': 'back_left', 'color': 'wood', 'text': ''}]},
            {'name': 'Armory Hall', 'kind': 'interior', 'floor': 'wood', 'walls': 'red', 'backdrop': 'none',
             'mood': 'warm', 'pieces': [{'kind': 'rug', 'spot': 'center', 'color': 'red', 'text': ''},
                                        {'kind': 'picture_frame', 'spot': 'back_left', 'color': 'wood', 'text': ''}]}])
        yard, hall = ([p['kind'] for p in s['pieces']] for s in sets)
        self.assertEqual(sets[0]['backdrop'], 'yard')
        self.assertEqual(yard[0], 'scrap_pile')
        self.assertNotIn('house', yard)
        self.assertEqual(hall[0], 'weapon_rack')
        self.assertFalse({'rug', 'picture_frame'} & set(hall))
        self.assertEqual(sets[1]['floor'], 'stone')

    def test_shot_fixes_never_override_the_words(self):
        shots = [shot('In this town, everyone glows.'), shot('I go to the scrapyard alone.'),
                 shot('Theo runs to the gate.', actor='right', cast='right', action='run')]
        fixes = [checks.ShotFix(shot=2, problem='x', on_screen='other', action='sit'),  # "I" line stays mine
                 checks.ShotFix(shot=3, problem='x', on_screen='narrator'),  # Theo's line keeps Theo
                 checks.ShotFix(shot=2, problem='x', prop_shown=True)]
        checks.apply_shot_fixes(shots, fixes, self.prod, True, None, None)
        self.assertEqual((shots[1]['actor'], shots[1]['blocking']['cast']), ('left', 'left'))
        self.assertNotEqual(shots[1]['action'], 'sit')  # no sitting without the words
        self.assertEqual(shots[1]['blocking']['object'], 'custom_a')
        self.assertEqual(shots[2]['actor'], 'right')

    def test_a_flagged_still_gets_a_camera_that_can_work(self):
        two = shot('Theo and I talk.', cast='both', camera='left')
        alone = shot('I wait.', camera='wide')
        self.assertEqual(checks.new_camera(two, checks.StillCheck(shot=1, ok=False, problem='missing_person'), set()),
                         'two')
        self.assertEqual(checks.new_camera(alone, checks.StillCheck(shot=1, ok=False, problem='missing_person',
                                                                     camera='two'), set()), 'left')
        self.assertIsNone(checks.new_camera(alone, checks.StillCheck(shot=1, ok=False, problem='missing_prop'),
                                            {'left'}))

    def test_code_judges_what_the_vision_model_saw(self):
        from story import Shot
        look = checks.StillLook(people=1, monster_visible=False, small_object_in_hand=False, too_dark=False,
                                view_blocked=False)
        alone = Shot.model_validate(shot('I wait.', camera='wide'))
        both = Shot.model_validate(shot('Theo and I talk.', cast='both', camera='two'))
        close = Shot.model_validate(shot('Theo and I talk.', cast='both', camera='left'))
        self.assertEqual(checks.still_problems(look, alone, None), [])
        self.assertEqual(checks.still_problems(look, both, None), ['missing_person'])
        self.assertEqual(checks.still_problems(look, close, None), [])  # a close-up shows one face
        beast = shot('The monster roars.')
        beast['blocking']['creature'] = 'attack'
        self.assertEqual(checks.still_problems(look, Shot.model_validate(beast), {'name': 'the monster'}),
                         ['missing_monster'])

    def test_shot_fixes_preserve_valid_shot_and_new_camera_avoids_triples(self):
        shots = [shot('In this town, everyone glows.', camera='wide'),
                 shot('I hand Theo the key.', actor='left', cast='both', camera='two', action='give', obj='custom_a'),
                 shot('I sit on the bench.', actor='left', cast='left', camera='wide', action='sit'),
                 shot('I look around.', actor='left', cast='left', camera='wide', action='look')]
        shots[2]['blocking']['seated'] = 'left'
        fixes = [checks.ShotFix(shot=2, problem='x', on_screen='narrator'),
                 checks.ShotFix(shot=3, problem='x', on_screen='other')]
        checks.apply_shot_fixes(shots, fixes, self.prod, True, None, None)
        from story import Shot
        for s in shots:
            Shot.model_validate(s)
        # Candidate 'wide' at index 3 would create 3 consecutive ('set_1', 'wide', 'left') across indices 1..3
        triple_shots = [shot('A', camera='wide'), shot('B', camera='wide'),
                        shot('C', camera='left'), shot('D', camera='overhead')]
        cam = checks.new_camera(triple_shots[2], checks.StillCheck(shot=3, ok=False, problem='too_dark'),
                                {'left'}, triple_shots, 2)
        self.assertEqual(cam, 'low')

    def test_figurative_monster_lines_do_not_spawn_creature(self):
        shots = [shot('In this town, shadows glow.'),
                 shot('Everyone assumes these prints belong to monsters.'),
                 shot('She thinks it makes them monsters in the dark.'),
                 shot("I don't see monsters anymore."),
                 shot('Theo smiled by the door.')]
        self.assertIsNone(writer.show_threat(shots, self.prod))

    def test_follow_camera_never_survives_non_moving_action(self):
        follow = shot('I stare at the locked door.', camera='follow', action='walk')
        shots = [shot('In this town, shadows glow.'), follow]
        writer.trust_the_line(shots)
        self.assertEqual(shots[1]['action'], 'look')
        self.assertNotEqual(shots[1]['camera'], 'follow')
        follow2 = shot('I stare at the locked door.', camera='follow', action='ponder')
        writer.enforce_coverage([shot('In this town, shadows glow.'), follow2])
        from story import Shot
        Shot.model_validate(follow2)


if __name__ == '__main__':
    unittest.main()

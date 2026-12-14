"""Typed world events: the line's ball, door-screen-bell chain or portions become a strict, timed plan."""
import unittest

import anime_events as E


def shot(text, place='Gym', actor='left'):
    return {'text': text, 'actor': actor, 'blocking': {'location': place, 'cast': 'left', 'object': 'none'}}


def one(text):
    events, issues = E.plan([shot(text)])
    return events[0], issues


class PlanTest(unittest.TestCase):
    def test_receive_answers_a_far_ball_and_goes_near_the_net(self):
        (e,), _ = one('I drop under the first ball, but my receive goes near the net.')
        self.assertEqual((e['type'], e['actor'], e['origin'], e['target'], e['receive'], e['ordinal']),
                         ('ball', 'left', 'far', 'net', True, 1))
        self.assertEqual(e['contact']['word'], 'receive')

    def test_untouched_winner_crosses_to_the_far_side(self):
        (e,), _ = one('I rise from the floor as the winning ball lands on the other side.')
        self.assertEqual((e['contact'], e['origin'], e['target'], e['result']), (None, 'near', 'far', 'point'))
        self.assertEqual(e['land']['word'], 'lands')

    def test_serve_landing_on_our_side_starts_with_the_hitter(self):
        (e,), _ = one('I serve, and the ball lands on our side.')
        self.assertEqual((e['origin'], e['target']), ('near', 'near'))

    def test_negated_unreal_and_quoted_lines_stage_nothing(self):
        for text in ('No ball lands yet.', 'If the ball lands out, we lose.', 'She yells "the ball lands!" at me.',
                     'One door stays shut, and the wind never pushes the screen.'):
            self.assertEqual(one(text)[0], [], text)

    def test_chain_counts_doors_and_rings_the_bell(self):
        (e,), _ = one('The deliveries open two doors, and the moving air pushes the screen into the bell.')
        self.assertEqual((e['type'], e['doors'], e['target'], e['contact']), ('chain', 2, 'bell', True))
        self.assertEqual((e['open']['word'], e['push']['word']), ('open', 'pushes'))

    def test_chain_without_a_bell_is_a_failed_control(self):
        (e,), _ = one('The door opens, and the draft pushes the screen.')
        self.assertEqual((e['doors'], e['target'], e['contact']), (1, None, False))

    def test_portions_count_and_cap(self):
        for text, n in (('I press the last fold into place, finishing three portions before the bell.', 3),
                        ('I fold one dumpling shut.', 1), ('We finish 5 plates.', 5)):
            (e,), _ = one(text)
            self.assertEqual((e['type'], e['count']), ('portions', n), text)
        events, issues = one('I fold twelve dumplings before dawn.')
        self.assertEqual(events, [])
        self.assertIn('at most 8', issues[0])

    def test_repeated_word_cues_the_right_occurrence(self):
        (e,), _ = one('The ball lands short, then the second ball lands on the other side.')
        self.assertEqual((e['land']['n'], e['target']), (2, 'far'))  # the clause that names the side owns the cue
        words = [['the', .1, .2], ['ball', .2, .3], ['lands', 1.0, 1.2], ['lands', 2.0, 2.2]]
        self.assertEqual(E.frame_of({'word': 'lands', 'n': 2, 'lead': 0}, words, 120, .5), 61)
        self.assertEqual(E.frame_of({'word': 'lands', 'n': 3, 'lead': 0}, words, 120, .5), 60)  # unaligned: default

    def test_state_carries_in_a_place_and_resets_on_a_new_one(self):
        shots = [shot('The ball lands on the other side.'), shot('I receive the ball near the net.'),
                 shot('I receive the ball near the net.', place='Street')]
        events, _ = E.plan(shots)
        self.assertEqual(events[1][0]['before'], {'at': 'far', 'airborne': False})
        self.assertEqual(events[2][0]['before'], {})

    def test_a_ball_in_play_carries_bare_contact_verbs_in_the_same_place(self):
        line = 'Hana reaches for my pass, and our spiker meets a towering block.'
        events, _ = E.plan([shot('I drop under the first ball, and my receive goes near the net.'), shot(line),
                            shot(line, place='Street'), shot('We pass the bakery.')])
        self.assertEqual(events[1][0]['contact']['word'], 'pass')
        self.assertEqual((events[2], events[3]), ([], []))  # a new place, or no ball yet: a pass is just a word
        events, _ = E.plan([shot('I serve the ball.', place='set_1'), shot(line, place='set_2')], ['gym', 'gym'])
        self.assertEqual(events[1][0]['type'], 'ball')  # the story's place name, not the per-shot set id
        self.assertEqual(one('Hana sets the ball on the shelf and asks me to rest.')[0], [])

    def test_generic_reported_and_modal_lines_stage_nothing(self):
        for text in ('In our league, every dropped ball costs a point, and sets need a two-point lead.',
                     'Hana points at the court, explaining where a good pass starts.',
                     'I sit down and admit to Hana that my passes are trapping her.',
                     'I call to Hana, asking her to trust me with the next receive.',
                     'I can change where our attack begins by changing the angle of my receive.'):
            self.assertEqual(one(text)[0], [], text)

    def test_a_scoring_set_is_not_a_touch_and_the_stands_are_out(self):
        events, _ = E.plan([shot('I serve the ball.'), shot('We lose that practice set by six points.'),
                            shot('It is a service ace, and we win the set.'), shot('Kaede sets our wing spiker.')])
        self.assertEqual((events[1], events[2]), ([], []))
        self.assertEqual(events[3][0]['contact']['word'], 'sets')  # the verb still is one
        (e,), _ = one('This one dips short, their libero dives, and the ball bounces off his forearm into the stands.')
        self.assertEqual((e['origin'], e['target']), ('near', 'out'))  # our serve, knocked out off their libero

    def test_misreads_from_the_fixture_lines(self):
        events, _ = E.plan([shot('I serve the ball.'), shot('Our spiker lands a hit, and our blocker stops the return.')])
        self.assertIsNone(events[1][0]['land'])  # "lands a hit" scores, it is not the ball touching down
        (e,), _ = one('I drop for the spike, but my pass sails away from Hana.')
        self.assertEqual((e['receive'], e['origin'], e['target']), (True, 'far', 'out'))
        (e,), _ = one('The serve arrives, and I angle my joined arms toward Hana.')
        self.assertEqual((e['receive'], e['origin'], e['actor']), (True, 'far', 'left'))
        (e,), _ = one('I drop for my receive, but the ball shoots toward the doors.')
        self.assertEqual(e['target'], 'out')
        events, _ = E.plan([shot('I serve the ball.'), shot('Hana reaches for my pass.', actor='right')])
        self.assertEqual(events[1][0]['actor'], 'right')  # Hana's touch, though the clause says "my"

    def test_doorway_and_a_weak_brush_of_the_bell(self):
        (e,), _ = one('Mei Ren opens the doorway, and the silk screen swings in the breeze.')
        self.assertEqual((e['doors'], e['target'], e['contact']), (1, None, False))
        (e,), _ = one('The screen brushes the bell, but barely moves it with one door open.')
        self.assertEqual((e['doors'], e['target'], e['contact'], e['weak']), (1, 'bell', True, True))

    def test_times_are_ordered_and_shift_moves_them(self):
        words = [['receive', 1.5, 1.8], ['net', 2.0, 2.2]]
        ball = {'type': 'ball', 'contact': {'word': 'receive', 'n': 1, 'lead': 0}, 'land': None}
        self.assertEqual(E.times(ball, words, 93)['contact'], 46)
        self.assertEqual(E.times({**ball, 'shift': 8}, words, 93)['contact'], 54)
        both = {**ball, 'land': {'word': 'net', 'n': 1, 'lead': 0}}
        t = E.times(both, words, 93)
        self.assertGreaterEqual(t['land'], t['contact'] + 14)
        chain = {'type': 'chain', 'open': None, 'push': {'word': 'x', 'n': 1, 'lead': 0}, 'contact': True}
        t = E.times(chain, [], 126)
        self.assertEqual(t['hit'], t['push'] + 9)
        early = {'type': 'portions', 'finish': {'word': 'press', 'n': 1, 'lead': 0}}
        self.assertEqual(E.times(early, [['press', .1, .3]], 120)['finish'], 22)  # room for the reach
        self.assertEqual(E.times({**ball, 'contact': {'word': 'x', 'n': 1}}, [['x', 0, .1]], 93)['contact'], 18)
        t = E.times({'type': 'portions', 'finish': None}, [], 120)
        self.assertLess(t['reach'], t['finish'])
        self.assertLess(t['finish'], t['clear'])

    def test_validate_rejects_malformed_plans(self):
        good = {'type': 'portions', 'id': 's1-portions', 'count': 3, 'finish': {'word': 'press', 'n': 1}}
        self.assertEqual(E.validate([good]), [good])
        for bad in ({**good, 'type': 'explosion'}, {**good, 'count': 0}, {**good, 'count': 9},
                    {**good, 'finish': {'word': 'Press!', 'n': 1}}, {**good, 'finish': {'word': 'press', 'n': 0}},
                    {'type': 'ball', 'id': 'b', 'origin': 'sky', 'target': 'far'},
                    {'type': 'chain', 'id': 'c', 'doors': 3}):
            with self.assertRaises(ValueError, msg=bad):
                E.validate([bad])
        with self.assertRaises(ValueError):
            E.validate([good, dict(good)])  # duplicate id

    def test_ballistic_reaches_its_target(self):
        p0, p1, T = (0, 0, 1), (2, 3, .1), .8
        v = E.ballistic(p0, p1, T)
        end = [a + b * T + (-.5 * 9.8 * T * T if k == 2 else 0) for k, (a, b) in enumerate(zip(p0, v))]
        for got, want in zip(end, p1):
            self.assertAlmostEqual(got, want)


class CompileTest(unittest.TestCase):
    def test_compile_attaches_events_and_drops_the_generic_prop(self):
        import anime_cloud as A
        import anime_universe as U
        p = U.load_profile(A.GOLD['universe_id'])
        s = A.inherit(A.AnimePackage.model_validate(A.GOLD).stories[0], p)
        line = 'I press the last fold into place, finishing three portions before the bell.'
        s = s.model_copy(update={'script': s.script.replace("That's the first spell on my very first page.", line)})
        ep, _ = A.C.compile_cloud_story(s, mode='anime_drama', anime=A.snapshot(s, p), use_local_art=False)
        found = [(i, e['type']) for i, row in enumerate(ep.anime['shot_direction']) for e in row.get('events', [])]
        self.assertIn((1, 'portions'), found)
        self.assertEqual(ep.shots[1].blocking.object, 'none')

    def test_anime_helper_code_reaches_the_picture_cache_key_only_for_anime(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        import anime_cloud as A
        import anime_universe as U
        import media
        from story import Episode
        read_json = media.read_json
        p = U.load_profile(A.GOLD['universe_id'])
        s = A.inherit(A.AnimePackage.model_validate(A.GOLD).stories[0], p)
        anime, _ = A.C.compile_cloud_story(s, mode='anime_drama', anime=A.snapshot(s, p), use_local_art=False)
        classic = Episode.model_validate(read_json(media.ROOT / 'episodes/hold-it-for-me.json'))
        sign = lambda ep: media.shot_signature(ep, ep.shots[0], 0, 'preview', 'cpu')
        with tempfile.TemporaryDirectory() as folder:
            helper = Path(folder) / 'events.py'
            helper.write_text('A = 1')
            with mock.patch.object(media, 'ANIME_HELPERS', (helper,)):
                before, plain = sign(anime), sign(classic)
                helper.write_text('A = 2')
                self.assertNotEqual(sign(anime), before)
                self.assertEqual(sign(classic), plain)



class SoundTest(unittest.TestCase):
    def test_staged_events_sound_on_their_frames(self):
        import numpy as np
        import sound
        staged = [{'id': 's1-ball', 'times': {'contact': 10, 'land': 40}},
                  {'id': 's1-chain', 'times': {'open': 5, 'hit': 30}, 'doors_open': 2, 'strikes': [30, 41], 'weak': False},
                  {'id': 's2-chain', 'times': {'open': None, 'hit': None}, 'doors_open': 0, 'strikes': []}]
        kinds = sound.event_sounds(staged)
        self.assertEqual([(k, f) for k, f, _ in kinds],
                         [('ball_hit', 10), ('ball_land', 40), ('door', 5), ('door', 7), ('bell', 30), ('bell', 41)])
        silent = np.zeros(sound.RATE * 2, '<i2').tobytes()
        out = np.frombuffer(sound.anime_sfx(silent, {}, 1, False, staged[:1]), '<i2')
        step = sound.RATE // sound.FPS
        self.assertEqual(len(out), sound.RATE * 2)
        self.assertFalse(out[:9 * step].any())  # nothing before the contact frame
        self.assertTrue(out[9 * step:10 * step].any())
        self.assertEqual(sound.anime_sfx(silent, {}, 1, False, None), silent)


if __name__ == '__main__':
    unittest.main()

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import writer

FILLER = ' '.join(f'{name} waves at me.' for name in 'Ana Ben Cal Dee Eli Fay Gus Hal Ivy Jon Kai Lu Max Ned Oz Pia Quin Rex Sol Tia Uma Val Wes Xan Yuri Zed Abe Bo Cy Dot'.split())
from story import Episode, coverage_preflight

SCRIPT = (
    "In this town, everyone has a number floating over their head that shows how many lies they told today. "
    "Most people get a zero by lunch. The mayor sits at a nine before breakfast. My neighbor Mrs. Pike once hit "
    "forty at her own wedding, and nobody went to the cake. My number has been zero my whole life, which sounds "
    "great until you realize nobody believes a kid who can't lie. My brother Theo is the opposite. He's sixteen, "
    "his number never drops below three, and he's the only person who has ever stuck up for me. Last night Theo "
    "came home soaked, holding a brass key, and his number was zero for the first time ever. He wouldn't say where "
    "he'd been. So this morning I followed him. He walked past the school, past the bakery with the blue awning, "
    "and down to the old boathouse by the lake. Inside, there were boxes stacked to the ceiling, every one labeled "
    "with a name from our street. I opened the one with my name. It was full of birthday cards I never got. Every "
    "single one was from Mom. Theo stepped in behind me. \"She wrote you every year,\" he said. \"Dad told you she "
    "forgot.\" I looked at the number over Theo's head. Still zero. All those lies he told every day were to keep "
    "Dad from finding the cards. He wasn't the liar in our house. He was protecting the truth. I took the brass key "
    "from his hand and locked the box. Then I looked up at my own number. For the first time in my life, it said one. "
    "Because when Dad asks where we were today, I already know what I'm going to say."
)


def production():
    sets = []
    for i, (name, kind, floor) in enumerate((('Our kitchen', 'interior', 'wood'), ('Main street', 'exterior', 'street'),
                                             ('Old boathouse', 'interior', 'wood'), ('Lake dock', 'exterior', 'sand'))):
        sets.append({'slot': f'set_{i + 1}', 'name': name, 'kind': kind, 'floor': floor, 'walls': 'cream',
                     'backdrop': 'houses' if kind == 'exterior' else 'none', 'mood': 'warm',
                     'pieces': [{'kind': 'boxes', 'spot': 'center', 'color': 'brown', 'text': 'mom'}]})
    return {'title': 'Zero Over Theo', 'logline': 'A kid who cannot lie follows their brother and finds hidden cards.',
            'lead': 'Me', 'other': 'Theo',
            'rule': {'kind': 'label', 'left': {'text': '0', 'color': 'white'}, 'right': {'text': '', 'color': 'red'},
                     'crowd': {'text': '0', 'color': 'white'}, 'changed': {'text': '1', 'color': 'gold'}},
            'cast_look': {'left': {'silhouette': 'cap', 'jacket': 'red'}, 'right': {'silhouette': 'cap', 'jacket': 'red'}},
            'sets': sets, 'hero_prop': {'name': 'brass key', 'looks_like': 'a small brass key with a round bow'}}


def scene_list(count, lines):
    """A canned scene list: count sets spread over the lines, alternating inside and outside."""
    inside = [{'kind': k, 'spot': spot, 'color': 'wood', 'text': ''}
              for k, spot in (('table', 'center'), ('chair', 'back_left'), ('boxes', 'back_right'))]
    outside = [{'kind': k, 'spot': spot, 'color': 'green', 'text': ''}
               for k, spot in (('bench', 'center'), ('tree', 'back_left'), ('bush', 'back_right'))]
    return {'sets': [{'name': f'Spot {i + 1}',
                      'kind': 'interior' if i % 2 else 'exterior', 'floor': 'wood' if i % 2 else 'grass',
                      'walls': 'cream', 'backdrop': 'houses', 'mood': 'warm', 'pieces': inside if i % 2 else outside}
                     for i in range(count)]}


def place_map(beats, names):
    """A canned place map: the main places in four equal stretches."""
    return {'lines': [{'place': names[min(len(names) - 1, i * len(names) // len(beats))], 'spot': f'spot {i % 3}'}
                      for i in range(len(beats))]}


def designer(first):
    """Answer the place map first, then one set per scene the step asks for."""
    replies = [first]

    def answer(model, messages, budget, schema, **kwargs):
        if replies:
            return replies.pop()
        wanted = schema['properties']['sets']['minItems']
        return scene_list(wanted, wanted)
    return answer


class WriterTest(unittest.TestCase):
    def test_split_beats_keeps_every_word_and_limits_length(self):
        beats = writer.split_beats(SCRIPT, 120)
        self.assertEqual(' '.join(beats).split(), SCRIPT.split())
        self.assertTrue(all(len(b.split()) <= 29 for b in beats))
        self.assertTrue(beats[0].startswith('In this town'))

    def test_sanitize_repairs_model_slips(self):
        data = writer.sanitize_production(production())
        self.assertEqual(data['rule']['right']['text'], '0')
        self.assertEqual(writer.caps('mom', 12), 'MOM')
        self.assertIn('fridge', {p['kind'] for p in data['sets'][0]['pieces']})
        self.assertGreaterEqual(len(data['sets'][0]['pieces']), 3)
        self.assertNotEqual(data['cast_look']['left'], data['cast_look']['right'])
        writer.Production.model_validate(data)

    def test_someone_elses_zero_keeps_my_number(self):
        data = production()
        data['rule'] = {'kind': 'label', 'left': {'text': '7', 'color': 'red'}, 'right': {'text': '0', 'color': 'green'},
                        'crowd': {'text': '1', 'color': 'green'}, 'changed': None}
        rule = 'A number counts heart shapes people split in two for you.'
        kept = writer.sanitize_production(json.loads(json.dumps(data)), rule,
                                          script='My big sister Jade has zero, so people trust her. My seven scares them.')
        self.assertEqual(kept['rule']['left']['text'], '7')
        zero = writer.sanitize_production(json.loads(json.dumps(data)), rule, script='My number is zero again today.')
        self.assertEqual(zero['rule']['left']['text'], '0')

    def test_any_storyboard_becomes_a_valid_long_episode(self):
        beats = writer.split_beats(SCRIPT, 120)
        prod = writer.Production.model_validate(writer.sanitize_production(production()))
        # A lazy storyboard: same set, same camera, same action on every line.
        board = [writer.Beat(set='set_1', light='day', cast='left', actor='left', action='look', camera='wide',
                             expression='neutral', hero_prop_visible=False, townspeople=0, mark='shown')] * len(beats)
        shots = writer.director_pass(beats, board, prod, prop_ready=True)
        writer.enforce_coverage(shots)
        episode = Episode.model_validate({
            'version': 2, 'title': prod.title, 'logline': prod.logline, 'mode': 'block_story', 'setting': 'coast',
            'seed': 1, 'left': prod.lead, 'right': prod.other, 'shots': shots,
            'design': writer.design_any_prop(prod.hero_prop.name, prod.hero_prop.looks_like).model_dump(),
            'cast_look': prod.cast_look.model_dump(), 'rule': prod.rule.model_dump(),
            'sets': [s.model_dump() for s in prod.sets]})
        self.assertGreaterEqual(len({s.blocking.location for s in episode.shots}), 4)
        self.assertEqual(episode.shots[0].blocking.crowd, 4)
        self.assertEqual(episode.shots[-1].speaker, 'none')
        coverage_preflight(episode, 120)

    def test_set_dresser_makes_places_recognizable(self):
        sets = [{'slot': f'set_{i}', 'name': name, 'kind': kind, 'pieces': [
            {'kind': 'signpost', 'spot': 'center', 'color': 'wood', 'text': ''},
            {'kind': 'boxes', 'spot': 'center', 'color': 'wood', 'text': ''}]}
            for i, (name, kind) in enumerate((('Our kitchen', 'interior'), ("Dad's attic", 'interior'),
                                             ('Maple Street', 'exterior'), ('The hospital', 'interior')), 1)]
        dressed = writer.dress_sets(sets)
        kinds = [{p['kind'] for p in s['pieces']} for s in dressed]
        self.assertIn('fridge', kinds[0])
        self.assertIn('boxes', kinds[1])
        self.assertIn('house', kinds[2])
        self.assertIn('hospital_bed', kinds[3])
        self.assertNotIn('signpost', kinds[0])
        for s in dressed:
            spots = [p['spot'] for p in s['pieces']]
            self.assertEqual(len(spots), len(set(spots)))

    def test_prop_handling_is_not_repeated(self):
        beats = writer.split_beats(SCRIPT, 120)
        prod = writer.Production.model_validate(writer.sanitize_production(production()))
        board = [writer.Beat(set=f'set_{1 + i * 4 // len(beats)}', light='day', cast='both', actor='left',
                             action=('pick_up', 'set_down')[i % 2], camera=('two', 'insert')[i % 2],
                             expression='neutral', hero_prop_visible=True, townspeople=0, mark='shown')
                 for i in range(len(beats))]
        shots = writer.director_pass(beats, board, prod, prop_ready=True)
        actions = [s['action'] for s in shots]
        self.assertLessEqual(actions.count('pick_up'), 1)
        self.assertLessEqual(actions.count('set_down'), 1)
        self.assertFalse(any(a in writer.HANDLING_LIMITS and b in writer.HANDLING_LIMITS
                             for a, b in zip(actions, actions[1:])))

    def test_every_shot_shows_what_its_line_says(self):
        prod = writer.Production.model_validate(writer.sanitize_production(production()))
        lines = ['In this town, everyone wears the number of lies they told.',
                 'At the bus stop, Leo’s 4 bobs as he drops his sketchbook.',
                 'My neighbor’s kid hums until his 2 flickers.',
                 'My number is always 0.',
                 'Every Sunday, Theo fixes the porch.',
                 'I sit alone on the steps.',
                 'Under the mat I see a brass key.']
        board = [writer.Beat(set='set_1', light='day', cast='both', actor='left', action='pick_up',
                             camera='insert', expression='neutral', hero_prop_visible=False, townspeople=0,
                             mark='shown')] * len(lines)
        shots = writer.director_pass(lines, board, prod, prop_ready=True)
        self.assertEqual(shots[1]['blocking']['featured'], '4')  # curly apostrophe still names Leo
        self.assertEqual(shots[2]['blocking']['featured'], '2')  # "my neighbor's kid" is still the town
        self.assertIsNone(shots[3]['blocking'].get('featured'))
        self.assertEqual(shots[4]['actor'], 'right')  # Theo leads his own line
        self.assertNotIn('insert', [s['camera'] for s in shots[:6]])  # no close-up of a prop nobody mentions
        self.assertEqual(shots[6]['camera'], 'insert')
        self.assertNotIn(shots[6]['action'], ('pick_up', 'set_down'))
        self.assertTrue(writer.other_leads('"I just wanted you to win," he says.', 'Theo', True))
        self.assertFalse(writer.other_leads('"Tryouts are next week," I tell him.', 'Theo', True))
        self.assertTrue(writer.other_leads('He looks up, and his mark is 9.', 'Theo', True))
        self.assertFalse(writer.other_leads('He drops his sketchbook.', 'Theo', False))
        writer.enforce_coverage(shots)
        self.assertFalse(any(s['camera'] in ('left', 'right') and s['action'] in ('pick_up', 'set_down', 'reach')
                             for s in shots))

    def test_the_right_object_and_the_right_person(self):
        prod = writer.Production.model_validate(writer.sanitize_production(production()))
        lines = ['In this town, everyone wears the number of lies they told.',
                 'The postman glows 3 as he rides past.',
                 'I find an old ledger on the shelf.',  # not the key
                 'I go to the scrapyard alone.',  # the storyboard puts Theo here
                 'In a heartbeat, it turns to dust.',  # nobody named: keeps the narrator
                 'Theo hands me the brass key.',
                 'I drape a heavy chain over the gate.']
        board = [writer.Beat(set='set_1', light='day', cast='right', actor='right', action='carry',
                             camera='wide', expression='neutral', hero_prop_visible=True, townspeople=0,
                             mark='shown')] * len(lines)
        shots = writer.director_pass(lines, board, prod, prop_ready=True)
        self.assertIsNotNone(shots[1]['blocking'].get('featured'))  # a postman is a townsperson, not Theo
        self.assertEqual([s['blocking']['object'] for s in shots[2:7]], ['none', 'none', 'none', 'custom_a', 'none'])
        self.assertEqual([(s['actor'], s['blocking']['cast']) for s in (shots[3], shots[4], shots[6])],
                         [('left', 'left')] * 3)
        self.assertNotIn(shots[2]['action'], ('carry', 'give', 'pick_up', 'set_down', 'press'))
        self.assertEqual(writer.prop_nouns('rusted iron ring'), ['ring'])
        self.assertEqual(writer.prop_nouns('broken_stopwatch'), ['stopwatch'])
        self.assertEqual(writer.prop_nouns("Dad's ring of keys"), ['ring'])
        from story import PROP_RECIPES, design_any_prop
        for words, _ in PROP_RECIPES:  # every recipe builds a valid prop
            self.assertTrue(design_any_prop(re.sub(r'[^a-z ]', ' ', words.split('|')[0]).strip() or 'ring', '').props)

    def test_sets_are_cut_on_scene_boundaries(self):
        prod = writer.Production.model_validate(writer.sanitize_production(production()))
        names = [x.name for x in prod.sets]  # Our kitchen, Main street, Old boathouse, Lake dock
        beats = ['In this town, everyone wears the number of lies they told.', 'On Main Street, the baker glows 3.',
                 'Back in our kitchen, Theo makes toast.', 'He hums to himself.', 'I watch him butter it.',
                 'He never lies to me.', 'Then his number flickers.', 'He grabs his coat.',
                 'I follow him to the old boathouse.', 'The door creaks.', 'Inside, he lifts a loose board.',
                 'There is a box of cards.', 'Each card has my name.', 'He sees me watching.',
                 'We walk out onto the lake dock.', 'He sits on the edge.', 'I sit next to him.',
                 'He tells me the truth.', 'My number stays at zero.', 'His drops to nothing.']
        # The model puts the walk to the boathouse and the dock one line late; the named place wins.
        labels = ([names[1]] * 2 + [names[0]] * 7 + [names[2]] * 6 + [names[3]] * 5)
        reply = {'lines': [{'place': place, 'spot': f'spot {i}'} for i, place in enumerate(labels)]}
        with mock.patch.object(writer, 'chat', side_effect=designer(reply)):
            staged = writer.break_into_sets('m', beats, prod, lambda: 600)
        starts = [x.first_line for x in staged.sets]
        self.assertGreaterEqual(len(staged.sets), 15)
        self.assertEqual(starts, sorted(set(starts)))
        self.assertTrue({1, 3, 9, 15} <= set(starts))  # a new set exactly where the story moves
        kitchen = [x for x in staged.sets if 3 <= x.first_line < 9 and x.kind == 'interior']
        self.assertTrue(kitchen and all(x.floor == prod.sets[0].floor for x in kitchen))  # one place, one look
        with mock.patch.object(writer, 'chat', side_effect=RuntimeError('offline')):
            staged = writer.break_into_sets('m', beats, prod, lambda: 600)
        self.assertGreaterEqual(len(staged.sets), 15)
        self.assertTrue({9, 15} <= {x.first_line for x in staged.sets})  # named places still cut the scenes
        porch = writer.dress_sets([{'name': 'House front porch steps', 'kind': 'exterior', 'pieces': [
            {'kind': 'door', 'spot': 'center', 'color': 'wood', 'text': ''}]},
            {'name': 'Hallway', 'kind': 'interior', 'pieces': [
                {'kind': 'signpost', 'spot': 'center', 'color': 'wood', 'text': 'TOWN'}]}])
        self.assertFalse({p['kind'] for p in porch[0]['pieces']} & writer.INDOOR_ONLY)
        self.assertNotIn('signpost', {p['kind'] for p in porch[1]['pieces']})

    def test_actions_come_from_their_own_line(self):
        prod = writer.Production.model_validate(writer.sanitize_production(production()))
        lines = ['In this town, everyone wears the number of lies they told.', 'My number is always 0.',
                 'I sit on the porch steps alone.', 'Every Sunday, Theo pulls weeds in the yard.',
                 'I see his mark drop from 9 to 0 every time I win.', 'I think about it all night.']
        board = [writer.Beat(set='set_1', light='day', cast='left', actor='left', action=action, camera='left',
                             expression='neutral', hero_prop_visible=False, townspeople=0, mark='shown')
                 for action in ('look', 'sit', 'look', 'walk', 'celebrate', 'climb')]
        shots = writer.director_pass(lines, board, prod, prop_ready=False)
        self.assertNotEqual(shots[1]['action'], 'sit')  # "My number is always 0" says nothing about sitting
        self.assertTrue(shots[2]['action'] == 'sit' or shots[2]['blocking']['seated'])
        self.assertEqual((shots[3]['actor'], shots[3]['action']), ('right', 'kneel'))  # Theo, weeding
        self.assertEqual(shots[4]['actor'], 'right')  # "his mark" shows him, not me celebrating
        self.assertNotEqual(shots[4]['action'], 'celebrate')
        self.assertNotEqual(shots[5]['action'], 'climb')

    def test_outline_checks_catch_wandering_and_unplanted_clues(self):
        beats = [writer.OutlineBeat(place=f'Place {i}', why_here='then', happens='x', viewer_learns='x')
                 for i in range(10)]
        plan = writer.Outline(narrator_age_and_situation='x', rule_in_one_sentence='x', beats=beats,
                              clue='a silver key')
        problems = ' '.join(writer.outline_problems(plan))
        self.assertIn('too many', problems)
        self.assertIn('no concrete reason', problems)
        self.assertIn('Plant the clue', problems)
        self.assertIn('heart', problems)

    def test_ending_needs_a_spoken_line_the_keepsake_and_no_moral(self):
        premise = writer.Pitch(title='x', rule='x', mark='1', my_exception='x', other_person='Dad', secret='x',
                               twist='x', ending='x', keepsake='orange hoodie', line='He kept every single one.')
        story = ('In this town, Dad and I live with numbers. ' + FILLER + ' ' +
                 'Dad cries. I learned that love is sacrifice.')
        problems = ' '.join(writer.story_checks(story, premise))
        self.assertIn('in quotes', problems)
        self.assertIn('orange hoodie', problems)
        self.assertIn('lesson', problems)
        good = ('In this town, Dad and I live with numbers. I wear the orange hoodie. ' + FILLER + ' ' +
                '"He kept every single one," Dad says. I zip up the orange hoodie and sit beside him.')
        self.assertEqual(writer.story_checks(good, premise), [])

    def test_twist_must_reread_the_rule_not_bend_it(self):
        base = dict(title='x', mark='a glowing trail', my_exception='x', other_person='Dad', secret='x', ending='x', wound='x',
                    ritual='x', keepsake='mug', line='Drink it.',
                    rule='In this town, your shadow moves three seconds before you do whenever danger is coming.')
        bent = writer.Pitch(**base, everyone_assumes='my shadow is broken',
                            what_it_really_means='it paused to watch the moment Dad died, which has not happened yet',
                            twist='My shadow is frozen on the moment Dad died.')
        cost = dict(what_they_secretly_gave_up='Dad takes every hit meant for me, and his arm is scarred from it',
                    proof_i_find='the long scar on his arm')
        reread = writer.Pitch(**base, **cost, everyone_assumes='my shadow is broken',
                              what_it_really_means='my shadow never moves because danger is never coming for me',
                              twist='Dad walks my route three seconds ahead of me so danger is never coming for me.')
        self.assertTrue(writer.pitch_problems(bent))
        self.assertEqual(writer.pitch_problems(reread), [])

    def test_truth_must_cost_the_other_person_something(self):
        base = dict(title='x', mark='a blue glow', my_exception='x', other_person='Mom', secret='x', ending='x',
                    wound='x', ritual='x', keepsake='music box', line='I never forgot you.',
                    rule='In this town, your glow turns blue when you think about someone you love.',
                    everyone_assumes='Mom is sad around me', twist='Mom is thinking about someone she loves: me.')
        soft = writer.Pitch(**base, what_it_really_means='the blue glow just means Mom thinks about someone she loves',
                            what_they_secretly_gave_up='Mom just cares about me a lot', proof_i_find='her glow')
        punch = writer.Pitch(**base, what_it_really_means='Mom is always thinking about someone she loves, me',
                             what_they_secretly_gave_up='Mom gave up her night shifts and sold her car so I could stay',
                             proof_i_find='the bus pass in her coat')
        self.assertTrue(any('cost' in p or 'soft' in p for p in writer.pitch_problems(soft)))
        self.assertEqual(writer.pitch_problems(punch), [])

    def test_ending_cannot_paste_the_heart_as_a_moral(self):
        premise = writer.Pitch(title='x', rule='x', mark='1', my_exception='x', other_person='Dad', secret='x',
                               twist='x', ending='x', heart='Grief is the only force strong enough to stop time for love.')
        story = 'In this town, Dad and I live with shadows. ' + FILLER + ' '
        moral = writer.story_checks(story + 'Grief is the only force strong enough to stop time for love.', premise)
        self.assertTrue(any('lesson' in p for p in moral))
        quiet = writer.story_checks(story + 'This year, Dad walks beside me instead of ahead.', premise)
        self.assertFalse(any('lesson' in p for p in quiet))

    def test_outline_labels_never_reach_the_narration(self):
        leaked = ('In this town, every vial fills with smoke when you shout. Dad is the other important person, named '
                  "Dad. Something strange starts the mystery: Dad's vial is leaking. I follow it to the attic. The "
                  'discovery. The truth that makes the opening rule mean something new. Dad opens the door.')
        clean = writer.clean_script(leaked)
        self.assertEqual(clean, "In this town, every vial fills with smoke when you shout. Dad's vial is leaking. "
                                'I follow it to the attic. Dad opens the door.')
        self.assertFalse(writer.LEAK.search(clean))

    def test_prose_cannot_repeat_borrow_or_lecture(self):
        premise = writer.Pitch(title='x', rule='x', mark='EMPTY', my_exception='x', other_person='Dad', secret='x',
                               twist='x', ending='x')
        glove = 'the frayed thumb of an old leather glove in my drawer'
        story = (f'In this town, a word floats over every head. Dad works late. I find {glove}. {FILLER} I hold '
                 f"{glove} up to the light. The word isn't a metaphor; the rule says it names what you hold. "
                 'We sit on the porch from her photo.')
        problems = ' '.join(writer.story_checks(story, premise))
        self.assertIn('only once', problems)
        self.assertIn('example story', problems)
        self.assertIn('do not explain', problems)

    def test_full_pipeline_with_canned_model(self):
        beats = writer.split_beats(SCRIPT, 120)
        pitch = {'pitches': [{'title': f'Pitch {i}', 'rule': 'In this town, lies show over heads.', 'mark': '0',
                              'my_exception': 'x', 'other_person': 'Theo', 'secret': 'x', 'twist': 'x',
                              'ending': 'x'} for i in range(5)]}
        cameras = ['low', 'insert', 'left', 'two', 'wide', 'right', 'overhead', 'shoulder']
        board = {'beats': [{'set': f'set_{1 + i * 4 // len(beats)}', 'light': 'day', 'cast': 'both', 'actor': 'left',
                            'action': ['look', 'walk', 'pick_up', 'give', 'nod', 'ponder'][i % 6],
                            'camera': cameras[i % len(cameras)], 'expression': 'worried',
                            'hero_prop_visible': i % 5 == 1, 'townspeople': 3 if i < 2 else 0, 'mark': 'shown'}
                           for i in range(len(beats))]}
        judging = {'scores': [{'index': i, 'one_simple_rule': 9 if i == 2 else 5, 'hook': 8, 'personal_stakes': 8,
                               'twist_follows_from_rule': 9 if i == 2 else 4, 'easy_to_follow': 8, 'problem': ''}
                              for i in range(5)]}
        places = ['Kitchen'] * 3 + ['Main street'] * 3 + ['Boathouse'] * 3 + ['Lake dock'] * 3
        plan = {'narrator_age_and_situation': 'a twelve-year-old who cannot lie',
                'rule_in_one_sentence': 'In this town, lies show over heads.',
                'what_i_want': 'to find out why Theo lies', 'heart': 'Theo lied to keep me safe all along',
                'clue': 'the brass whistle', 'clue_payoff': 'the whistle was his signal',
                'beats': [{'place': place, 'why_here': 'the brass whistle points me to the next place',
                           'happens': 'I find the brass whistle' if i in (2, 10) else 'x', 'viewer_learns': 'x'}
                          for i, place in enumerate(places)]}
        quiz = {'rule': 'lies show', 'what_is_different_about_me': 'I cannot lie',
                'other_person_and_who_they_are_to_me': 'Theo, my brother', 'what_i_want': 'the truth',
                'places': [{'place': 'boathouse', 'why_i_went': 'not said'}],
                'the_clue_and_what_it_meant': 'the whistle', 'what_i_believed_before_the_truth': 'he hated me',
                'what_the_other_person_did_for_me': 'kept me safe', 'the_twist': 'x',
                'how_the_twist_connects_to_the_rule': 'x', 'how_the_ending_made_me_feel': 'warm',
                'confusing_moments': []}
        clear = {**quiz, 'places': [{'place': 'boathouse', 'why_i_went': 'the whistle'}]}
        logic_ok = {'fixes': []}  # the logic check after each quiz
        outline_judge = {'scores': [{'index': 0, 'causal_drive': 7, 'clue_payoff': 7, 'setting_variety': 6, 'impact': 7, 'problem': ''},
                                    {'index': 1, 'causal_drive': 9, 'clue_payoff': 9, 'setting_variety': 8, 'impact': 9, 'problem': ''}]}
        replies = iter([pitch, pitch, judging, plan, plan, outline_judge, SCRIPT, quiz, {'fixes': ['"Mrs. Pike" is never explained']}, logic_ok,
                        SCRIPT, clear, {'fixes': []}, logic_ok, SCRIPT, production(),
                        place_map(beats, [x['name'] for x in production()['sets']]), scene_list(20, 20),
                        {'fixes': []}, board, {'fixes': []}])  # set check, storyboard, shot check
        with mock.patch.object(writer, 'chat', side_effect=lambda *a, **k: next(replies)), \
                mock.patch.object(writer, 'design_episode', return_value=None), \
                mock.patch.object(writer, 'borrowed', return_value=''), \
                mock.patch.object(writer, 'reference_examples', return_value=['example']):
            episode, report = writer.generate_story_first('m', 'block_story', '', 120, [], lambda: 600, 'coast', None)
        self.assertEqual(report['writer_path'], 'story-first')
        self.assertEqual(report['premise']['title'], 'Pitch 2')
        self.assertEqual(len(report['viewer_notes']), 1)
        self.assertIn('boathouse', report['viewer_notes'][0][0])
        self.assertEqual(report['viewer_quiz']['places'][0]['why_i_went'], 'the whistle')
        self.assertTrue(episode.shots[0].text.startswith('In this town'))
        self.assertIsNotNone(episode.rule)
        self.assertGreaterEqual(len(episode.sets), 15)  # a movie-like scene list, not four rooms
        self.assertGreaterEqual(len({shot.blocking.location for shot in episode.shots}), 15)
        locations = [shot.blocking.location for shot in episode.shots if shot.text]
        self.assertEqual(locations, sorted(locations, key=lambda slot: int(slot.split('_')[1])))  # story order

    def test_anime_drama_is_its_own_path(self):
        self.assertIsNone(writer.anime_source('block_story', 'Anime: Naruto'))
        self.assertEqual(writer.anime_source('anime_drama', 'Anime: Black Clover\nmy book is ripped'), 'Black Clover')
        beats = writer.split_beats(SCRIPT, 120)
        good = {'title': 'Blank Book', 'rule': 'In this town, at eighteen a magic book picks you.',
                'mark': 'a colored glow around every person', 'my_exception': 'my book is ripped and every page is blank',
                'other_person': 'my brother Theo', 'secret': 'my blank book cancels magic',
                'proof_i_find': "Theo's flames go out when he touches my blank book",
                'everyone_assumes': 'a blank book means no magic', 'what_it_really_means':
                'the blank book is blank because it cancels magic', 'threat': 'a demon that eats every spell thrown at it',
                'twist': 'my blank book cuts through the demon magic', 'ending': 'nobody laughs', 'wound': 'I am nobody',
                'keepsake': 'the ripped book', 'line': 'I found someone.'}
        pitch = {'pitches': [good] * 5}
        judging = {'scores': [{'index': 0, 'one_simple_rule': 9, 'hook': 9, 'personal_stakes': 9,
                               'twist_follows_from_rule': 9, 'easy_to_follow': 9, 'problem': ''}]}
        self.assertEqual(writer.anime_problems(writer.Pitch(**good)), [])
        self.assertTrue(writer.anime_problems(writer.Pitch(**{**good, 'threat': '', 'mark': 'a number'})))
        places = ['Square'] * 3 + ['Training ground'] * 3 + ['Castle hall'] * 3 + ['Forest'] * 3
        plan = {'narrator_age_and_situation': 'an eighteen-year-old with a blank book',
                'rule_in_one_sentence': 'In this town, at eighteen a magic book picks you.',
                'what_i_want': 'real magic of my own, but my book is blank and everyone laughs at it',
                'heart': 'the one they laughed at saves them', 'clue': 'the ripped book', 'clue_payoff': 'it cancels magic',
                'beats': [{'place': place, 'why_here': 'the ripped book leads me on',
                           'happens': 'I hold the ripped book' if i in (2, 10) else 'x', 'viewer_learns': 'x'}
                          for i, place in enumerate(places)]}
        quiz = {'rule': 'books', 'what_is_different_about_me': 'blank book', 'other_person_and_who_they_are_to_me': 'Theo',
                'what_i_want': 'magic', 'places': [{'place': 'square', 'why_i_went': 'the test'}],
                'the_clue_and_what_it_meant': 'book', 'what_i_believed_before_the_truth': 'I am nobody',
                'what_the_other_person_did_for_me': 'believed in me', 'the_twist': 'x', 'how_the_twist_connects_to_the_rule': 'x',
                'how_the_ending_made_me_feel': 'hype', 'confusing_moments': []}
        board = {'beats': [{'set': f'set_{1 + i * 4 // len(beats)}', 'light': 'night', 'cast': 'both', 'actor': 'left',
                            'action': ['look', 'cast', 'walk', 'power', 'nod', 'ponder'][i % 6],
                            'camera': ['low', 'left', 'two', 'wide', 'right', 'overhead'][i % 6], 'expression': 'worried',
                            'hero_prop_visible': False, 'townspeople': 3 if i < 2 else 0, 'mark': 'shown'}
                           for i in range(len(beats))]}
        outline_judge = {'scores': [{'index': 0, 'causal_drive': 9, 'clue_payoff': 9, 'setting_variety': 8, 'impact': 9, 'problem': ''},
                                    {'index': 1, 'causal_drive': 7, 'clue_payoff': 7, 'setting_variety': 7, 'impact': 7, 'problem': ''}]}
        replies = iter([pitch, pitch, judging, plan, plan, outline_judge, SCRIPT, quiz, {'fixes': []}, {'fixes': []}, SCRIPT, production(),
                        place_map(beats, [x['name'] for x in production()['sets']]), scene_list(20, 20),
                        {'fixes': []}, board, {'fixes': []}])  # set check, storyboard, shot check
        prompts = []

        def answer(model, messages, *a, **k):
            prompts.append(messages[0]['content'])
            return next(replies)
        with mock.patch.object(writer, 'chat', side_effect=answer), \
                mock.patch.object(writer, 'design_episode', return_value=None), \
                mock.patch.object(writer, 'borrowed', return_value=''), \
                mock.patch.object(writer, 'story_checks', return_value=[]), \
                mock.patch.object(writer, 'anime_examples', return_value=['example']):
            episode, report = writer.generate_story_first('m', 'anime_drama', 'Anime: Black Clover', 120, [],
                                                          lambda: 600, 'coast', None)
        self.assertIn('Black Clover', prompts[0])
        self.assertIn('anime-inspired', prompts[2])
        self.assertEqual(report['writer_path'], 'anime-drama')
        self.assertEqual(episode.mode, 'anime_drama')
        self.assertEqual(episode.rule.kind, 'aura')
        self.assertTrue({'cast', 'power'} & {shot.action for shot in episode.shots})

    def test_power_moves_stay_out_of_the_standard_flow(self):
        def shot(text):
            return {'camera': 'left', 'actor': 'left', 'action': 'look', 'expression': 'neutral', 'text': text,
                    'blocking': {'cast': 'left', 'seated': None}}
        anime = [shot('In this town, everyone glows.'), shot('I swung the sword at it.'), shot('My book flew open.')]
        writer.act_out(anime, 'Black Clover')
        self.assertEqual([s['action'] for s in anime[1:]], ['cast', 'power'])
        plain = [shot('In this town, everyone glows.'), shot('I swung the sword at it.'), shot('My book flew open.')]
        writer.act_out(plain)
        self.assertFalse({'cast', 'power'} & {s['action'] for s in plain})
        schemas = []
        with mock.patch.object(writer, 'chat', side_effect=lambda m, msgs, b, schema, **k: schemas.append(schema) or
                               {'beats': []}):
            writer.storyboard('m', ['one line'], writer.Production.model_validate(
                writer.sanitize_production(production())), lambda: 60)
        self.assertNotIn('cast', schemas[0]['$defs']['Beat']['properties']['action']['enum'])

    def test_lines_are_acted_out_with_visible_gestures(self):
        def shot(text, action='look', camera='left'):
            return {'camera': camera, 'actor': 'left', 'action': action, 'expression': 'neutral', 'text': text,
                    'blocking': {'cast': 'left', 'seated': None}}
        shots = [shot('In this town, everyone glows.', camera='low'), shot('I scream at the mirror until my throat hurts.'),
                 shot('I gasp and stumble back from the door.'), shot('I point at the locket in her hand.'),
                 shot('She holds a tiny key.', camera='insert'), shot('I run to the old tower before sunset.')]
        writer.act_out(shots)
        self.assertEqual([s['action'] for s in shots[1:4]], ['shout', 'recoil', 'point'])
        self.assertEqual(shots[4]['action'], 'look')
        self.assertEqual(shots[5]['action'], 'run')
        self.assertEqual(shots[5]['camera'], 'follow')
        self.assertEqual(shots[2]['expression'], 'worried')

    def test_rule_device_matches_the_rule(self):
        self.assertEqual(writer.rule_kind('Everyone leaves glowing footprints where they walk'), 'trail')
        self.assertEqual(writer.rule_kind('static noise over your head gets louder when you lie'), 'label')
        self.assertEqual(writer.rule_kind('a bright glow around everyone who is loved'), 'aura')
        data = {'rule': {'kind': 'trail', 'left': {'text': 'silent', 'color': 'white'},
                         'right': {'text': 'HUM', 'color': 'blue'}, 'crowd': {'text': 'NOISE', 'color': 'white'},
                         'changed': None}, 'sets': [], 'cast_look': {}, 'hero_prop': {}}
        rule = writer.sanitize_production(data, 'static noise over heads')['rule']
        self.assertEqual(rule['kind'], 'label')
        self.assertEqual(rule['left']['text'], 'SILENT')

    def test_sets_drop_pieces_that_do_not_belong(self):
        sets = [{'slot': 'set_1', 'name': 'The Sunken Woods', 'kind': 'exterior', 'pieces': [
                    {'kind': k, 'spot': '', 'color': 'wood', 'text': ''}
                    for k in ('hospital_bed', 'tree', 'tree', 'tree', 'rock', 'bookshelf')]},
                {'slot': 'set_2', 'name': 'The Attic', 'kind': 'interior', 'pieces': [
                    {'kind': k, 'spot': '', 'color': 'wood', 'text': ''}
                    for k in ('front_desk', 'boxes', 'car', 'crate')]}]
        woods, attic = (set(p['kind'] for p in s['pieces']) for s in writer.dress_sets(sets))
        self.assertNotIn('hospital_bed', woods)
        self.assertNotIn('bookshelf', woods)
        self.assertLessEqual(sum(p['kind'] == 'tree' for p in sets[0]['pieces']), 2)
        self.assertNotIn('front_desk', attic)
        self.assertNotIn('car', attic)

    def test_voice_is_casual_and_spoken(self):
        stiff = ('In this town, the light radiates beneath every door, an unadulterated, opaque glow that lingers '
                 'upon the faces of those who gaze at it, and nobody in the whole wide town ever dares to speak of it.')
        problems = ' '.join(writer.voice_problems(stiff))
        self.assertIn('radiat', problems)
        self.assertIn('unadulterated', problems)
        self.assertIn('sound written', problems)
        casual = ("In this town, everyone glows. Like, literally glows. Mine's gray. I'm not even kidding, it's "
                  "the only gray one at school. Dad says it's fine. It's not fine.")
        self.assertEqual(writer.voice_problems(casual), [])
        for reference in writer.reference_examples():
            self.assertEqual(writer.voice_problems(reference), [])

    def test_story_checks_catch_late_introductions_and_meta_lines(self):
        premise = mock.Mock(other_person='Mom, whose static was loud until she left.')
        late = 'In this town, everyone hums. ' + 'I walk to school and nothing happens. ' * 12 + 'Mom comes home.'
        self.assertTrue(any('first quarter' in p for p in writer.story_checks(late, premise)))
        early = 'In this town, everyone hums. Mom is the loudest person I know. ' + FILLER
        self.assertEqual(writer.story_checks(early, premise), [])
        self.assertNotIn('twist', writer.clean_script('In this town, we glow. The twist landed hard. I run.').casefold())

    def test_rule_stays_visible_until_the_twist(self):
        shots = [{'blocking': {'rule': 'hidden' if i < 8 else 'changed'}} for i in range(10)]
        production_ = mock.Mock(rule=mock.Mock(changed={'text': 'X', 'color': 'red'}))
        writer.show_rule(shots, production_)
        self.assertEqual([s['blocking']['rule'] for s in shots], ['shown'] * 8 + ['changed'] * 2)
        production_.rule.changed = None
        writer.show_rule(shots, production_)
        self.assertEqual({s['blocking']['rule'] for s in shots}, {'shown'})

    def test_split_beats_enforces_char_limit_dedup_and_clean_empty(self):
        self.assertEqual(writer.clean_script('   '), '')
        long_sentence = 'In this town, ' + ' '.join(['superlongword'] * 22) + '.'
        repeated = 'I froze. ' + FILLER + ' I froze.'
        beats = writer.split_beats(long_sentence + ' ' + repeated, 120)
        self.assertTrue(all(len(b) <= 188 and len(b.split()) <= 29 for b in beats))
        lowered = [b.casefold() for b in beats]
        self.assertEqual(len(lowered), len(set(lowered)))

    def test_fit_length_reaches_120s_audio_minimum_and_storyboard_fallback_stages(self):
        short_script = 'In this town, everyone glows. ' + ' '.join(['word'] * 330)
        expanded = 'In this town, everyone glows. ' + ' '.join(['word'] * 440)
        with mock.patch.object(writer, 'chat', return_value=expanded) as mocked:
            result = writer.fit_length('m', short_script, 120, lambda: 60)
        self.assertGreaterEqual(len(result.split()), round(writer.word_target(120) * .94))
        mocked.assert_called_once()
        prod = writer.Production.model_validate(writer.sanitize_production({'sets': [], 'rule': {'kind': 'label'}}))
        self.assertEqual(len(prod.sets), 4)
        with mock.patch.object(writer, 'design_episode', return_value=None), \
                mock.patch.object(writer, 'break_into_sets', return_value=prod), \
                mock.patch('checks.check_sets', side_effect=lambda m, b, p, *a: p), \
                mock.patch('checks.check_shots', side_effect=lambda *a: None), \
                mock.patch.object(writer, 'storyboard', side_effect=RuntimeError('timeout')):
            episode = writer.stage_story('m', 'block_story', SCRIPT, mock.Mock(title='T', rule='In this town, lies show.'),
                                         prod, 120, [], lambda: 600, 'coast', lambda *_: None)
        self.assertGreaterEqual(len(episode.shots), 12)

    def test_fast_pacing_set_rotation_and_active_gestures(self):
        fast_script = ' '.join(f'Sentence number {i} moves the mystery forward fast now.' for i in range(1, 45))
        beats = writer.split_beats(fast_script, 120)
        self.assertGreater(len(beats), 30)
        self.assertLessEqual(len(beats), 38)
        self.assertTrue(all(len(b.split()) <= 22 and len(b) <= 188 for b in beats))

        sets = writer.sanitize_sets([
            {'name': 'Forest Edge', 'kind': 'exterior', 'floor': 'dirt', 'walls': 'green', 'backdrop': 'trees',
             'mood': 'warm', 'pieces': [
                 {'kind': 'tree', 'spot': 'center', 'color': 'green', 'text': ''},
                 {'kind': 'bush', 'spot': 'back_left', 'color': 'green', 'text': ''},
                 {'kind': 'bench', 'spot': 'back_right', 'color': 'wood', 'text': ''}]},
            {'name': 'Forest Deep', 'kind': 'exterior', 'floor': 'dirt', 'walls': 'green', 'backdrop': 'trees',
             'mood': 'warm', 'pieces': [
                 {'kind': 'tree', 'spot': 'center', 'color': 'green', 'text': ''},
                 {'kind': 'bush', 'spot': 'back_left', 'color': 'green', 'text': ''},
                 {'kind': 'streetlamp', 'spot': 'back_right', 'color': 'wood', 'text': ''}]},
        ])
        self.assertNotEqual([p['spot'] for p in sets[0]['pieces']], [p['spot'] for p in sets[1]['pieces']][:len(sets[0]['pieces'])])

        idle_shots = [
            {'camera': 'low', 'actor': 'left', 'action': 'look', 'expression': 'neutral',
             'text': 'In this town, numbers float.', 'blocking': {'cast': 'left'}},
            *[{'camera': 'left', 'actor': 'left', 'action': 'idle', 'expression': 'neutral',
               'text': f'Beat {k} keeps things moving.', 'blocking': {'cast': 'left'}} for k in range(1, 7)],
        ]
        writer.act_out(idle_shots)
        self.assertFalse(any(s['action'] == 'idle' for s in idle_shots[1:]))

        premise = mock.Mock(other_person='Dad', line='"Go."', keepsake='old key', heart='he cared')
        robotic = ('In this town, footsteps glow. Dad checks his old key in the kitchen. '
                   'I run to the alley because the trail stops there. '
                   'I go to the bridge because his glove fell there. '
                   'He smiles with the old key and says "You saw it right." We sit together.')
        self.assertTrue(any('I go/run to' in p for p in writer.story_checks(robotic, premise)))

        set_down_shots = [
            {'camera': 'low', 'speaker': 'narrator', 'actor': 'left', 'action': 'look', 'expression': 'neutral',
             'prop': 'none', 'sign': 'NONE', 'text': 'In this town, light reveals lies.',
             'blocking': {'location': 'set_1', 'light': 'dawn', 'cast': 'left', 'object': 'none', 'state': 'rest',
                          'sound': 'room', 'hold': .03, 'seated': None, 'transition': 'cut', 'crowd': 0, 'rule': 'shown'}},
            *[{'camera': 'wide', 'speaker': 'narrator', 'actor': 'left', 'action': 'set_down', 'expression': 'neutral',
               'prop': 'none', 'sign': 'NONE', 'text': f'I set the mask down carefully on step {k}.' if k == 1 else f'The crowd watches {k}.',
               'blocking': {'location': f'set_{k % 2 + 1}', 'light': 'dawn', 'cast': 'left', 'object': 'custom_a', 'state': 'rest',
                            'sound': 'room', 'hold': .03, 'seated': None, 'transition': 'cut', 'crowd': 0, 'rule': 'shown'}}
              for k in range(1, 5)],
        ]
        writer.trust_the_line(set_down_shots)
        writer.enforce_coverage(set_down_shots)
        self.assertEqual(sum(s['action'] == 'set_down' for s in set_down_shots), 1)

        import sound
        self.assertEqual(sound.VOICES['narrator'], 'am_adam')
        self.assertEqual(sound.DEFAULT_VOICE_PRESET, 'adam_free')
        self.assertIn('adam_free', sound.VOICE_PRESETS)
        self.assertIn('local_kokoro', sound.VOICE_PRESETS)
        self.assertGreaterEqual(sound.SPEECH_SPEED, 1.2)
        fake_tts = mock.Mock()
        fake_tts.get_voices.return_value = ('am_adam', 'am_fenrir', 'am_liam')
        fake_tts.get_voice_style.side_effect = lambda name: {'am_adam': 10.0, 'am_fenrir': 20.0, 'am_liam': 30.0}[name]
        voice_obj = sound.Voice.__new__(sound.Voice)
        voice_obj.tts = fake_tts
        voice_obj.ffmpeg = None
        voice_obj.home = None
        self.assertAlmostEqual(voice_obj._voice('narrator'), 0.60 * 10 + 0.40 * 20)
        # Edge failure falls back cleanly to offline Kokoro without crashing
        voice_obj.ffmpeg = 'ffmpeg'
        sample = sound.np.zeros(sound.RATE, dtype=sound.np.float32)
        with mock.patch.object(voice_obj, '_synth_edge', side_effect=OSError('offline')), \
             mock.patch.object(voice_obj, '_synth_kokoro', return_value=(sample, sound.RATE)) as fb:
            out_s, out_r = voice_obj._dialogue_samples('Hello world.', 'narrator')
        fb.assert_called_once()
        self.assertEqual(out_r, sound.RATE)
        with tempfile.TemporaryDirectory() as vdir:
            sound.save_voice_settings(vdir, 'adam_classic')
            self.assertEqual(sound.load_voice_settings(vdir)['preset'], 'adam_classic')

        from types import SimpleNamespace
        past_item = SimpleNamespace(
            title='Old Bakers', setting='coast',
            shots=[SimpleNamespace(text='In this town, bread floats.')],
            sets=[SimpleNamespace(name='Old Bakery'), SimpleNamespace(name='Dusty Attic')],
            design=SimpleNamespace(props=[SimpleNamespace(name='Porcelain Mask')]),
        )
        recent, places, props = writer.recent_usage([past_item])
        self.assertEqual(places, ['Old Bakery', 'Dusty Attic'])
        self.assertEqual(props, ['Porcelain Mask'])
        self.assertIn('world', recent[0])

    def test_open_ended_pieces_backdrops_and_genre_freedom(self):
        import checks
        import story

        sanitized = writer.sanitize_sets([
            {
                'name': 'Neon Night Market',
                'kind': 'exterior',
                'floor': 'street',
                'walls': 'slate',
                'mood': 'neon',
                'backdrop': 'city',
                'pieces': [
                    {'kind': 'ramen-cart!!', 'spot': 'center', 'color': 'red', 'text': 'NOODLES'},
                    {'kind': 'coral_tank', 'spot': 'back_left', 'color': 'paint', 'text': ''},
                    {'kind': 'arcade_cabinet', 'spot': 'back_right', 'color': 'gold', 'text': 'WIN'},
                ],
            },
            {
                'name': 'Red Desert Mesa',
                'kind': 'exterior',
                'floor': 'sand',
                'walls': 'wood',
                'mood': 'warm',
                'backdrop': 'desert',
                'pieces': [
                    {'kind': 'solar_orrery', 'spot': 'center', 'color': 'brass', 'text': ''},
                    {'kind': 'piano', 'spot': 'mid_right', 'color': 'wood', 'text': ''},
                ],
            },
        ])
        self.assertEqual(sanitized[0]['backdrop'], 'neon')
        self.assertEqual(sanitized[1]['backdrop'], 'desert')
        first_kinds = {p['kind'] for p in sanitized[0]['pieces']}
        self.assertTrue({'ramen_cart', 'coral_tank', 'arcade_cabinet'} <= first_kinds)
        self.assertEqual(writer.backdrop_for('Harbor Cannery Pier'), 'harbor')
        self.assertEqual(writer.backdrop_for('Red Rock Canyon'), 'canyon')
        self.assertEqual(writer.backdrop_for('Ancient Mist Grove'), 'forest_mist')
        for raw_set in sanitized:
            story.StorySet.model_validate(raw_set)
        checks.SetFix.model_validate({'set': 1, 'problem': 'needs marine look', 'name': 'Sunken Aquarium',
                                      'backdrop': 'harbor', 'pieces': ['coral_tank', 'neon_sign', 'arcade_cabinet']})

        comedy_irony = writer.Pitch(
            title='Millionaire Watch',
            rule='In this town, whatever happens upstairs happens downstairs twenty-four hours later.',
            mark='a silver wristwatch tag',
            my_exception='My upstairs neighbor lives in a penthouse so I bet my whole savings.',
            other_person='Mr. Vance',
            secret='Vance hires overnight cleaners to wear his watch while scrubbing his garage.',
            what_they_secretly_gave_up='I blew my savings renting tools and took the night cleaning shift.',
            proof_i_find='the laminated night cleaner badge stamped with my apartment number',
            everyone_assumes='wearing the penthouse watch tomorrow means I finally got rich',
            what_it_really_means='driving that car and wearing that watch tomorrow happens because I took the cleaning shift upstairs',
            twist='My future self driving the sports car was cleaning Mr. Vance\'s car on the night shift.',
            ending='Please do not tell me I have to scrub that yacht too.',
            wound='I wanted an easy shortcut out of broke summer jobs.',
            ritual='Every night Vance leaves a fresh keycard by the service elevator.',
            keepsake='the keycard',
            line='"Keep the engine dry while you wax the hood, kid."',
        )
        self.assertEqual(writer.pitch_problems(comedy_irony), [])

        # Competing story plans are weighed cold and all 12 silhouettes + 14 jacket colors validate cleanly.
        for sil in writer.SILHOUETTES:
            for col in writer.JACKETS[:2]:
                story.CharacterLook.model_validate({'silhouette': sil, 'jacket': col})
        for col in writer.JACKETS:
            story.CharacterLook.model_validate({'silhouette': 'hood', 'jacket': col})
        places_a = ['Harbor'] * 3 + ['Cannery'] * 3 + ['Beacon'] * 3 + ['Breakwater'] * 3
        places_b = ['Clocktower'] * 3 + ['Tunnel'] * 3 + ['Observatory'] * 3 + ['Roof'] * 3
        plan_a = {'narrator_age_and_situation': 'night watchman kid', 'rule_in_one_sentence': 'In this town, salt reveals lies.',
                  'what_i_want': 'learn why the ledger is blank', 'heart': 'truth costs something real',
                  'clue': 'brass whistle', 'clue_payoff': 'the whistle opened the hatch',
                  'beats': [{'place': p, 'why_here': 'the brass whistle points me onward',
                             'happens': 'I find the brass whistle' if i in (2, 10) else 'I search', 'viewer_learns': 'hint'}
                            for i, p in enumerate(places_a)]}
        plan_b = {**plan_a, 'beats': [{**b, 'place': p} for b, p in zip(plan_a['beats'], places_b)]}
        judging_plans = {'scores': [
            {'index': 0, 'causal_drive': 6, 'clue_payoff': 6, 'setting_variety': 6, 'impact': 6, 'problem': ''},
            {'index': 1, 'causal_drive': 10, 'clue_payoff': 10, 'setting_variety': 9, 'impact': 10, 'problem': ''},
        ]}
        seq = iter([plan_a, plan_b, judging_plans])
        with mock.patch.object(writer, 'chat', side_effect=lambda *a, **k: next(seq)):
            chosen = writer.outline('m', comedy_irony, lambda: 60)
        self.assertEqual(chosen.beats[0].place, 'Clocktower')

    def test_rule_colors_match_story_and_pacing_floor(self):
        import story
        honest_script = (
            'In this town, every lie glows around your shoulders. The baker glows yellow when she tells a small lie. '
            'I never lie so my light stays blue. I see my dad standing by the gate, glowing a bright yellow light. '
            'I hate that yellow light. At night Dad turns his glow white to calm me down, and his yellow glow '
            'steadies against my blue.'
        )
        raw = {
            'title': 'The Honest Lie', 'logline': 'Lies glow around you.', 'lead': 'Me', 'other': 'Dad',
            'rule': {'kind': 'aura', 'left': {'text': '', 'color': 'red'}, 'right': {'text': '', 'color': 'red'},
                     'crowd': {'text': '', 'color': 'blue'}, 'changed': {'text': '', 'color': 'white'}},
            'sets': [{'name': f'Spot {k}', 'kind': 'exterior', 'floor': 'street', 'walls': 'slate',
                      'mood': 'cool', 'backdrop': 'city', 'pieces': []} for k in range(1, 5)],
            'hero_prop': {'name': 'ledger', 'looks_like': 'small red book'},
        }
        sanitized = writer.sanitize_production(raw, 'a colored glow around everyone', script=honest_script)
        self.assertEqual(sanitized['rule']['right']['color'], 'yellow')
        self.assertEqual(sanitized['rule']['left']['color'], 'blue')
        story.RuleLook.model_validate(sanitized['rule'])

        prod = writer.Production.model_validate(sanitized)
        shots = [
            {'camera': 'wide', 'speaker': 'narrator', 'actor': 'left', 'action': 'look', 'expression': 'neutral',
             'prop': 'none', 'sign': 'NONE', 'text': 'In this town, every lie glows around your shoulders.',
             'blocking': {'location': 'set_1', 'light': 'dawn', 'cast': 'left', 'object': 'none', 'state': 'rest',
                          'sound': 'wind', 'hold': .03, 'seated': None, 'transition': 'cut', 'crowd': 3, 'rule': 'shown'}},
            {'camera': 'wide', 'speaker': 'narrator', 'actor': 'left', 'action': 'look', 'expression': 'neutral',
             'prop': 'none', 'sign': 'NONE', 'text': 'Mrs. Bell the baker glows yellow when she smiles.',
             'blocking': {'location': 'set_1', 'light': 'dawn', 'cast': 'left', 'object': 'none', 'state': 'rest',
                          'sound': 'wind', 'hold': .03, 'seated': None, 'transition': 'cut', 'crowd': 0, 'rule': 'shown'}},
            {'camera': 'left', 'speaker': 'narrator', 'actor': 'left', 'action': 'look', 'expression': 'neutral',
             'prop': 'none', 'sign': 'NONE', 'text': 'I hate my own blue light when I run home.',
             'blocking': {'location': 'set_2', 'light': 'dawn', 'cast': 'left', 'object': 'none', 'state': 'rest',
                          'sound': 'wind', 'hold': .03, 'seated': None, 'transition': 'cut', 'crowd': 0, 'rule': 'shown'}},
            {'camera': 'two', 'speaker': 'narrator', 'actor': 'right', 'action': 'look', 'expression': 'neutral',
             'prop': 'none', 'sign': 'NONE', 'text': '"You are safe," Dad says as his glow turns white.',
             'blocking': {'location': 'set_2', 'light': 'night', 'cast': 'both', 'object': 'none', 'state': 'rest',
                          'sound': 'hush', 'hold': .03, 'seated': None, 'transition': 'cut', 'crowd': 0, 'rule': 'shown'}},
            {'camera': 'wide', 'speaker': 'none', 'actor': 'right', 'action': 'idle', 'expression': 'neutral',
             'prop': 'none', 'sign': 'NONE', 'text': '',
             'blocking': {'location': 'set_2', 'light': 'night', 'cast': 'both', 'object': 'none', 'state': 'rest',
                          'sound': 'hush', 'hold': 1.3, 'seated': None, 'transition': 'cut', 'crowd': 0, 'rule': 'shown'}},
        ]
        writer.match_lines(shots, prod, False)
        writer.show_rule(shots, prod)
        self.assertEqual(shots[1]['blocking']['featured'], 'YELLOW')
        self.assertEqual(shots[3]['blocking']['rule'], 'changed')
        self.assertGreaterEqual(writer.word_target(120), 455)

        # Anti-repeat cooldowns block back-to-back rule types and cap glowing/aura videos to 1 in 5.
        from types import SimpleNamespace
        glow_ep = SimpleNamespace(title='Past Glow', rule=SimpleNamespace(kind='aura'),
                                  shots=[SimpleNamespace(text='In this town, lies glow yellow.')],
                                  sets=[], design=None)
        num_ep = SimpleNamespace(title='Past Num', rule=SimpleNamespace(kind='label'),
                                 shots=[SimpleNamespace(text='In this town, a timer floats over heads.')],
                                 sets=[], design=None)
        self.assertIn('glow', writer.cooldown_styles([glow_ep, num_ep, num_ep, num_ep]))
        self.assertEqual(writer.cooldown_styles([glow_ep, num_ep, num_ep, num_ep, num_ep]), {'number'})

        glow_pitch = {'title': 'Another Glow', 'rule': 'In this town, lies glow purple.', 'mark': 'a purple glow',
                      'my_exception': 'mine stays green', 'other_person': 'Dad', 'secret': 's',
                      'what_they_secretly_gave_up': 'Dad paid my debt all along so I stayed safe.',
                      'proof_i_find': 'paid ledger', 'everyone_assumes': 'green means bad',
                      'what_it_really_means': 'lies glow green when hidden', 'twist': 'lies glow green to shield me',
                      'ending': 'quiet porch', 'wound': 'fear', 'ritual': 'locks box', 'keepsake': 'ring',
                      'line': '"It was never yours."'}
        timer_pitch = {**glow_pitch, 'title': 'Zero Clock', 'rule': 'In this town, a countdown timer floats over heads.',
                       'mark': 'a floating timer', 'what_it_really_means': 'the timer counts backwards from birth',
                       'twist': 'the countdown timer already hit zero'}
        judge_pick = {'scores': [{'index': 0, 'one_simple_rule': 9, 'hook': 9, 'personal_stakes': 9,
                                  'twist_follows_from_rule': 9, 'easy_to_follow': 9, 'meaning': 9, 'gut_punch': 9,
                                  'problem': ''}]}
        seq = iter([{'pitches': [glow_pitch] * 4 + [timer_pitch]}, judge_pick])
        with mock.patch.object(writer, 'chat', side_effect=lambda *a, **k: next(seq)):
            picked = writer.pitch('m', '', [glow_ep, num_ep], lambda: 60, ['ex'], rounds=1)
        self.assertEqual(picked.title, 'Zero Clock')

    def test_cast_naming_sets_jargon_and_30_plus_scaling(self):
        self.assertEqual(writer.clean_character_name('Elias (Young Adult, calm, stil'), 'Elias')
        self.assertEqual(writer.clean_character_name('ELIAS'), 'Elias')
        self.assertEqual(writer.clean_character_name('Broker', hint='Elias, the city broker'), 'Elias')

        prod = writer.Production.model_validate(writer.sanitize_production({
            **production(), 'other': 'ELIAS (Young Adult, calm, stil',
            'rule': {'kind': 'label', 'left': {'text': 'SILENT', 'color': 'blue'},
                     'right': {'text': 'LISTEN', 'color': 'gold'},
                     'crowd': {'text': 'CALM', 'color': 'white'}, 'changed': None},
            'hero_prop': {'name': 'cracked headphones', 'looks_like': 'worn headphones'},
        }, rule_text='In this town, everyone has a word floating above their head.',
            premise=mock.Mock(other_person='Elias, my coworker', mark='a word over every head')))
        self.assertEqual(prod.other, 'Elias')

        lines = [
            'In this town, everyone wears a loud word over their head.',
            'Across the aisle, a man with "Patient" over his head laughed at a three-hour delay.',
            'My word is SILENT.',
            'I grab his sleeve and pull him toward the exit.',
            'He checks his watch without speaking.',
            'I wear the cracked headphones every morning before school.',
        ]
        board = [writer.Beat(set='set_1', light='day', cast='left', actor='left', action='look',
                             camera='left', expression='neutral', hero_prop_visible=False, townspeople=0,
                             mark='shown') for _ in lines]
        shots = writer.director_pass(lines, board, prod, prop_ready=True)
        self.assertEqual(shots[1]['blocking']['featured'], 'PATIENT')
        self.assertEqual(shots[3]['blocking']['cast'], 'both')
        self.assertEqual((shots[4]['blocking']['cast'], shots[4]['actor']), ('right', 'right'))
        self.assertEqual(shots[5]['camera'], 'insert')

        sets = writer.sanitize_sets([
            {'name': 'Mirror Apartment Living Room', 'kind': 'interior', 'floor': 'grass', 'walls': 'gray',
             'backdrop': 'city', 'mood': 'cool', 'pieces': [
                 {'kind': 'clockwork_gear', 'spot': 'center', 'color': 'brass', 'text': ''},
                 {'kind': 'sofa', 'spot': 'back_left', 'color': 'blue', 'text': ''}]},
            {'name': 'Archive Hall', 'kind': 'interior', 'floor': 'wood', 'walls': 'cream',
             'backdrop': 'none', 'mood': 'warm', 'pieces': [
                 {'kind': 'clockwork_gear', 'spot': 'center', 'color': 'brass', 'text': ''},
                 {'kind': 'bookshelf', 'spot': 'back_left', 'color': 'wood', 'text': ''}]},
            {'name': 'Basement Desk', 'kind': 'interior', 'floor': 'wood', 'walls': 'gray',
             'backdrop': 'none', 'mood': 'gloomy', 'pieces': [
                 {'kind': 'clockwork_gear', 'spot': 'center', 'color': 'brass', 'text': ''},
                 {'kind': 'desk', 'spot': 'back_right', 'color': 'wood', 'text': ''}]},
        ])
        self.assertEqual(sets[0]['floor'], 'wood')
        self.assertTrue(all('clockwork_gear' in {p['kind'] for p in s['pieces']} for s in sets))

        bad_places = ['Kitchen'] * 6 + ['Porch'] * 4
        camp_plan = writer.Outline(
            narrator_age_and_situation='x', rule_in_one_sentence='x', what_i_want='find the truth',
            heart='he hid the bill to keep me safe', clue='receipt', clue_payoff='shows payment',
            beats=[writer.OutlineBeat(place=p, why_here='found the receipt there', happens='found receipt',
                                      viewer_learns='x') for p in bad_places])
        camp_msgs = ' '.join(writer.outline_problems(camp_plan))
        self.assertIn('too few', camp_msgs)
        self.assertIn('Too many beats', camp_msgs)

        self.assertTrue(writer.voice_problems('I stepped into the Archive Scriptorium with a calibration dial.'))
        self.assertTrue(writer.voice_problems('We opened a secret canister valve in the laboratory.'))
        self.assertGreaterEqual(writer.sets_wanted(['beat'] * 36), 30)
        import sound, story
        self.assertEqual(story.MAX_SETS, 40)
        groups = list(sound.caption_groups([['In', 0, .2], ['this', .2, .4], ['town,', .4, .7], ['lies', .7, 1.0], ['burn.', 1.0, 1.3]]))
        self.assertTrue(all(len(g) <= 2 for g in groups))

        from types import SimpleNamespace
        glow_ep = SimpleNamespace(title='Old Glow', rule=SimpleNamespace(kind='aura'),
                                  shots=[SimpleNamespace(text='In this town, lies glow yellow.')],
                                  sets=[], design=None)
        shadow_pitch = {'title': 'Dark Tether', 'rule': 'In this town, your shadow shows fear.',
                        'mark': 'a dark tether around people', 'my_exception': 'mine stays still',
                        'other_person': 'Elias', 'secret': 's', 'what_they_secretly_gave_up': 'Elias hid the real trap for years.',
                        'proof_i_find': 'note', 'everyone_assumes': 'still is weak',
                        'what_it_really_means': 'shadow moves only when you stand in danger',
                        'twist': 'the shadow stayed still because he stood ahead', 'ending': 'porch',
                        'wound': 'fear', 'ritual': 'steps ahead', 'keepsake': 'badge', 'line': '"Look."'}
        timer_pitch = {**shadow_pitch, 'title': 'Count Down', 'rule': 'In this town, a number floats over heads.',
                       'mark': 'a floating number above heads', 'what_it_really_means': 'the number is days already lived',
                       'twist': 'his floating number hits zero today'}
        judge_pick = {'scores': [{'index': 0, 'one_simple_rule': 9, 'hook': 9, 'personal_stakes': 9,
                                  'twist_follows_from_rule': 9, 'easy_to_follow': 9, 'meaning': 9, 'gut_punch': 9,
                                  'problem': ''}]}
        seq = iter([{'pitches': [shadow_pitch] * 4 + [timer_pitch]}, judge_pick])
        with mock.patch.object(writer, 'chat', side_effect=lambda *a, **k: next(seq)):
            picked = writer.pitch('m', '', [glow_ep], lambda: 60, ['ex'], rounds=1)
        self.assertEqual(picked.title, 'Count Down')

        # Live c195c58363fb failure-mode regressions: ASS non-overlap, lead naming, prop nouns, exterior routing
        self.assertEqual(writer.clean_character_name("Leo's Friend", 'Me'), 'Me')
        self.assertIn('earbud', writer.prop_nouns('Earbud Case'))
        self.assertTrue(writer.voice_problems('Her larynx was trapped in a cumulative deletion battery pack.'))
        self.assertNotIn('pillar', writer.FILLERS['interior'])
        from story import Shot
        s_obj = Shot(camera='left', speaker='narrator', actor='left', action='idle', expression='neutral',
                     prop='none', sign='NONE', text='In this town, lies hurt.')
        ass_text = sound.captions(s_obj, [['In', .05, .13], ['this', .13, .26], ['town,', .21, .79], ['every', .79, 1.02]], 432, 768)
        ev_times = [line.split(',')[1:3] for line in ass_text.splitlines() if line.startswith('Dialogue: 0,')]
        for (_, prev_end), (next_start, _) in zip(ev_times, ev_times[1:]):
            self.assertLessEqual(prev_end, next_start)
        anime_ass = sound.captions(s_obj, [['In', .05, .13], ['this', .13, .26], ['town,', .21, .79]], 432, 768, anime=True)
        lines = [line for line in anime_ass.splitlines() if line.startswith('Dialogue: 0,')]
        self.assertEqual([line.rsplit('}', 1)[1] for line in lines], ['IN', 'THIS', 'TOWN'])  # one word, caps, no comma
        self.assertIn('Style: Caption,Arial Black,', anime_ass)
        self.assertNotIn('Arial Black', ass_text)  # Classic keeps its caption
        num_prod = writer.sanitize_production({
            'title': 'Count Fix', 'lead': "Leo's Friend", 'other': 'Leo',
            'rule': {'kind': 'label', 'left': {'text': '10YRS', 'color': 'red'},
                     'right': {'text': 'HEAR', 'color': 'cyan'}, 'crowd': {'text': '0', 'color': 'orange'}},
            'sets': [{'name': 'Bakery', 'kind': 'interior', 'pieces': []},
                     {'name': 'Bedroom', 'kind': 'interior', 'pieces': []}],
            'hero_prop': {'name': 'Earbud Case', 'looks_like': 'a white case'},
        }, rule_text='In this town, every lie adds a second of silence.', script='On the crosswalk, a businessman freezes. In the park, a kid stops.')
        self.assertEqual(num_prod['lead'], 'Me')
        self.assertEqual(num_prod['rule']['right']['text'], '0')
        self.assertTrue(any(s['kind'] == 'exterior' for s in num_prod['sets']))

        # 31dd8a7210f8 regressions: quote-split boundary, junk piece filtering, label sync, hard word cap pruning
        beats_q = writer.split_beats('In this town, rules hurt. "I pay that debt every day." I stare at the band on the counter.', 120)
        self.assertFalse(any(b.endswith(' I') or b == 'I' for b in beats_q))
        self.assertEqual(writer.sanitize_piece_kind('elara_wrist_detail'), '')
        self.assertEqual(writer.sanitize_piece_kind('prop'), '')
        long_draft = 'In this town, numbers float over heads. ' + ' '.join(
            [f'Line {k} shows another detail about the long walk across town every single day.' for k in range(55)]) + ' "It was always you." I drop my bag and smile.'
        trimmed = writer._prune_to_budget(None, long_draft, 200, 170, 215, lambda: 60)
        self.assertLessEqual(len(trimmed.split()), 215)
        self.assertIn('It was always you.', trimmed)
        self.assertIn('smile.', trimmed)




if __name__ == '__main__':
    unittest.main()

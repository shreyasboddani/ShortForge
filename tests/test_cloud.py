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
    def test_import_audit_names_everything_that_will_be_ignored(self):
        story = cloud_story.CloudStory(
            title='The Yellow Bus Pass', rule='In this town, your shadow detaches when you skip doing something you hate.',
            hero_prop='yellow bus pass', script=SAMPLE_STORY, other_person='Leo', left_mark='SILENT',
            hero_prop_edit_trigger='punches a gold star',
            places=[{'name': 'Crosswalk', 'backdrop': 'suburb'}, 'School Bus', 'Corner Bakery', 'School Cafeteria',
                    'Harbor Dock', 'Lighthouse Stairwell', 'Moon Base'],
            extra_props=[{'name': 'rubber duck', 'looks_like': 'a yellow duck'}],
            beats=[{'line': 'Leo smiles at me on the bus.', 'place': 'Bus Depot', 'camera': 'dolly', 'extra_prop': 'kite'}])
        _, report = cloud_story.compile_cloud_story(story, use_local_art=False)
        audit = ' | '.join(report['staging_audit'])
        for expected in ('left_mark "SILENT"', 'backdrop "suburb"', 'not word-for-word in the script, so it is ignored',
                         'place "Bus Depot"', 'camera "dolly"', 'extra_prop "kite"', '"rubber duck" is never mentioned',
                         'hero_prop_edit_trigger', 'place "Moon Base" is never reached', 'no role'):
            self.assertIn(expected, audit)

    def test_still_check_flags_artifacts_hidden_faces_and_crops(self):
        import checks
        shot = next(iter(cloud_story.compile_cloud_story(cloud_story.CloudStory(
            title='The Yellow Bus Pass', rule='In this town, your shadow detaches when you skip doing something you hate.',
            hero_prop='yellow bus pass', script=SAMPLE_STORY), use_local_art=False)[0].shots))
        shot = shot.model_copy(update={'camera': 'two', 'action': 'look',
                                       'blocking': shot.blocking.model_copy(update={'object': 'none'})})
        look = checks.StillLook(people=2, monster_visible=False, small_object_in_hand=False, too_dark=False,
                                view_blocked=False, face_visible=False, head_cut_off=True, text_cut_off=False,
                                glow_bubble=True, floating_object=True)
        found = checks.still_problems(look, shot, None)
        for problem in ('face_hidden', 'cut_off', 'glow_artifact', 'floating_object'):
            self.assertIn(problem, found)
        clean = look.model_copy(update={'face_visible': True, 'head_cut_off': False, 'glow_bubble': False,
                                        'floating_object': False})
        self.assertFalse({'face_hidden', 'cut_off', 'glow_artifact', 'floating_object'} & set(checks.still_problems(clean, shot, None)))
        holding = shot.model_copy(update={'blocking': shot.blocking.model_copy(update={'object': 'letter'})})
        self.assertNotIn('floating_object', checks.still_problems(look, holding, None))  # a held prop is not floating

    def test_narrated_everyday_objects_are_staged(self):
        self.assertEqual(cloud_story._builtin_object('Inside was an old job acceptance letter.'), 'letter')
        self.assertEqual(cloud_story._builtin_object('Grandpa hands me a key.'), 'key')
        self.assertIsNone(cloud_story._builtin_object('My name is printed in big letters on the wall.'))
        self.assertEqual(cloud_story._builtin_object('I find a photo of us.', {'letter', 'key'}), 'letter')

    def test_cloud_places_follow_the_story_not_passing_mentions(self):
        story = cloud_story.CloudStory(
            title='The Yellow Bus Pass', rule='In this town, your shadow detaches when you skip doing something you hate.',
            hero_prop='yellow bus pass', script=SAMPLE_STORY,
            places=['Crosswalk', 'School Bus', 'Corner Bakery', 'School Cafeteria', 'Harbor Dock', 'Lighthouse Stairwell'],
            beats=[{'line': 'Later in the school cafeteria, a kid laughs at my glued dark outline.', 'place': 'School Cafeteria',
                    'cast': 'left', 'camera': 'wide', 'expression': 'sad'}])
        episode, _ = cloud_story.compile_cloud_story(story, use_local_art=False)
        names = {s.slot: s.name.split('#')[0].strip() for s in episode.sets}
        seq = [names[shot.blocking.location] for shot in episode.shots]
        runs = [seq[0]] + [b for a, b in zip(seq, seq[1:]) if a != b]
        self.assertEqual(runs, ['Crosswalk', 'Corner Bakery', 'School Bus', 'School Cafeteria', 'Harbor Dock', 'Lighthouse Stairwell'])
        cafeteria = next(shot for shot in episode.shots if shot.text.startswith('Later in the school cafeteria'))
        self.assertEqual(cafeteria.expression, 'sad')
        layouts = {}
        for s in episode.sets:  # a place keeps its core layout every time it returns
            layouts.setdefault(s.name.split('#')[0].strip(), []).append([p.kind for p in s.pieces][:4])
        self.assertTrue(all(all(v == group[0] for v in group) for group in layouts.values()), layouts)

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
                       '"stories"', 'UNLIMITED UNSEEN SETTINGS', '1.20x', 'ANTI-COLLISION',
                       'STRICTLY BANNED WORDS', 'hero_prop_edit_looks_like'):
            self.assertIn(phrase, cloud_story.CHAT_SETUP_PROMPT)
        for phrase in ('SYSTEM UPGRADE PATCH', 'UNLIMITED UNSEEN LOCATIONS', 'hero_prop_edit_looks_like', 'extra_props'):
            self.assertIn(phrase, cloud_story.CHAT_UPDATE_PROMPT)
        for phrase in ('BANNED WORDS', 'hero_prop_edit_looks_like', 'visual_brief', 'extra_props',
                       'OVERHEAD MARK & COLOR LOCK', 'KINETIC 1.6s', '"lighting":', '"materials":', 'mars | space | moon'):
            self.assertIn(phrase, prompt)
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
        self.assertTrue(any(p.decal == 'star' and p.show_when == 'changed' for p in ex_ep.design.props[0].pieces))
        doc_md = (Path(__file__).resolve().parents[1] / 'docs' / 'CLOUD_MASTER_PROMPT.md').read_text(encoding='utf-8')
        self.assertIn(cloud_story.CHAT_SETUP_PROMPT, doc_md)
        self.assertIn(cloud_story.CHAT_UPDATE_PROMPT, doc_md)
        self.assertIn('bus', writer.place_words('School Bus'))
        self.assertIn('gym', writer.place_words('School Gym'))
        with mock.patch.object(cloud_browser, 'discover_chrome_profiles',
                               return_value=[('Profile 3', 'Work [Profile 3]'), ('Default', 'Your Chrome [Default]')]):
            self.assertEqual(cloud_browser.resolve_chrome_profile('Shreyas(Work)'), 'Profile 3')
            self.assertEqual(cloud_browser.resolve_chrome_profile('Work'), 'Profile 3')

    def test_unseen_bank_mars_and_lunchbag_smiley_edit(self):
        script = (
            'In this town, every promise you keep leaves a bright gold line on your wrist. '
            'At the crosswalk, a banker rushes past with five shining stripes on his cuff. '
            'Inside the corner bakery, the baker grins while serving warm buns. '
            'Inside the bank lobby, the teller stamps papers behind tall brass bars while my wrist stays blank. '
            'Dad Ben meets me inside our warm kitchen carrying a plain brown lunch bag. '
            'He uncorks a thick marker and slowly draws a smiley face onto the brown lunch bag. '
            'Our ginger tabby cat hops onto a chair watching him finish the round eyes cleanly. '
            'Outside by the front porch, I hold the smiley lunch bag tight as cold wind hits. '
            'On the sidewalk, kids point and laugh at my empty cuff beside the smiley lunch bag. '
            'After school I follow Dad into the vault hallway at the bank after closing time. '
            'Behind the steel door sit fifty savings books with my name dated every Friday. '
            '"Every gold mark on my wrist came from keeping your college savings alive," Dad says quietly. '
            'I squeeze the smiley lunch bag tight and step beside him toward home.'
        )
        payload = json.dumps({
            'stories': [{
                'title': 'Smiley Bag Promise',
                'rule': 'In this town, every promise you keep leaves a bright gold line on your wrist.',
                'mark_kind': 'label',
                'other_person': 'Ben, my dad',
                'hero_prop': 'lunch bag',
                'hero_prop_looks_like': 'a plain crinkled brown paper lunch bag',
                'hero_prop_edit_looks_like': 'a brown paper lunch bag with a black smiley face drawn on front',
                'hero_prop_edit_trigger': 'draws a smiley face',
                'extra_props': [{'name': 'tabby cat', 'looks_like': 'an orange tabby cat', 'where': 'Our Kitchen'}],
                'places': [
                    {'name': 'Town Crosswalk', 'kind': 'exterior', 'floor': 'street', 'backdrop': 'city', 'key_objects': ['crosswalk_stripe', 'traffic_light']},
                    {'name': 'Corner Bakery', 'kind': 'interior', 'floor': 'tile', 'key_objects': ['pastry_case', 'cash_register']},
                    {'name': 'First National Bank', 'kind': 'interior', 'floor': 'tile', 'backdrop': 'none', 'key_objects': ['bank_counter', 'vault_door']},
                    {'name': 'Our Kitchen', 'kind': 'interior', 'floor': 'wood', 'key_objects': ['table', 'cat']},
                    {'name': 'Front Porch', 'kind': 'exterior', 'floor': 'wood', 'backdrop': 'suburban', 'key_objects': ['bench']},
                ],
                'script': script,
            }]
        })
        stories = cloud_story.parse_cloud_payload(payload)
        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            ep, _ = cloud_story.compile_cloud_story(stories[0], seconds=60)
        # Verify unseen bank builders, Mars/custom primitives, cat prop, and live smiley decal
        self.assertTrue(any(p.decal == 'smiley' and p.show_when == 'changed' for p in ep.design.props[0].pieces))
        self.assertTrue(any(p.slot == 'custom_b' and 'cat' in p.name.lower() for p in ep.design.props))
        all_pieces = {p.kind for s in ep.sets for p in s.pieces}
        self.assertIn('bank_counter', all_pieces)
        self.assertTrue(any(s.action == 'draw' and s.blocking.state == 'changed' for s in ep.shots))

    def test_stills_check_separates_gpu_vram_and_reports_progress(self):
        from contextlib import contextmanager
        import checks
        import story

        ep_story = cloud_story.parse_cloud_payload(cloud_story.CHAT_SETUP_PROMPT[cloud_story.CHAT_SETUP_PROMPT.index('{\n  "stories"'):])[0]
        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            ep, _ = cloud_story.compile_cloud_story(ep_story, seconds=60)
        events = []

        @contextmanager
        def fake_ctx():
            events.append('enter_ctx')
            yield
            events.append('exit_ctx')

        def fake_preview(*args, **kwargs):
            events.append('preview')
            return None

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shot1 = folder / 'shot-01'
            shot1.mkdir()
            (shot1 / 'frame-0001.jpg').write_bytes(b'x')
            with mock.patch.object(media, 'preview_episode', side_effect=fake_preview), \
                 mock.patch.object(checks, 'still_path', return_value=shot1 / 'frame-0001.jpg'), \
                 mock.patch.object(checks, 'look_at', return_value=checks.StillLook(people=2, monster_visible=True, small_object_in_hand=True, too_dark=False, view_blocked=False)), \
                 mock.patch.object(checks, '_unload_vision_model'):
                msgs = []
                _, notes = checks.check_stills(ep, folder, media.Limits(60), say=msgs.append, rounds=2, local_ctx=fake_ctx)
        self.assertEqual(events[:3], ['preview', 'enter_ctx', 'exit_ctx'])
        self.assertTrue(any('Local vision checking still' in m for m in msgs))

    def test_changed_mark_tracks_correct_side_and_transition_word(self):
        script = (
            'In this town, floating numbers count mistakes every day. '
            'At the crosswalk, a kid runs past with two glowing yellow overhead. '
            'Inside the corner bakery, a man drops bread while his tag climbs to four. '
            'On the sidewalk outside, Dad Ben holds a badge shining calm green zero. '
            'My counter stays stubborn red twelve across every class and hallway at school. '
            '"I carry a tiny piece for you on every trip," Dad says gently. '
            'My twelve becomes thirteen right as Dad slips the piece inside his badge. '
            'I step beside him toward our kitchen with thirteen shining brightly.'
        )
        payload = json.dumps({
            'stories': [{
                'title': 'Thirteen Badge Test',
                'rule': 'In this town, floating numbers count mistakes.',
                'mark_kind': 'label',
                'left_mark': '12',
                'left_color': 'red',
                'right_mark': '0',
                'right_color': 'green',
                'crowd_mark': '2',
                'crowd_color': 'gold',
                'changed_mark': '13',
                'changed_color': 'red',
                'other_person': 'Ben, my dad',
                'hero_prop': 'photo print',
                'places': ['Crosswalk', 'Bakery', 'Kitchen'],
                'script': script,
            }]
        })
        story_obj = cloud_story.parse_cloud_payload(payload)[0]
        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            ep, _ = cloud_story.compile_cloud_story(story_obj, seconds=35)
        self.assertEqual(ep.rule.changed_side, 'left')
        for sh in ep.shots:
            if 'I carry a piece' in sh.text:
                self.assertEqual(sh.blocking.rule, 'shown')
            if 'becomes thirteen' in sh.text:
                self.assertEqual(sh.blocking.rule, 'changed')

    def test_no_false_one_woman_featured_or_color_text_mismatch(self):
        script = (
            'In this town, your glowing tag counts every person you made laugh. '
            'At the crosswalk, a kid rushes by with glowing tag thirty overhead. '
            'On the sidewalk, Dad Ben stands beside me with a calm green zero badge. '
            'My glowing tag stays stuck at red zero while everyone stares. '
            'One woman points at my joke card and starts laughing too. '
            'My zero becomes one right as Dad laughs with tears in his eyes.'
        )
        payload = json.dumps({
            'stories': [{
                'title': 'One Laugh Guard',
                'rule': 'In this town, your glowing tag counts every person you made laugh.',
                'mark_kind': 'label',
                'left_mark': '0',
                'left_color': 'red',
                'right_mark': 'WHITE',
                'right_color': 'red',  # deliberately mismatched against text 'WHITE'
                'crowd_mark': '3',
                'crowd_color': 'gold',
                'changed_mark': '1',
                'changed_color': 'green',
                'other_person': 'Ben, my dad',
                'hero_prop': 'joke card',
                'places': ['Crosswalk', 'Sidewalk', 'Kitchen'],
                'script': script,
            }]
        })
        story_obj = cloud_story.parse_cloud_payload(payload)[0]
        # Pad lightly to clear 80-word minimum while keeping all test clauses intact
        story_obj = story_obj.model_copy(update={
            'script': story_obj.script + ' We walk home past the bakery and sit together in our warm kitchen beside our glowing tags.'
        })
        with mock.patch.object(cloud_story, 'os_has_local_model', return_value=False):
            ep, _ = cloud_story.compile_cloud_story(story_obj, seconds=40)
        # 'WHITE' label color must never render in mismatched red
        self.assertEqual(ep.rule.right.color, 'white')
        # Opening townsperson with 'thirty' extracts 30 cleanly
        crosswalk_feat = [sh.blocking.featured for sh in ep.shots if 'thirty' in sh.text.lower()]
        self.assertEqual(crosswalk_feat, ['30'])
        # Post-exception 'One woman points at my joke card' must NEVER assign featured='1': she stands beside me
        # wearing the town's mark, not a number read from the line
        woman_shots = [sh for sh in ep.shots if 'one woman' in sh.text.lower()]
        self.assertTrue(woman_shots)
        self.assertEqual(woman_shots[0].blocking.featured, '3')
        self.assertEqual(woman_shots[0].blocking.cast, 'both')

    def test_cloud_batch_queue_runs_after_active_batch(self):
        import desktop
        from types import SimpleNamespace

        valid_json = cloud_story.CHAT_SETUP_PROMPT[cloud_story.CHAT_SETUP_PROMPT.index('{\n  "stories"'):]
        win = desktop.StudioWindow.__new__(desktop.StudioWindow)
        win.closing = False
        win.worker = None
        win.outside = None
        win.active_batch = None
        win.queue_armed = False
        win.pending_cloud = []
        win.cloud_json_box = mock.Mock()
        win.cloud_json_box.toPlainText.return_value = valid_json
        win.preset = mock.Mock(currentData=lambda: 'standard')
        win.cloud_seconds = mock.Mock(value=lambda: 120)
        win.encoder = mock.Mock(currentData=lambda: 'h264_amf')
        win.minutes = mock.Mock(value=lambda: 0)
        win.cloud_status = mock.Mock()
        win.cloud_stage_btn = mock.Mock()
        win.cloud_queue_btn = mock.Mock()
        win.cloud_queue_label = mock.Mock()
        win.cloud_clear_queue_btn = mock.Mock()
        win.cloud_start_queue_btn = mock.Mock()
        win.check_music = lambda: None
        win.note_activity = mock.Mock()
        win.update_home = mock.Mock()
        win.refresh_queue = mock.Mock()
        win.error = mock.Mock(side_effect=AssertionError('Unexpected error dialog'))

        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(desktop, 'HOME', Path(tmp)):
            # 1. Queue while another batch is already running
            is_busy = True
            win.producing = lambda: is_busy
            win.queue_cloud_paste()
            self.assertEqual(len(win.pending_cloud), 1)
            self.assertTrue(win.queue_armed)
            win.cloud_json_box.clear.assert_called_once()
            win.cloud_queue_btn.setText.assert_called_with('Queue After Current')
            win.cloud_stage_btn.setEnabled.assert_called_with(False)

            # 2. Persistence round-trip (including armed=True across Studio restarts)
            reloaded = win._load_pending_cloud()
            self.assertEqual(len(reloaded), 1)
            self.assertEqual(reloaded[0]['count'], 1)
            self.assertTrue(win._loaded_armed)

            # 3. Once the active batch completes, start_next_queued_cloud_batch pops & starts it
            is_busy = False
            with mock.patch.object(win, '_run_cloud_entry') as runner:
                started = win.start_next_queued_cloud_batch()
            self.assertTrue(started)
            self.assertEqual(len(win.pending_cloud), 0)
            self.assertEqual(win._load_pending_cloud(), [])
            runner.assert_called_once()

            # 4. Pausing disarms auto-start & persists armed=False to disk
            is_busy = True
            win.queue_cloud_paste()
            self.assertTrue(win.queue_armed)
            win.running_batch = lambda: None
            win.cancel_download = mock.Mock()
            win.pause_active()
            self.assertFalse(win.queue_armed)
            win._load_pending_cloud()
            self.assertFalse(win._loaded_armed)

            # 5. CLI drain_cloud_queue waits for active worker and pops/runs armed batches
            import cloud_story as cs_mod
            import publishing as pub_mod
            import shortforge
            import studio as st_mod

            win.clear_queued_cloud_batches()
            win.queue_cloud_paste()  # re-arm with 1 entry in pending_queue.json
            with mock.patch.object(shortforge, 'HOME', Path(tmp)), \
                 mock.patch.object(shortforge, 'running_worker', side_effect=[{'batch': 'prev1'}, None]), \
                 mock.patch.object(shortforge, 'jobs', return_value=[{'status': 'approved'}]), \
                 mock.patch.object(cs_mod, 'enqueue_cloud_batch', return_value=('nextb1', 1)) as enq, \
                 mock.patch.object(shortforge, 'run_batch', return_value=[{'id': 'j1', 'status': 'review'}]) as rb, \
                 mock.patch.object(pub_mod, 'prepare_batch') as prep, \
                 mock.patch('time.sleep'):
                shortforge.drain_cloud_queue(wait_active=True, notify=lambda *_: None)
            enq.assert_called_once()
            rb.assert_called_once()
            prep.assert_called_once()
            self.assertEqual(win._load_pending_cloud(), [])

    def test_all_blender_scripts_have_no_undefined_globals(self):
        import builtins
        import symtable

        builtin_names = set(dir(builtins)) | {'__file__', '__name__', '__package__', 'bpy', 'mathutils'}
        blender_dir = Path(__file__).resolve().parents[1] / 'blender'
        problems = []
        for path in sorted(blender_dir.glob('*.py')):
            module = symtable.symtable(path.read_text(encoding='utf-8'), str(path), 'exec')
            globals_ = builtin_names | {symbol.get_name() for symbol in module.get_symbols()
                                        if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()}
            scopes = list(module.get_children())
            while scopes:
                scope = scopes.pop()
                for symbol in scope.get_symbols():
                    if symbol.is_global() and symbol.is_referenced() and symbol.get_name() not in globals_:
                        problems.append(f'{path.name}:{scope.get_lineno()} ({scope.get_name()}): {symbol.get_name()}')
                scopes.extend(scope.get_children())
        self.assertEqual(problems, [])


if __name__ == '__main__':
    unittest.main()

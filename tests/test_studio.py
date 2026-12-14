import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dashboard
import media
from media import ROOT, Limits, Paused, master_audio, read_json
from sound import align_words, captions
from story import (
    WORLDS, Episode, NarrationEdit, RenderReview, Shot, StagingEdit, apply_narration_edits, check_town_opening, coverage_preflight, direct_batch, feature_scene,
    generate_feature,
    normalize_direction, originality, review_ending,
    review_similarity, review_story_context, story_payload,
    visual_preflight,
)
import studio


class StoryTests(unittest.TestCase):
    def setUp(self):
        self.episode = Episode.model_validate(read_json(ROOT / 'episodes/two-tickets.json'))

    def test_parallel_originality_preserves_order_and_scores(self):
        from concurrent.futures import ProcessPoolExecutor
        previous = [self.episode.model_copy(update={'title': name}) for name in ('First','Second')]
        with ProcessPoolExecutor(max_workers=2) as pool:
            for history in (previous, previous+[self.episode], []):
                self.assertEqual(originality(self.episode, history, pool=pool),
                                 originality(self.episode, history))
            self.assertEqual(originality(self.episode, previous, pool=pool)['closest'], 'First')

    def test_samples_are_valid_and_distinct(self):
        samples = [Episode.model_validate(read_json(path)) for path in (ROOT / 'episodes').glob('*.json')]
        self.assertEqual({episode.setting for episode in samples}, {'station', 'roof', 'archive', 'coast', 'metro'})
        for episode in samples:
            self.assertFalse(originality(episode, [other for other in samples if other != episode])['rejected'])
        self.assertTrue(originality(self.episode, [self.episode])['rejected'])

    def test_town_opening_establishes_the_rule_and_names_the_second_character(self):
        lines = ["In this town, red tags mean stay put.", "Except mine says go.",
                 "Nina is my sister. I need to catch her before the doors lock."]
        check_town_opening(lines, 'Nina')
        with self.assertRaisesRegex(ValueError, 'state the rule'):
            check_town_opening(lines[1:], 'Nina')
        with self.assertRaisesRegex(ValueError, 'Name Nina'):
            check_town_opening(lines[:2] + ['The doors lock in a minute.'], 'Nina')
        with self.assertRaisesRegex(ValueError, 'personal name'):
            check_town_opening(lines, 'The sorter will save the sprout.')

    def test_first_viewer_sees_only_the_cut_in_playback_order(self):
        episode = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        response = {'message': {'content': json.dumps({'gaps': [
            {'shot': 2, 'quote': 'One woman is still sitting', 'missing': 'The marker rule has not been explained.'},
            {'shot': 32, 'quote': 'Outside the cut', 'missing': 'This shot is outside the cut.'},
            {'shot': 2, 'quote': 'An invented line', 'missing': 'This quote was never spoken.'},
        ]})}}
        with patch('story.ollama', return_value=response) as api:
            gaps = review_story_context('local', episode, lambda: 10)
        self.assertEqual([gap.shot for gap in gaps], [2])
        scenes = json.loads(api.call_args.args[1]['messages'][1]['content'])
        shots = [shot for scene in scenes for shot in scene['shots']]
        self.assertEqual([shot['spoken'] for shot in shots], [shot.text for shot in episode.shots])
        self.assertNotIn(episode.logline, json.dumps(scenes))

    def test_rejects_unrenderable_or_unknown_actions(self):
        shot = self.episode.shots[0].model_dump()
        for changes in ({'camera': 'insert', 'prop': 'none'}, {'action': 'reveal', 'prop': 'book'},
                        {'action': '__import__'}, {'argv': ['unknown']}, {'sign': '<script>'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Shot.model_validate(shot | changes)

    def test_an_existing_title_is_rejected_even_with_a_different_script(self):
        other = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json'))
        renamed = other.model_copy(update={'title': self.episode.title.upper() + '!'})
        self.assertEqual(originality(renamed, [self.episode])['closest'], self.episode.title)
        self.assertTrue(originality(renamed, [self.episode])['rejected'])

    def test_feature_replans_a_duplicate_title_before_designing_art(self):
        seen = {'title': self.episode.title.upper(), 'logline': 'A genuinely different logline.'}
        progress = []
        with patch('story.stream_story', side_effect=[seen, RuntimeError('next outline requested')]) as writer, \
                patch('story.design_episode') as art:
            with self.assertRaisesRegex(RuntimeError, 'next outline requested'):
                generate_feature('local', 'block_story', '', 115, [self.episode, self.episode],
                                 lambda: 5, 'coast', progress.append)
        retried = json.loads(writer.call_args.args[0]['messages'][1]['content'])
        self.assertIn(self.episode.title, retried['revision'])
        self.assertEqual(len(retried['previous_plots_to_avoid']), 1)
        art.assert_not_called()

    def test_plot_comparison_needs_matching_events_and_a_real_library_title(self):
        other = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json'))
        for title, matches, rejected in (
                (self.episode.title, ['hook', 'conflict', 'ending'], True),
                (self.episode.title, ['hook', 'choice', 'ending'], False),
                ('Unknown episode', ['hook', 'conflict', 'ending'], False)):
            payload = {'closest_title': title, 'reason': 'Test plot match.'} | {
                f'same_{name}': name in matches for name in ('hook', 'conflict', 'choice', 'ending')}
            with patch('story.ollama', return_value={'message': {'content': json.dumps(payload)}}) as model:
                report = review_similarity('gemma4:12b', other, [self.episode], lambda: 5)
            self.assertEqual(report['too_close'], rejected)
            user_prompt = json.loads(model.call_args.args[1]['messages'][1]['content'])
            self.assertEqual(user_prompt['previous'][0]['title'], self.episode.title)
            self.assertTrue(user_prompt['previous'][0]['resolving_beats'])

    def test_ending_review_catches_identical_static_final_blocking(self):
        story = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json'))
        blocking = story.shots[-1].blocking
        for shot in story.shots[-5:]:
            shot.action = 'idle'
            shot.blocking = blocking
        with patch('story.ollama') as model:
            self.assertFalse(review_ending('gemma4:12b', story, lambda: 5).result_is_staged)
        model.assert_not_called()

    def test_long_coverage_uses_new_props_and_specific_actions(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        coverage_preflight(feature, 108)
        self.assertFalse(visual_preflight(feature))
        broken = feature.model_copy(deep=True)
        broken.shots[0].action = 'walk'
        with self.assertRaisesRegex(ValueError, 'opening transit'):
            coverage_preflight(broken, 108)
        broken = feature.model_copy(deep=True)
        broken.shots[1].blocking.seated = None
        self.assertIn('seated person', visual_preflight(broken)[0])
        manifest = feature.model_dump() | {'design': None}
        with self.assertRaisesRegex(ValueError, 'story object available'):
            Episode.model_validate(manifest)

    def test_scene_direction_fixes_opening_and_keeps_a_visible_handoff(self):
        beat = {'text': 'I hold the loose spring against its old groove.', 'camera': 'wide', 'speaker': 'narrator',
                'actor': 'left', 'expression': 'worried', 'action': 'walk', 'cast': 'left',
                'object': 'none', 'light': 'day', 'state': 'rest'}
        last = beat | {'text': 'I give her the spring and wait for an answer.', 'camera': 'insert', 'action': 'give'}
        opening, handoff = [Shot.model_validate(shot) for shot in
                            feature_scene([beat, last], 'signal_room', 'metro', 'custom_a', [])]
        self.assertEqual((opening.camera, opening.action, opening.blocking.object), ('insert', 'look', 'custom_a'))
        self.assertNotEqual(handoff.camera, opening.camera)
        self.assertEqual((handoff.action, handoff.blocking.cast, handoff.blocking.object), ('give', 'both', 'custom_a'))
        set_down = beat | {'text': 'I put the spring down and let her see the broken end.',
                           'action': 'look', 'object': 'hero'}
        grounded = feature_scene([set_down], 'signal_room', 'metro', 'custom_a', [])
        self.assertEqual((grounded[0]['action'], grounded[0]['actor']), ('set_down', 'left'))
        token = set_down | {'text': 'I put the time token down.', 'object': 'transit_pass'}
        grounded = feature_scene([token], 'signal_room', 'metro', 'custom_a', [], hero_name='time token')
        self.assertEqual(grounded[0]['blocking']['object'], 'custom_a')
        on_bench = beat | {'text': 'I see Eli sitting on the bench.', 'action': 'look'}
        grounded = feature_scene([on_bench], 'concourse', 'metro', 'custom_a', [], cast_names=('Nia', 'Eli'))
        self.assertEqual((grounded[0]['blocking']['seated'], grounded[0]['blocking']['cast']), ('right', 'both'))

    def test_narrated_pickup_corrects_the_blocking_actor_and_action(self):
        beat = {'text': 'I pick up the bent locker tag.', 'camera': 'insert', 'speaker': 'narrator',
                'actor': 'right', 'expression': 'worried', 'action': 'look', 'cast': 'right',
                'object': 'hero', 'light': 'night', 'state': 'rest'}
        shot = Shot.model_validate(feature_scene([beat], 'signal_room', 'metro', 'custom_a', [])[0])
        self.assertEqual((shot.actor, shot.action, shot.blocking.cast), ('left', 'pick_up', 'left'))

    def test_visual_preflight_catches_camera_directions_in_dialogue(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        feature.shots[1].text = f'Shot 2: Wide shot. {feature.shots[1].text}'
        self.assertIn('camera notes in the spoken line', visual_preflight(feature)[0])

    def test_visual_preflight_rejects_an_opening_the_custom_prop_cannot_show(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        feature.shots[0].action = 'open'
        self.assertIn('solid custom prop', visual_preflight(feature)[0])

    def test_frame_review_only_reframes_a_sampled_shot_with_its_evidence_intact(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        suggestion = RenderReview(notes=['The marker is too small.'], reframe_shot=4, camera='insert')
        self.assertEqual(studio.reframe_reviewed_shot(feature, suggestion, {1, 9}, 108), feature)
        revised = studio.reframe_reviewed_shot(feature, suggestion, {4}, 108)
        self.assertEqual(revised.shots[3].camera, 'insert')
        self.assertEqual(revised.shots[3].blocking, feature.shots[3].blocking)

    def test_narration_edits_preserve_blocking_and_reject_duplicates(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        replacement = "I hear the click, but that thing still won't go blue."
        edited = apply_narration_edits(feature, [NarrationEdit(shot=1, line=replacement),
                                                NarrationEdit(shot=3, line=replacement)], 108)
        self.assertEqual(edited.shots[0].text, replacement)
        self.assertEqual(edited.shots[2], feature.shots[2])
        self.assertEqual(edited.shots[0].blocking, feature.shots[0].blocking)

    def test_staging_repair_changes_the_action_and_requires_a_valid_object(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        repair = StagingEdit(shot=1, actor='left', action='pick_up', cast='left', object='custom_a', seated=None)
        edited = apply_narration_edits(feature, [], 108, staging_edits=[repair])
        self.assertEqual(edited.shots[0].action, 'pick_up')
        self.assertEqual(edited.shots[0].text, feature.shots[0].text)
        invalid = repair.model_copy(update={'object': 'watering_can'})
        self.assertEqual(apply_narration_edits(feature, [], 108, staging_edits=[invalid]), feature)

    def test_cast_variants_enter_the_render_signature_and_require_a_distinct_pair(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        cast_look = {'left': {'silhouette': 'curls', 'jacket': 'red'},
                     'right': {'silhouette': 'cap', 'jacket': 'cream'}}
        directed = Episode.model_validate(feature.model_dump() | {'cast_look': cast_look})
        signature = lambda episode: media.shot_signature(episode, episode.shots[0], 0, 'preview', 'cpu')
        self.assertNotEqual(signature(directed), signature(feature))
        cast_look['right']['silhouette'] = 'curls'
        with self.assertRaisesRegex(ValueError, 'different silhouette'):
            Episode.model_validate(feature.model_dump() | {'cast_look': cast_look})

    def test_measured_short_audio_holds_render_before_blender(self):
        feature = Episode.model_validate(read_json(ROOT / 'episodes/hold-it-for-me.json'))
        with tempfile.TemporaryDirectory() as folder, patch.object(media, 'Voice') as voice, \
                patch.object(media, 'tool', side_effect=lambda name: name), patch.object(media, 'command') as process:
            voice.return_value.synthesize.return_value = {'frames': 60, 'words': [], 'energy': [], 'timing': 'test'}
            with self.assertRaisesRegex(ValueError, '48.0s for a 115s brief'):
                media.render_episode(feature, Path(folder), 'fast', 'cpu', Limits(10, disk_gb=0),
                                     lambda _: None, target_seconds=115)
            process.assert_not_called()

    def test_alignment_preserves_known_spelling_and_remains_ordered(self):
        words, method = align_words('Three Alder tickets.', [('Three', .1, .36), ('tickets', .67, .96)], 1.0)
        self.assertEqual(method, 'whisper')
        self.assertEqual(words[1], ['Alder', .36, .67])
        self.assertEqual(words[-1][0], 'tickets.')
        fallback, method = align_words('One two three', [], .9)
        self.assertEqual(method, 'estimated')
        self.assertEqual(fallback[-1][2], .9)
        ass = captions(self.episode.shots[0], words, 432, 768, 'Curly {example}')
        self.assertIn(r'\pos(', ass)
        self.assertNotIn('{EXAMPLE}', ass)

    def test_cinematic_manifest_checks_cast_and_location_variety(self):
        episode = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json'))
        self.assertEqual(len({shot.blocking.location for shot in episode.shots}), 5)
        dup = episode.model_dump()
        for shot in dup['shots']:
            shot['blocking']['location'] = 'kitchen'
        with self.assertRaisesRegex(ValueError, 'three distinct locations'):
            Episode.model_validate(dup)
        shot = episode.shots[2].model_dump()
        shot['blocking']['cast'] = 'left'
        with self.assertRaisesRegex(ValueError, 'acting character'):
            Shot.model_validate(shot)

    def test_writer_schema_requests_spoken_cinematic_shots(self):
        schema = story_payload('gemma4:12b', 'block_story', '', '', 58, [])['format']
        self.assertEqual(schema['properties']['version']['const'], 2)
        shot = schema['$defs']['Shot']
        self.assertIn('blocking', shot['required'])
        self.assertNotIn('none', shot['properties']['speaker']['enum'])
        self.assertGreater(shot['properties']['text']['minLength'], 0)

    def test_each_world_limits_the_writer_to_available_sets(self):
        for world, locations in WORLDS.items():
            schema = story_payload('gemma4:12b', 'block_story', '', '', 58, [], world=world)['format']
            self.assertEqual(schema['properties']['setting']['const'], world)
            self.assertEqual(schema['$defs']['Blocking']['properties']['location']['enum'], list(locations))
        current = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json')).model_dump()
        with self.assertRaisesRegex(ValueError, 'selected story world'):
            Episode.model_validate(current | {'setting': 'alpine'})

    def test_director_chat_limits_changes_to_local_batch_options(self):
        response = dict(reply='I will lead with an orbital story.', standing='Sharper hooks.',
                        next_batch='A visible payoff.', lead_world='orbital', duration=44, mode=None)
        with patch('story.ollama', return_value={'message': {'content': json.dumps(response)}}):
            self.assertEqual(direct_batch('gemma4:12b', 'Start in space', {}, lambda: 70), response)

    def test_unstaged_model_insert_uses_available_subject(self):
        episode = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json')).model_dump()
        shot = episode['shots'][0]
        shot['blocking']['object'] = 'none'
        shot['text'] = 'A line\nwith a wrap.'
        adjustments = normalize_direction(episode)
        self.assertEqual(shot['camera'], 'left')
        self.assertEqual(shot['text'], 'A line with a wrap.')
        self.assertEqual(len(adjustments), 1)

    def test_three_repeated_framings_are_varied_before_validation(self):
        shot = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json')).shots[0]
        prepared = {'shots': [shot.model_dump() for _ in range(3)]}
        self.assertEqual(len(normalize_direction(prepared)), 1)
        self.assertEqual(prepared['shots'][2]['camera'], 'left')

    def test_writer_can_repair_a_handoff_missing_its_cast_and_prop(self):
        episode = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json'))
        first = episode.shots[0].model_dump()
        final = first | {'action': 'give', 'camera': 'two',
                         'blocking': first['blocking'] | {'object': 'none', 'cast': 'left'}}
        self.assertEqual(len(normalize_direction({'shots': [first, final]})), 2)
        cooked = Shot.model_validate(final)
        self.assertEqual(cooked.blocking.cast, 'both')
        self.assertEqual(cooked.blocking.object, 'tin')

    def test_visual_preflight_catches_prop_substitution_in_an_insert(self):
        episode = Episode.model_validate(read_json(ROOT / 'episodes/the-morning-i-hid.json'))
        self.assertEqual(visual_preflight(episode), [])
        episode.shots[0].text = 'I pulled the pencil into the light.'
        self.assertIn('storyboard uses tin', visual_preflight(episode)[0])

    def test_local_music_has_finite_mix_and_rights_record(self):
        with tempfile.TemporaryDirectory() as folder:
            track = Path(folder) / 'background.mp3'
            self.assertIsNone(master_audio(track, 65)[2])
            track.write_bytes(b'user audio fixture')
            source, filters, report = master_audio(track, 65)
            self.assertEqual(source[-1], track)
            self.assertIn('atrim=duration=65.00000', filters[1])
            self.assertIn('sidechaincompress', filters[1])
            self.assertEqual(report['publication_clearance'], 'unverified')
            media.save_json(track.with_suffix('.json'), {'source_name': 'Original.mp3', 'sha256': report['sha256']})
            self.assertEqual(master_audio(track, 65)[2]['source_name'], 'Original.mp3')
            track.write_bytes(b'Unexpected replacement')
            with self.assertRaisesRegex(ValueError, 'background MP3 changed'):
                master_audio(track, 65)
            track.unlink()
            with self.assertRaisesRegex(FileNotFoundError, 'background MP3 is missing'):
                master_audio(track, 65)

    def test_deadline_and_pause_flag(self):
        with self.assertRaises(Paused):
            Limits(-.1).check()
        with tempfile.TemporaryDirectory() as folder:
            flag = Path(folder) / 'pause'
            flag.touch()
            with self.assertRaises(Paused):
                Limits(stop=flag).check()


class QueueTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name)
        for module in (studio, media, dashboard):
            swap = patch.object(module, 'HOME', self.home)
            swap.start()
            self.addCleanup(swap.stop)
        self.episode = Episode.model_validate(read_json(ROOT / 'episodes/petty-weather.json'))

    def test_app_can_see_a_worker_started_elsewhere(self):
        self.assertIsNone(studio.running_worker())
        with studio.worker_lock('batch-1'):
            found = studio.running_worker()
            self.assertEqual(found['batch'], 'batch-1')
            with self.assertRaises(RuntimeError):
                with studio.worker_lock('batch-2'):
                    pass
        self.assertIsNone(studio.running_worker())
        self.assertFalse((self.home / 'worker.json').exists())

    def test_five_video_batch_allocates_a_different_world_to_each_job(self):
        batch = studio.enqueue(5, lead_world='orbital')
        configurations = [row['config'] for row in studio.jobs(batch)]
        assigned = [config['world'] for config in configurations]
        self.assertEqual(assigned[0], 'orbital')
        self.assertEqual(set(assigned), set(WORLDS))
        self.assertEqual(len({config['arc'] for config in configurations}), 5)

    def test_partial_manifest_jobs_and_id_gate(self):
        batch = studio.enqueue(manifests=(self.episode,))
        row = studio.jobs(batch)[0]
        self.assertEqual(row['status'], 'ready')
        self.assertEqual(row['config']['mode'], 'comedy')
        self.assertEqual(studio.history(), [self.episode])
        with self.assertRaises(ValueError):
            studio.job_folder('../secrets')

    def test_imported_manifest_batches_accept_any_story_count(self):
        batch = studio.enqueue(manifests=(self.episode, self.episode))
        self.assertEqual(len(studio.jobs(batch)), 2)
        with self.assertRaises(ValueError):
            studio.enqueue(count=2)

    def test_approval_gate_and_dry_run(self):
        batch = studio.enqueue(manifests=(self.episode,))
        job_id = studio.jobs(batch)[0]['id']
        folder = studio.job_folder(job_id)
        with self.assertRaises(ValueError):
            studio.export(job_id, self.home / 'exports', dry_run=True)
        (folder / 'episode.mp4').write_bytes(b'test fixture')
        (folder / 'qa.json').write_text('{"passed": true}', encoding='ascii')
        studio.set_job(job_id, 'review', 'QA passed')
        studio.review(job_id, 'approved')
        path = studio.export(job_id, self.home / 'exports', dry_run=True)
        self.assertEqual(json.loads(path.read_text())['operation'], 'local dry run')
        self.assertIsNone(json.loads(path.read_text())['platform_disclosure_decision'])

    def test_resuming_completed_jobs_does_not_render_again(self):
        batch = studio.enqueue(manifests=(self.episode,))
        renderer = lambda *_args, **_options: {'passed': True}
        with patch.object(studio, 'render_episode', side_effect=renderer) as mock:
            studio.run_batch(batch, notify=lambda _: None)
            studio.run_batch(batch, notify=lambda _: None)
        mock.assert_called_once()
        self.assertEqual(studio.jobs(batch)[0]['status'], 'review')

    def test_write_only_leaves_manifest_ready_without_rendering(self):
        batch = studio.enqueue(manifests=(self.episode,))
        with patch.object(studio, 'render_episode') as renderer:
            studio.run_batch(batch, notify=lambda _: None, write_only=True)
        renderer.assert_not_called()
        self.assertEqual(studio.jobs(batch)[0]['status'], 'ready')

    def test_batch_renders_each_story_before_writing_the_next_one(self):
        batch = studio.enqueue(3)
        first = studio.jobs(batch)[0]['id']
        folder = studio.job_folder(first)
        folder.mkdir(parents=True)
        media.save_json(folder / 'episode.json', self.episode.model_dump())
        studio.set_job(first, 'ready', 'Manifest validated')
        order = []

        def write(*args):
            order.append('write')
            return self.episode, {'visual_preflight': []}

        def render(*args, **kwargs):
            order.append('render')

        with patch.object(studio, 'local_writer'), patch.object(studio, 'generate', side_effect=write), \
                patch.object(studio, 'render_episode', side_effect=render):
            rows = studio.run_batch(batch, notify=lambda _: None)
        self.assertEqual(order, ['render', 'write', 'render', 'write', 'render'])
        self.assertTrue(all(row['status'] == 'review' for row in rows))

    def test_five_video_batch_recovers_the_same_failed_slot_from_each_cause(self):
        batch = studio.enqueue(5, encoder='amf')
        initial = studio.jobs(batch)
        first = initial[0]['id']
        studio.set_job(first, 'failed', 'Writing failed', error='The audience needs to know who is calling.')
        writes, renders = [], []

        def write(model, mode, brief, script, seconds, past, budget, world, notify):
            writes.append((world, brief))
            if len(writes) == 1:
                raise studio.StoryValidationError('The rule and its exception conflict.')
            return self.episode, {'visual_preflight': []}

        def render(episode, folder, preset, encoder, *args, **kwargs):
            renders.append((folder.name, encoder))
            if len(renders) == 1:
                raise media.StoryDurationError('The spoken cut is 89s for a 120s brief.')
            if len(renders) == 2:
                raise RuntimeError('ffmpeg.exe exited with 1')

        tags = {'models': [{'name': studio.DEFAULT_MODEL}, {'name': studio.ART_MODEL}]}
        with patch.object(studio, 'local_writer'), patch.object(studio, 'ollama', return_value=tags), \
                patch.object(studio, 'generate', side_effect=write), \
                patch.object(studio, 'render_episode', side_effect=render):
            finished = studio.run_batch(batch, notify=lambda _: None)
        self.assertIn('who is calling', writes[0][1])
        self.assertIn('rule and its exception conflict', writes[1][1])
        self.assertIn('spoken cut is 89s', writes[2][1])
        self.assertEqual([world for world, _ in writes[:3]], [initial[0]['config']['world']] * 3)
        self.assertEqual(renders[:3], [(first, 'amf'), (first, 'amf'), (first, 'cpu')])
        self.assertEqual([row['id'] for row in finished], [row['id'] for row in initial])
        self.assertEqual([row['status'] for row in finished], ['review'] * 5)

    def test_story_slot_returns_after_other_slots_get_a_turn(self):
        batch = studio.enqueue(3)
        rows = studio.jobs(batch)
        order = []

        def write(job, brief, past, limits, update, attempt, problem):
            order.append(job['world'])
            if order.count(job['world']) <= 2 and job['world'] == rows[0]['config']['world']:
                raise studio.StoryValidationError('Fix the relationship setup.')
            return self.episode, {'writer': job['model'], 'target_seconds': job['seconds']}

        with patch.object(studio, 'STORY_ATTEMPTS', 2), patch.object(studio, 'write_draft', side_effect=write), \
                patch.object(studio, 'render_episode'):
            finished = studio.run_batch(batch, notify=lambda _: None)
        worlds = [row['config']['world'] for row in rows]
        self.assertEqual(order, [worlds[0], *worlds, worlds[0]])
        self.assertEqual([row['status'] for row in finished], ['review'] * 3)

    def test_resume_repairs_an_existing_manifest_after_short_voiceover(self):
        batch = studio.enqueue(manifests=(self.episode,))
        job_id = studio.jobs(batch)[0]['id']
        with patch.object(studio, 'render_episode', side_effect=media.StoryDurationError('The spoken cut is 89s.')), \
                patch.object(studio, 'write_draft', side_effect=Paused('Pause requested')):
            self.assertEqual(studio.run_batch(batch, notify=lambda _: None)[0]['status'], 'paused')
        folder = studio.job_folder(job_id)
        self.assertTrue((folder / 'episode.json').is_file())
        self.assertTrue((folder / 'story-repair.json').is_file())
        with patch.object(studio, 'render_episode'), patch.object(
                studio, 'write_draft', return_value=(self.episode, {})) as writer:
            finished = studio.run_batch(batch, notify=lambda _: None)
        self.assertIn('spoken cut is 89s', writer.call_args.args[-1])
        self.assertEqual((finished[0]['id'], finished[0]['status']), (job_id, 'review'))
        self.assertFalse((folder / 'story-repair.json').exists())

    def test_resume_can_select_an_installed_writer_for_unwritten_jobs(self):
        batch = studio.enqueue(model='gemma4:12b')
        model = 'qwen3.6:35b-a3b'
        with patch.object(studio, 'local_writer'), patch.object(studio, 'ollama', return_value={
                'models': [{'name': model, 'size': 10}]}), patch.object(
                studio, 'generate', return_value=(self.episode, {'visual_preflight': []})) as writer:
            studio.run_batch(batch, notify=lambda _: None, write_only=True, model_override=model)
        self.assertEqual(writer.call_args.args[0], model)
        self.assertEqual(studio.jobs(batch)[0]['config']['model'], model)

    def test_loopback_host_and_csrf(self):
        app, _ = dashboard.create_app('127.0.0.1:8765')
        client = app.test_client()
        base = 'http://127.0.0.1:8765'
        self.assertEqual(client.get('/', base_url=base).status_code, 200)
        self.assertEqual(client.get('/', base_url='http://external.invalid').status_code, 403)
        self.assertEqual(client.post('/action/create', base_url=base).status_code, 403)
        self.assertEqual(client.get('/episode/unknown/video', base_url=base).status_code, 404)

    def test_requeued_slot_caps_repair_attempts_and_unexpected_errors_do_not_abort_batch(self):
        batch = studio.enqueue(3)
        rows = studio.jobs(batch)
        calls = {}

        def write(job, brief, past, limits, update, attempt, problem):
            w = job['world']
            calls[w] = calls.get(w, 0) + 1
            if w == rows[0]['config']['world']:
                raise studio.StoryValidationError('Stubborn validation error')
            if w == rows[1]['config']['world']:
                raise IndexError('unexpected bug in slot 2')
            return self.episode, {'writer': job['model'], 'target_seconds': job['seconds']}

        with patch.object(studio, 'STORY_ATTEMPTS', 2), patch.object(studio, 'write_draft', side_effect=write), \
                patch.object(studio, 'render_episode'):
            finished = studio.run_batch(batch, notify=lambda _: None)
        # Slot 0 runs 2 attempts up front + 2 requeued repair rounds = 4 total (bounded, not infinite).
        self.assertEqual(calls[rows[0]['config']['world']], 2 + studio.REQUEUE_ROUNDS)
        self.assertEqual([r['status'] for r in finished], ['failed', 'failed', 'review'])

    def test_recoverable_value_error_requeues_and_attempt2_keeps_primary_writer(self):
        batch = studio.enqueue(3, seconds=120)
        rows = studio.jobs(batch)
        models_seen = []

        def gen(model, mode, brief, script, seconds, past, budget, world, notify):
            models_seen.append((world, model))
            if world == rows[0]['config']['world'] and len([w for w, _ in models_seen if w == world]) <= 2:
                raise ValueError('transient Episode model validation slip')
            return self.episode, {'visual_preflight': []}

        tags = {'models': [{'name': studio.DEFAULT_MODEL}, {'name': studio.ART_MODEL}]}
        with patch.object(studio, 'STORY_ATTEMPTS', 2), patch.object(studio, 'local_writer'), \
                patch.object(studio, 'ollama', return_value=tags), \
                patch.object(studio, 'generate', side_effect=gen), \
                patch.object(studio, 'render_episode'):
            finished = studio.run_batch(batch, notify=lambda _: None)
        first_models = [m for w, m in models_seen if w == rows[0]['config']['world']]
        self.assertEqual(first_models[:2], [studio.DEFAULT_MODEL, studio.DEFAULT_MODEL])
        self.assertEqual([r['status'] for r in finished], ['review', 'review', 'review'])


if __name__ == '__main__':
    unittest.main()

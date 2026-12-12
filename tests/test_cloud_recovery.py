"""Regression cases from an interrupted multi-story Classic import."""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cloud_story as cloud
import media
import sculptor
import studio
from story import design_any_prop, visual_preflight


def source(name):
    lines = [
        'In this town, every lost game adds one point above your head.',
        'I have nine, and I need a tenth to join the team.',
        'My sister Mia saves me a spot at the last table.',
        'His number goes up by one. I sit at the far end of the bench again.',
        'Mia walks with me to the music room to get my sticks.',
        'I tap my knees with my drumstick while she finds the rules.',
        'I notice the name of the last winner on her desk.',
        'We enter the practice room and I lift both sticks to play.',
        'Mia smiles and I start the next round.'
    ]
    return cloud.CloudStory(title=name, rule=lines[0], script=' '.join(lines), other_person='Mia, my sister',
                            hero_prop='wooden drumstick', hero_prop_looks_like='maple stick with red grip',
                            places=['School Yard', 'Music Room', 'Practice Room', 'Bench'],
                            beats=[cloud.CloudBeat(line=s, place='Music Room' if i>3 else 'School Yard',
                                                  action='point') for i,s in enumerate(lines)])


class Recovery(unittest.TestCase):
    def test_foot_support_does_not_slide(self):
        import math
        from blender.stride import walk_pose
        for distance in (1.28, 1.55, 2.7):
            for run in (False, True):
                for lead in (0, 1):
                    plants = {}
                    for tick in range(241):
                        t = tick/240
                        z, phase, legs = walk_pose(distance,t,run,lead)
                        for index,(hip,knee,ankle) in enumerate(legs):
                            self.assertAlmostEqual(hip+knee+ankle, 0)
                            heel = z+.56-.219*math.cos(hip)-.226*math.cos(hip+knee)-.1275
                            self.assertGreaterEqual(heel,-1e-8)
                            stance = math.floor(phase/math.pi + 1e-9)
                            if stance % 2 == index:
                                self.assertAlmostEqual(heel, 0)
                                y = -distance*t + .219*math.sin(hip)+.226*math.sin(hip+knee)
                                self.assertAlmostEqual(y, plants.setdefault(stance, y))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for module, name, value in ((studio, 'HOME', root), (cloud, 'CLOUD_BATCH_DIR', root/'cloud_batches')):
            ctx = patch.object(module, name, value)
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_resume_after_shutdown_in_first_art_pass(self):
        items = [source(f'Game {i}') for i in range(3)]
        raw = json.dumps({'stories':[s.model_dump(exclude_unset=True) for s in items]})
        with patch.object(cloud, 'stage_cloud_job', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                cloud.enqueue_cloud_batch(raw, use_local_writer=False)
        rows = studio.jobs()[::-1]
        self.assertEqual(len(rows), 3)
        for row,item in zip(rows,items):
            original = media.read_json(studio.job_folder(row['id'])/'cloud-source.json')
            self.assertEqual(item, cloud.CloudStory.model_validate(original))
            self.assertNotIn('left_outfit', original)
        with patch('studio.local_writer', return_value=nullcontext()), \
             patch('cloud_story.design_unseen_props_and_sets', return_value=design_any_prop('wooden drumstick','')):
            result = studio.run_batch(rows[0]['batch'], notify=lambda _:None, write_only=True,
                                      model_override='unneeded-writer', minimum_disk_gb=0)
        self.assertEqual([row['status'] for row in result], ['ready']*3)
        self.assertEqual([r['id'] for r in result], [r['id'] for r in rows])

    def test_legacy_restore_checks_entire_order_and_never_replaces_completed_work(self):
        items = [source('A'), source('B'), source('C')]
        batch = studio.enqueue(3, model='chatgpt-cloud')
        rows = studio.jobs(batch)
        for row in rows:
            studio.set_job(row['id'], 'failed', 'Missing cloud manifest')
        ep,_ = cloud.compile_cloud_story(items[0],use_local_art=False)
        folder = studio.job_folder(rows[0]['id'])
        folder.mkdir(parents=True)
        media.save_json(folder/'episode.json',ep.model_dump())
        studio.set_job(rows[0]['id'], 'approved', 'Untouched')
        raw = lambda sources: json.dumps([s.model_dump() for s in sources])
        with self.assertRaises(ValueError):
            cloud.prepare_recovery(batch, raw(items[::-1]))
        path, total = cloud.prepare_recovery(batch,raw(items))
        self.assertEqual(total,2)
        self.assertNotIn(rows[0]['id'],media.read_json(path)['jobs'])
        self.assertFalse((studio.job_folder(rows[1]['id'])/'episode.json').exists())
        with patch('studio.local_writer', return_value=nullcontext()), \
             patch('cloud_story.design_unseen_props_and_sets',return_value=design_any_prop('wooden drumstick','')):
            result = studio.run_batch(batch,notify=lambda _:None,write_only=True,minimum_disk_gb=0)
        self.assertEqual([r['status'] for r in result],['approved','ready','ready'])
        self.assertEqual(result[0]['stage'],'Untouched')

    def test_merged_bench_line_and_playing(self):
        ep,_ = cloud.compile_cloud_story(source('Music'),use_local_art=False)
        self.assertFalse(visual_preflight(ep))
        self.assertTrue(any(s.action=='sit' and s.actor=='left' for s in ep.shots if 'far end' in s.text))
        self.assertTrue(any(s.blocking.gesture=='play_drums' for s in ep.shots))
        self.assertLess(sum(s.action=='point' for s in ep.shots),3)

    def test_quantity_bound_to_noun_and_kept_for_the_next_shot(self):
        from cloud_direction import quantity
        self.assertEqual(quantity('my 9 changes as i open three doors', 'doors?'), 3)
        self.assertIsNone(quantity('i have 7 and hear recordings', 'recordings?'))
        item = source('Record')
        for i, text in [(4, 'Five doors line the wall of our practice hall.'),
                        (5, 'On the recording display I see four recordings.'),
                        (6, 'Beside each one I see the same day.')]:
            item.script = item.script.replace(item.beats[i].line, text)
            item.beats[i].line = text
        ep,_ = cloud.compile_cloud_story(item, use_local_art=False)
        self.assertEqual([s.blocking.quantity for s in ep.shots if s.blocking.quantity], [5, 4, 4])

    def test_worker_contention_never_leaves_duplicate_import(self):
        raw = json.dumps([source('A').model_dump(), source('B').model_dump()])
        with patch.object(studio, 'worker_lock', side_effect=RuntimeError('busy')):
            with self.assertRaisesRegex(RuntimeError, 'busy'):
                cloud.enqueue_cloud_batch(raw, use_local_writer=False)
        self.assertEqual(studio.jobs(), [])
        batch,n = cloud.enqueue_cloud_batch(raw, use_local_writer=False)
        self.assertEqual(n, 2)
        self.assertEqual([r['status'] for r in studio.jobs(batch)], ['ready','ready'])

    def test_model_startup_failure_returns_recoverable_batch(self):
        raw = json.dumps([source('A').model_dump()])
        with patch.object(studio, 'local_writer', side_effect=OSError('offline')):
            batch, n = cloud.enqueue_cloud_batch(raw)
        self.assertEqual(n,1)
        row, = studio.jobs(batch)
        self.assertEqual(row['status'],'queued')
        self.assertEqual(row['error'],'offline')
        self.assertTrue((studio.job_folder(row['id'])/'cloud-source.json').exists())

    def test_art_brief_once_per_physical_location(self):
        with patch.object(cloud,'design_unseen_props_and_sets',return_value=design_any_prop('wooden drumstick','')) as sculpt:
            ep,_ = cloud.compile_cloud_story(source('Same room'),use_local_art=True)
        briefs = sculpt.call_args.args[4]
        self.assertEqual(len(briefs),len({s.name.split('#')[0].strip() for s in ep.sets}))
        self.assertLess(len(briefs),len(ep.sets))

    def test_no_automatic_box_for_specific_shapes(self):
        self.assertIsNone(cloud._builtin_object('I can see him smiling through the window.'))
        self.assertEqual(cloud._builtin_object('I hold an empty can.'), 'tin')
        self.assertEqual(cloud._builtin_object('I open a box.'), 'tin')
        def parts(n,looks):
            return design_any_prop(n,looks).props[0].pieces
        self.assertTrue(any(p.decal=='star' for p in parts('pink ticket','pink ticket with gold star')))
        self.assertEqual(6,sum(p.shape=='torus' for p in parts('circled sheet','six circled numbers')))
        self.assertNotEqual(parts('small clay frog','green frog'), parts('yellow paper kite','kite'))
        self.assertNotEqual(parts('wooden drumstick','red handle'),parts('blue ruler','wooden ruler'))
        card = parts('activity card','four colored stamps with KAI written beside each one')
        self.assertEqual([p.text for p in card if p.text], ['KAI']*4)
        self.assertEqual(sum(p.shape=='torus' for p in parts('song sheet','a page with 6 circled words')), 6)
        self.assertGreater(len(parts('game guide','two smiling robot players')), 10)
        self.assertGreater(len(parts('guitar charm','pink guitar with cream neck')), 6)

    def test_pacing_respects_longer_holds_and_ignores_repeated_set_slots(self):
        from cloud_direction import pace_reveals
        from types import SimpleNamespace
        places = [SimpleNamespace(slot=str(i), name=name) for i,name in enumerate(('Shop #1','Shop #2','Park #1'))]
        shots = [dict(text='I watch.',camera='wide',action='look',blocking=dict(location=str(min(i,2)),hold=.03))
                 for i in range(39)]
        shots[2]['blocking']['gesture'] = 'compare'
        shots[3]['blocking'].update(gesture='readout',hold=1.2)
        pace_reveals(shots,places,120)
        self.assertEqual([s['blocking']['hold'] for s in shots[:4]], [.03,.20,.34,1.2])

    def test_sculptor_retries_only_bad_slots(self):
        pieces = [dict(shape='box',color='navy',x=i*8,bottom=i*7,y=0,width=30,depth=25,height=12,tilt=0)
                  for i in range(6)]
        retry = [dict(p, height=18) for p in pieces]
        with patch.object(sculptor,'stream_story',side_effect=[{'a':pieces,'b':[pieces[0]]*6},{'b':retry}]) as model:
            art = sculptor.sculpt('test',{'a':'corner','b':'wheel'},lambda:60,lambda _:None)
        self.assertEqual(set(art),{'a','b'})
        self.assertEqual(['b'],model.call_args.args[0]['format']['required'])

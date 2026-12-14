"""Mixed-world routing tests. The adapted fixture exercises metadata, not lore quality."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile
import json
import anime_cloud as a


def mixed():
    first=deepcopy(a.GOLD['stories'][0])
    second=json.loads(json.dumps(first).replace('Flame magic','Flame Breathing').replace('Water magic','Water Breathing'))
    second['title']='The Last Wind'
    b=second['anime']
    b.update(universe_id='demon_slayer',terms_used=['corps','kasugai','breathing','form'])
    b['hero'].update(origin='mountain villages',wardrobe='slayer')
    b['hero']['power'].update(tier='mizunoto')
    b['threat'].update(kind='mimic',beats=['flame','water'])
    b['axes'].update(threat='mimic',setting_anchor='bamboo')
    for check,rule in zip(b['lore_checks'],a.U.load_profile('demon_slayer').power_system.rules):
        check['rule']=rule.id
    second['script']+=' A Kasugai Crow shows the Corps my Total Concentration Breathing form.'
    return dict(contract='anime-batch-1',stories=[first,second])


class MixedBatch(TestCase):
    def test_two_profiles(self):
        batch=a.parse_batch(a.compact(mixed()),a.U.load_profile('naruto'),[])
        self.assertEqual([s.anime.universe_id for s in batch.stories],['black_clover','demon_slayer'])
        for story in batch.stories:
            p=a.U.load_profile(story.anime.universe_id)
            self.assertEqual(story.mark_kind,p.render_map.mark_kind)
            self.assertEqual(a.snapshot(story,p)['profile_sha'],a.U.profile_sha(p))

    def test_bad_second_never_enqueues(self):
        data=mixed()
        data['stories'][1]['anime']['hero']['origin']='Common Realm'
        with mock.patch.object(a,'history',return_value=[]),mock.patch.object(a.C,'enqueue_cloud_batch') as queue:
            with self.assertRaisesRegex(ValueError,'demon_slayer.*hero.origin'):
                a.enqueue_anime(a.compact(data))
            queue.assert_not_called()

    def test_legacy_zip(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'batch.zip'
            with ZipFile(path,'w') as z:
                for i,s in enumerate(mixed()['stories']):
                    z.writestr(f'{i}.json',a.compact(dict(contract='anime-1',universe_id=s['anime']['universe_id'],stories=[s])))
            self.assertEqual(len(a.parse_batch(path,prior=[]).stories),2)

    def test_draft_requires_explicit_batch_choice(self):
        raw=a.compact(mixed())
        opt={'soundtrack_cleared':True,'made_for_kids':False}
        with TemporaryDirectory() as tmp, mock.patch.object(a,'HISTORY',Path(tmp)/'history.json'), \
                mock.patch.object(a.C,'enqueue_cloud_batch') as queue, \
                mock.patch.object(a,'parse_batch',return_value=a.AnimeBatch.model_validate(mixed())), \
                mock.patch.object(a.U,'load_profile',return_value=a.U.load_profile('naruto')):
            with self.assertRaisesRegex(ValueError,'draft worlds'):
                a.enqueue_anime(raw,auto_youtube=opt)
            queue.assert_not_called()
            a.enqueue_anime(raw,auto_youtube=opt,draft_opt_in=True)
            self.assertEqual(queue.call_args.kwargs['auto_youtube'],opt)

    def test_packet(self):
        packet=a.all_world_packet()
        self.assertIn('anime-batch-1',packet)
        self.assertNotIn('One universe per file',packet)
        self.assertNotIn('anime-1',packet.split('\nBEGIN_PROFILES_JSONL\n')[0])
        profiles=packet.split('\nBEGIN_PROFILES_JSONL\n')[1].splitlines()
        self.assertEqual({json.loads(s)['id'] for s in profiles},{r['id'] for r in a.U.index_rows()})


    def test_isolated_queue_and_retry_sources(self):
        import studio
        with TemporaryDirectory() as tmp, mock.patch.object(studio,'HOME',Path(tmp)), \
                mock.patch.object(a,'HISTORY',Path(tmp)/'history.json'):
            batch,n=a.enqueue_anime(a.compact(mixed()),a.U.load_profile('naruto'),
                                    use_local_writer=False,encoder='cpu',preset='preview')
            rows=studio.jobs(batch)
            self.assertEqual((n,len(rows)),(2,2))
            expected=['black_clover','demon_slayer']
            self.assertEqual([r['universe_id'] for r in a.history()],expected)
            for row,uid in zip(rows,expected):
                self.assertEqual(row['status'],'ready',row['error'])
                folder=studio.job_folder(row['id'])
                source=a.AnimeStory.model_validate_json((folder/'cloud-source.json').read_text('utf8'))
                self.assertEqual(source.anime.universe_id,uid)
                episode=json.loads((folder/'episode.json').read_text('utf8'))
                self.assertEqual(episode['anime']['universe_id'],uid)
                self.assertEqual(episode['anime']['profile_sha'],a.U.profile_sha(a.U.load_profile(uid)))

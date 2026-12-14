from copy import deepcopy
import unittest
import anime_cloud as a
import writer


class Contract(unittest.TestCase):
    def setUp(self):
        self.p=a.U.load_profile('black_clover')

    def test_gold_and_prompt(self):
        pkg=a.parse(a.compact(a.GOLD),self.p,[])
        self.assertEqual(pkg.stories[0].places[0].floor,self.p.world.environments[0].floor)
        self.assertIn(a.compact(a.GOLD),a.ANIME_SETUP_PROMPT)
        self.assertIn(a.compact(a.ENUMS),a.ANIME_SETUP_PROMPT)
        for cls in [a.AnimeBlock,a.AnimeStory]:
            for key in cls.model_fields:
                self.assertIn(key+':',a.ANIME_SETUP_PROMPT)
        for key,vals in a.C.CLOUD_ALLOWED.items():
            self.assertEqual(set(a.ENUMS[key]),vals|({'cast','power'} if key=='action' else set()))
        self.assertLessEqual(a.U.estimate(a.ANIME_SETUP_PROMPT),7000)  # owner: ask the writer for full storyboards
        self.assertLessEqual(a.U.estimate(a.build_anime_batch_prompt(self.p,{},[])),3500)
        self.assertIn(a.U.universe_packet(self.p),writer.anime_packet('BC'))
        with self.assertRaisesRegex(ValueError,'Anime Studio'):
            a.C.parse_cloud_payload(a.compact(a.GOLD))

    def test_errors(self):
        for key,val,err in [('category','fake','category'),('color','black','color'),
                            ('clue_line','not here','clue_line'),('clue_line','I sign the front','clue_line'),
                            ('script','Asta','barred'),('script','Black Clover','barred'),('contract','','contract')]:
            raw=deepcopy(a.GOLD)
            s=raw['stories'][0]
            if key=='script':
                s[key]+=' '+val
            elif key=='contract':
                raw.pop(key)
            else:
                s['anime']['hero']['power'][key]=val
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,err):
                a.parse(a.compact(raw),self.p,[])
        past=[dict(title='Other',universe_id=self.p.id,axes=a.GOLD['stories'][0]['anime']['axes'])]
        with self.assertRaisesRegex(ValueError,'axes'):
            a.parse(a.compact(a.GOLD),self.p,past)


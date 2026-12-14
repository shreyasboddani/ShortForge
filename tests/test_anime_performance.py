import unittest
import anime_cloud as ac
import anime_direction as d
from test_anime_threat import shot


class Performances(unittest.TestCase):
    def test_named_actor_offer_and_expression(self):
        shots=[shot('Kit holds out her hand for my book.'),shot('Kit laughs too.'),
               shot('Kit comes running down the steps.'),shot('I tuck it under my arm instead.')]
        shots[0]['action']='give'
        d.perform(shots,[],'Kit')
        self.assertEqual([s['action'] for s in shots],['reach','nod','run','reach'])
        self.assertEqual([s['actor'] for s in shots],['right','right','right','left'])
        self.assertEqual(shots[0]['blocking']['gesture'],'offer')
        self.assertEqual(shots[1]['blocking']['gesture'],'laugh')
        self.assertEqual(shots[3]['blocking']['gesture'],'clutch')

    def test_gold_retake(self):
        p=ac.U.load_profile('black_clover')
        s=ac.parse(ac.compact(ac.GOLD),p,[]).stories[0]
        ep,_=ac.C.compile_cloud_story(s,mode='anime_drama',anime=ac.snapshot(s,p),use_local_art=False)
        self.assertTrue(ep.shots[0].text.startswith(s.rule))
        self.assertEqual(ep.creature.shape,'vortex')
        self.assertTrue(any('villain' in row['on_screen'] for row in ep.anime['shot_direction']))
        self.assertTrue(any('threat' in row['on_screen'] for row in ep.anime['shot_direction']))
        for phrase,color in [('baker uses','ORANGE'),('farmer uses','BLUE')]:
            line=next(q for q in ep.shots if phrase in q.text)
            self.assertEqual((line.actor,line.blocking.featured),('right',color))
        self.assertFalse(any(q.action=='give' and 'holds out' in q.text for q in ep.shots))
        self.assertFalse(any(q.action=='point' and 'point' not in q.text for q in ep.shots))


    def test_contradictory_direction(self):
        p=ac.U.load_profile('black_clover')
        for key,value in [('actor','both'),('camera','follow')]:
            pkg=ac.AnimePackage.model_validate(ac.GOLD)
            setattr(pkg.stories[0].beats[0],key,value)
            errors=ac.validate_anime_package(pkg,p,[])
            self.assertTrue(any('beats.0.'+key in e for e in errors))

    def test_unseen_villain_rejected(self):
        p=ac.U.load_profile('black_clover')
        pkg=ac.AnimePackage.model_validate(ac.GOLD)
        pkg.stories[0].anime.villain=ac.AnimeVillain(name='Unmentioned Duchess')
        errors=ac.validate_anime_package(pkg,p,[])
        self.assertTrue(any('villain.name' in e for e in errors))


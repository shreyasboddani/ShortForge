import unittest

import anime_universe as u


class Profiles(unittest.TestCase):
    def test_coverage(self):
        profiles = [u.read_profile(f) for f in u.DIRECTORY.glob('*.json')]
        self.assertGreaterEqual(len(profiles), 10)
        self.assertEqual(u.index_rows(),u.index_for(profiles))
        self.assertFalse(list(u.duplicates(profiles)))
        for p in profiles:
            with self.subTest(id=p.id):
                self.assertGreaterEqual(u.depth_score(p), 70)
                self.assertLessEqual(u.estimate(u.universe_packet(p)),1800)
                self.assertEqual(u.resolve(p.title),p.id)
                self.assertEqual(u.UniverseProfile.model_validate_json(u.universe_packet(p,2)),p)

    def test_renamed_copy_and_empty(self):
        p=u.load_profile('black_clover')
        copy=p.model_copy(deep=True)
        copy.id='another_school'
        copy.title='Another School'
        for c in copy.power_system.categories:
            c.name='Other '+c.id
        self.assertTrue(list(u.duplicates([p,copy])))
        copy.power_system.rules.clear()
        copy.power_system.terminology.clear()
        copy.world.environments.clear()
        self.assertLess(u.depth_score(copy),70)

    def test_invalid_profile(self):
        p=u.load_profile('demon_slayer')
        for key, value in (('floor','dust'),('mood','flat'),('backdrop','borrowed')):
            data=p.model_dump()
            data['world']['environments'][0][key]=value
            with self.assertRaisesRegex(ValueError,key):
                u.UniverseProfile.model_validate(data)
        data=p.model_dump()
        data.update(status='verified',sources=[])
        with self.assertRaisesRegex(ValueError,'two distinct'):
            u.UniverseProfile.model_validate(data)


    def test_writer_prompt_matches_schema(self):
        import sys; sys.path.insert(0,'tools'); from anime_profiles import writer_prompt
        from cloud_story import CLOUD_ALLOWED
        text=writer_prompt()
        for key in [*CLOUD_ALLOWED['backdrop'],*u.UniverseProfile.model_fields]:
            self.assertIn(key,text)
        self.assertIn('"ace_of_diamond"',writer_prompt('ace_of_diamond'))

import json
import struct
import tempfile
import unittest
from pathlib import Path

from asset_library import register, resolve, search_local, validate_glb
from lip_sync import compile_mouth, parse_rhubarb
from motion_plan import route, segment_clear, gait, prepare_motion
from shot_manifest import CloudManifestV2, Word, compile_timeline

FIXTURES=Path(__file__).parent/'fixtures'


class AdvancedMotionTests(unittest.TestCase):
    def load(self, name):
        m=CloudManifestV2.model_validate_json((FIXTURES/f'manifest-v2-{name}.json').read_text(encoding='utf-8'))
        raw=json.loads((FIXTURES/f'manifest-v2-{name}-timing.json').read_text(encoding='utf-8'))
        timed=compile_timeline(m,[Word.model_validate(w) for w in raw['words']],audio_seconds=raw['audio_seconds'])
        return m,timed

    def test_route_around_wall(self):
        rect=[(-.4,-.7,.4,.7)]
        a,b=(-2.,0.),(2.,0.)
        path=route(a,b,rect)
        self.assertGreater(len(path),2)
        self.assertEqual(path[0],a)
        self.assertEqual(path[-1],b)
        self.assertTrue(all(segment_clear(x,y,rect) for x,y in zip(path,path[1:])))
        with self.assertRaises(ValueError):
            route(a,(0.,0.),rect)

    def test_gait_has_stance_frames_and_exact_destination(self):
        poses=gait([(0.,0.),(0.,-1.)],[0.,0.,0.],[0.,0.,-1.],0.,0.,True,60,.4,1.)
        self.assertEqual(poses[0]['position'],[0.,0.,0.])
        self.assertEqual(poses[-1]['position'],[0.,0.,-1.])
        self.assertEqual(poses[-1]['left_foot'],[-.18,.1,-1.])
        self.assertEqual(poses[-1]['right_foot'],[.18,.1,-1.])
        self.assertTrue(any(a['left_foot']==b['left_foot'] for a,b in zip(poses,poses[1:])))
        self.assertTrue(any(p['right_foot'][1]>.12 for p in poses))

    def test_fixture_motion_compiles(self):
        m,timed=self.load('motion')
        plan=prepare_motion(m,timed[0])
        self.assertIn('0',plan)
        self.assertEqual(plan['0']['frames'][-1]['position'],m.beats[0].actions[0].end_position)
        for shot in timed:
            prepare_motion(m,shot)

    def test_rhubarb_cue_validation_and_offset(self):
        cues=parse_rhubarb({'mouthCues':[{'start':0,'end':.1,'value':'X'}, {'start':.1,'end':.4,'value':'D'}]},.4,.03)
        self.assertEqual(cues,[[.03,.13,'X'],[.13,.43,'D']])
        with self.assertRaises(ValueError):
            parse_rhubarb({'mouthCues':[{'start':0,'end':.4,'value':'bad'}]},.4,.03)

    def test_visible_speaker_only_and_silence(self):
        m,timed=self.load('porch')
        beat=timed[1]
        n=beat.end_frame-beat.start_frame
        self.assertEqual(compile_mouth(timed[0]),{})
        cues=compile_mouth(beat,[.7]*n)
        self.assertEqual(set(cues),{'mira'})
        self.assertTrue(any(c[2] for c in cues['mira']))
        self.assertTrue(all(not c[2] for c in compile_mouth(beat,[0.]*n)['mira']))
        with self.assertRaises(ValueError):
            compile_mouth(beat,[.1])


def glb(path, data):
    # Synthetic fixture only, not a downloaded model.
    raw=json.dumps(data).encode()
    raw+=b' '*((-len(raw))%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(raw))+struct.pack('<I4s',len(raw),b'JSON')+raw)


class AssetRegistryTests(unittest.TestCase):
    def test_original_glb_smoke_fixture(self):
        from scripts.smoke_asset import make_cube
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/'cube.glb'
            make_cube(path)
            self.assertGreater(validate_glb(path),100)
            register('cube',path,'original','urn:shortforge:original:cube',root=root/'registry',confirm_cc0=True)
            self.assertIn('cube',resolve(['cube'],root/'registry'))

    def test_approval_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/'sample.glb'
            glb(p,{'asset':{'version':'2.0'},'meshes':[{'primitives':[]}]})
            registry=root/'registry'
            kwargs=dict(provider='kenney',source_url='https://kenney.nl/assets',tags=['chair','wood'],root=registry)
            with self.assertRaises(ValueError):
                register('chair',p,**kwargs)
            register('chair',p,confirm_cc0=True,**kwargs)
            self.assertEqual(search_local('wood chair',registry)[0]['id'],'chair')
            resolved=resolve(['chair'],registry)
            Path(resolved['chair']['path']).write_bytes(b'bad')
            with self.assertRaises(ValueError):
                resolve(['chair'],registry)

    def test_external_resource_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'unsafe.glb'
            glb(path,{'asset':{'version':'2.0'},'meshes':[{}],'images':[{'uri':'https://example.com/x'}]})
            with self.assertRaises(ValueError):
                validate_glb(path)

import json
import unittest
from pathlib import Path

from shot_manifest import CloudManifestV2, Word
from roblox_preview import build_bundle
from render_backend import validate_blender_manifest

FIX=Path(__file__).parent/'fixtures'

class RendererSwitchTests(unittest.TestCase):
    def fixture(self,name):
        data=json.loads((FIX/f'manifest-v2-{name}.json').read_text(encoding='utf-8'))
        timing=json.loads((FIX/f'manifest-v2-{name}-timing.json').read_text(encoding='utf-8'))
        return data,timing

    def bundle(self,data,timing,approved=()):
        return build_bundle(CloudManifestV2.model_validate_json(json.dumps(data)),[Word.model_validate(w) for w in timing['words']],timing['audio_seconds'],approved)

    def test_studio_comparison(self):
        data,timing=self.fixture('roblox-look')
        bundle=self.bundle(data,timing)
        self.assertEqual(bundle['fps'],30)
        self.assertEqual(len(bundle['timeline']),len(data['beats']))
        self.assertIn('preview only',bundle['capture_status'])

    def test_studio_rejects_unapproved_catalog_id(self):
        data,timing=self.fixture('roblox-look')
        data['cast'][0]['roblox_hair_id']=123456
        with self.assertRaisesRegex(ValueError,'not approved'):
            self.bundle(data,timing)
        self.bundle(data,timing,[123456])

    def test_studio_rejects_unsupported_features(self):
        data,timing=self.fixture('roblox-look')
        data['beats'][0]['speech']=[{'cast_id':'mira','word_start':0,'word_end':1}]
        with self.assertRaisesRegex(ValueError,'speech'):
            self.bundle(data,timing)

    def test_blender_rejects_studio_only_template(self):
        data,_=self.fixture('roblox-look')
        data['sets'][0]['pieces'][0].update(shape='roblox_asset',roblox_asset_id='approved_test')
        with self.assertRaisesRegex(ValueError,'cannot render in Blender'):
            validate_blender_manifest(CloudManifestV2.model_validate_json(json.dumps(data)))

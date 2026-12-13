"""Classic production fingerprints captured before the anime branch at 94ca20b."""
import hashlib
import json
import os
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import cloud_story as cloud
from test_cloud import SAMPLE_STORY


def digest(value):
    if not isinstance(value, str):
        value = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(value.encode()).hexdigest()


def fingerprints():
    with patch.dict(os.environ, SHORTFORGE_CLOUD_SCHEMA='legacy'):
        data = dict(setup=cloud.CHAT_SETUP_PROMPT, update=cloud.CHAT_UPDATE_PROMPT,
                    direction=cloud.DIRECTION, selected_setup=cloud.selected_setup_prompt(),
                    selected_update=cloud.selected_update_prompt(),
                    batch=cloud.build_batch_prompt(5, 120, '', 'block_story', {}),
                    vocabulary={k: sorted(v) for k, v in cloud.CLOUD_ALLOWED.items()})
        for model in (cloud.CloudStory, cloud.CloudPackage):
            data[model.__name__] = [(name, field.is_required(), field.get_default(call_default_factory=True)
                                     if not field.is_required() else None)
                                    for name, field in model.model_fields.items()]
        raw = json.dumps(dict(title='The Yellow Bus Pass', rule=SAMPLE_STORY.split('.')[0]+'.',
                              mark='shadow detaches', mark_kind='aura', left_mark='STILL', left_color='cyan',
                              right_mark='GONE', right_color='gold', other_person='Leo, my older brother',
                              hero_prop='yellow bus pass', places=['Crosswalk', 'School Bus', 'Corner Bakery',
                              'School Cafeteria', 'Harbor Dock', 'Lighthouse Stairwell'], script=SAMPLE_STORY))
        ep, _ = cloud.compile_cloud_story(cloud.parse_cloud_payload(raw)[0], seconds=90, use_local_art=False)
        data['episode'] = ep.model_dump(mode='json')
        data['shot_plan'] = data['episode']['shots']
        return {key: digest(val) for key, val in data.items()}


LOCK = {'CloudPackage': '2df690701af74859c2860756ef7330597c803f5b5474cd5c2536b2f30f096264',
 'CloudStory': '26474e7aacd6a39ffb6e82a2606188eb0da3228b7ed3f2d641f02c28d8744548',
 'batch': '0650b9bc4bef6063f7ce29cdc91ac665a8d8eb18be7bd88974b511ea4e704c9a',
 'direction': '5035d901dd8b1a441c672124d4a5ffbd5904ac6c95ec4c9fe1c6182c4abcfc2d',
 'episode': 'ac5f7f62494a0c3cfc98699122bc0bcdfc541133041b9c1cb535394ab286d926',
 'selected_setup': 'b1bd499d4b40e38a809861ca464b8c9a114056e21e4901b72b7b3e5d19394f5d',
 'selected_update': '14c26892682518377d8dbc685b498ee0ac46e856684aa5845137d95cb84da259',
 'setup': 'd2567e2e478629b0f3d36ba53ac6adb49f07fdc3aae6da5611fe4de517eb1c2a',
 'shot_plan': '3280d5440799270e650c503332fa418a4c92e5c0a2b15fbb475221db43cac54c',
 'update': '658f426b40aa4089fd49d25e656ea4580d8b35f75b33fc2d36adac2fa5af96e5',
 'vocabulary': 'cd17b59e43cec8c76de940227bc744c5baf86e79491e1265bc08537e84a361e8'}


class ClassicContract(unittest.TestCase):
    def test_fingerprints(self):
        for key, actual in fingerprints().items():
            with self.subTest(key=key):
                self.assertEqual(actual, LOCK[key])

    def test_navigation(self):
        src = (Path(__file__).resolve().parents[1] / 'desktop.py').read_text('utf8')
        self.assertEqual(re.findall(r"\('([^']+)', self\.build_\w+\)", src)[:5],
                         ['Create', 'Queue', 'Videos', 'Publish', 'Setup'])
        # 94ca20b actually appends Cloud AFTER Anime. Keep the baseline visible until the UI migration.
        pages = re.findall(r'self.pages.addWidget\(self.build_(\w+)\(\)\)', src)
        self.assertEqual(pages, ['anime', 'cloud'])


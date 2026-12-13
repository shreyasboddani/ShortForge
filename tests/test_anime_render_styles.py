"""Phase 5: anime costumes and power styles reach Blender only through the anime snapshot."""
import ast
from pathlib import Path
import unittest

import anime_cloud as ac
import anime_universe as u

BLENDER = Path(__file__).resolve().parents[1] / 'blender'


def constant(path, name):
    tree = ast.parse((BLENDER / path).read_text(encoding='utf-8'))
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == name)


def choices(model, field):
    return set(model.model_fields[field].annotation.__args__)


class AnimeRenderStyles(unittest.TestCase):
    def test_every_costume_has_a_builder(self):
        self.assertEqual(set(constant('journey.py', 'ANIME_OUTFITS')), choices(u.Wardrobe, 'target_outfit') - {''})
        source = (BLENDER / 'journey.py').read_text(encoding='utf-8')
        for outfit in constant('journey.py', 'ANIME_OUTFITS'):
            self.assertIn(f"outfit == '{outfit}'", source)

    def test_every_style_has_an_effect(self):
        source = (BLENDER / 'rules.py').read_text(encoding='utf-8')
        for style in choices(u.RenderMap, 'cast_style') - {'orb'}:
            self.assertIn(f"move == 'cast' and style == '{style}'", source)
        for style in choices(u.RenderMap, 'power_style') - {'sparks'}:
            self.assertIn(f"move == 'power' and style == '{style}'", source)

    def test_snapshot_carries_the_hero_costume(self):
        p = u.load_profile('black_clover')
        dress = next(x for x in p.character_design.wardrobe if x.target_outfit)

        class Hero: wardrobe = dress.id
        class Brief: hero, story_shape, axes = Hero, 'underdog_reveal', {}
        class Story: anime = Brief
        snap = ac.snapshot(Story, p)
        self.assertEqual(snap['target_outfit'], dress.target_outfit)
        self.assertEqual((snap['cast_style'], snap['power_style']), (p.render_map.cast_style, p.render_map.power_style))

    def test_library_uses_the_costumes(self):
        used = {d.target_outfit for p in map(u.read_profile, u.DIRECTORY.glob('*.json')) for d in p.character_design.wardrobe}
        self.assertGreaterEqual(len(used - {''}), 6)


if __name__ == '__main__':
    unittest.main()

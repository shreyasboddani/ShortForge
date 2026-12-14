"""Phase 5: anime costumes and power styles reach Blender only through the anime snapshot."""
import ast
import re
import typing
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

        class Power: reveal_line, color = '', 'green'
        class Hero: wardrobe, power = dress.id, Power
        class Threat: name, kind, form, color, words = 'Wash Spin', 'runaway_spell', '', '', []
        class Brief: hero, story_shape, axes, hero_look, other_look, threat, villain = (Hero, 'underdog_reveal', {},
                                                                                        None, None, Threat, None)
        class Story: anime, beats, script = Brief, [], ''
        snap = ac.snapshot(Story, p)
        self.assertEqual(snap['target_outfit'], dress.target_outfit)
        self.assertEqual((snap['cast_style'], snap['power_style']), (p.render_map.cast_style, p.render_map.power_style))
        self.assertEqual(snap['hero_model'], p.render_map.hero_model.model_dump())

    def test_every_hero_model_part_has_a_builder(self):
        source = (BLENDER / 'journey.py').read_text(encoding='utf-8')
        for kind in choices(u.HeroModel, 'accessory') - {'none', 'armband'}:
            self.assertIn(f"kind == '{kind}'", source)
        self.assertIn("== 'armband'", source)
        for hair in choices(u.HeroModel, 'hair') - {'long'}:  # 'long' is the rig's fallback branch
            self.assertIn(f"silhouette == '{hair}'", source)
        self.assertEqual(set(constant('journey.py', 'ANIME_HAIR')), choices(u.HeroModel, 'hair_color'))
        self.assertEqual(set(constant('journey.py', 'ANIME_EYES')), choices(u.HeroModel, 'eyes'))

    def test_every_universe_has_its_own_hero_model(self):
        models = [p.render_map.hero_model for p in map(u.read_profile, u.DIRECTORY.glob('*.json'))]
        self.assertTrue(all(models))
        self.assertEqual(len({tuple(m.model_dump().values()) for m in models}), len(models))

    def test_every_universe_builds_its_own_world(self):
        styles = typing.get_args(typing.get_args(u.RenderMap.model_fields['architecture'].annotation)[0])
        sets = (BLENDER / 'anime_sets.py').read_text(encoding='utf8')
        journey = (BLENDER / 'journey.py').read_text(encoding='utf8')
        for style in styles:  # each style has a street, a far landmark, a room branch or default, and townsfolk clothes
            self.assertIn(f"'{style}':", sets.split('EXTERIOR = ')[1].split('SKYLINE')[0])
            self.assertIn(f"'{style}':", sets.split('SKYLINE = ')[1])
            self.assertIn(f"'{style}':", journey.split('CIVILIAN = ')[1].split('ACCENT')[0])
            self.assertIn(f"'{style}':", journey.split('UNIFORMS = ')[1].split('def ')[0])
        self.assertEqual(set(styles), set(re.findall(r"'(\w+)'", sets.split('STYLES = ')[1].split(')')[0])))
        self.assertTrue(all(p.render_map.architecture for p in map(u.read_profile, u.DIRECTORY.glob('*.json'))))
        self.assertIn('        import anime_sets', (BLENDER / 'kit.py').read_text(encoding='utf8'))  # lazy: Classic never loads it

    def test_library_uses_the_costumes(self):
        used = {d.target_outfit for p in map(u.read_profile, u.DIRECTORY.glob('*.json')) for d in p.character_design.wardrobe}
        self.assertGreaterEqual(len(used - {''}), 6)


if __name__ == '__main__':
    unittest.main()

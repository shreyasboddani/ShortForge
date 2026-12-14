"""Coastal story locations and travelling character shots for ShortForge."""

import json
import math
from pathlib import Path
import random
import re
import sys

import bpy
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene import area, box, cone, decal_glyph, disk, ellipsoid, key, label, material, pivot, rod, torus
from worlds import BUILDERS
import rules
from stride import walk_pose
from rules import MOVING, dress


def colors(phase):
    night = phase == 'night'
    daylight = phase == 'day'
    specs = {
        'slate': ((.026, .08, .133), 0, .57, 0),
        'ocean': ((.022, .16, .205) if night else (.06, .28, .31), .28, .25, 0),
        'sky': ((.047, .116, .232) if night else (.33, .61, .77) if daylight else (.69, .37, .23), 0, 1, .44),
        'mist': ((.105, .216, .35) if night else (.43, .63, .68) if daylight else (.40, .39, .48), 0, .90, .23),
        'ink': ((.018, .035, .053), 0, .52, 0),
        'brick': ((.29, .109, .126), 0, .76, 0),
        'sand': ((.52, .35, .25), 0, .82, 0),
        'cream': ((.80, .72, .56), 0, .49, 0),
        'paint': ((.066, .263, .289), .06, .51, 0),
        'wood': ((.204, .095, .061), 0, .71, 0),
        'brass': ((.59, .324, .105), .57, .33, 0),
        'gold': ((1, .55, .12), .1, .30, 2.4),
        'prop_gold': ((.76, .45, .11), .55, .40, 0),
        'spark': ((1, .60, .17), 0, .44, 5.5),
        'glass': ((.10, .36, .50), .1, .26, .4),
        'signal_blue': ((.02, .28, 1), 0, .29, 2.8),
        'green': ((.061, .17, .128), 0, .81, 0),
        'red': ((.62, .12, .075), 0, .48, 0),
        'navy': ((.035, .075, .24), 0, .62, 0),
        'purple': ((.26, .08, .36), 0, .58, 0),
        'orange': ((.78, .27, .05), 0, .52, 0),
        'teal': ((.04, .34, .38), .05, .48, 0),
        'coral': ((.72, .22, .20), 0, .55, 0),
        'charcoal': ((.07, .08, .10), 0, .66, 0),
        'white': ((.91, .92, .96), 0, .51, 0),
        'blue': ((.035, .21, .83), 0, .50, 0),
        'yellow': ((.98, .64, .036), 0, .51, 0),
        'silver': ((.60, .67, .79), .75, .30, 0),
        'pink': ((.96, .23, .45), 0, .52, 0),
    }
    return {name: material(name, *spec) for name, spec in specs.items()}


def point(name, place, color, power, radius, parent=None):
    bulb = bpy.data.lights.new(name, 'POINT')
    bulb.energy, bulb.color, bulb.shadow_soft_size = power, color, radius
    obj = bpy.data.objects.new(name, bulb)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = place
    return obj


def stone(name, pos, scale, mat, rng):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler.z = rng.uniform(-math.pi, math.pi)
    obj.data.materials.append(mat)
    return obj


def window(x, y, z, w, h, m, lit=False):
    box('Painted casement', (x, y, z), (w + .12, .1, h + .13), m['wood'])
    box('Window glass', (x, y - .06, z), (w, .028, h), m['gold'] if lit else m['glass'])
    box('Vertical muntin', (x, y - .084, z), (.036, .036, h + .02), m['cream'], .009)
    box('Horizontal muntin', (x, y - .084, z), (w + .02, .035, .035), m['cream'], .008)
    box('Stone sill', (x, y - .09, z - h / 2 - .08), (w + .22, .22, .09), m['sand'])


def house(x, y, w, height, m, shade):
    box('Plaster house', (x, y, height / 2), (w, 1.35, height), m[shade], .065)
    for side in (-1, 1):
        roof = box('Standing seam roof', (x + side * .28 * w, y, height + .21),
                   (w * .65, 1.56, .13), m['slate'], .03)
        roof.rotation_euler.y = side * .50
    box('Chimney', (x - w * .28, y + .25, height + .56), (.23, .24, .55), m['brick'])
    box('Door lintel', (x + .22 * w, y - .72, .78), (.48, .09, 1.28), m['wood'])
    box('Door', (x + .22 * w, y - .78, .73), (.34, .05, 1.12), m['paint'])
    window(x - .22 * w, y - .71, 1.0, .42, .65, m, True)
    window(x + .13 * w, y - .71, height - .58, .48, .59, m, True)
    for dx in (-.43, .43):
        box('Base trim', (x + w * dx, y - .699, .24), (.12, .08, .46), m['sand'])


def kitchen(m, rng, phase):
    box('Kitchen subfloor', (0, 0, -.13), (16, 12, .22), m['wood'])
    for i in range(-13, 14):
        box('Scrubbed pine', (i * .31, 0, -.023), (.302, 9, .052),
            m['wood'] if i % 4 else m['sand'], .009)
    box('Limewashed wall', (0, 2.15, 2.75), (12, .22, 5.52), m['sand'])
    box('Crossbeam', (0, 1.83, 3.26), (10, .35, .21), m['wood'])
    box('Crown trim', (0, 1.85, 3.10), (10, .23, .067), m['cream'])
    for x in (-3.8, -.40, 3.8):
        box('Old ceiling timber', (x, 1.9, 1.73), (.16, .22, 3.47), m['wood'])
    box('Shiplap dado', (0, 1.98, .48), (10, .08, .86), m['paint'])
    for j in range(5):
        box('Panel groove', (0, 1.927, .1 + j * .155), (10, .031, .018), m['slate'], .006)
    window(-1.38, 1.94, 2.05, 1.51, 1.38, m, phase != 'night')
    box('Door casing', (2.26, 1.94, 1.29), (1.03, .16, 2.49), m['wood'])
    box('Painted back door', (2.26, 1.845, 1.28), (.82, .052, 2.32), m['paint'])
    disk('Back door knob', (1.98, 1.803, 1.12), .052, .045, m['brass'], front=True)
    box('Coat rack', (1.05, 1.81, 1.76), (.91, .14, .18), m['wood'])
    for x in (.73, 1.04, 1.35):
        rod('Hook', (x, 1.72, 1.76), (x, 1.62, 1.83), .049, m['brass'])
    box('Wool scarf', (1.35, 1.63, 1.49), (.16, .12, .55), m['red'], .033)
    box('Sideboard', (-2.15, 1.47, .55), (1.62, .75, 1.08), m['wood'], .045)
    for i in range(3):
        box('Drawer', (-2.15, 1.075, .31 + .25 * i), (1.39, .04, .19), m['sand'])
        rod('Drawer pull', (-2.28, 1.04, .31 + .25 * i), (-2.02, 1.04, .31 + .25 * i), .034, m['brass'])
    ellipsoid('Kettle', (-2.4, 1.35, 1.19), (.17, .14, .14), m['slate'])
    rod('Kettle spout', (-2.28, 1.33, 1.2), (-2.16, 1.3, 1.32), .058, m['slate'])
    for x in (-2.77, -1.75):
        disk('Glazed mug', (x, 1.4, 1.18), .072, .17, m['cream'], vertices=16)
    box('Breakfast table', (-.82, .24, .91), (1.67, .86, .13), m['wood'], .042)
    for x in (-1.54, -.10):
        for y in (-.10, .57):
            box('Splayed table leg', (x, y, .45), (.11, .11, .89), m['wood'])
    box('Linen table runner', (-.85, .39, .983), (.42, .64, .018), m['cream'], .005)
    disk('Ceramic bowl', (-1.3, .38, 1.02), .16, .085, m['paint'], vertices=24)
    for x in (-1.56, -.76):
        box('Chair seat', (x, 1.03, .50), (.51, .42, .09), m['paint'])
        box('Chair back', (x, 1.21, .84), (.51, .073, .45), m['paint'])
        for dx in (-.19, .19):
            box('Chair leg', (x + dx, 1.03, .25), (.07, .11, .5), m['wood'])
    disk('Pendant shade', (0, .30, 2.84), .25, .11, m['slate'])
    ellipsoid('Pendant globe', (0, .30, 2.76), (.11, .11, .072), m['gold'])
    point('Pendant pool', (0, .38, 2.68), (1, .54, .28), 76, .38)


def sea(m, rng):
    water = box('Ocean surface', (0, 6.0, -.43), (130, 124, .09), m['ocean'], 0)
    shader = water.data.materials[0].node_tree
    tex = shader.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 5.5
    tex.inputs['Detail'].default_value = 2.1
    coords = shader.nodes.new('ShaderNodeTexCoord')
    shader.links.new(coords.outputs['Object'], tex.inputs['Vector'])
    bump = shader.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .29
    bump.inputs['Distance'].default_value = .095
    shader.links.new(tex.outputs['Fac'], bump.inputs['Height'])
    shader.links.new(bump.outputs['Normal'], shader.nodes.get('Principled BSDF').inputs['Normal'])
    box('Distant air', (0, 55, 5), (170, .2, 100), m['sky'], 0)
    for i in range(14):
        stone('Far coastline', ((i - 6) * 3.5, 24 + rng.uniform(-2, 4), -.42),
              (rng.uniform(2.1, 4), rng.uniform(2, 4), rng.uniform(.42, 2.1)), m['mist'], rng)
    for i in range(36):
        x, y = rng.uniform(-14, 14), rng.uniform(2.05, 17)
        streak = box('Ripple highlight', (x, y, -.376), (rng.uniform(.18, .93), .025, .012),
                     m['mist'], .004)
        streak.rotation_euler.z = rng.uniform(-.16, .16)


def vapor():
    mist = bpy.data.materials.new('Sea mist')
    mist.use_nodes = True
    graph = mist.node_tree
    graph.nodes.clear()
    output = graph.nodes.new('ShaderNodeOutputMaterial')
    scattering = graph.nodes.new('ShaderNodeVolumeScatter')
    scattering.inputs['Color'].default_value = (.38, .57, .83, 1)
    scattering.inputs['Anisotropy'].default_value = .23
    noise = graph.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.1
    density = graph.nodes.new('ShaderNodeMath')
    density.operation = 'MULTIPLY'
    density.inputs[1].default_value = .092
    graph.links.new(noise.outputs['Fac'], density.inputs[0])
    graph.links.new(density.outputs[0], scattering.inputs['Density'])
    graph.links.new(scattering.outputs['Volume'], output.inputs['Volume'])
    box('Low harbor fog', (0, 9.4, .90), (31, 14.9, 2.7), mist, 0)
    point('Harbor haze backlight', (-3.2, 5.65, 2.4), (.24, .52, 1), 527, 1.5)


def lamp(x, y, m, z=0):
    disk('Cast lamp post', (x, y, z + 1.19), .045, 2.38, m['ink'], vertices=12)
    disk('Lamp footing', (x, y, z + .12), .16, .24, m['slate'], vertices=12)
    box('Harbor lamp glass', (x, y, z + 2.25), (.22, .21, .30), m['gold'], .035)
    box('Lamp cap', (x, y, z + 2.43), (.30, .30, .09), m['ink'])
    point('Amber streetlight', (x, y - .05, z + 2.22), (1, .51, .25), 47, .33)


def village(m, rng, phase):
    sea(m, rng)
    box('Cobbled seawall', (0, .0, -.24), (21, 3.5, .44), m['slate'])
    for ix in range(-12, 13):
        for iy in range(-3, 4):
            x, y = ix * .48 + .235 * (iy % 2), iy * .36 - .13
            box('Wet paving', (x, y, -.018), (.465, .349, .079),
                m['slate'] if rng.random() < .90 else m['paint'], .023)
    for x in range(-12, 13):
        box('Seawall cap', (x * .54, 1.72, .12), (.527, .36, .24), m['sand'])
    for i, shade in enumerate(('brick', 'paint', 'sand', 'brick', 'paint')):
        house((i - 2) * 2.15, 2.68 + .15 * (i % 2), 1.96, 2.2 + i % 3 * .28, m, shade)
    for x in (-3.55, 2.27):
        lamp(x, 1.18, m)
    for x in (-4.8, .1, 4.85):
        stone('Harbor stone at low tide', (x, -1.80, -.21), (.79, .47, .37), m['slate'], rng)
    for x in (-4.3, 3.45):
        disk('Rain barrel', (x, 1.37, .34), .23, .66, m['wood'], vertices=16)
        for z in (.15, .52):
            disk('Barrel hoop', (x, 1.37, z), .238, .042, m['brass'], vertices=16)


def market(m, rng, phase):
    sea(m, rng)
    box('Market plaza foundations', (0, -1.5, -.23), (17, 10, .415), m['sand'])
    for row in range(-5, 5):
        for column in range(-9, 10):
            x = column * .56 + .27 * (row % 2)
            box('Old market flagstone', (x, row * .49, -.026), (.535, .465, .061),
                m[rng.choice(('sand', 'sand', 'slate'))], .021)
    for index, x in enumerate((-3.04, .25, 3.57)):
        house(x, 4.05, 2.45, 2.43 + .26 * (index % 2), m, ('cream', 'paint', 'brick')[index])
        trim = m[('brick', 'green', 'paint')[index]]
        for j in range(9):
            canvas = box('Striped awning', (x + (j - 4) * .244, 2.80, 2.08),
                         (.247, 1.30, .042), trim if j % 2 else m['cream'], .009)
            canvas.rotation_euler.x = .27
        for k, dx in enumerate((-.66, .12)):
            box('Stacked market crate', (x + dx, 2.19, .26 + k * .08),
                (.65, .55, .50 + k * .16), m['wood'], .023)
    for left in (-3.5, .42):
        right = left + 3.75
        rod('Pennant line', (left, 2.55, 2.86), (right, 2.55, 2.80), .018, m['ink'])
        for j in range(7):
            flag = box('Dyed canvas flag', (left + .5 * j + .31, 2.55, 2.70), (.23, .018, .26),
                       m[('red', 'cream', 'paint', 'brass')[j % 4]], .007)
            flag.rotation_euler.y = (-1) ** j * .18


def workshop(m, rng, phase):
    box('Workshop floor', (0, 0, -.14), (15, 12, .25), m['wood'])
    for j in range(-15, 16):
        box('Rough oak floor plank', (j * .315, -.30, -.027), (.30, 9, .045),
            m[rng.choice(('wood', 'wood', 'sand'))], .007)
    box('Workshop back wall', (0, 2.3, 2.58), (12, .24, 5.2), m['slate'])
    for x in (-3.7, -1.8, .5, 2.7, 4.6):
        box('Workshop upright', (x, 2.12, 1.7), (.15, .18, 3.42), m['wood'])
    box('Workshop beam', (0, 2.03, 3.42), (10, .31, .24), m['wood'])
    window(-1.10, 2.11, 2.15, 1.5, 1.24, m, phase != 'night')
    box('Workbench slab', (1.13, 1.48, .89), (2.98, .92, .16), m['sand'], .052)
    for x in (-.10, 2.37):
        for y in (1.13, 1.84):
            box('Workbench timber leg', (x, y, .426), (.17, .17, .85), m['wood'])
    for z in (1.34, 2.45):
        box('Storage shelf', (2.52, 1.97, z), (2.0, .43, .09), m['wood'])
        for j in range(5):
            x = 1.71 + .39 * j
            h = rng.uniform(.15, .37)
            disk('Glazed workshop jar', (x, 1.95, z + .053 + h / 2), .098, h, m['green'], vertices=16)
    for x in (-1.70, 1.38):
        disk('Hanging metal shade', (x, .94, 2.85), .23, .13, m['brass'], vertices=20)
        point('Workshop practical', (x, .94, 2.76), (1, .61, .33), 64, .32)


def ferry(m, frames, phase, state):
    root = pivot('Ferry', (-2.6, 3.2, -.34))
    box('Deep red hull', (0, 0, .18), (3.45, 1.17, .49), m['brick'], .22, root)
    bow = box('Tapered bow', (1.48, 0, .28), (.9, .83, .37), m['brick'], .16, root)
    bow.rotation_euler.z = .12
    box('Waterline band', (0, -.58, .22), (2.96, .035, .064), m['cream'], .014, root)
    box('Ferry deck', (-.10, 0, .48), (3.24, 1.12, .12), m['wood'], .05, root)
    box('Pilot house', (-.24, 0, .88), (1.55, .85, .74), m['paint'], .084, root)
    box('Cream roof', (-.24, 0, 1.28), (1.76, .95, .18), m['cream'], .071, root)
    for x in (-.78, -.31, .17):
        box('Lit pilot window', (x, -.435, .99), (.34, .069, .32), m['gold'], .029, root)
    rod('Mast', (-.22, 0, 1.31), (-.22, 0, 1.91), .051, m['wood'], root)
    ellipsoid('Mast lamp', (-.22, 0, 1.96), (.067, .067, .081), m['spark'], root)
    for x in (-1.35, 1.17):
        for y in (-.48, .48):
            rod('Rail stanchion', (x, y, .53), (x, y, .79), .04, m['cream'], root)
    rod('Port rail', (-1.35, -.48, .79), (1.17, -.48, .79), .042, m['cream'], root)
    for t, x, y in ((0, -2.9, 3.37), (1, 1.6, 3.65)):
        if phase == 'dawn' and state == 'empty':
            x, y = 1.12 + 2.8 * t, 2.1 + 1.1 * t
        root.location = (x, y, -.32)
        root.rotation_euler = (.036 * math.cos(t * 8), .017 * math.sin(t * 8), -.15 + t * .23)
        key(root, 1 + round(t * (frames - 1)), 'location', 'rotation_euler')
    return root


def pier(m, rng, phase, frames, state):
    sea(m, rng)
    for i in range(-17, 18):
        x = i * .32
        box('Salt-stained decking', (x, -.28, -.047), (.306, 2.62, .124),
            m['wood'] if rng.random() < .77 else m['sand'], .014)
    for x in (-4.54, -2.31, .0, 2.31, 4.54):
        for y in (-1.44, .95):
            box('Blackened pier pile', (x, y, -.25), (.19, .19, 1.0), m['wood'])
            disk('Mooring cap', (x, y, .27), .113, .077, m['brass'], vertices=12)
    for x in (-3.58, 3.25):
        lamp(x, .81, m)
    for x, y in ((-3.02, .67), (-2.53, .63), (2.51, -.61)):
        box('Shipping crate', (x, y, .24), (.45, .51, .49), m['sand'], .033)
        for dx in (-.15, .15):
            box('Crate board', (x + dx, y - .26, .25), (.07, .033, .45), m['wood'])
    for i in range(13):
        stone('Breakwater', (3.77 + .29 * i, 3.45 + .13 * i, -.14),
              (rng.uniform(.29, .59), rng.uniform(.36, .75), rng.uniform(.29, .76)), m['slate'], rng)
    for a, b in (((-2.31, -.95, .27), (-1.8, .85, .29)), ((2.31, -.25, .07), (3.55, .83, .09))):
        middle = Vector(a).lerp(Vector(b), .56)
        middle.z -= .046
        rod('Mooring line', a, middle, .034, m['sand'])
        rod('Mooring line', middle, b, .034, m['sand'])
    if phase == 'night':
        vapor()
    return ferry(m, frames, phase, state)


def tower(m, rng, phase):
    box('Slab landing', (0, -.35, -.10), (13, 7, .19), m['slate'])
    box('Round tower interior wall', (0, 2.05, 2.18), (8.1, .49, 4.39), m['slate'])
    for row in range(9):
        for col in range(-7, 8):
            x = col * .58 + (.29 if row % 2 else 0)
            box('Masonry block', (x, 1.765, .25 + row * .49), (.55, .10, .458),
                m['slate'] if rng.random() < .69 else m['mist'], .022)
    for step in range(10):
        x, z = -2.63 + step * .38, .082 + step * .113
        box('Tower tread', (x, .07, z - .074), (.407, 1.38, .165), m['wood'])
        box('Metal nosing', (x - .19, -.01, z + .005), (.048, 1.36, .043), m['brass'], .009)
        if step % 2 == 0:
            rod('Guard post', (x, .755, z), (x, .755, z + 1.05), .045, m['brass'])
    rod('Continuous stair rail', (-2.68, .755, 1.16), (1.10, .755, 2.27), .064, m['brass'])
    box('Light deck', (1.66, .06, 1.02), (1.74, 1.43, .19), m['wood'])
    window(1.10, 1.64, 2.95, 1.01, 1.51, m, phase == 'dawn')
    window(-1.80, 1.62, 1.74, .63, 1.28, m)
    point('Stair landing light', (-2.13, 1.40, 2.17), (1, .46, .20), 68, .32)


def cliff(m, rng, phase, state):
    sea(m, rng)
    box('Grass headland', (0, -.55, -.20), (9.8, 4.6, .37), m['green'], .15)
    for i in range(29):
        x, y = rng.uniform(-7, 7), rng.uniform(1.4, 3.2)
        stone('Tide-worn rock', (x, y, -.15), (rng.uniform(.24, .87), rng.uniform(.43, 1.08),
                                              rng.uniform(.28, .79)), m['slate'], rng)
    for i in range(18):
        x, y = rng.uniform(-5.8, 5.8), rng.uniform(-2.9, -1.9)
        stone('Broken foreground edge', (x, y, -.23), (rng.uniform(.32, .90), rng.uniform(.31, .66),
                                                       rng.uniform(.23, .59)), m['slate'], rng)
    root = pivot('Lighthouse', (1.52, 1.40, -.04))
    disk('Lighthouse foundation', (0, 0, .111), .79, .25, m['slate'], root, vertices=20)
    for i in range(7):
        disk('Painted circular tower course', (0, 0, .41 + i * .51), .67 - i * .021, .51,
             m['brick'] if i in (1, 4) else m['cream'], root, vertices=32)
    disk('Beacon gallery', (0, 0, 3.91), .75, .19, m['slate'], root, vertices=32)
    disk('Beacon room', (0, 0, 4.23), .49, .59, m['gold'] if state in ('lit', 'open') else m['glass'],
         root, vertices=12)
    for i in range(12):
        angle = math.tau * i / 12
        x, y = .51 * math.cos(angle), .51 * math.sin(angle)
        rod('Beacon mullion', (x, y, 3.99), (x, y, 4.55), .044, m['slate'], root)
    disk('Lighthouse cap', (0, 0, 4.61), .57, .20, m['slate'], root, vertices=24)
    box('Lighthouse door', (0, -.69, .70), (.51, .112, 1.19), m['paint'], .065, root)
    for x in (-2.47, -.89, 2.55):
        for j in range(5):
            rod('Bent dune grass', (x + j * .035, .31, .007),
                (x + j * .046 - .1, .365, .18 + rng.uniform(0, .16)), .025, m['sand'])
    if state in ('lit', 'open'):
        point('New dawn', (1.55, 1.13, 4.18), (1, .48, .12), 890, 1.3)
        area('Beam over the water', (1.57, 1.48, 4.25), (-3, 3.66, -.30), 1150, (1, .58, .23), 1.24)
    return root


ANIME_OUTFITS = ('robe_cape', 'noble_coat', 'haori', 'kimono', 'gakuran', 'hero_suit', 'combat_suit', 'armor_light',
                 'gi', 'tunic', 'waistcoat')
CIVILIAN = {'medieval_fantasy': 'tunic', 'feudal_japan': 'kimono', 'imperial_china': 'kimono',  # townsfolk by world
            'victorian_industrial': 'waistcoat', 'wild_frontier': 'tunic', 'japanese_school': 'gakuran',
            'modern_japan': 'hoodie', 'scifi_city': 'combat_suit'}
ACCENT = {'cyan': 'teal', 'violet': 'purple', 'silver': 'white'}
UNIFORMS = {  # what the other speaker's uniform is dyed in each kind of world; one fixed pick per universe
    'medieval_fantasy': ('ink', 'navy', 'red', 'green', 'slate', 'wood'), 'feudal_japan': ('ink', 'charcoal', 'navy'),
    'modern_japan': ('charcoal', 'navy', 'slate', 'ink', 'red'), 'japanese_school': ('navy', 'ink', 'charcoal', 'slate'),
    'scifi_city': ('charcoal', 'white', 'slate', 'navy'), 'victorian_industrial': ('navy', 'ink', 'wood', 'charcoal'),
    'imperial_china': ('teal', 'coral', 'navy', 'gold'), 'wild_frontier': ('wood', 'orange', 'green', 'sand')}


def uniform_color(anime):
    colors = UNIFORMS.get(anime.get('architecture'), ('ink',))
    return colors[sum(map(ord, anime.get('universe_id', ''))) % len(colors)]
WIDE_SLEEVES = ('robe_cape', 'haori', 'kimono')


def anime_outfit(outfit, torso, coat, trim, m):
    """Anime-gated costumes (only reached when the job carries an anime snapshot), built from the same block kit."""
    if outfit == 'robe_cape':
        box('Robe skirt', (0, 0, -.12), (.74, .43, .27), coat, .03, torso)
        box('Cape', (0, .225, .06), (.80, .05, .86), m['ink'], .02, torso)
        box('Cape collar', (0, .06, .64), (.72, .36, .09), m['ink'], .03, torso)
        disk('Cape clasp', (0, -.215, .58), .05, .02, m['brass'], torso, front=True)
    elif outfit == 'noble_coat':
        box('Coat tails', (0, .03, -.15), (.71, .38, .32), coat, .02, torso)
        box('High collar', (0, .02, .66), (.56, .34, .10), trim, .02, torso)
        for x in (-.09, .09):
            for z in (.16, .30, .44):
                disk('Coat button', (x, -.212, z), .025, .015, m['brass'], torso, front=True)
        for s in (-1, 1):
            box('Epaulette', (s * .30, 0, .64), (.18, .30, .05), m['brass'], .015, torso)
    elif outfit == 'haori':
        box('Haori hem', (0, 0, -.13), (.72, .42, .27), coat, .025, torso)
        for s in (-1, 1):
            box('Haori lapel', (s * .13, -.215, .30), (.09, .03, .66), trim, .008, torso)
        box('Haori cord', (0, -.24, .38), (.18, .02, .025), m['cream'], .006, torso)
        disk('Haori crest', (0, .205, .45), .09, .015, trim, torso, front=True)
    elif outfit == 'kimono':
        box('Kimono skirt', (0, 0, -.16), (.70, .41, .34), coat, .025, torso)
        for s in (-1, 1):
            box('Crossed collar', (s * .07, -.212, .46), (.07, .025, .36), trim, .008, torso).rotation_euler.y = s * .5
        box('Obi sash', (0, 0, .11), (.71, .41, .14), trim, .02, torso)
        box('Obi cord', (0, -.215, .11), (.30, .02, .03), m['gold'], .006, torso)
    elif outfit == 'gakuran':
        box('Gakuran front', (0, -.205, .32), (.66, .03, .64), m['navy'], .012, torso)
        box('Standing collar', (0, .0, .66), (.56, .36, .11), m['navy'], .025, torso)
        for z in (.08, .20, .32, .44, .56):
            disk('Gakuran button', (0, -.226, z), .026, .015, m['brass'], torso, front=True)
    elif outfit == 'hero_suit':
        disk('Chest emblem', (0, -.215, .44), .11, .02, trim, torso, front=True)
        box('Hero belt', (0, 0, .07), (.71, .41, .08), m['ink'], .015, torso)
        box('Belt buckle', (0, -.215, .07), (.13, .03, .10), m['gold'], .01, torso)
        box('Short cape', (0, .22, .30), (.70, .04, .60), trim, .015, torso)
    elif outfit == 'combat_suit':
        box('Chest rig', (0, -.215, .38), (.58, .05, .34), m['charcoal'], .02, torso)
        for x in (-.18, 0, .18):
            box('Mag pouch', (x, -.25, .32), (.13, .04, .14), m['slate'], .012, torso)
        box('Utility belt', (0, 0, .08), (.71, .41, .08), m['ink'], .015, torso)
        box('Collar guard', (0, 0, .64), (.60, .38, .08), m['charcoal'], .025, torso)
    elif outfit == 'armor_light':
        box('Breastplate', (0, -.205, .38), (.62, .07, .44), m['silver'], .04, torso)
        for s in (-1, 1):
            ellipsoid('Pauldron', (s * .36, 0, .60), (.17, .20, .09), m['silver'], torso)
            box('Tasset', (s * .16, -.19, -.06), (.22, .05, .16), m['silver'], .02, torso)
        box('Sword belt', (0, 0, .07), (.71, .41, .07), m['wood'], .015, torso)
    elif outfit == 'tunic':
        box('Tunic skirt', (0, 0, -.13), (.72, .42, .26), coat, .025, torso)
        box('Tunic belt', (0, 0, .07), (.71, .41, .08), m['wood'], .015, torso)
        box('Belt pouch', (.22, -.22, .02), (.12, .05, .13), m['wood'], .015, torso)
        box('Laced collar', (0, -.212, .52), (.12, .025, .22), trim, .006, torso)
    elif outfit == 'waistcoat':
        box('Waistcoat', (0, -.208, .30), (.50, .03, .58), trim, .01, torso)
        for z in (.12, .24, .36):
            disk('Vest button', (0, -.226, z), .02, .012, m['brass'], torso, front=True)
        box('Cravat', (0, -.226, .58), (.12, .02, .12), m['white'], .006, torso)
        box('Coat tails', (0, .03, -.12), (.71, .38, .26), coat, .02, torso)
    elif outfit == 'gi':
        for s in (-1, 1):
            box('Gi lapel', (s * .07, -.212, .44), (.08, .025, .40), trim, .008, torso).rotation_euler.y = s * .45
        box('Gi belt', (0, 0, .10), (.71, .41, .08), m['ink'], .015, torso)
        for s in (-1, 1):
            box('Belt tail', (s * .06, -.22, .0), (.06, .02, .16), m['ink'], .006, torso)


ANIME_HAIR = {'black': (.025, .022, .03), 'brown': (.12, .055, .03), 'chestnut': (.22, .07, .03), 'blonde': (.62, .45, .16),
              'ash': (.38, .37, .36), 'white': (.80, .80, .82), 'red': (.50, .05, .04), 'orange': (.75, .25, .05),
              'pink': (.80, .30, .45), 'blue': (.06, .15, .55), 'teal': (.04, .38, .38), 'green': (.08, .35, .10),
              'purple': (.25, .08, .45)}
ANIME_AURA = {'silver': (.8, .85, 1), 'black': (.5, .2, .9), 'red': (1, .25, .1), 'blue': (.3, .6, 1),
              'green': (.4, 1, .3), 'purple': (.7, .3, 1), 'gold': (1, .8, .3), 'white': (.9, .95, 1)}
ANIME_EYES = {'brown': (.26, .16, .08), 'blue': (.12, .32, .62), 'green': (.14, .48, .26), 'gold': (.70, .48, .08),
              'red': (.60, .06, .05), 'violet': (.36, .14, .60), 'gray': (.35, .37, .40)}


def anime_accessory(kind, head, torso, trim, m):
    """The universe's signature item on the lead (anime jobs only), from the same block kit as the costumes."""
    if kind == 'headband':
        box('Headband', (0, -.005, .40), (.65, .51, .07), trim, .02, head)
        for s in (-1, 1):
            box('Headband tail', (s * .05, .26, .30), (.06, .03, .20), trim, .006, head).rotation_euler.y = s * .3
    elif kind == 'long_scarf':
        box('Scarf wrap', (0, -.02, .66), (.58, .43, .13), trim, .05, torso)
        box('Scarf front tail', (-.15, -.23, .46), (.13, .035, .30), trim, .015, torso).rotation_euler.y = -.12
        box('Scarf back tail', (.18, .23, .36), (.14, .04, .58), trim, .015, torso).rotation_euler.y = .18
    elif kind == 'witch_hat':
        disk('Hat brim', (0, 0, .47), .52, .035, m['ink'], head, vertices=24)
        box('Hat band', (0, .02, .53), (.42, .42, .06), trim, .02, head)
        cone('Hat cone', (0, .05, .78), .25, .56, m['ink'], head).rotation_euler.x = .22
    elif kind == 'kasa':
        cone('Kasa', (0, 0, .55), .56, .20, m['sand'], head)
        torus('Kasa rim', (0, 0, .46), .53, .012, m['wood'], head)
    elif kind == 'goggles':
        box('Goggle strap', (0, 0, .44), (.645, .505, .05), m['ink'], .015, head)
        for s in (-1, 1):
            disk('Goggle rim', (s * .12, -.262, .45), .08, .04, trim, head, front=True)
            disk('Goggle lens', (s * .12, -.285, .45), .06, .01, m['glass'], head, front=True)
    elif kind == 'side_mask':
        mask = pivot('Pushed-up mask', (.12, -.20, .50), head)  # worn on the forehead so every angle reads it
        mask.rotation_euler = (-.7, 0, .3)
        ellipsoid('Mask face', (0, 0, 0), (.13, .05, .15), m['white'], mask)
        for dx in (-.05, .05):
            ellipsoid('Mask mark', (dx, -.045, .03), (.03, .01, .012), m['red'], mask)
    elif kind == 'katana_hip':
        rod('Sheath', (-.27, -.20, .10), (-.36, .45, -.18), .045, m['ink'], torso)
        disk('Guard', (-.27, -.235, .115), .06, .02, m['brass'], torso, front=True)
        rod('Hilt', (-.27, -.24, .115), (-.22, -.42, .19), .035, trim, torso)
    elif kind == 'blade_back':
        box('Back blade', (0, .25, .45), (.17, .04, 1.0), m['slate'], .01, torso).rotation_euler.y = .6
        rod('Back hilt', (.28, .25, .86), (.36, .25, .99), .04, trim, torso)
        box('Blade strap', (0, -.205, .35), (.06, .03, .80), m['wood'], .008, torso).rotation_euler.y = -.6
    elif kind == 'horns':
        for s in (-1, 1):
            cone('Horn', (s * .17, -.04, .57), .055, .20, m['cream'], head).rotation_euler.y = s * .3
    elif kind == 'circlet':
        torus('Circlet', (0, -.01, .40), .33, .018, m['gold'], head)
        disk('Circlet gem', (0, -.345, .40), .035, .02, trim, head, front=True)
    elif kind == 'headset':
        for s in (-1, 1):
            disk('Earpiece', (s * .32, .01, .23), .08, .05, m['charcoal'], head, vertices=14).rotation_euler.y = 1.5708
        rod('Mic boom', (.33, -.02, .20), (.15, -.27, .11), .014, m['charcoal'], head)
        ellipsoid('Mic tip', (.15, -.28, .11), (.025, .025, .025), trim, head)
    elif kind == 'grimoire_hip':
        box('Hip book pages', (.25, -.25, -.02), (.25, .06, .31), m['cream'], .01, torso)
        box('Hip book cover', (.24, -.285, -.02), (.26, .02, .34), m['ink'], .01, torso)
        disk('Book seal', (.24, -.30, .0), .06, .012, trim, torso, front=True)
        rod('Book chain', (.12, -.22, .12), (.20, -.29, .14), .012, m['brass'], torso)
    elif kind == 'sports_cap':
        box('Cap crown', (0, .02, .49), (.64, .51, .17), trim, .07, head)
        box('Cap bill', (0, -.33, .42), (.42, .26, .03), trim, .015, head)
    elif kind == 'hair_flower':
        for i in range(5):
            a = i * 1.2566
            ellipsoid('Petal', (.20 + .06 * math.cos(a), -.25, .45 + .06 * math.sin(a)), (.05, .02, .05), m['coral'], head)
        ellipsoid('Flower heart', (.20, -.27, .45), (.03, .015, .03), m['gold'], head)
    elif kind == 'necktie':
        for s in (-1, 1):
            box('Shirt collar', (s * .07, -.21, .62), (.10, .03, .07), m['white'], .008, torso).rotation_euler.y = s * .5
        box('Tie knot', (0, -.22, .58), (.08, .03, .06), trim, .008, torso)
        box('Tie blade', (0, -.225, .40), (.10, .025, .30), trim, .008, torso)


def rig(side, m, seed, setting, look=None):
    left = side == 'left'
    x = .02 if left else 1.10
    root = pivot('Traveler' if left else 'Ferry passenger', (x, -.45, 0))
    lead = seed % 4
    profile = lead if left else seed // 4 % 4
    if not left and (profile == lead or (lead, profile) == (3, 0)):
        profile = (profile + 1) % 4 if profile != 3 else 1
    size = (.93, .99, .87, 1.04)[profile] + (.0 if left else .08)
    if look and look.get('body_scale'):
        size = float(look['body_scale'])
    root.scale = (size,) * 3
    skin = material('Face clay', ((.54, .29, .20), (.29, .118, .068), (.62, .34, .22),
                                  (.40, .20, .13))[profile], roughness=.38, subsurf=.14)
    hair = material('Hair clay', ((.096, .039, .025), (.035, .030, .061), (.20, .065, .028),
                                  (.09, .072, .068))[profile], roughness=.52)
    if look and 'skin_rgb' in look:
        skin = material('Authored skin', look['skin_rgb'], roughness=.38, subsurf=.14)
        hair = material('Authored hair', look['hair_rgb'], roughness=.52)
    if look and look.get('anime_hair'):
        hair = material(f'Anime hair {side}', look['anime_hair'], roughness=.45)
    wardrobe = {
        'alpine': ('red', 'cream'), 'metro': ('slate', 'brick'),
        'garden': ('green', 'sand'), 'orbital': ('cream', 'paint'),
    }
    clothes = wardrobe.get(setting, (('red', 'paint'), ('paint', 'sand'),
                                     ('green', 'brick'), ('brick', 'cream'))[seed % 4])
    coat = m[look['jacket'] if look else clothes[0 if left else 1]]
    torso = pivot('Jacket', (0, 0, .55), root)
    box('Canvas jacket', (0, 0, .32), (.69, .39, .65), coat, .026, torso)
    box('Dark zipper', (0, -.194, .32), (.043, .022, .55), m['ink'], .010, torso)
    for z in (.14, .29, .43):
        disk('Brass snap', (.047, -.211, z), .022, .015, m['brass'], torso, front=True)
    for s in (-1, 1):
        box('Utility pocket', (s * .177, -.205, .17), (.16, .036, .14), coat, .016, torso)
    outfit = (look or {}).get('outfit')
    trim = m[look['trim']] if (look or {}).get('trim') else m['cream'] if (look or {}).get('jacket') not in ('cream', 'gold') else m['navy']
    if outfit in ('varsity', 'striped'):
        for z in ((.09, .15) if outfit == 'varsity' else (.16, .30, .44, .58)):
            box('Ribbed band', (0, -.212, z), (.68, .04, .045), trim, .007, torso)
        if outfit == 'varsity':
            disk('Club patch', (.18, -.22, .46), .082, .026, trim, torso, front=True)
            label('V', (.18, -.24, .46), .13, coat, torso)
    elif outfit == 'overalls':
        box('Denim bib', (0, -.224, .21), (.60, .064, .41), m['navy'], .018, torso)
        for x in (-.20, .20):
            box('Bib strap', (x, -.215, .49), (.085, .07, .32), m['navy'], .01, torso)
            disk('Bib button', (x, -.262, .39), .029, .017, m['brass'], torso, front=True)
        box('Bib pocket', (0, -.263, .21), (.24, .02, .16), m['slate'], .012, torso)
    elif outfit == 'hoodie':
        box('Hood roll', (0, .135, .626), (.66, .32, .25), coat, .096, torso)
        box('Pullover front', (0, -.218, .33), (.645, .057, .60), coat, .024, torso)
        box('Pouch', (0, -.26, .17), (.44, .043, .16), coat, .018, torso)
        for x in (-.08, .08):
            box('Cord', (x, -.26, .50), (.018, .022, .24), trim, .006, torso)
    elif outfit == 'satchel':
        box('Bag strap', (0, -.235, .35), (.075, .045, .78), m['wood'], .01, torso).rotation_euler.y = -.74
        box('Crossbody bag', (.21, -.255, .12), (.31, .13, .25), m['wood'], .033, torso)
        box('Pocket flap', (.21, -.324, .17), (.30, .03, .11), m['sand'], .012, torso)
    elif outfit in ANIME_OUTFITS:
        anime_outfit(outfit, torso, coat, trim, m)
    elif look and look.get('strict_wardrobe'):
        pass
    elif setting in ('coast', 'alpine'):
        scarf = m['cream'] if left else m['sand']
        box('Knit scarf', (0, -.054, .624), (.53, .38, .12), scarf, .052, torso)
        tail = box('Scarf end', (-.17, -.211, .47), (.14, .035, .29), scarf, .016, torso)
        tail.rotation_euler.y = -.27 if left else .13
    elif setting == 'orbital':
        for x in (-.176, .176):
            box('Crew harness webbing', (x, -.207, .357), (.055, .035, .46), m['slate'], .010, torso)
        box('Crew marker', (.16, -.236, .508), (.115, .033, .06), m['red'] if left else m['gold'], .015, torso)
    elif setting == 'garden':
        box('Gardener apron', (0, -.219, .24), (.44, .041, .41), m['sand'], .021, torso)
        box('Apron pocket', (.087, -.245, .17), (.21, .034, .12), m['wood'], .014, torso)
    else:
        box('City coat bib', (0, -.216, .402), (.33, .033, .27), m['ink'], .021, torso)
    head = pivot('Head', (0, -.022, .669), torso)
    box('Block-shaped face', (0, -.013, .225), (.61, .47, .50), skin, .036, head)
    silhouette = (look['silhouette'] if look else
                  ('curls' if left else 'cap', 'swept', 'long', 'cap')[profile])
    if silhouette == 'custom':
        pass
    elif silhouette == 'curls':
        box('Squared curl cap', (0, .029, .467), (.628, .485, .17), hair, .055, head)
        for i, x in enumerate((-.23, -.137, -.04, .054, .157, .237)):
            box('Curl', (x, -.216, .433 + .013 * i), (.115, .11, .115), hair, .037, head)
        ellipsoid('Low ponytail', (.20, .197, .29), (.134, .13, .18), hair, head)
        disk('Ponytail tie', (.16, .17, .38), .074, .047, m['brass'], head, vertices=14)
    elif silhouette == 'cap':
        ellipsoid('Dark hair', (0, .018, .396), (.282, .24, .15), hair, head)
        box('Knitted watch cap', (0, .021, .492), (.65, .513, .205), m['slate'], .071, head)
        box('Folded knit edge', (0, -.029, .442), (.66, .494, .082), m['paint'], .023, head)
    elif silhouette == 'swept':
        box('Short swept hair', (0, .041, .445), (.615, .48, .25), hair, .068, head)
        fringe = box('Side part', (-.125, -.197, .401), (.29, .108, .13), hair, .045, head)
        fringe.rotation_euler.y = -.28
    elif silhouette == 'beanie':
        box('Knit beanie', (0, .025, .49), (.645, .51, .21), m['coral'] if left else m['teal'], .072, head)
        box('Beanie cuff', (0, -.025, .435), (.66, .49, .088), m['cream'], .024, head)
        ellipsoid('Pom pom', (0, .05, .625), (.095, .095, .095), m['cream'], head)
        for sx in (-.34, .34):
            disk('Headphone cup', (sx, .01, .23), .115, .075, m['ink'], head, vertices=14)
        rod('Headband arch', (-.33, .01, .34), (.33, .01, .34), .028, m['brass'], head)
    elif silhouette == 'ponytail':
        box('Sleek crown', (0, .035, .455), (.62, .485, .20), hair, .058, head)
        box('Forehead bangs', (0, -.21, .41), (.42, .08, .12), hair, .032, head)
        disk('Hair band', (0, .27, .41), .085, .055, m['gold'], head, vertices=12, front=True)
        tail = box('High ponytail', (0, .37, .24), (.17, .19, .42), hair, .048, head)
        tail.rotation_euler.x = .26
    elif silhouette == 'hood':
        box('Hoodie cowl', (0, .04, .29), (.71, .56, .58), coat, .055, head)
        box('Hoodie rim', (0, -.18, .31), (.66, .12, .52), coat, .04, head)
        box('Inside hair bangs', (0, -.20, .43), (.44, .09, .11), hair, .03, head)
        for sx in (-.10, .10):
            rod('Hood drawstring', (sx, -.215, .55), (sx, -.22, .38), .016, m['cream'], torso)
    elif silhouette == 'bun':
        box('Parted crown', (0, .03, .45), (.62, .485, .19), hair, .056, head)
        ellipsoid('Top bun', (0, .06, .595), (.17, .17, .145), hair, head)
        rod('Hairpin', (-.18, .06, .60), (.18, .06, .60), .016, m['gold'], head)
        for sx in (-.118, .118):
            box('Glass frame', (sx, -.26, .253), (.15, .022, .11), m['ink'], .008, head)
        rod('Glasses bridge', (-.05, -.26, .258), (.05, -.26, .258), .014, m['ink'], head)
    elif silhouette == 'bob':
        box('Bob top', (0, .025, .455), (.635, .50, .19), hair, .055, head)
        for sx in (-.26, .26):
            box('Bob cheek lock', (sx, -.01, .255), (.125, .41, .37), hair, .045, head)
        box('Bob back', (0, .20, .255), (.61, .14, .37), hair, .045, head)
        for sx in (-.118, .118):
            for z0 in (.205, .30):
                rod('Glass rim h', (sx - .072, -.26, z0), (sx + .072, -.26, z0), .012, m['brass'], head)
            for dx in (-.072, .072):
                rod('Glass rim v', (sx + dx, -.26, .205), (sx + dx, -.26, .30), .012, m['brass'], head)
    elif silhouette == 'mohawk':
        box('Side taper left', (-.26, .02, .41), (.08, .44, .12), hair, .025, head)
        box('Side taper right', (.26, .02, .41), (.08, .44, .12), hair, .025, head)
        for k, (y_off, h_off) in enumerate(((-.14, .15), (0, .20), (.14, .17))):
            box('Mohawk spike', (0, y_off, .51 + .03 * (k == 1)), (.12, .13, h_off),
                m['teal'] if left and not (look or {}).get('anime_hair') else hair, .022, head)
    elif silhouette == 'fedora':
        disk('Hat brim', (0, 0, .44), .46, .045, m['charcoal'], head, vertices=16)
        box('Hat crown', (0, .01, .53), (.52, .46, .18), m['charcoal'], .042, head)
        box('Hat ribbon', (0, .01, .475), (.535, .475, .055), coat, .018, head)
    elif silhouette == 'spiky':
        box('Spiky base', (0, .03, .445), (.62, .48, .18), hair, .052, head)
        for dx, dy, rot in ((-.16, -.10, -.32), (0, -.13, 0), (.16, -.10, .32), (-.12, .09, -.25), (.12, .09, .25)):
            sp = box('Hair spike', (dx, dy, .555), (.13, .13, .19), hair, .025, head)
            sp.rotation_euler.y = rot
    elif silhouette == 'wild':
        box('Wild base', (0, .03, .45), (.64, .50, .19), hair, .052, head)
        for dx, dy, z, ry, rx in ((-.22, -.05, .56, -.6, 0), (-.08, -.10, .61, -.2, 0), (.08, -.10, .61, .2, 0),
                                  (.22, -.05, .56, .6, 0), (-.18, .15, .57, -.5, .4), (0, .18, .61, 0, .5),
                                  (.18, .15, .57, .5, .4), (0, .28, .42, 0, 1.2)):
            spike = box('Wild spike', (dx, dy, z), (.15, .15, .30), hair, .03, head)
            spike.rotation_euler = (rx, ry, 0)
        for dx in (-.13, 0, .13):
            box('Wild bang', (dx, -.235, .40), (.11, .06, .16), hair, .02, head).rotation_euler.y = dx * 2
    elif silhouette == 'twin_tails':
        box('Twin crown', (0, .035, .455), (.62, .485, .20), hair, .058, head)
        box('Twin bangs', (0, -.21, .41), (.46, .08, .12), hair, .032, head)
        for s in (-1, 1):
            ellipsoid('Tail tie', (s * .34, .06, .40), (.07, .07, .07), m['gold'], head)
            box('Twin tail', (s * .41, .06, .14), (.15, .16, .48), hair, .05, head).rotation_euler.y = s * .2
    elif silhouette == 'topknot':
        box('Slick crown', (0, .04, .44), (.62, .48, .17), hair, .05, head)
        box('Knot tie', (0, .12, .55), (.12, .12, .04), m['cream'], .01, head)
        ellipsoid('Topknot', (0, .12, .61), (.11, .11, .10), hair, head)
    else:
        box('Shoulder-length back', (0, .172, .263), (.626, .18, .52), hair, .059, head)
        for x in (-.217, .217):
            box('Side lock', (x, -.020, .30), (.142, .365, .43), hair, .057, head)
        ellipsoid('Center part', (0, .025, .439), (.285, .234, .135), hair, head)
    if look and look.get('accessory'):
        anime_accessory(look['accessory'], head, torso, trim, m)
    eyes, pupils, brows, brow_outers, lids_top, lids_bot = [], [], [], [], [], []
    iris_palette = ((.12, .32, .52), (.26, .16, .08), (.14, .42, .26), (.40, .24, .09))
    iris_mat = material(f'Iris {side}', look['eye_rgb'] if look and 'eye_rgb' in look else iris_palette[(profile + (1 if not left else 0)) % 4], 0, .08)
    lid_mat = material(f'Eyelid {side}', look['skin_rgb'] if look and 'skin_rgb' in look else ((.48, .25, .17), (.25, .10, .058), (.56, .30, .19), (.36, .17, .11))[profile], 0, .42)
    for s in (-1, 1):
        x = s * .118
        eyes.append(ellipsoid('Eye white', (x, -.242, .253), (.062, .018, .054), m['cream'], head))
        ellipsoid('Iris', (x, -.258, .253), (.038, .012, .042), iris_mat, head)
        pupils.append(ellipsoid('Pupil', (x, -.266, .253), (.024, .011, .030), m['ink'], head))
        lids_top.append(box('Upper eyelid', (x, -.260, .292), (.124, .032, .052), lid_mat, .008, head))
        lids_bot.append(box('Lower eyelid', (x, -.260, .212), (.122, .028, .040), lid_mat, .008, head))
        brows.append(box('Brow', (x - s * .018, -.246, .325), (.076, .028, .028), hair, .010, head))
        brow_outers.append(box('Brow outer', (x + s * .036, -.245, .325), (.054, .026, .024), hair, .009, head))
        box('Ear', (.308 * s, .019, .201), (.082, .109, .135), skin, .025, head)
    ellipsoid('Nose', (0, -.254, .188), (.039, .046, .035), skin, head)
    mouth = ellipsoid('Mouth', (0, -.246, .108), (.052, .019, .015), m['ink'], head)
    mouth_corners = [
        ellipsoid(f'Mouth corner {s}', (s * .055, -.244, .108), (.026, .015, .012), m['ink'], head)
        for s in (-1, 1)
    ]
    teeth = box('Teeth', (0, -.250, .112), (.074, .012, .016), m['cream'], .004, head)
    teeth.scale = (.001, .001, .001)
    head['lids_top'] = lids_top
    head['lids_bot'] = lids_bot
    head['brow_outers'] = brow_outers
    head['mouth_corners'] = mouth_corners
    head['teeth'] = teeth
    tear_mat = material('Character tear', (.45, .82, 1.0), 0, .1, .75)
    tears = [box(f'Tear stream {i}', (s * .115, -.250, .185), (.038, .014, .062), tear_mat, .006, head)
             for i, s in enumerate((-1, 1))]
    sweat = ellipsoid('Sweat drop', (.235, -.245, .325), (.022, .014, .036), tear_mat, head)
    for tr in tears:
        tr.scale = (.001, .001, .001)
    sweat.scale = (.001, .001, .001)
    if look and 'head_scale' in look:
        head.scale = (float(look['head_scale']),)*3
    head['tears'] = tears
    head['sweat'] = sweat
    arms, elbows, hands, legs, feet, knees = [], [], [], [], [], []
    for s in (-1, 1):
        arm = pivot('Shoulder', (s * .362, 0, .53), torso)
        box('Upper sleeve', (0, 0, -.13), (.24, .28, .29), trim if outfit == 'varsity' else coat, .022, arm)
        if s < 0 and (look or {}).get('accessory') == 'armband':
            box('Armband', (0, 0, -.12), (.255, .295, .08), trim, .01, arm)
        elbow = pivot('Elbow', (0, 0, -.267), arm)
        box('Lower sleeve', (0, 0, -.112), (.205, .225, .246), trim if outfit == 'varsity' else coat, .022, elbow)
        if outfit in WIDE_SLEEVES:
            box('Wide sleeve', (0, .02, -.10), (.29, .34, .22), coat, .02, elbow)
        hand = pivot('Hand', (0, -.009, -.257), elbow)
        box('Palm', (0, 0, -.02), (.153, .16, .139), skin, .020, hand)
        arms.append(arm)
        elbows.append(elbow)
        hands.append(hand)
        leg = pivot('Hip', (s * .132, 0, .56), root)
        box('Upper trouser leg', (0, 0, -.111), (.246, .244, .233), m['ink'], .035, leg)
        knee = pivot('Knee', (0, 0, -.219), leg)
        box('Lower trouser leg', (0, 0, -.111), (.231, .233, .224), m['ink'], .027, knee)
        foot = pivot('Ankle', (0, 0, -.226), knee)
        box('Laced boot', (0, -.065, -.047), (.237, .374, .148), m['slate'], .043, foot)
        box('Boot sole', (0, -.063, -.105), (.239, .375, .045), m['cream'], .012, foot)
        legs.append(leg)
        feet.append(foot)
        knees.append(knee)
    return root, torso, head, eyes, pupils, brows, mouth, arms, elbows, hands, legs, feet, knees


def _animate_edit_scale(obj, scale_target, press_frames, is_show):
    if press_frames and is_show:
        obj.scale = (.001, .001, .001)
        obj.keyframe_insert(data_path='scale', frame=1)
        obj.scale = (.001, .001, .001)
        obj.keyframe_insert(data_path='scale', frame=max(2, round(press_frames * .34)))
        obj.scale = scale_target
        obj.keyframe_insert(data_path='scale', frame=max(3, round(press_frames * .58)))
    elif not is_show:
        obj.scale = (.001, .001, .001)
        obj.keyframe_insert(data_path='scale', frame=1)


def focal_landmark(design, loc, blocking):
    """The sculpted landmark for this place, unless a performance builds its own equipment in that spot."""
    if blocking.get('gesture') in ('count_doors', 'play_drums', 'readout'):
        return None
    return next((detail for detail in (design or {}).get('sets', []) if detail['location'] == loc), None)


def design_bounds(pieces):
    """Axis-aligned bounds of rotated primitive pieces, in their own units."""
    points = []
    for piece in pieces:
        rotation = piece.get('rotation') or ((90, 0, 0) if piece['shape'] == 'torus' else (0, 0, 0))
        matrix = Euler(tuple(math.radians(a) for a in rotation)).to_matrix()
        extent = Vector(tuple(sum(abs(row[j]) * piece['size'][j] for j in range(3)) * .5 for row in matrix))
        center = Vector(piece['position'])
        points.extend((center - extent, center + extent))
    return ([min(p[axis] for p in points) for axis in range(3)],
            [max(p[axis] for p in points) for axis in range(3)])


def landmark_fit(detail, back=2.85, front=1.3):
    """Where and how large to build a landmark so it reads as the room's focal structure.

    Authored landmarks arrive at any scale (a record rack 0.5 tall). Grow each to about 2 units tall or 2.3 wide,
    keep it between the actors' lane (y=front) and the back wall, center it at the kit's back-center spot and
    stand it on the floor. Centered on x=0 so a two-shot frames it between the actors.
    """
    lows, highs = design_bounds(detail['pieces'])
    width, depth, height = (max(.05, h - l) for l, h in zip(lows, highs))
    scale = max(1.0, min(2.0 / height, 2.1 / width, (back - front) / depth, 2.6))
    x = -(lows[0] + highs[0]) * .5 * scale  # centered on the gap between a pair, not behind either actor
    y = back - highs[1] * scale
    return (x, y, -lows[2] * scale), scale


def shape_design(root, details, m, scale, state='rest', press_frames=None):
    for piece in details['pieces']:
        vis_rule = piece.get('show_when', 'always')
        if vis_rule == 'rest' and state == 'changed':
            if not press_frames:
                continue
        if vis_rule == 'changed' and state != 'changed':
            continue
        p = [v * scale for v in piece['position']]
        size = [v * scale for v in piece['size']]
        color = (piece.get('changed_color') if state == 'changed' else None) or piece['color']
        paint = m['prop_gold'] if color == 'gold' and state != 'lit' else m[color]
        if color == 'glass' and state == 'lit':
            paint = m['signal_blue']
        if press_frames and state == 'changed' and color != piece['color']:
            original = m['prop_gold' if piece['color'] == 'gold' else piece['color']]
            paint = paint.copy()
            paint.name = 'Animated prop color'
            final_color = paint.node_tree.nodes.get('Principled BSDF').inputs['Base Color']
            changed = tuple(final_color.default_value)
            final_color.default_value = original.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value
            final_color.keyframe_insert(data_path='default_value', frame=round(press_frames * .42))
            final_color.default_value = changed
            final_color.keyframe_insert(data_path='default_value', frame=round(press_frames * .60))
        decal_kind = piece.get('decal') or 'none'
        if decal_kind != 'none':
            obj = decal_glyph(decal_kind, p, max(size[0], size[2]), paint, root)
        elif piece['shape'] == 'sphere':
            obj = ellipsoid(details['name'], p, [v / 2 for v in size], paint, root)
        elif piece['shape'] == 'cylinder':
            obj = disk(details['name'], p, size[0] / 2, size[2], paint, root, vertices=24)
            obj.scale.y = size[1] / max(.01, size[0])
        elif piece['shape'] == 'cone':
            obj = cone(details['name'], p, max(.01, max(size[0], size[1]) / 2), size[2], paint, root, vertices=20)
            if abs(size[0] - size[1]) > .004:
                obj.scale.y = size[1] / max(.01, size[0])
        elif piece['shape'] == 'torus':
            obj = torus(details['name'], p, max(.015, max(size[0], size[1]) * .36), max(.005, size[2] * .45), paint, root, front=True)
        else:
            obj = box(details['name'], p, size, paint, min(size) * .14, root)
        rot = piece.get('rotation')
        if rot and len(rot) == 3:
            obj.rotation_euler = tuple(math.radians(a) for a in rot)
        if piece.get('text'):
            text = str(piece['text'])[:12]
            ink = m['cream'] if color in ('ink', 'black', 'navy') else m['ink']
            if root.get('flat_clue') and not rot:
                font_size = min(size[1]*.77, size[0]*1.37/len(text))
                lbl = label(text, (p[0], p[1], p[2]+size[2]*.5+.002), font_size, ink, root)
                lbl.rotation_euler = (0,0,0)
            else:
                lbl = label(text, (p[0], p[1] - size[1] * .52 - .005, p[2]),
                            max(.022, min(.065, size[2] * .35)), ink, root)
            if vis_rule == 'changed' and press_frames:
                _animate_edit_scale(lbl, tuple(lbl.scale), press_frames, True)
        if vis_rule == 'changed' and press_frames:
            _animate_edit_scale(obj, tuple(obj.scale), press_frames, True)
        elif vis_rule == 'rest' and state == 'changed' and press_frames:
            obj.scale = tuple(obj.scale)
            obj.keyframe_insert(data_path='scale', frame=1)
            obj.scale = (.001, .001, .001)
            obj.keyframe_insert(data_path='scale', frame=max(3, round(press_frames * .50)))


def prop(kind, m, state, design, press_frames=None):
    root = pivot(kind, (0, 0, 0))
    lid = orb = glow = None
    custom = next((item for item in design.get('props', []) if item['slot'] == kind), None)
    if custom:
        pieces = custom['pieces']
        # A cylinder turned sideways is a horizontal stick. Using its unrotated height
        # placed it above the hand and turned flat decals into thick standing blocks.
        bounds = []
        for piece in pieces:
            rotation = piece.get('rotation') or ((90,0,0) if piece['shape']=='torus' else (0,0,0))
            matrix = Euler(tuple(math.radians(a) for a in rotation)).to_matrix()
            extent = Vector(tuple(sum(abs(row[j])*piece['size'][j] for j in range(3))*.5 for row in matrix))
            center = Vector(piece['position'])
            bounds.extend((center-extent,center+extent))
        mins = [min(point[axis] for point in bounds) for axis in range(3)]
        maxes = [max(point[axis] for point in bounds) for axis in range(3)]
        span = [high - low for low, high in zip(mins, maxes)]
        grip_origin = [(mins[0] + maxes[0]) * .5, (mins[1] + maxes[1]) * .5, mins[2]]
        centered = [piece | {'position': [coordinate - grip for coordinate, grip in
                                         zip(piece['position'], grip_origin)]} for piece in pieces]
        flat = span[2] < .25 * max(span[:2])
        root['flat_clue'] = flat
        scale = min(.76, (.39 if flat else .32) / max(span))
        shape_design(root, custom | {'pieces': centered}, m, scale, state, press_frames)  # hand-sized
        root['custom_grip'] = True
        if state == 'lit' and any(piece['color'] == 'glass' for piece in custom['pieces']):
            glow = point('Blue light from the story prop', (0, -.04, .18), (.14, .53, 1), 38, .26, root)
    elif kind == 'tin':
        box('Blue biscuit tin', (0, 0, .022), (.43, .32, .17), m['paint'], .045, root)
        box('Tin interior', (0, 0, .103), (.375, .27, .018), m['ink'], .019, root)
        box('Brass rib', (0, -.164, .007), (.35, .028, .033), m['brass'], .009, root)
        for x in (-.137, .137):
            box('Worn latch', (x, -.171, .057), (.055, .041, .066), m['brass'], .009, root)
        lid = pivot('Tin hinge', (0, .148, .111), root)
        box('Hinged lid', (0, -.148, .008), (.447, .327, .056), m['paint'], .025, lid)
        box('Golden lid seam', (0, -.308, -.003), (.375, .012, .014), m['gold'], .004, lid)
        orb = ellipsoid('Pocket sunrise', (0, -.015, .11), (.111, .107, .105), m['spark'], root)
        glow = point('Light carried in the tin', (0, -.18, .19), (1, .42, .09), 38, .19, root)
        for i in range(8):
            a = math.tau * i / 8
            box('Stamped lid rib', (.14 * math.cos(a), -.14 + .094 * math.sin(a), .038),
                (.028, .023, .013), m['brass'], .003, lid)
    elif kind == 'bag':
        box('Canvas travel bag', (0, 0, .16), (.48, .33, .38), m['wood'], .067, root)
        box('Bag flap', (0, -.176, .23), (.47, .071, .19), m['sand'], .041, root)
        rod('Travel handle', (-.10, 0, .36), (.10, 0, .36), .049, m['brass'], root)
    elif kind == 'letter':
        box('Folded ivory letter', (0, 0, .022), (.37, .27, .041), m['cream'], .012, root)
        box('Embossed crease', (0, 0, .047), (.32, .016, .008), m['sand'], .004, root)
        disk('Wax seal', (0, -.042, .048), .037, .017, m['red'], root, vertices=18)
    elif kind == 'compass':
        disk('Brass compass shell', (0, 0, .017), .147, .065, m['brass'], root)
        disk('Compass dial', (0, 0, .057), .113, .018, m['cream'], root)
        box('Compass needle', (0, 0, .074), (.025, .18, .019), m['red'], .006, root)
    elif kind == 'key':
        disk('Old key bow', (-.106, 0, .027), .066, .045, m['brass'], root, vertices=14)
        box('Key shaft', (.015, 0, .028), (.246, .039, .043), m['brass'], .010, root)
        box('Key tooth', (.11, -.039, .028), (.065, .081, .043), m['brass'], .008, root)
    elif kind == 'trail_tag':
        tag = box('Orange trail tag', (0, .025, .032), (.25, .31, .055), m['red'], .025, root)
        tag.rotation_euler.z = -.11
        disk('Trail tag rivet', (0, .112, .075), .039, .028, m['brass'], root, vertices=16)
        box('White trail mark', (0, -.011, .071), (.055, .137, .012), m['cream'], .004, root)
    elif kind == 'pocket_watch':
        disk('Pocket watch rim', (0, 0, .035), .143, .06, m['brass'], root)
        disk('Pocket watch face', (0, 0, .072), .117, .02, m['cream'], root)
        for angle in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
            disk('Watch index', (.092 * math.cos(angle), .092 * math.sin(angle), .087), .014, .012,
                 m['ink'], root, vertices=8)
        rod('Hour hand', (0, 0, .09), (.04, -.04, .09), .018, m['ink'], root)
        lid = pivot('Minute pivot', (0, 0, 0), root)
        rod('Minute hand', (0, 0, .092), (.026, .081, .092), .011, m['red'], lid)
        box('Winding crown', (0, .152, .042), (.068, .045, .064), m['brass'], .014, root)
    elif kind == 'seedling':
        disk('Terracotta starter pot', (0, 0, .102), .111, .191, m['brick'], root, vertices=16)
        disk('Clay rim', (0, 0, .193), .12, .041, m['red'], root, vertices=16)
        rod('Green stem', (.011, 0, .197), (-.012, 0, .367), .023, m['green'], root)
        for side in (-1, 1):
            leaf = ellipsoid('New leaf', (side * .063, 0, .312 + .033 * side), (.083, .033, .027), m['paint'], root)
            leaf.rotation_euler.y = side * -.42
    elif kind == 'data_cube':
        box('Data cube housing', (0, 0, .117), (.231, .231, .230), m['slate'], .039, root)
        indicator = m['spark'] if state == 'lit' else m['glass']
        box('Data status window', (0, -.117, .123), (.172, .021, .087), indicator, .013, root)
        box('Identification strip', (0, 0, .236), (.145, .057, .017), m['cream'], .005, root)
    elif kind == 'transit_pass':
        box('Porcelain transit pass', (0, 0, .025), (.32, .20, .042), m['cream'], .015, root)
        box('Red fare band', (0, .05, .050), (.284, .042, .012), m['red'], .006, root)
        for x in (-.086, -.032, .022, .087):
            box('Stamped fare mark', (x, -.038, .049), (.019, .048, .012), m['ink'], .004, root)
    elif kind == 'signal_lantern':
        lens = m['gold'] if state == 'lit' else m['glass']
        disk('Lantern foot', (0, 0, .032), .11, .064, m['brass'], root, vertices=16)
        disk('Lantern glass', (0, 0, .136), .087, .19, lens, root, vertices=16)
        disk('Lantern cap', (0, 0, .246), .116, .054, m['ink'], root, vertices=16)
        for x in (-.081, .081):
            rod('Lantern cage', (x, -.041, .03), (x, -.041, .25), .019, m['brass'], root)
        rod('Lantern handle', (-.071, 0, .29), (.071, 0, .29), .027, m['brass'], root)
    elif kind == 'photograph':
        box('Cream photograph', (0, 0, .021), (.28, .34, .034), m['cream'], .012, root)
        box('Photo background', (0, .029, .041), (.222, .220, .010), m['glass'], .003, root)
        for x, color in ((-.055, 'red'), (.048, 'ink')):
            ellipsoid('Figure in the photograph', (x, .024, .054), (.035, .074, .012), m[color], root)
    elif kind == 'rope_spool':
        for z in (.018, .116):
            disk('Rope spool end', (0, 0, z), .137, .032, m['wood'], root, vertices=20)
        for z in (.037, .053, .069, .085, .101):
            disk('Coiled rope', (0, 0, z), .107, .019, m['cream'], root, vertices=24)
    elif kind == 'watering_can':
        disk('Watering can body', (0, 0, .103), .114, .20, m['paint'], root, vertices=18)
        rod('Long watering spout', (.079, 0, .075), (.248, -.023, .216), .047, m['brass'], root)
        rod('Can handle', (-.117, 0, .122), (-.159, 0, .216), .028, m['wood'], root)
    elif kind == 'sample_vial':
        disk('Sample vial chamber', (0, 0, .113), .069, .221, m['glass'], root, vertices=18)
        disk('Vial stopper', (0, 0, .231), .075, .059, m['ink'], root, vertices=18)
        disk('Settled sample', (0, 0, .043), .063, .061, m['gold'] if state == 'lit' else m['green'], root, vertices=18)
    return root, lid, orb, glow


def stage_mark(side, loc, cast, shot_idx=0, action='look'):
    if loc == 'kitchen':
        return Vector((-.11 if side == 'left' else 1.02, -.48, 0))
    if loc == 'tower':
        return Vector((.95 if side == 'left' else 1.69, .01, 1.105))
    if cast != 'both':
        x = -.32 if side == 'left' else .32
        return Vector((x + .14 * math.sin(shot_idx * 1.1), -.16 + .08 * math.cos(shot_idx * .7), 0))
    layout = shot_idx % 4
    if action == 'give':
        return Vector((-.56 if side == 'left' else .58, -.12 if side == 'left' else .08, 0))
    if layout == 0:  # shoulder-to-shoulder confidants with clear breathing room
        return Vector((-.68 if side == 'left' else .70, -.16 if side == 'left' else -.10, 0))
    if layout == 1:  # dramatic depth stagger (foreground / midground separation)
        return Vector((-.54 if side == 'left' else .68, -.36 if side == 'left' else .54, 0))
    if layout == 2:  # tense wide gap / confrontation
        return Vector((-.82 if side == 'left' else .86, -.12 if side == 'left' else .24, 0))
    return Vector((-.58 if side == 'left' else .64, -.22 if side == 'left' else .28, 0))


def seat_mark(side, loc='', set_name=''):
    if 'bus' in set_name:
        return Vector((-.78 if side == 'left' else .78, .28, 0))
    return Vector((-.32 if side == 'left' else .82, .61, 0))


def use_bench(shot):
    return shot['blocking'].get('seated') or shot['action'] in ('sit', 'rise')


def ease_between(t, begin, end):
    fraction = max(0.0, min(1.0, (t - begin) / (end - begin)))
    return fraction * fraction * (3 - 2 * fraction)


def handoff_arm(side, camera):
    return 0 if side == 'right' or camera == 'insert' else 1


def reach_with_arm(rig, arm_index, target, amount):
    torso, arm, elbow, hand = rig[1], rig[7][arm_index], rig[8][arm_index], rig[9][arm_index]
    target = hand.matrix_world.translation.lerp(target, amount)
    direction = torso.matrix_world.inverted() @ target - arm.location
    upper, lower = .267, .257
    distance = min(upper + lower - .003, max(.05, direction.length))
    axis = direction.normalized()
    down = Vector((0, -.16, -1))
    bend = (down - axis * down.dot(axis)).normalized()
    along = (upper * upper - lower * lower + distance * distance) / (2 * distance)
    elbow_offset = axis * along + bend * math.sqrt(max(0, upper * upper - along * along))
    upper_rotation = elbow_offset.to_track_quat('-Z', 'Y')
    forearm = upper_rotation.inverted() @ (axis * distance - elbow_offset)
    arm.rotation_euler = upper_rotation.to_euler()
    elbow.rotation_euler = forearm.to_track_quat('-Z', 'Y').to_euler()


def contact_time(job):
    # Anchor the moment the hands meet to the verb in the aligned narration.
    for word, start, end in job.get('words', ()):
        if re.fullmatch(r'(?:hands?|handed|giv(?:e|es)|gave|passes|pass|passed|slides?)', word.lower().strip('.,!?')):
            return min(.82, max(.18, (start + end) * 15 / job['frames']))
    return .50


def animate_handoff(actors, shot, t, frame):
    actor = shot['actor']
    # Step into reach, meet at one point, then let the receiving hand withdraw with the prop.
    approach = ease_between(t, .04, .34) * (1 - ease_between(t, .68, .97))
    contact = ease_between(t, .10, .43) * (1 - ease_between(t, .57, .91))
    for side, rig in actors.items():
        rig[0].location += Vector((.09, .02, 0) if side == 'left' else (-.09, -.035, 0)) * approach
        key(rig[0], frame, 'location')
    bpy.context.view_layer.update()
    indices = {side: handoff_arm(side, shot['camera']) for side in actors}
    shoulders = [rig[7][indices[side]].matrix_world.translation for side, rig in actors.items()]
    # hands meet in front of both chests at arm's length, never inside the other body
    midpoint = (shoulders[0] + shoulders[1]) * .5 + Vector((0, -.26, -.13))
    for side, rig in actors.items():
        offset = Vector((-.035 if side == 'left' else .035, .03 if side == actor else 0, 0))
        index = indices[side]
        if contact:
            reach_with_arm(rig, index, midpoint + offset, contact)
        key(rig[7][index], frame, 'rotation_euler')
        key(rig[8][index], frame, 'rotation_euler')


def scene_bench(m):
    box('Wood bench seat', (.23, .67, .36), (2.05, .55, .12), m['wood'], .031)
    for x in (-.65, 1.11):
        box('Bench iron foot', (x, .69, .16), (.10, .48, .34), m['slate'], .021)
        rod('Bench back support', (x, .89, .14), (x, .92, .80), .067, m['ink'])
    for z in (.57, .76):
        box('Bench back slat', (.23, .96, z), (2.04, .075, .115), m['wood'], .018)


def act(actor, side, shot, job, t, frame, passenger=False):
    root, torso, head, eyes, pupils, brows, mouth, arms, elbows, hands, legs, feet, knees = actor
    b = shot['blocking']
    move = shot['action'] if shot['actor'] == side or shot.get('_together') else 'idle'
    gesture = b.get('gesture') if shot['actor'] == side else None
    score_change = any(c['side'] == side and c['word'] for c in b.get('marks', ()))
    if score_change and b['object'] != 'none' and shot['actor'] == side and gesture == 'glance_up':
        gesture = 'present'  # lifting the eyes must not drop the evidence out of frame
    locomotion = move in ('walk', 'run', 'board', 'climb')
    shot_idx = job.get('index', 0)
    base = stage_mark(side, b['location'], b['cast'], shot_idx, shot['action'])
    if '_equipment' in shot and side == shot['actor']:
        base = shot['_equipment'].copy()
    if b['location'] == 'kitchen' and shot['camera'] == 'insert':
        base = Vector((.19 if side == 'left' else 1.05, .33, 0))
    if passenger:
        base = Vector((1.09, -.12, .53))
    seated = float(b.get('seated') in (side, 'both'))
    set_name = shot.get('_set_name', '')
    in_bus = 'bus' in set_name and shot.get('_set_kind') == 'interior'
    if in_bus and not locomotion:
        seated = 1.0
    transition = max(0, min(1, (t - .13) / .58))
    transition = transition * transition * (3 - 2 * transition)
    if move in ('sit', 'rise') or seated:
        seated = transition if move == 'sit' else 1 - transition if move == 'rise' else 1.0
        base = seat_mark(side, b['location'], set_name) - Vector((0, .37 * (1 - seated), 0))
        base.z = seated * (.425 - .56 * root.scale.z) + (.012 * math.sin(t * math.tau * 2.3) if in_bus else 0)
    kneel = transition if move == 'kneel' else 0
    base.z -= .25 * kneel
    planted = None
    phase = (shot_idx * 1.7 + (1.1 if side == 'right' else 0.0)) % math.tau
    sway = math.sin(t * math.pi + phase)
    # Match strides to distance rather than cycling the legs six times over a short step.
    step = t * (3.0 if move == 'run' else 3.5) * math.tau
    walk_facing = .82
    if locomotion:
        if b['location'] == 'tower':
            x = -2.64 + 3.72 * t
            base = Vector((x, .03, .082 + .113 * min(9, int(t * 10))))
            walk_facing = .98
        else:
            path_kind = (shot_idx + job['seed']) % 4
            if b['cast'] == 'both':
                # Each performer owns a lane. Never walk straight through a partner.
                dx, dy = (.14 if side=='left' else -.14), -1.28
                x0, y0 = -.5*dx, .46
                step = t * math.tau * 1.75
            else:
                x0, y0, dx, dy = ((-1.35,.32,2.70,-.50), (1.35,.28,-2.70,-.50),
                                  (-.24,.76,.44,-1.55), (-.95,.56,2.10,-1.20))[path_kind]
            base.x += x0 + dx*t
            base.y += y0 + dy*t
            walk_facing = math.atan2(dx, -dy)
            if move == 'board':
                base.y -= .72 * (1 - t)
            if move in ('walk','run') and not passenger and not seated:
                height, step, planted = walk_pose(math.hypot(dx,dy)/root.scale.z, t,
                                                  move=='run', int(side=='right'))
                base.z += height * root.scale.z
    elif not seated and not passenger:
        # Motivated step-in / lean shift instead of floating in one spot
        step_dir = 1.0 if side == 'left' else -1.0
        if '_equipment' in shot:
            pass
        elif move in ('shout', 'point', 'reach', 'draw'):
            stride = ease_between(t, .08, .42)
            base.x += step_dir * .20 * stride
            base.y -= .16 * stride
        else:
            base.x += .012 * math.sin(t * math.pi + phase)
    root.location = base
    exchanging = shot['action'] == 'give'
    other_present = b['cast'] == 'both'
    facing_partner = other_present and (exchanging or shot['speaker'] in ('left', 'right') or shot['camera'] in ('two', 'shoulder'))
    # Alone, a character stands three-quarters on and shifts naturally, never dead straight-on.
    away = {'left': .44, 'right': -.44}.get(shot['camera'], (.42 if shot_idx % 2 == 0 else -.34) if side == 'left' else (-.42 if shot_idx % 2 == 0 else .34))
    listener_turn = (.30 if side == 'left' else -.30) if (other_present and shot['actor'] != side) else 0
    root.rotation_euler.z = (
        (.92 if side == 'left' else -.92) if exchanging else
        (walk_facing if locomotion else
         (.05 if seated else (.30 if side == 'left' else -.30) if facing_partner else listener_turn or away))
    )
    if '_equipment' in shot and side == shot['actor']:
        root.rotation_euler.z = 0
    bob = 0 if planted else .045 * abs(math.sin(step)) if locomotion else .014 * math.sin(t * math.tau + phase)
    torso.location.z = .55 + bob
    beat = math.sin(math.pi * t) ** 1.35
    accent = beat * (.82 + .18 * math.cos(t * math.tau * 1.5))
    listener_lean = .06 * beat if (other_present and shot['actor'] != side and shot['expression'] in ('worried', 'surprised', 'sad', 'scared')) else 0
    # Hip/shoulder contrapposto: upper body counter-twists softly & head anticipates turns by shifting gaze lead
    torso.rotation_euler.x = -.14 if move == 'run' else (-.04 * beat if locomotion else -.015 + listener_lean + .042 * math.sin(t * math.tau + phase))
    torso.rotation_euler.y = (.045 * sway) if not locomotion else -.04 * math.sin(step)
    torso.rotation_euler.z = -.09 * math.sin(step) if locomotion else (.11 if other_present else .07) * math.sin(t * math.tau * .5 + phase)
    head.rotation_euler.x = (.25 if move in ('open', 'close', 'ponder', 'reach', 'draw') else .11 * math.sin(t * math.pi * 1.5) ** 2 if (other_present and shot['actor'] != side) else .035) * beat
    head.rotation_euler.y = (.075 * math.sin(t * math.pi * 1.3 + phase)) if not locomotion else 0.0
    gaze = (.26 if side == 'left' else -.26) if (facing_partner or listener_turn) else (-.30 if move == 'look' else .16 * sway)
    head.rotation_euler.z = gaze * (.30 + .70 * ease_between(t, .03, .38)) - torso.rotation_euler.z * .35
    listener_expr = 'sad' if shot['expression'] in ('sad', 'worried') else 'surprised' if shot['expression'] in ('surprised', 'scared') else 'angry' if shot['expression'] in ('angry',) else 'happy' if shot['expression'] == 'happy' else 'neutral'
    expr = shot['expression'] if shot['actor'] == side else (listener_expr if other_present else 'neutral')
    quoted = shot['speaker'] == 'narrator' and shot['actor'] == side and re.search(r'["“].+["”]', shot['text'])
    energy = job['energy'][frame - 1] if shot['speaker'] == side or quoted else 0
    jaw_open = (.014 if expr in ('surprised', 'scared') else .008 if expr == 'happy' else 0) + .038 * energy
    mouth.scale.z = .011 + jaw_open
    mouth.scale.x = {'happy': .068, 'smirk': .058, 'surprised': .038, 'scared': .042, 'angry': .052, 'determined': .050}.get(expr, .054)
    mouth.location.z = .108 - .006 * energy + (.004 if expr == 'happy' else -.005 if expr in ('sad', 'worried', 'angry') else 0)
    lids_top = head.get('lids_top') or ()
    lids_bot = head.get('lids_bot') or ()
    brow_outers = head.get('brow_outers') or ()
    mouth_corners = head.get('mouth_corners') or ()
    teeth = head.get('teeth')
    for ci, mc in enumerate(mouth_corners):
        cs = 2 * ci - 1
        corner_dz = {'happy': .014, 'smirk': (.015 if ci == 1 else -.002), 'sad': -.013, 'worried': -.010,
                     'angry': -.012, 'determined': -.006, 'scared': -.009, 'surprised': -.005}.get(expr, 0)
        mc.location = (cs * (.058 if expr == 'happy' else .052), -.244, .108 + corner_dz - .005 * energy)
        mc.rotation_euler.y = cs * (0.28 if expr in ('happy',) else 0.30 * ci if expr == 'smirk' else -0.25 if expr in ('sad', 'worried', 'angry') else 0)
        key(mc, frame, 'location', 'rotation_euler')
    if teeth is not None:
        show_teeth = (expr in ('happy', 'angry', 'surprised', 'scared') and energy > .15) or (expr == 'happy' and beat > .35)
        teeth.scale = (1.0, 1.0, .65 + .45 * min(1.0, energy)) if show_teeth else (.001, .001, .001)
        teeth.location.z = .112 - .003 * energy
        key(teeth, frame, 'scale', 'location')
    show_tears = (expr in ('worried', 'sad') and (move in ('recoil', 'shake', 'ponder', 'nod') or b.get('light') == 'memory'))
    show_sweat = (expr in ('surprised', 'scared') and move in ('shout', 'recoil', 'ponder'))
    for tr in head.get('tears') or ():
        tr.scale = (.9 + .15 * math.sin(t * math.tau * 2),) * 3 if show_tears else (.001, .001, .001)
        key(tr, frame, 'scale')
    if head.get('sweat'):
        sw = head['sweat']
        pulse = 1.0 + .15 * math.sin(t * math.tau * 2)
        sw.scale = (.022 * pulse, .014 * pulse, .036 * pulse) if show_sweat else (.001, .001, .001)
        key(sw, frame, 'scale')
    blink = .15 if frame % (86 if side == 'left' else 97) in (32, 33) else 1
    carrying = b['object'] != 'none' and (shot['actor'] == side and (shot['camera'] == 'insert' or gesture in ('clutch', 'present', 'inspect')) or
        move in ('carry', 'run', 'walk', 'climb', 'board', 'close', 'open', 'reach', 'set_down',
                 'pick_up', 'wind', 'press', 'draw') or exchanging)
    g_arm = 0 if (shot_idx % 4 == 2 and not carrying and shot['camera'] != 'insert') else 1
    for i, (eye, pupil, brow, arm, elbow, hand, leg, foot, knee) in enumerate(
            zip(eyes, pupils, brows, arms, elbows, hands, legs, feet, knees)):
        s = 2 * i - 1
        inner_tilt = {'worried': -.44, 'sad': -.50, 'angry': .42, 'determined': .28, 'surprised': .16,
                      'scared': -.22, 'happy': .16, 'smirk': (.26 if i == 1 else -.08), 'neutral': -.06}[expr]
        outer_tilt = {'worried': -.18, 'sad': -.26, 'angry': .24, 'determined': .18, 'surprised': .22,
                      'scared': .12, 'happy': .22, 'smirk': (.28 if i == 1 else -.04), 'neutral': -.04}[expr]
        brow_z = .325 + {'surprised': .034, 'scared': .032, 'happy': .014, 'sad': .010, 'worried': .008,
                         'angry': -.024, 'determined': -.016, 'smirk': (.018 if i == 1 else -.006)}.get(expr, 0) + .010 * beat
        brow.rotation_euler.y = s * inner_tilt
        brow.location.z = brow_z
        if i < len(brow_outers):
            brow_outers[i].rotation_euler.y = s * outer_tilt
            brow_outers[i].location.z = brow_z - (.008 if expr in ('sad', 'worried') else -.006 if expr in ('angry', 'surprised') else 0)
            key(brow_outers[i], frame, 'rotation_euler', 'location')
        lid_drop = {'angry': .48, 'determined': .40, 'smirk': .30, 'sad': .28, 'worried': .18,
                    'surprised': -.22, 'scared': -.28, 'happy': .08}.get(expr, 0.0)
        cheek_lift = {'happy': .42, 'smirk': .25, 'angry': .28, 'determined': .20, 'scared': -.12, 'surprised': -.15}.get(expr, 0.0)
        if i < len(lids_top):
            lids_top[i].location.z = .294 - .030 * lid_drop if blink > .5 else .254
            lids_top[i].rotation_euler.y = s * (-.22 if expr in ('sad', 'worried') else .18 if expr in ('angry', 'determined') else 0)
            lids_top[i].scale.z = 1.6 if blink < .5 else max(.55, 1.0 + .45 * lid_drop)
            key(lids_top[i], frame, 'location', 'rotation_euler', 'scale')
        if i < len(lids_bot):
            lids_bot[i].location.z = .210 + .018 * cheek_lift
            key(lids_bot[i], frame, 'location')
        eye_wide = 1.15 if expr in ('surprised', 'scared') else .86 if expr in ('angry', 'determined') else 1.0
        eye.scale.z = .054 * blink * eye_wide
        pupil.scale.z = .030 * blink * (1.12 if expr in ('surprised', 'scared') else .92 if expr == 'angry' else 1.0)
        pupil.location.x = s * .118 + (.015 * beat if move == 'look' else -.007)
        arm.rotation_euler.y = -.11 * s
        arm.rotation_euler.x = -.07 + (.38 * s * math.sin(step) if locomotion else .13 * s * math.sin(t * math.pi + phase))
        elbow.rotation_euler.x = -.18 - (.24 * max(0, s * math.sin(step - .55)) if locomotion else .12 * beat)
        # Expressive wrist articulation (never stiff mannequin hands)
        hand.rotation_euler = (
            (.35 * math.sin(t * math.tau * 2.5 + i) if energy > .12 else .10 * sway),
            s * (.22 if expr in ('happy', 'surprised') else -.18 if expr == 'angry' else .05),
            (.24 * math.sin(t * math.tau * 3) if move in ('draw', 'wave') else 0.0),
        )
        hand_index = handoff_arm(side, shot['camera']) if exchanging else int(shot['camera'] != 'insert')
        if carrying and i == hand_index:
            arm.rotation_euler.x = -.83 - .29 * beat
            arm.rotation_euler.y = -.62 if shot['camera'] == 'insert' else .25
            elbow.rotation_euler.x = -.57 if shot['camera'] == 'insert' else -.82
        if move in ('press', 'draw') and carrying and i == (1 if shot['camera'] == 'insert' else 0):
            sketch_x = .18 * math.sin(t * math.tau * 3.5) if move == 'draw' else 0.0
            sketch_y = .14 * math.cos(t * math.tau * 3.5) if move == 'draw' else 0.0
            arm.rotation_euler.x = -.52 - .36 * accent + sketch_y
            arm.rotation_euler.y = -.43 * s + sketch_x
            elbow.rotation_euler.x = -.49 - .22 * accent
            hand.rotation_euler = (-.38 + sketch_y * 1.4, s * sketch_x * 1.4, sketch_x * 1.2)
        elif move == 'draw' and not carrying and i == g_arm:
            sketch = ease_between(t, .12, .88)
            arm.rotation_euler.x = -.78 * sketch + .14 * math.sin(t * math.tau * 4)
            elbow.rotation_euler.x = -.72 * sketch + .18 * math.cos(t * math.tau * 4)
            hand.rotation_euler = (.30 * math.sin(t * math.tau * 4), s * .25 * math.cos(t * math.tau * 4), 0)
        if move == 'reach' and not carrying and i == g_arm:
            anticipate = -ease_between(t, .0, .10) * .15 + ease_between(t, .10, .34) * 1.08 - ease_between(t, .34, .65) * .08
            pose_curve = anticipate * (1 - ease_between(t, .78, 1.0))
            arm.rotation_euler.x = -.20 - .78 * pose_curve
            elbow.rotation_euler.x = -.18 - .36 * pose_curve
        if move == 'wave' and i == g_arm:
            arm.rotation_euler.y = -1.55 * s - .12 * beat
            arm.rotation_euler.x = -.39
            elbow.rotation_euler.y = s * (.74 + .29 * math.sin(t * math.tau * 3))
        ramp = (-ease_between(t, .0, .09) * .10 + ease_between(t, .09, .30) * 1.06 - ease_between(t, .30, .55) * .06) * (
            1 - ease_between(t, .82, 1.0))
        if move == 'point' and i == g_arm:
            arm.rotation_euler.x = -1.44 * ramp
            arm.rotation_euler.y = -.14 * s
            elbow.rotation_euler.x = -.06
        elif move == 'point' and i != g_arm:
            arm.rotation_euler.x = -.18 * ramp
        if move == 'ponder' and i == g_arm and not carrying:
            arm.rotation_euler.x = -.95 * ramp
            arm.rotation_euler.y = .32 * s * ramp
            elbow.rotation_euler.x = (-1.85 - .12 * math.sin(t * math.tau * 2)) * ramp
        elif move == 'ponder' and i != g_arm and not carrying:
            arm.rotation_euler.x = -.22 * ramp
        if move == 'celebrate':
            arm.rotation_euler.y = -s * (.10 + 2.45 * ramp)
            elbow.rotation_euler.y = s * .25 * math.sin(t * math.tau * 4) * ramp
        if move == 'shout':
            arm.rotation_euler.x = -.30 * ramp
            arm.rotation_euler.y = -s * .62 * ramp
            elbow.rotation_euler.x = -.95 * ramp
        if move == 'recoil':
            arm.rotation_euler.x = -1.32 * ramp
            arm.rotation_euler.y = s * .18 * ramp
            elbow.rotation_euler.x = -1.38 * ramp
        if gesture == 'sketch' and i == g_arm:
            arm.rotation_euler.x = -.84 - .20 * math.sin(t * math.tau * 3)
            arm.rotation_euler.y = .22 * math.sin(t * math.tau * 2)
            elbow.rotation_euler.x = -.38 - .18 * math.cos(t * math.tau * 3)
        if gesture == 'high_wave' and i==hand_index:
            arm.rotation_euler.x = -.36 - 2.46 * ramp
            arm.rotation_euler.y = s*(-.26 + .69*ramp) + .25*math.sin(t*math.tau*2)
            elbow.rotation_euler.x = -.37
        if gesture in ('listen', 'resolve', 'step_back') and not carrying:
            emphasis = ease_between(t,.08,.35)*(1-ease_between(t,.66,.97))
            if gesture == 'listen' and i == g_arm:
                arm.rotation_euler.x = -.48 * emphasis
                arm.rotation_euler.y = -.19 * s * emphasis
                elbow.rotation_euler.x = -.19 - 2.24 * emphasis
                hand.rotation_euler.x = -.51 * emphasis
            elif gesture == 'resolve' and i == g_arm:
                arm.rotation_euler.x = -.47 * emphasis
                arm.rotation_euler.y = .64 * s * emphasis
                elbow.rotation_euler.x = -.18 - 1.69 * emphasis
            elif gesture == 'step_back':
                arm.rotation_euler.x = -.51 * emphasis
                arm.rotation_euler.y = -.56 * s * emphasis
                elbow.rotation_euler.x = -.18 - 1.06 * emphasis
        elif gesture in ('tap','spin','offer','work','compare','scan'):
            if i == hand_index or gesture in ('work','compare'):
                phase_t = t * math.tau * (3 if gesture == 'tap' else 1.5)
                arm.rotation_euler.x = -.45 - .4 * ramp
                elbow.rotation_euler.x = -.8 - .25 * ramp
                arm.rotation_euler.y = s * .34
                if gesture == 'tap':
                    elbow.rotation_euler.x = -.34 + .44 * math.sin(phase_t)
                    hand.rotation_euler.x = .35 * math.sin(phase_t + .44)
                elif gesture in ('offer', 'scan'):
                    arm.rotation_euler.x = -.39 - .86 * ramp
                    elbow.rotation_euler.x = -.88 + .69 * ramp
                elif gesture == 'work':
                    arm.rotation_euler.y = s * (.64 + .13 * math.sin(phase_t*2))
                    elbow.rotation_euler.x += .23 * math.cos(phase_t*2+i)
                elif gesture == 'spin':
                    arm.rotation_euler.x -= .38 * math.sin(math.pi*t)
                    hand.rotation_euler.z = .6 * math.sin(phase_t)
                elif gesture == 'compare':
                    arm.rotation_euler.y = s * .564
                    elbow.rotation_euler.x -= .22 * math.sin(math.pi*t)
        elif gesture in ('present', 'inspect', 'clutch') and i == hand_index:
            arm.rotation_euler.x = -.16 - (.98 if gesture == 'present' else .53) * (.6 + .4 * ramp)
            arm.rotation_euler.y = s * (.58 if gesture == 'clutch' else .25)
            elbow.rotation_euler.x = -.7 - (.85 if gesture == 'clutch' else .50) * ramp
        elif gesture in ('explain', 'shrug') and not carrying:
            emphasis = ramp * (.8 + .2 * math.sin(math.tau * 2 * t + i))
            arm.rotation_euler.y = -s * (.14 + (.74 if gesture == 'shrug' else .28) * emphasis)
            arm.rotation_euler.x = -.45 * emphasis
            elbow.rotation_euler.x = -.23 - (1.35 if gesture == 'shrug' or i == g_arm else .45) * emphasis
        elif gesture == 'laugh':
            arm.rotation_euler.x = -.42 * ramp
            elbow.rotation_euler.x = -1.15 * ramp
            arm.rotation_euler.y = .54 * s * ramp
        if move == 'cast':  # wind up, then thrust both hands at the target as the blast leaves
            thrust = ease_between(t, .22, .36) * (1 - ease_between(t, .82, 1))
            back = ease_between(t, .04, .22) * (1 - ease_between(t, .22, .36))
            arm.rotation_euler.x = .55 * back - 1.48 * thrust
            arm.rotation_euler.y = -s * (.10 + .08 * thrust)
            elbow.rotation_euler.x = -.95 * back - .05 * thrust
        if move == 'power':  # arms open and down, palms out, as the power rises
            arm.rotation_euler.y = -s * (.12 + .82 * ramp)
            arm.rotation_euler.x = -.32 * ramp
            elbow.rotation_euler.x = -.38 * ramp
        if planted:
            if not carrying or i != hand_index:
                arm.rotation_euler.x = -.07 - .35*s*math.cos(step)
            leg.rotation_euler.x, knee.rotation_euler.x, foot.rotation_euler.x = planted[i]
        elif locomotion:
            leg.rotation_euler.x = s * math.sin(step) * (.54 if move == 'run' else .36)
            knee.rotation_euler.x = max(0, -.38 * s * math.sin(step))
        elif seated or kneel:
            leg.rotation_euler.x = -1.40 * seated - (.91 if i == 0 else .33) * kneel
            knee.rotation_euler.x = 1.46 * seated + (.78 if i == 0 else .91) * kneel
        elif move in ('set_down', 'pick_up'):  # gentle knee bend when picking up or placing a prop
            crouch = .36 * beat
            leg.rotation_euler.x = -.32 * crouch
            knee.rotation_euler.x = .64 * crouch
        else:  # relaxed staggered stance with subtle weight shift instead of concrete legs
            leg.rotation_euler.x = (.06 if i == 0 else -.05) + .025 * sway
            knee.rotation_euler.x = (.08 if i == 0 else .04) + .035 * sway
        if not planted:
            foot.rotation_euler.x = -.75 * (leg.rotation_euler.x + knee.rotation_euler.x)
        for obj, chan in ((eye, 'scale'), (pupil, 'location'), (pupil, 'scale'), (brow, 'rotation_euler'),
                          (brow, 'location'), (arm, 'rotation_euler'), (elbow, 'rotation_euler'),
                          (hand, 'rotation_euler'), (leg, 'rotation_euler'), (knee, 'rotation_euler'),
                          (foot, 'rotation_euler')):
            key(obj, frame, chan)
    if move in ('set_down', 'pick_up'):
        torso.rotation_euler.x = .15 + .43 * beat
    ramp = min(1, t / .20) * min(1, (1 - t) / .14)
    ramp = ramp * ramp * (3 - 2 * ramp)
    if move == 'nod' and not gesture:
        head.rotation_euler.x = .24 * abs(math.sin(t * math.tau * 2.2)) * ramp
    elif move == 'shake':
        head.rotation_euler.z = .42 * math.sin(t * math.tau * 2.6) * ramp
    elif move == 'shout':
        torso.rotation_euler.x = .13 * ramp
        head.rotation_euler.x = -.12 * ramp
        mouth.scale.z = .012 + (.05 + .02 * abs(math.sin(t * math.tau * 5))) * ramp
    elif move == 'recoil':
        torso.rotation_euler.x = -.20 * ramp
        root.location.y += .32 * ramp
        head.rotation_euler.x = -.10 * ramp
        mouth.scale.z = .012 + .03 * ramp
    elif move == 'celebrate':
        root.location.z += .14 * abs(math.sin(t * math.tau * 2.5)) * ramp
    elif move == 'cast':
        torso.rotation_euler.x = .16 * ease_between(t, .22, .36) * (1 - ease_between(t, .82, 1))
        mouth.scale.z = .012 + .04 * ease_between(t, .2, .34) * (1 - ease_between(t, .5, .7))
    elif move == 'power':
        root.location.z += (.12 + .03 * math.sin(t * math.tau * 3)) * ramp
        head.rotation_euler.x = -.16 * ramp
        torso.rotation_euler.x = -.08 * ramp
    elif move == 'point':
        torso.rotation_euler.x = .08 * ramp
        head.rotation_euler.z = (-.18 if g_arm == 1 else .18) * ramp
    elif move == 'ponder':
        head.rotation_euler.y = (.11 if g_arm == 1 else -.11) * ramp
    elif move == 'reach' and not carrying:
        torso.rotation_euler.x = .14 * accent
    if b.get('gesture') == 'bow':
        # Down and back up, shallow enough that the face and the label stay readable for most of the shot.
        dip = ease_between(t, .12, .42) - ease_between(t, .58, .86)
        torso.rotation_euler.x += .50 * dip
        head.rotation_euler.x += .16 * dip
    if gesture == 'sing':
        head.rotation_euler.x -= .26*ramp
        head.rotation_euler.y += .145*math.sin(t*math.tau*1.6)
        mouth.scale.z = .03+.03*abs(math.sin(t*math.tau*3.25))
        torso.rotation_euler.z += .19*math.sin(t*math.tau)
    if gesture == 'aside':
        root.location.x += (-.48 if side=='left' else .48)*ease_between(t,.1,.68)
        for i,leg in enumerate(legs):
            leg.rotation_euler.y += (-1 if side=='left' else 1)*.24*math.sin(math.pi*ease_between(t,.03+.22*i,.56+.22*i))
            key(leg,frame,'rotation_euler')
    if gesture == 'follow_gaze':
        head.rotation_euler.z += (.40 if side == 'left' else -.40) * math.sin(math.tau*t)
        head.rotation_euler.x += .24 * ramp
        torso.rotation_euler.z += .18 * math.sin(math.tau*t - .45)
    elif gesture == 'listen':
        head.rotation_euler.y -= .23 * ramp
        torso.rotation_euler.x += .13 * ease_between(t,.05,.47)
    elif gesture == 'resolve':
        head.rotation_euler.x += .17 * math.sin(math.tau*t)
        torso.rotation_euler.x -= .11 * ramp
    elif gesture == 'step_back':
        head.rotation_euler.x -= .15 * ramp
        torso.rotation_euler.x -= .16 * ramp
    if score_change or gesture == 'glance_up':
        head.rotation_euler.x -= .17 * ramp
    elif gesture in ('inspect', 'clutch', 'work', 'spin', 'tap', 'compare', 'scan'):
        head.rotation_euler.x = .30 * ramp
        head.rotation_euler.z = (-.22 if shot['camera'] == 'insert' else .22) * ramp
    elif gesture == 'laugh':
        chuckle = math.sin(t * math.tau * 3.5)
        head.rotation_euler.x = (-.24 + .1 * chuckle) * ramp
        torso.rotation_euler.x = .13 * chuckle * ramp
        mouth.scale.z += .027 * ramp
    elif other_present and shot['actor'] != side and not exchanging:
        # Delayed acknowledgement, not mirrored simultaneous gestures.
        head.rotation_euler.x += .13 * math.sin(math.pi * ease_between(t, .42, .80))
    key(root, frame, 'location', 'rotation_euler')
    key(torso, frame, 'rotation_euler', 'location')
    key(head, frame, 'rotation_euler')
    key(mouth, frame, 'scale', 'location')


def stage_object(parts, actors, shot, t, frame):
    root, lid, orb, glow = parts
    b = shot['blocking']
    loc, state, move = b['location'], b['state'], shot['action']
    actor = actors.get(shot['actor'])
    grip = Vector((0, -.028, .034)) if root.get('custom_grip') else Vector((0, -.045, .065))
    if actor and move == 'give' and len(actors) == 2:
        bpy.context.view_layer.update()
        other = 'right' if shot['actor'] == 'left' else 'left'
        start, end = (
            actors[side][9][handoff_arm(side, shot['camera'])].matrix_world.translation
            for side in (shot['actor'], other)
        )
        blend = ease_between(t, .45, .55)
        root.location = start.lerp(end, blend) + grip
    elif actor and move in ('set_down', 'pick_up'):
        bpy.context.view_layer.update()
        start = actor[9][0 if shot['camera'] == 'insert' else 1].matrix_world.translation
        ground = actor[0].location + Vector((.06, -.54, .10 if loc == 'tower' else .035))
        surface = Vector((-.35, .14, 1.008)) if loc == 'kitchen' and shot['camera'] == 'insert' else ground
        blend = min(1, t * 1.65)
        root.location = (start + grip).lerp(surface, 1 - blend if move == 'pick_up' else blend)
    elif actor and move in ('run', 'walk', 'climb', 'board', 'carry') and shot['camera'] != 'insert':
        bpy.context.view_layer.update()
        hand = actor[9][1]
        root.location = hand.matrix_world.translation + (grip if root.get('custom_grip') else Vector((.02, -.14, .047)))
    elif actor and root.get('flat_clue') and b.get('gesture') in ('inspect', 'present', 'glance_up'):
        bpy.context.view_layer.update()
        hand = actor[9][0 if shot['camera'] == 'insert' else 1]
        root.location = hand.matrix_world.translation + Vector((0, -.105, .075))
    elif loc == 'kitchen':
        root.location = (-.35, .14, 1.059)
    elif loc == 'tower':
        root.location = (.44, -.51, 1.50)
    elif actor:
        bpy.context.view_layer.update()
        hand = actor[9][0 if shot['camera'] == 'insert' else 1]
        root.location = hand.matrix_world.translation + (grip if root.get('custom_grip') else Vector((.015, -.070, .060)))
    else:
        root.location = (-.28, -.57, .036)
    root.rotation_euler = (0, .045 * math.sin(t * math.tau), -.10)
    if b['object'] == 'pocket_watch':
        root.rotation_euler.x = .66 if shot['camera'] == 'insert' else .14
    if root.get('flat_clue') and actor and move not in ('set_down', 'pick_up'):
        root.rotation_euler.x = (.92 if shot['camera'] == 'insert' else .77 if move == 'give' else
                                 1.12 if b.get('gesture') in ('inspect', 'present', 'glance_up') else .32)
    if b.get('gesture') == 'pin' and len(actors)==2:
        target = actors['right'][1].matrix_world @ Vector((-.13,-.238,.39))
        root.location = root.location.lerp(target,ease_between(t,.2,.65))
        root.rotation_euler.x = 1.48
    elif b.get('gesture') == 'deposit' and actor:
        target = actor[0].matrix_world @ Vector((.27,-.56,.926))
        root.location = root.location.lerp(target,ease_between(t,.11,.61))
        root.rotation_euler.x = 0
        root.scale = (1-ease_between(t,.50,.64),)*3
        key(root,frame,'scale')
    elif b.get('gesture') == 'spin':
        root.rotation_euler.z += math.tau * 2 * ease_between(t,.12,.9)
    elif b.get('gesture') == 'compare':
        root.rotation_euler.x = 1.18 if root.get('flat_clue') else .25
        root.rotation_euler.z = .32 * math.sin(math.tau*t)
        root.location.y -= .089
    elif b.get('gesture') == 'scan' and actor:
        target = actor[0].matrix_world @ Vector((.27,-.56,.87))
        root.location = root.location.lerp(target,ease_between(t,.1,.44)*(1-ease_between(t,.58,.84)))
        root.rotation_euler.x = .08
    key(root, frame, 'location', 'rotation_euler')
    if b['object'] == 'pocket_watch':
        motion = 0 if state == 'stopped' else 1 if state == 'reverse' else -1
        lid.rotation_euler.z = motion * t * 1.6
        key(lid, frame, 'rotation_euler')
        return
    if lid is None:
        if glow is not None:
            pulse = max(0.0, 1 - abs(t - .35) / .11, 1 - abs(t - .66) / .11) if move == 'press' else .65
            glow.data.energy = 6 + 64 * pulse
            key(glow.data, frame, 'energy')
            lens = bpy.data.materials['signal_blue'].node_tree.nodes.get('Principled BSDF')
            lens.inputs['Emission Strength'].default_value = .20 + 3.6 * pulse
            lens.inputs['Emission Strength'].keyframe_insert(data_path='default_value', frame=frame)
        return
    ease = min(1, max(0, (t - .15) / .38))
    ease = ease * ease * (3 - 2 * ease)
    opened = (1 - ease if move == 'close' else ease if move == 'open' else float(state in ('lit', 'open', 'empty')))
    strength = opened if state == 'lit' else 0
    lid.rotation_euler.x = -1.80 * opened
    orb.location.z = .068 + .56 * strength + .018 * math.sin(t * math.tau)
    orb.scale = (.089 * strength + .001,) * 3
    glow.data.energy = 11 + strength * 137 if state == 'lit' else 0
    key(lid, frame, 'rotation_euler')
    key(orb, frame, 'location', 'scale')
    key(glow.data, frame, 'energy')


def second_angle(shot, actors, shot_idx=0):
    """The angle a line cuts to halfway through, rotating reaction, OTS, low hero, and reveal angles like an edited film."""
    kind, b = shot['camera'], shot['blocking']
    actor = shot['actor'] if shot['actor'] in actors else next(iter(actors), None)
    if not actor or shot['action'] in ('sit', 'rise', 'board') or b.get('gesture') in ('readout','swing_door','scan','play_drums','count_doors','piano','chess','pull_chair','deposit','window'):
        return None  # body seat/board moves keep one continuous angle
    other = 'right' if actor == 'left' else 'left'
    both = b['cast'] == 'both' and other in actors
    if shot['action'] in ('give', 'draw', 'press', 'pick_up', 'set_down') or any(
            cue['word'] for cue in b.get('marks', ())):
        return None  # keep the change visible across contact
    if b.get('gesture') in ('inspect', 'present') and b['object'] != 'none' and kind != 'insert':
        return dict(shot, camera='insert')
    if kind == 'follow':
        return dict(shot, camera=actor, actor=actor)
    if kind in ('wide', 'overhead', 'low', 'two'):
        if both and shot['action'] in MOVING:
            return dict(shot, camera='two')
        if both:
            return dict(shot, camera=('two', other, actor)[shot_idx % 3], actor=other if shot_idx % 3 == 1 else actor)
        return dict(shot, camera=actor, actor=actor)
    if kind in ('left', 'right'):
        return dict(shot, camera=('shoulder' if shot_idx % 2 else 'two') if both else 'wide',
                    actor=other if both else actor)
    if kind == 'shoulder':
        return dict(shot, camera='two' if both else actor, actor=other if both else actor)
    if kind == 'insert':
        return dict(shot, camera=actor, actor=actor, blocking=dict(b, object='none'))
    return None


CREATURE_HEAD = None  # set when the shot shows the story's monster


def camera_view(cam, shot, actors, parts, t):
    b = shot['blocking']
    loc, kind = b['location'], shot['camera']
    if b['cast'] == 'both' and cam.get('rule_kind') == 'trail' and kind in ('two', 'low', 'overhead'):
        kind = 'two'
    if kind == 'shoulder' and (len(actors) != 2 or b.get('seated') or shot['action'] in ('sit', 'rise', 'kneel')):
        kind = 'two' if len(actors) == 2 else shot['actor']
    if kind == 'insert' and shot['action'] == 'give' and len(actors) == 2:
        kind = 'two'  # a handoff needs both people in frame; 'two' has a dedicated give framing
    idx = cam.get('shot_index', 0)
    side_dir = -1 if idx % 2 == 0 else 1
    arc_mode = idx % 4
    ease_t = t * t * (3 - 2 * t)
    actor = actors.get(shot['actor'])
    anchor = actor[0].location.copy() if actor else Vector((0, 0, 0))
    sitting = b.get('seated') in (shot['actor'], 'both') or shot['action'] == 'sit' and t > .6
    face = 1.22 if sitting else 1.43
    if kind == 'insert':
        # a medium close on the hands: the object, who holds it and their face read in one frame (the old 74-80 mm
        # lens at one metre filled the frame with a blurred jacket and a tiny object)
        target = parts[0].location + Vector((0, 0, .24 if shot['action'] != 'open' else .28))
        side = -1 if shot['actor'] == 'left' else 1
        orbit = (.34 - .20 * ease_t) if arc_mode % 2 == 0 else (-.22 + .26 * ease_t)
        origin, lens = target + Vector((side * orbit, -1.62 + .14 * ease_t, .30 - .05 * ease_t)), 46 + 4 * ease_t
    elif kind == 'overhead':
        target = (Vector((.28, .55, .55)) if not actor else anchor + Vector((0, .13, .75)))
        if bpy.data.objects.get('Ceiling'):  # dynamic crane sweep inside room under ceiling
            sx = side_dir * (1.25 - .85 * ease_t) if arc_mode < 2 else (-.55 + 1.10 * ease_t)
            origin, lens = target + Vector((sx, -3.40 + .55 * ease_t, 2.04 - .28 * ease_t)), 27 + 3 * ease_t
        else:  # alternating high orbital crane arc outdoors
            sx = side_dir * (2.05 - 1.10 * ease_t) if arc_mode < 2 else (-.85 + 1.70 * ease_t)
            origin, lens = target + Vector((sx, -5.5 + .85 * ease_t, 3.6 - .48 * ease_t)), 31 + 3 * ease_t
        if loc == 'snow_lodge':
            origin.z, lens = 2.86, 36
    elif kind == 'shoulder':
        other = 'right' if shot['actor'] == 'left' else 'left'
        focus = actor[0].location
        foreground = actors[other][0].location
        side = 1 if other == 'right' else -1
        target = focus + Vector((0, 0, face + .08))
        away = foreground - focus
        away.z = 0
        away = away.normalized() if away.length > .01 else Vector((side, -1, 0)).normalized()
        across = Vector((-away.y, away.x, 0))
        if across.y > 0:  # stay on the audience side, where the faces are
            across = -across
        gap = max(.95, (foreground - focus).length)
        back = 1.66 - .22 * ease_t
        aside = .66
        while aside < 2.2 and math.atan2(aside, back) - math.atan2(aside, gap + back) < math.radians(20):
            aside += .05
        origin = foreground + away * back + across * (aside + .12 * ease_t) + Vector((0, 0, 1.56 - .06 * ease_t))
        lens = 48 + 5 * ease_t
    elif kind == 'low':
        if cam.get('rule_kind') == 'trail' and shot['action'] in MOVING and arc_mode % 2 == 0:
            # ankle-height POV looking forward along the glowing footprints while walking, like Reference 6
            target = anchor + Vector((.06 * side_dir, 1.35, .62))
            origin, lens = anchor + Vector((.28 * side_dir, -1.65 + .45 * ease_t, .20)), 26 + 4 * ease_t
        else:
            target = anchor + Vector((.10 * side_dir, .35, 1.18))
            lat = side_dir * (1.05 - .45 * ease_t) if arc_mode % 2 == 0 else side_dir * (.55 + .40 * ease_t)
            origin, lens = anchor + Vector((lat, -2.85 + .25 * ease_t, .62 + .08 * ease_t)), 32
    elif kind == 'follow':  # dynamic 3/4 track: leading ahead, low stride, or sweeping alongside
        if arc_mode == 0:  # leading front-3/4 dolly
            target = anchor + Vector((.18 * side_dir, .08, 1.16))
            origin, lens = anchor + Vector((.95 * side_dir - .45 * ease_t, -2.65 + .35 * ease_t, 1.32 - .12 * ease_t)), 44
        elif arc_mode == 1:  # low heroic walking angle
            target = anchor + Vector((0, .1, 1.05))
            origin, lens = anchor + Vector((1.15 * side_dir, -2.75 + .20 * ease_t, .78 + .10 * ease_t)), 36
        else:  # sweeping lateral track
            target = anchor + Vector((.28 * side_dir, .1, 1.12))
            origin, lens = anchor + Vector((1.25 * side_dir - .65 * side_dir * ease_t, -3.15 + .40 * ease_t, 1.28)), 42
    elif kind == 'wide':
        if loc == 'cliff':
            target = Vector((.50, .45, 1.94))
            origin, lens = Vector((-3.30 + .45 * ease_t, -8.12 + .45 * ease_t, 3.08)), 43
        elif loc == 'pier' and not actor:
            target = Vector((.42, 2.67, .61))
            origin, lens = Vector((-.89 + .35 * ease_t, -3.70 + .35 * ease_t, 2.78)), 40
        else:
            if bpy.data.objects.get('Ceiling'):
                target = Vector((.12, .55, 1.24)) + .55 * anchor
                if arc_mode == 0:  # lateral slider truck across room
                    origin, lens = target + Vector((side_dir * (1.15 - 1.10 * ease_t), -3.55, .58)), 42
                elif arc_mode == 1:  # descending diagonal push
                    origin, lens = target + Vector((side_dir * .85, -3.75 + .60 * ease_t, .92 - .28 * ease_t)), 41 + 4 * ease_t
                elif arc_mode == 2:  # low-ish corner reveal pulling slightly out
                    origin, lens = target + Vector((-side_dir * .95, -3.20 - .40 * ease_t, .42 + .18 * ease_t)), 43
                else:  # classic smooth dolly push
                    origin, lens = target + Vector((side_dir * (.80 - .35 * ease_t), -3.65 + .45 * ease_t, .62 - .10 * ease_t)), 42 + 3 * ease_t
            else:
                target = Vector((.12, .48, 1.36)) + .55 * anchor
                fixed = {'ice_cave': (1.9, .92), 'rope_station': (-2.31, 1.15),
                         'snow_lodge': (2.1, .59), 'snow_pass': (-2.75, .46),
                         'street': (-2.75, .46), 'signal_room': (2.1, .63),
                         'garden_bridge': (2.75, .46)}.get(loc)
                if fixed:
                    side, height = fixed
                    origin, lens = target + Vector((side * (1 - .25 * ease_t), -4.85 + .45 * ease_t, height)), 47
                elif arc_mode == 0:  # sweeping lateral slider truck outdoors
                    origin, lens = target + Vector((side_dir * (2.25 - 1.85 * ease_t), -4.75, .72)), 44
                elif arc_mode == 1:  # crane down and push in
                    origin, lens = target + Vector((side_dir * 1.65, -5.15 + .80 * ease_t, 1.35 - .55 * ease_t)), 45 + 3 * ease_t
                elif arc_mode == 2:  # slow wide pull-back reveal
                    origin, lens = target + Vector((-side_dir * 1.45, -4.20 - .65 * ease_t, .55 + .25 * ease_t)), 46
                else:
                    origin, lens = target + Vector((side_dir * (1.85 - .55 * ease_t), -4.85 + .55 * ease_t, .82)), 47
    elif kind == 'two':
        center = sum((rig[0].location for rig in actors.values()), Vector((0, 0, 0))) / max(1, len(actors))
        target = center + Vector((0, 0, 1.19))
        if cam.get('rule_kind') == 'trail' and shot['action'] != 'give':
            target += Vector((0, .56, -.46))
            origin, lens = target + Vector((side_dir * (.84 - .65 * ease_t), -4.0, 1.94 - .4 * ease_t)), 39
        elif shot['action'] == 'give':
            origin, lens = target + Vector((.34 - .28 * ease_t, -4.13 + .24 * ease_t, .6)), 53
            target.z -= .08
        elif bpy.data.objects.get('Ceiling'):
            lat = side_dir * (1.10 - .75 * ease_t) if arc_mode % 2 == 0 else (-side_dir * .65 + side_dir * .95 * ease_t)
            origin, lens = target + Vector((lat, -3.78 + .48 * ease_t, .46 - .08 * ease_t)), 46 + 4 * ease_t
        else:
            lat = side_dir * (1.35 - .85 * ease_t) if arc_mode % 2 == 0 else (-side_dir * .75 + side_dir * 1.05 * ease_t)
            origin, lens = target + Vector((lat, -4.65 + .55 * ease_t, .58 - .10 * ease_t)), 48 + 4 * ease_t
    else:
        side = -1 if kind == 'left' else 1
        size = actor[0].scale.z if actor else 1.0
        target = anchor + Vector((.03, -.072, ((1.16 if shot['action'] == 'run' else face) + .16) * size))
        holding = parts and b['object'] != 'none' and shot['actor'] == kind
        if holding:  # drop to keep the held prop in frame
            target.z -= .30
        if not holding and (shot['action'] in ('recoil', 'shout', 'shake') or
                            shot['expression'] in ('worried', 'surprised', 'sad', 'angry', 'scared', 'smirk', 'determined') and shot['action'] in ('look', 'idle')):
            if cam.get('rule_kind') != 'label' and shot['action'] in ('recoil', 'shout'):
                target.z -= .12  # tight dramatic reaction that still keeps the whole head in frame
                arc_x = side * (.40 - .16 * ease_t)
                origin, lens = target + Vector((arc_x, -1.95 + .12 * ease_t, .04)), 46
            else:
                target.z -= .12  # keep reaction expressive while labels fit inside top frame
                arc_x = side * (.60 - .34 * ease_t) if arc_mode % 2 == 0 else side * (.34 + .28 * ease_t)
                origin, lens = target + Vector((arc_x, -1.80 + .28 * ease_t, -.04 + .10 * ease_t)), 44 + 4 * ease_t
        elif arc_mode == 1:  # slow 3/4 orbital cheek sweep
            origin, lens = target + Vector((side * (.92 - .62 * ease_t), -2.28 + .15 * ease_t, .08)), 45
        elif arc_mode == 2:  # subtle low-to-eye tension rise
            origin, lens = target + Vector((side * .58, -2.36 + .32 * ease_t, -.06 + .20 * ease_t)), 44 + 3 * ease_t
        elif arc_mode == 3:  # emotional breath pull-back
            origin, lens = target + Vector((side * (.48 + .24 * ease_t), -2.05 - .28 * ease_t, .10)), 46 - 2 * ease_t
        else:  # crisp close push-in
            origin, lens = target + Vector((side * (.74 - .34 * ease_t), -2.32 + .42 * ease_t, .10 - .05 * ease_t)), 45 + 3 * ease_t
    if CREATURE_HEAD is not None and kind in ('wide', 'low', 'overhead', 'two', 'follow'):
        # frame the cast against the monster: aim up between them and step back so it fits
        target = target.lerp(CREATURE_HEAD, .5 if kind == 'low' else .42)
        back = origin - target
        back.z *= 0 if kind == 'low' else 1  # a low angle steps back along the ground, never under it
        origin = target + back * 1.3 if kind != 'low' else Vector((target.x + back.x * 1.2, target.y + back.y * 1.2,
                                                                    max(.14, origin.z)))
        origin.z = max(.12, origin.z)
    if kind in ('wide', 'two', 'overhead'):
        origin = origin.lerp(target, .07 * t)
    if cam.get('rule_kind') == 'label' and kind in ('left', 'right', 'shoulder', 'low', 'two'):
        target.z += .13
        if kind in ('left', 'right') and actor:
            # The taller the actor the more headroom the label needs.
            origin = target + (origin - target) * max(1, actor[0].scale.z * 1.10)
    if cam.get('anime') and kind in ('left', 'right') and actor and not (parts and b['object'] != 'none' and
                                                                     shot['actor'] == kind):
        # anime dialogue is chest-up: the frame about 1.2 m wide, the face in the upper third (a tag keeps headroom)
        tag = cam.get('rule_kind') == 'label'
        drop = anchor.z + ((1.16 if shot['action'] == 'run' else face) - (.13 if tag else .31)) * actor[0].scale.z - target.z
        target.z += drop
        origin.z += drop - .06  # the same angle, a touch lower: eye level or just under it
        origin = target + (origin - target) * (.74 if tag else .63)
    if kind != 'insert':
        origin = origin + Vector((.018 * math.sin(t * math.tau * .7), .01 * math.sin(t * math.tau * .45),
                                  .013 * math.cos(t * math.tau * .55)))
    if len(actors)==2 and kind in ('wide','two') and CREATURE_HEAD is None and loc.startswith('set_'):
        # A tall frame cannot follow just the speaker on a two-person crossing.
        # Keep the dolly path relative to the pair and fit both outer shoulders.
        center = (actors['left'][0].location + actors['right'][0].location) * .5
        if kind == 'wide' and cam.get('rule_kind') != 'trail':
            offset = Vector((center.x-target.x,center.y-target.y,0))
            target += offset
            origin += offset
        view = (target-origin).to_track_quat('-Z','Y').inverted()
        for rig in actors.values():
            point = view @ (rig[0].location + Vector((0,0,1.08)) - origin)
            clearance = abs(point.x) + .56*rig[0].scale.x
            lens = min(lens, .47*cam.data.sensor_width*max(.5,-point.z-.14)/clearance)
    if '_equipment' in shot:
        sign = -1 if shot['actor'] == 'left' else 1
        target = shot['_equipment'] + Vector((0,-.09,1.02))
        if b['gesture']=='window':
            scale = actor[0].scale.z
            target = shot['_equipment'] + Vector((0,-.05,1.47))*scale
            origin, lens = target+Vector((-.21+.31*ease_t,-2.31+.22*ease_t,.04))*scale, 51
        elif b['gesture']=='deposit':
            target = shot['_equipment'] + Vector((.27,-.47,.93))*actor[0].scale.z
            # The slot faces the performer, so a front camera only sees the machine's back and hides the body.
            # A side profile lays the performer and the slot out side by side with the reaching hand between.
            target.z += .12*actor[0].scale.z
            origin, lens = target + Vector((2.45-.25*ease_t,-.42,.48-.08*ease_t))*actor[0].scale.z, 36
        elif b['gesture']=='chess':
            target = shot['_equipment'] + Vector((0,-.54,.89))
            origin, lens = target + Vector((sign*(.6-.97*ease_t),-1.68,1.8-.74*ease_t)), 51
        elif b['gesture']=='count_doors':
            sweep = max(0, (b.get('quantity', 9) or 1)*.3335 - 1.15)
            target = shot['_equipment'] + Vector((sweep*(2*ease_t-1),1.97,1.42))
            origin, lens = target + Vector((0,-1.42,.105)), 17  # POV beyond the lead's head
        elif b['gesture']=='readout':
            scale = actor[0].scale.z
            target = shot['_equipment'] + Vector((sign*(.92+.23*ease_t),0,1.21))*scale
            origin, lens = target + Vector((.29*sign,-2.86+.62*ease_t,.19))*scale, 48
        elif b['gesture']=='swing_door':
            target.x += .25*sign if b['cast']!='both' else -.04*sign
            origin, lens = target + Vector((-.91*sign,-4.25+.25*ease_t,.58)), 40
        else:
            target.y -= .24
            origin, lens = target + Vector((side_dir*(1.33-1.90*ease_t),-2.85,.97-.46*ease_t)), 46
    cam.location = origin
    cam.rotation_euler = (target - origin).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.dof.focus_distance = (target - origin).length


def clear_view(scene, cam, actors, parts, shot, frames, extra=()):
    """Hide any set piece that stands between the lens and the actor or the prop, like a front door, a tree or
    a box in front of a face. Pieces built by kit carry a 'piece' number so a whole piece hides together."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mine = set()
    for actor in actors.values():
        mine |= {actor[0], *actor[0].children_recursive}
    if parts:
        mine |= {parts[0], *parts[0].children_recursive}
    goals = []
    if CREATURE_HEAD is not None:
        goals.append(lambda: CREATURE_HEAD)
    if shot['blocking']['object'] != 'none' and parts:
        goals.append(lambda: parts[0].matrix_world.translation)
    for actor in actors.values():
        goals += [lambda a=actor: a[2].matrix_world.translation + Vector((0, 0, .15)),
                  lambda a=actor: a[2].matrix_world.translation + Vector((-.24, 0, .05)),
                  lambda a=actor: a[2].matrix_world.translation + Vector((.24, 0, .05)),
                  lambda a=actor: a[1].matrix_world.translation]
    mine.update(o for o in scene.objects if o.get('performance') or o.get('villain'))
    hidden = set()
    ignore_names = ('Ground', 'Floor', 'Asphalt', 'Sidewalk', 'Rug', 'Back wall', 'Ceiling', 'Aura', 'Glowing', 'Vortex')
    for frame in sorted({1, max(1, frames // 4), max(1, frames // 2), max(1, 3 * frames // 4), frames, *extra}):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        start = cam.matrix_world.translation.copy()
        # Hide any foreground set piece whose bounding box grazes or sits inside the camera's near clearance bubble
        for obj in list(scene.objects):
            if obj in mine or obj.hide_render or obj.type != 'MESH' or obj.get('piece') is None:
                continue
            if any(obj.name.startswith(n) for n in ignore_names):
                continue
            pts = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
            mins = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
            maxs = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
            closest = Vector((min(max(start.x, mins.x), maxs.x), min(max(start.y, mins.y), maxs.y),
                              min(max(start.z, mins.z), maxs.z)))
            if (closest - start).length < .72:
                piece = obj.get('piece')
                for o in [o for o in scene.objects if o.get('piece') == piece]:
                    o.hide_render = o.hide_viewport = True
                    hidden.add(o.name)
        for goal in goals:
            end = goal()
            ray = end - start
            reach = ray.length - .25
            origin = start
            for _ in range(6):
                hit, where, _, _, obj, _ = scene.ray_cast(depsgraph, origin, ray.normalized(), distance=reach)
                if not hit or obj is None:
                    break
                original = obj.original if hasattr(obj, 'original') else obj
                if original in mine or any(original.name.startswith(n) for n in ignore_names):
                    break
                piece = original.get('piece')
                group = [o for o in scene.objects if piece is not None and o.get('piece') == piece] or [original]
                for o in group:
                    o.hide_render = o.hide_viewport = True
                    hidden.add(o.name)
                reach -= (where - origin).length + .01
                origin = where + ray.normalized() * .01
                depsgraph = bpy.context.evaluated_depsgraph_get()
    scene.frame_set(scene.frame_start)
    return hidden


def main(job):
    global CREATURE_HEAD
    CREATURE_HEAD = None  # one Blender may render several jobs (preview.py): never frame last shot's monster
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = job['samples']
    scene.render.resolution_x, scene.render.resolution_y = job['width'], job['height']
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 92
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    shot = job['shot']
    b = shot['blocking']
    loc, phase = b['location'], b['light']
    m = colors(phase)
    setting = job['setting']
    design = job.get('design') or {}
    detailed = job.get('detailed_look', False)
    rng = random.Random(job['seed'])
    world = bpy.data.worlds.new('Coastal light')
    world.use_nodes = True
    background = world.node_tree.nodes.get('Background')
    background.inputs[0].default_value = (.054, .092, .17, 1) if phase == 'night' else (.33, .25, .28, 1)
    background.inputs[1].default_value = .42
    scene.world = world
    boat = None
    story_set = next((spec for spec in job.get('sets') or [] if spec['slot'] == loc), None)
    if story_set:
        shot['_set_name'] = story_set.get('name', '').casefold()
        shot['_set_kind'] = story_set.get('kind', 'interior')
        import kit

        place_key = shot['_set_name'].split('#')[0].strip().encode()
        if focal_landmark(design, loc, b):
            # The authored landmark takes the back-center spot the camera sees. Drop the kit piece standing there.
            story_set = {**story_set, 'pieces': [p for p in story_set['pieces'] if p.get('spot') != 'back_center']}
        if b.get('gesture') in ('play_drums', 'readout', 'swing_door', 'count_doors'):
            replaced = {'play_drums': ('drum','cymbal','stool'), 'readout': ('monitor','mixing','screen'),
                        'swing_door': ('door',), 'count_doors': ('door','panel')}[b['gesture']]
            story_set = {**story_set,'pieces':[p for p in story_set['pieces']
                                              if not any(term in p['kind'] for term in replaced)]}
        anime = job.get('anime') or {}
        kit.build(story_set, phase, job['seed'] ^ kit.zlib.crc32(place_key), anime.get('architecture') or None,
                  ACCENT.get(anime.get('accent'), anime.get('accent')) if anime.get('accent') in {*kit.KIT_COLORS, *ACCENT}
                  else 'red')
    elif setting in BUILDERS:
        BUILDERS[setting](loc, phase, rng, m)
    elif loc == 'pier':
        boat = pier(m, rng, phase, job['frames'], b['state'])
    elif loc == 'cliff':
        cliff(m, rng, phase, b['state'])
    else:
        {'kitchen': kitchen, 'village': village, 'tower': tower, 'market': market, 'workshop': workshop}[
            loc](m, rng, phase)
    if use_bench(shot) and b.get('gesture') == 'play_drums':
        seat = seat_mark(shot['actor'],loc,shot.get('_set_name',''))
        disk('Drum stool seat',seat + Vector((0,0,.375)),.26,.09,m['ink'])
        disk('Drum stool base',seat + Vector((0,0,.178)),.04,.356,m['slate'])
    elif use_bench(shot) or loc == 'concourse':
        scene_bench(m)
    if b.get('creature', 'none') != 'none' and job.get('creature'):
        import creature

        words = shot.get('text', '').casefold()
        inside = (story_set or {}).get('kind') == 'interior'
        # behind and between two people, or beside one person, so it is never hidden behind a body
        where = (.3, 2.5) if b['cast'] == 'both' else (1.85, 1.9) if b['cast'] != 'right' else (-1.6, 1.9)
        monster = creature.build(job['creature'], b['creature'], inside, job['frames'],
                                 'rust' if 'rust' in words else 'ice' if re.search(r'ice|frozen|froze|frost', words)
                                 else 'stone', where)
        creature.clear_spot(monster)
        CREATURE_HEAD = creature.head(monster, inside)
    detail = focal_landmark(design, loc, b)
    if detail and not (CREATURE_HEAD is not None and job.get('anime')):  # anime: the threat takes its spot
        # A vertical frame sees roughly +-1.2 units at this depth. The old +-2.45 side spots put every landmark
        # out of shot. Stand it at the kit's back-center spot, behind and between the actors.
        anchor, scale = landmark_fit(detail)
        shape_design(pivot(detail['name'], anchor), detail, m, scale)
    cast_look = dict(job.get('cast_look') or {})
    anime = job.get('anime') or {}
    civilian = CIVILIAN.get(anime.get('architecture'))
    costume = anime.get('target_outfit') or civilian
    if costume:  # anime only: the hero wears the universe's costume, or its townsfolk clothes
        cast_look['left'] = dict(cast_look.get('left') or {}, outfit=costume)
    if anime.get('other_outfit') or civilian:  # the other speaker in the world's uniform, never Classic varsity
        cast_look['right'] = dict(cast_look.get('right') or {}, outfit=anime.get('other_outfit') or civilian,
                                  jacket=uniform_color(anime))
    model = (job.get('anime') or {}).get('hero_model')
    if model:  # anime only: the universe's hero model (hair, eyes, colours, signature item)
        cast_look['left'] = dict(cast_look.get('left') or {}, silhouette=model['hair'], jacket=model['coat'],
                                 trim=model['trim'], anime_hair=ANIME_HAIR[model['hair_color']],
                                 eye_rgb=ANIME_EYES[model['eyes']], accessory=model['accessory'])
    other = (job.get('anime') or {}).get('other_model')
    if other:  # the story's other speaker: their own hair, eyes and item, still in the world uniform
        cast_look['right'] = dict(cast_look.get('right') or {}, silhouette=other['hair'],
                                  anime_hair=ANIME_HAIR[other['hair_color']], eye_rgb=ANIME_EYES[other['eyes']],
                                  accessory=other['accessory'])
    stranger = rules.featured_side(b) if b.get('featured') is not None else None
    extra_id = b.get('extra_id') if b.get('extra_id') is not None else job.get('index', 0)
    if stranger:  # a townsperson the line is about: in the lead's spot, or beside the lead in a two-shot
        looks = [{'silhouette': s, 'jacket': j}
                 for s in ('curls', 'cap', 'swept', 'long', 'beanie', 'ponytail', 'hood', 'bun', 'bob',
                           'mohawk', 'fedora', 'spiky')
                 for j in ('cream', 'slate', 'red', 'brass', 'green', 'paint', 'wood', 'navy', 'purple',
                           'orange', 'teal', 'coral', 'charcoal', 'gold')]
        lead = cast_look.get('left') or {}
        other = cast_look.get('right') or {}
        looks = [look for look in looks if look['jacket'] not in (lead.get('jacket'), other.get('jacket'))
                 and look['silhouette'] not in (lead.get('silhouette'), other.get('silhouette'))] or looks
        cast_look[stranger] = dict(looks[(job['seed'] + 7 * extra_id) % len(looks)],
                                   outfit=civilian or ('satchel', 'striped', 'varsity', 'hoodie')[extra_id % 4])
        if anime:  # anime townsperson: anime hair, never a Classic hat
            import anime_avatar
            pick = random.Random(job['seed'] + 7 * extra_id)
            cast_look[stranger].update(silhouette=pick.choice(anime_avatar.CROWD_HAIR),
                                       anime_hair=ANIME_HAIR[pick.choice(anime_avatar.CROWD_COLORS)],
                                       eye_rgb=ANIME_EYES[pick.choice(sorted(ANIME_EYES))])
    plans = anime.get('shot_direction') or []
    seen = plans[job.get('index', 0)].get('on_screen') or [] if job.get('index', 0) < len(plans) else []
    if stranger and 'villain' in seen and anime.get('villain'):  # the line is the villain's: they play the part
        cast_look[stranger] = villain_look(anime['villain'])
    villain = None
    actors = {side: rig(side, m, job['seed'] + (97 * extra_id if side == stranger else 0),
                        setting, cast_look.get(side))
              for side in ('left', 'right') if b['cast'] in (side, 'both')}
    if anime:  # anime only: R15-style avatars with layered hair, same pivots and animation
        import anime_avatar
        for side, actor in actors.items():
            anime_avatar.avatarize(actor, cast_look.get(side))
        if 'villain' in seen and anime.get('villain') and not stranger:  # behind the threat, on screen when named
            villain = villain_figure(anime['villain'], m, job, setting, b, actors, frames=job['frames'])
    sketch = actors.get(shot['actor']) if b.get('gesture') == 'sketch' else None
    if sketch:
        board = pivot('Sketch slate', (0, -.26, .36), sketch[1])
        box('Oak rim', (0, 0, 0), (.55, .045, .42), m['wood'], .015, board)
        box('Slate face', (0, -.024, 0), (.51, .02, .38), m['ink'], .008, board)
        chalk = pivot('Chalk', (0, 0, 0), board)
        box('Chalk stick', (0, -.062, 0), (.037, .13, .037), m['cream'], .008, chalk)
        if 'face' in shot.get('text', '').lower():
            glyph = decal_glyph('smiley', (0, -.037, 0), .28, m['cream'], board)
            for i, stroke in enumerate(sorted(glyph.children, key=lambda o: ('eye' not in o.name, o.name))):
                scale = stroke.scale.copy()
                start = round(job['frames'] * (.18 + .09 * i))
                stroke.scale *= .001
                key(stroke, start, 'scale')
                stroke.scale = scale
                key(stroke, start + 2, 'scale')
    equipment = action_equipment(shot, actors, m, job)
    if equipment:
        parent = equipment[0]
        while parent.parent:
            parent = parent.parent
        for ob in parent.children_recursive:
            ob['performance'] = True
    passenger = boat is not None and 'right' in actors and shot['action'] == 'wave'
    if passenger:
        actors['right'][0].parent = boat
        actors['right'][0].scale = (.74,) * 3
    parts = prop(b['object'], m, b['state'], design, job['frames'] if shot['action'] in ('press', 'draw') else None)
    cam = bpy.data.objects.new('Story camera', bpy.data.cameras.new('Story lens'))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.data.sensor_fit = 'HORIZONTAL'
    cam['shot_index'] = job.get('index', 0) + job['seed'] % 4
    cam['rule_kind'] = (job.get('rule') or {}).get('kind', '')
    cam['anime'] = int(job.get('index', 0) < len(plans))
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = (4.0 if shot['camera'] == 'insert' else 1.8 if shot['camera'] in ('left', 'right', 'shoulder') else
                                   2.8 if shot['camera'] in ('low', 'two', 'follow') else 5.6)
    night = phase == 'night'
    daylight = phase == 'day'
    sheltered = (story_set or {}).get('kind') == 'interior' or loc in ('ice_cave', 'snow_lodge', 'kitchen', 'tower', 'signal_room', 'garden_shed', 'machine_bay')
    sky_power = 250 if night or loc == 'ice_cave' else 490 if sheltered else 800
    area('Broad sky', (-3.9, -2.8, 5.2), (0, 0, .8), sky_power,
         (.43, .65, 1) if night else (.86, .93, 1) if daylight else (1, .66, .40), 5)
    area('Cold rim', (2.9, 3.5, 4.6), (0, 0, 1), 320 if sheltered else 490,
         (.34, .57, 1) if night else (1, .83, .66) if daylight else (1, .49, .21), 4.2)
    area('Soft reflected fill', (2.3, -4.2, 2.5), (0, 0, .8), 76 if night or sheltered else 145,
         (.55, .67, 1) if night else (.75, .81, 1), 4.5)
    if loc == 'kitchen':
        area('Amber practical', (-2.17, 1.35, 2.23), (.25, -.50, 1.0), 111, (1, .46, .19), 2.1)
    if detailed and story_set:
        from look import character, finish_surfaces, night_glow, sky

        if not sheltered:
            sky(scene, world, setting, phase)
        for side, actor in actors.items():
            character(actor, m, setting, side, (cast_look.get(side) or {}).get('silhouette'))
        from look import story_lighting

        story_lighting(scene, world, story_set, phase, actors, shot)
        finish_surfaces()
    elif detailed:
        from look import enhance

        enhance(scene, world, setting, loc, phase, m, actors, job['seed'])
    frames = job['frames']
    shot_idx = job.get('index', 0)
    second = second_angle(shot, actors, shot_idx)
    cut = None
    if second and frames >= 52:
        words = job.get('words', [])
        boundaries = [1 + round(w[1] * 30) for w in words if .33 * frames <= w[1] * 30 <= .70 * frames]
        target = frames * (.42 if second['camera'] == 'insert' else .58)
        cut = min(boundaries, key=lambda f: abs(f - target), default=round(target)) | 1
    contact_at = contact_time(job) if shot['action'] == 'give' else .50
    shot['_together'] = (len(actors) == 2 and shot['action'] in ('walk', 'run')
                         and not b.get('seated') and b['location'] != 'tower' and not passenger
                         and bool(re.search(r"\b(?:we (?:both )?(?:walk|run|head|jog|race|step|enter|arrive|go|cross)|(?:walk|run) together|(?:leads?|walks?) me|i follow (?:him|her|them))\b",
                                            shot.get('text', ''), re.I)))
    paths = {side: [] for side in actors}
    for frame in range(1, frames + 1, 2):
        t = (frame - 1) / max(1, frames - 1)
        for side, actor in actors.items():
            act(actor, side, shot, job, t, frame, passenger and side == 'right')
            if frame % 6 == 1:
                paths[side].append((actor[0].location.copy(), frame))
        if sketch:
            # Trace the two eyes and smile, then move the hand aside for the reveal.
            u = ease_between(t, .34, .69)
            x = -.085 + .18 * ease_between(t, .17, .27) - .21 * u + .38 * ease_between(t, .69, .89)
            z = .07 - .12 * ease_between(t, .28, .35) - .07 * math.sin(math.pi * u)
            chalk.location = (x, -.038 - .08 * ease_between(t, .69, .89), z)
            key(chalk, frame, 'location')
            bpy.context.view_layer.update()
            for arm, target in enumerate((board.matrix_world @ Vector((-.26, -.03, -.05)),
                                          chalk.matrix_world @ Vector((0, -.07, 0)))):
                reach_with_arm(sketch, arm, target, 1)
                key(sketch[7][arm], frame, 'rotation_euler')
                key(sketch[8][arm], frame, 'rotation_euler')
        if equipment:
            play_action(equipment, actors[shot['actor']], shot, t, frame, frames)
        prop_t = t
        if shot['action'] == 'give' and len(actors) == 2 and not passenger:
            prop_t = .5 * t / contact_at if t < contact_at else .5 + .5 * (t - contact_at) / (1 - contact_at)
            animate_handoff(actors, shot, prop_t, frame)
        stage_object(parts, actors, shot, prop_t, frame)
        if shot['action'] in ('press', 'draw') and parts[0].get('flat_clue') and shot['actor'] in actors:
            operator = actors[shot['actor']]
            index = int(shot['camera'] == 'insert')
            bpy.context.view_layer.update()
            contact = ease_between(t, .09, .42) * (1 - ease_between(t, .55, .87))
            target = parts[0].matrix_world @ Vector((.06, .13, .11))
            if contact:
                reach_with_arm(operator, index, target, contact)
                key(operator[7][index], frame, 'rotation_euler')
                key(operator[8][index], frame, 'rotation_euler')
        if cut and frame == cut:  # hold the first angle until the frame before the cut
            camera_view(cam, shot, actors, parts, min(1, (frame - 1) / max(1, cut - 1)))
            key(cam, frame - 1, 'location', 'rotation_euler')
            key(cam.data, frame - 1, 'lens')
            key(cam.data.dof, frame - 1, 'focus_distance')
        if cut and frame >= cut:
            camera_view(cam, second, actors, parts, (frame - cut) / max(1, frames - cut))
        else:
            camera_view(cam, shot, actors, parts, (frame - 1) / max(1, (cut or frames + 1) - 2))
        key(cam, frame, 'location', 'rotation_euler')
        key(cam.data, frame, 'lens')
        key(cam.data.dof, frame, 'focus_distance')
    crowd_rig = rig
    if anime:  # anime only: the crowd are avatars too, in the world's everyday clothes with anime hair
        import anime_avatar

        def crowd_rig(side, m, seed, setting, look=None):
            pick = random.Random(seed)
            look = dict(look or {}, silhouette=pick.choice(anime_avatar.CROWD_HAIR), outfit=civilian or 'tunic',
                        anime_hair=ANIME_HAIR[pick.choice(anime_avatar.CROWD_COLORS)],
                        eye_rgb=ANIME_EYES[pick.choice(sorted(ANIME_EYES))])
            actor = rig(side, m, seed, setting, look)
            anime_avatar.avatarize(actor, look)
            return actor
    dress(crowd_rig, m, job, actors, paths, cam)
    if anime:  # the rule's floor hoops read as game selection rings on anime avatars; the rim light stays
        for ob in bpy.data.objects:
            if ob.name.startswith('Aura ring'):
                ob.hide_render = True
    clear_view(scene, cam, actors, parts, shot, frames, (cut - 1, cut) if cut else ())
    # Smooth all actor/prop F-curves with AUTO_CLAMPED Bezier handles while keeping camera cuts crisp
    cam_actions = {a for obj in (cam, cam.data, cam.data.dof)
                   if getattr(obj, 'animation_data', None) and obj.animation_data.action
                   for a in (obj.animation_data.action,)}
    for act_data in bpy.data.actions:
        curves = list(getattr(act_data, 'fcurves', ()) or ())
        for layer in getattr(act_data, 'layers', ()) or ():
            for strip in getattr(layer, 'strips', ()) or ():
                for bag in getattr(strip, 'channelbags', ()) or ():
                    curves.extend(getattr(bag, 'fcurves', ()) or ())
        for fcu in curves:
            pts = fcu.keyframe_points
            for kp in pts:
                if cut and act_data in cam_actions and int(round(kp.co.x)) == cut - 1:
                    kp.interpolation = 'CONSTANT'
                else:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'
    plans = anime.get('shot_direction') or []
    if job.get('index', 0) < len(plans):  # anime only: the storyboard's camera move, hits and effects
        import anime_motion
        anime_motion.direct(scene, cam, actors, shot, job, frames, plans[job.get('index', 0)])
    if job.get('index', 0) < len(plans) and plans[job.get('index', 0)].get('events'):  # anime only: world events
        import events
        events.stage(scene, cam, actors, shot, job, frames, plans[job.get('index', 0)]['events'], reach_with_arm)
    if villain:  # after the storyboard move, so the spot is judged through the final lens
        frame_villain(scene, cam, actors, villain, frames)
    if job.get('index', 0) < len(plans):  # anime only: no passer-by between the lens and the cast
        import events
        events.unblock(scene, cam, actors, frames)
        anime_motion.crisp(scene, cam, frames)
        print('DECLUTTER', anime_motion.declutter(scene, cam, actors, frames))
    scene.frame_start = job.get('start', 1)
    scene.frame_end = job.get('end', frames)
    scene.render.filepath = str(Path(job['output']) / 'frame-')
    bpy.ops.render.render(animation=True)


def villain_look(villain):
    model = villain['look']
    return dict(silhouette=model['hair'], jacket=model['coat'], trim=model['trim'], outfit='noble_coat',
                anime_hair=ANIME_HAIR[model['hair_color']], eye_rgb=ANIME_EYES[model['eyes']],
                accessory=model['accessory'], body_scale=1.08)


def villain_figure(villain, m, job, setting, b, actors, frames):
    """Anime only: the villain stands at the back on the far side, casting at the threat, lit in their aura."""
    global CREATURE_HEAD
    import anime_avatar
    look = villain_look(villain)
    actor = rig('right', m, job['seed'] + 4049, setting, look)
    anime_avatar.avatarize(actor, look)
    root, arms = actor[0], actor[7]
    side = -1 if b.get('cast') == 'right' else 1  # the far side from the lead, who stands camera left
    if CREATURE_HEAD is not None:  # at the threat's edge, pushing the spell into it, clear of the cast in front
        root.location = (CREATURE_HEAD.x + side * 1.75, CREATURE_HEAD.y - .55, 0)
        root.rotation_euler.z = side * -.9
    else:  # alone: at the back on the far side, facing the cast
        root.location = (side * 1.45, 1.2, 0)
        root.rotation_euler.z = side * -.45  # turned toward the middle, where the threat looms
    aura = bpy.data.lights.new('Villain aura', 'POINT')
    aura.energy, aura.color, aura.shadow_soft_size = 160, ANIME_AURA.get(villain.get('aura'), (.7, .3, 1)), .5
    light = bpy.data.objects.new('Villain aura', aura)
    bpy.context.collection.objects.link(light)
    light.parent, light.location = root, (0, -.6, 1.4)
    for ob in (root, *root.children_recursive):
        ob['villain'] = True
    if CREATURE_HEAD is None:  # framing: a wide keeps the villain in the picture
        CREATURE_HEAD = root.location + Vector((0, 0, 1.6))
    return actor


def frame_villain(scene, cam, actors, villain, frames):
    """Once the camera is keyed: move the villain to the closest spot the lens sees at mid-shot without covering
    or hiding behind the cast, turn them to the threat (or the cast), and raise both hands at it."""
    from bpy_extras.object_utils import world_to_camera_view
    root = villain[0]
    scene.frame_set(max(1, frames // 2))
    bodies = []  # each cast member's screen centre x and width
    for a in actors.values():
        top = world_to_camera_view(scene, cam, a[2].matrix_world.translation)
        low = world_to_camera_view(scene, cam, a[0].matrix_world.translation)
        bodies.append((top.x, .42 * abs(top.y - low.y), abs(top.y - low.y)))
    tallest = max([h for _, _, h in bodies] or [.5])
    best = None
    for x in (-2.2, -1.8, -1.4, 1.4, 1.8, 2.2, -1.0, 1.0):
        for y in (.4, .9, 1.4, 1.9, 2.4):
            spot = Vector((x, y, 0))
            low, top = world_to_camera_view(scene, cam, spot), world_to_camera_view(scene, cam, spot + Vector((0, 0, 1.9)))
            size = top.y - low.y
            gap = min([abs(top.x - x) - .5 * (w + .42 * size) for x, w, _ in bodies] or [1])
            if top.z <= .5 or not (.1 < top.x < .9 and top.y < .97 and low.y > .02) or gap < .02 or size > tallest:
                continue
            score = size + .5 * min(gap, .2)  # as big as the cast allows, never overlapping a body
            if best is None or score > best[0]:
                best = (score, spot)
    if best:
        root.location = best[1]
    aim = CREATURE_HEAD if CREATURE_HEAD is not None else sum((a[2].matrix_world.translation for a in actors.values()),
                                                               Vector()) / max(1, len(actors))
    face = Vector((aim.x - root.location.x, aim.y - root.location.y))
    # the rig faces -y; a three-quarter turn at most, so the villain's face still reads to the lens
    root.rotation_euler.z = max(-1.0, min(1.0, math.atan2(face.x, -face.y))) if face.length > .1 else 0
    scene.frame_set(1)
    bpy.context.view_layer.update()
    for frame in (1, frames):  # both hands up at the threat, pushing harder as the shot goes on
        for i in range(2):
            reach_with_arm(villain, i, aim + Vector((0, 0, .3 * (frame > 1))), 1.)
            key(villain[7][i], frame, 'rotation_euler')
            key(villain[8][i], frame, 'rotation_euler')


def action_equipment(shot, actors, m, job):
    """Build interactive scenery in the performer's lane. Return the objects requiring keyframes."""
    b, side = shot['blocking'], shot['actor']
    actor = actors.get(side)
    action = b.get('gesture')
    if not actor or action not in ('pull_chair','deposit','piano','chess','count_doors','play_drums', 'readout', 'swing_door', 'scan','window'):
        return None
    sign = -1 if side == 'left' else 1
    loc = stage_mark(side, b['location'], b['cast'], job.get('index', 0), shot['action'])
    if b.get('seated') in (side, 'both'):
        loc = seat_mark(side, b['location'], shot.get('_set_name',''))
    root = pivot('Performance', loc, None)
    root.scale = tuple(actor[0].scale)
    shot['_equipment'] = loc
    if action == 'window':
        for side in (-1,1):
            box('Window jamb',(side*.558,-.57,1.52),(.103,.12,1.66),m['cream'],.01,root)
            box('Wall return',(side*1.13,-.55,1.4),(1.07,.08,3.1),m['teal'],.006,root)
        box('Window sill',(0,-.57,.784),(1.21,.22,.119),m['cream'],.01,root)
        box('Window apron',(0,-.54,.32),(1.22,.09,.86),m['teal'],.01,root)
        box('Window lintel',(0,-.56,2.33),(1.22,.14,.114),m['cream'],.01,root)
        box('Transom',(0,-.54,2.78),(1.22,.09,.8),m['teal'],.01,root)
        return root,None
    if action == 'pull_chair':
        chair = pivot('Pull chair', (sign*.7,.12,0), root)
        box('Seat',(0,0,.454),(.51,.51,.074),m['wood'],.028,chair)
        box('Chair back',(0,.218,.751),(.51,.067,.62),m['teal'],.037,chair)
        for x in (-.2,.2):
            for y in (-.2,.2):
                box('Chair leg',(x,y,.215),(.058,.058,.43),m['wood'],.012,chair)
        return chair,pivot('Grip',(sign*-.19,.176,.92),chair)
    if action == 'piano':
        box('Keyboard base',(0,-.514,.592),(1.42,.397,.17),m['navy'],.022,root)
        for x in (-.585,.585):
            box('Keyboard support',(x,-.50,.285),(.1,.24,.57),m['wood'],.016,root)
        keys = []
        for i in range(18):
            x = (i-8.5)*.073
            keys.append(box('Ivory key',(x,-.484,.69),(.069,.298,.031),m['white'],.004,root))
            if i%7 in (0,1,3,4,5):
                box('Ebony key',(x+.036,-.55,.72),(.034,.17,.047),m['ink'],.003,root)
        return root,keys
    if action == 'chess':
        knight = bool(re.search(r'\bknight\b',shot['text'],re.I))
        placing = knight and bool(re.search(r'\b(?:starting|back|reset)\b', shot['text'],re.I))
        shot['_placing'] = placing
        box('Chess table',(0,-.667,.683),(1.21,1.14,.122),m['wood'],.026,root)
        box('Stem',(0,-.667,.314),(.24,.24,.628),m['navy'],.026,root)
        piece=None
        for col in range(8):
            for row in range(8):
                x,y=(col-3.5)*.13,-.667+(row-3.5)*.13
                box('Square',(x,y,.749),(.129,.129,.022),m['teal' if (col+row)%2 else 'cream'],0,root)
                if row in (0,7) or row in (1,6) and col in (1,4,6):
                    pawn=pivot('Piece',(x,y,.761),root)
                    dark = (side=='right') != (row<4)
                    mat=m['ink' if dark else 'white']
                    disk('Base',(0,0,.015),.048,.03,mat,pawn)
                    if row in (0,7) and col in (1,6):
                        ellipsoid('Knight neck',(0,0,.084),(.029,.035,.063),mat,pawn)
                        ellipsoid('Muzzle',(0,-.025,.124),(.027,.054,.029),mat,pawn)
                        cone('Ear',(0,.018,.151),.017,.047,mat,pawn)
                    else:
                        cone('Pawn body',(0,0,.069),.041,.097,mat,pawn)
                        ellipsoid('Crown',(0,0,.112),(.033,.033,.033),mat,pawn)
                    if (row,col)==((7,6) if knight else (6,4)):
                        piece=pawn
        shot['_piece_start'] = piece.location.copy()
        return root,piece
    if action == 'deposit':
        box('Coin tower',(.27,-.67,.58),(.573,.288,1.16),m['navy'],.036,root)
        box('Metal bezel',(.27,-.514,.926),(.436,.033,.396),m['silver'],.023,root)
        box('Coin slot',(.27,-.488,.926),(.355,.022,.054),m['ink'],.006,root)
        return root,pivot('Input',(.27,-.482,.926),root)
    if action == 'count_doors':
        count = b.get('quantity', 9) or 1
        for k in range(count):
            door_x = (k-(count-1)/2)*.667
            mat = m[('navy', 'teal', 'blue')[k%3]]
            box('Booth frame', (door_x,2.12,1.09), (.658,.13,2.18), m['wood'], .012, root)
            box('Booth door', (door_x,2.04,1.04), (.595,.074,2.048), mat, .012, root)
            box('Booth glass', (door_x,1.992,1.27), (.43,.027,.48), m['glass'], .01, root)
            label(str(k+1),(door_x,1.966,1.818),.304,m['white'],root)
            disk('Latch',(door_x+.211,1.979,.868),.045,.055,m['gold'],root,front=True)
        return root,None
    if action == 'play_drums':
        import kit
        kit.drum_kit(0, -.57, 'red', '', None, root)
        for index in range(2):
            stick = pivot('Drumstick grip', (0, 0, 0), actor[9][index])
            rod('Maple stick', (0, .075, 0), (0, -.33, 0), .015, m['wood'], stick)
            ellipsoid('Stick bead', (0, -.346, 0), (.02,.035,.02), m['cream'], stick)
        return root, None
    if action == 'swing_door':
        # Door swings toward the background. Keep the opening clear of the other performer.
        # Recess it into an actual booth, with enough clearance for the full door arc.
        for x in (.48, 1.49):
            box('Booth return', (sign*x,.72,1.1), (.095,1.38,2.2), m['slate'], .013, root)
        box('Booth rear', (sign*.985,1.42,1.1), (1.1,.08,2.2), m['navy'], .01, root)
        box('Booth roof', (sign*.985,.71,2.21), (1.17,1.57,.11),m['wood'],.02,root)
        for x in (.68,.89,1.1,1.31):
            box('Acoustic tile',(sign*x,1.34,1.23),(.193,.08,1.37),m['teal'],.018,root)
        box('Threshold', (sign*.985,.71,.019), (1.08,1.49,.038), m['silver'],.006,root)
        hinge = pivot('Door hinge', (sign*1.41, .06, 0), root)
        for k in (.52, 1.45):
            box('Frame', (sign*k, .08, 1.03), (.09,.13,2.06), m['navy'], .014, root)
        box('Door lintel', (sign*.985,.08,2.07), (1.04,.13,.12), m['navy'], .014, root)
        box('Padded panel', (-sign*.433,0,1), (.865,.084,2), m['teal'], .02, hinge)
        box('Sash', (-sign*.433,-.05,1.48), (.665,.038,.66), m['cream'], .012, hinge)
        box('Studio window', (-sign*.433,-.08,1.48), (.575,.035,.56), m['glass'], .012, hinge)
        for i in range(4):
            box('Door slat', (-sign*.433,-.048,.26+.16*i), (.67,.037,.123), m['paint'], .01, hinge)
        knob = pivot('Handle', (-sign*.76,-.105,.958), hinge)
        ellipsoid('Doorknob',(0,0,0),(.072,.076,.072),m['brass'],knob)
        return hinge, knob
    if action == 'scan':
        box('Scanner post', (.27,-.56,.39), (.26,.29,.78), m['navy'], .03, root)
        box('Ticket scanner', (.27,-.56,.77), (.35,.33,.115), m['slate'], .02, root)
        box('Reader face', (.27,-.56,.836), (.26,.22,.024), m['ink'], .01, root)
        light = box('Scan confirmed',(.27,-.733,.77),(.208,.03,.054),m['green'],.01,root)
        return root, light
    # A visible, countable recording desk instead of a miniature screen in a hand.
    monitor = pivot('Playback monitor', (sign*1.16,-.34,1.26), root)
    box('Monitor case',(0,0,0),(1.36,.12,1.048),m['navy'],.026,monitor)
    box('Monitor screen',(0,-.066,0),(1.29,.019,.98),m['ink'],.009,monitor)
    box('Console', (0,-.04,-.59), (1.56,.77,.12),m['wood'],.02,monitor)
    for k in (-.53,.53):
        box('Console foot', (k,0,-.958),(.13,.39,.656),m['slate'],.02,monitor)
    # Old jobs did not store the count. New unnumbered readouts use a single waveform.
    count = b.get('quantity', 9)
    spacing = min(.16, .9/(count or 1))
    for i in range(count or 1):
        z = spacing*((count or 1)/2 - .5 - i)
        if count:
            label(str(i+1),(-.56,-.097,z),min(.072,spacing*.8),m['white'],monitor)
        for j in range(12):
            box('Audio track',(-.44+j*.075,-.084,z),(.062,.015,spacing*(.25+.52*abs(math.sin((i+2)*(j+.3))))),
                m['blue'] if i%2 else m['teal'], .002,monitor)
        if 'door' in shot['text'].lower():
            box('Closed door',(.52,-.095,z),(.061,.02,spacing*.81),m['orange'],.004,monitor)
            box('Knob',(.536,-.111,z),(.015,.015,.015),m['white'],.002,monitor)
    playhead = box('Playback cursor',(0,-.109,0),(.014,.012,.93),m['white'],.002,monitor)
    return monitor, playhead


def play_action(equipment, actor, shot, t, frame, frames):
    prop, target = equipment
    gesture = shot['blocking']['gesture']
    if gesture in ('pull_chair','deposit','chess','piano'):
        sign = -1 if shot['actor']=='left' else 1
        u = ease_between(t,.22,.74)
        if gesture == 'pull_chair':
            prop.location.y = .12 - .64*u
            prop.rotation_euler.z = sign*.26*u
        if gesture == 'chess':
            target.location = shot['_piece_start'].copy()
            travel = (1-u) if shot['_placing'] else u
            target.location.y -= .26*travel
            if shot['_piece_start'].x > .25:
                target.location.x -= .13*travel
            target.location.z = .761 + .074*math.sin(math.pi*u)
        if gesture == 'piano':
            for idx, keycap in enumerate(target):
                phase = int(t*9) + (3 if idx>8 else 0)
                hit = idx == (phase*3)%7 + (9 if idx>8 else 1)
                keycap.location.z = .69 - (.018*abs(math.sin(math.pi*t*9)) if hit else 0)
                key(keycap,frame,'location')
        bpy.context.view_layer.update()
        hands = (0,1) if gesture=='piano' else (int(sign>0) if gesture=='pull_chair' else 1,)
        for hand in hands:
            if gesture == 'piano':
                point = prop.matrix_world @ Vector(((-.27 if not hand else .27)+.124*math.sin(t*math.tau*2+hand),
                                                    -.392, .793+.053*math.cos(math.pi*t*9+math.pi*hand)))
            else:
                point = target.matrix_world.translation + Vector((0,0,.137 if gesture=='chess' else 0))
            reach_with_arm(actor,hand,point,1. if gesture=='piano' else ease_between(t,.02,.22)*(1-ease_between(t,.74,.95)))
            key(actor[7][hand],frame,'rotation_euler')
            key(actor[8][hand],frame,'rotation_euler')
        return
    if gesture in ('count_doors','window'):
        return
    if gesture == 'readout':
        target.location.x = -.474 + .918*t
        key(target, frame, 'location')
        return
    if gesture == 'scan':
        target.scale = (1,1,1) if t > .47 else (.001,)*3
        key(target, frame, 'scale')
        return
    if gesture == 'swing_door':
        sign = -1 if shot['actor']=='left' else 1
        prop.rotation_euler.z = -sign*.85*(1-ease_between(t,.16,.68))
        key(prop, frame, 'rotation_euler')
        bpy.context.view_layer.update()
        i = int(sign>0)
        reach_with_arm(actor, i, target.matrix_world.translation, ease_between(t,.05,.22)*(1-ease_between(t,.72,.94)))
        key(actor[7][i],frame,'rotation_euler')
        key(actor[8][i],frame,'rotation_euler')
        return
    bpy.context.view_layer.update()
    for i in range(2):
        # Alternate left and right hits at 120 bpm, with a shorter downward stroke.
        phase = ((frame-1)/30 + i*.5) % 1
        lift = math.sin(math.pi*phase) ** .7
        contact = Vector((.295*(2*i-1),-.31, .832+lift*.295))
        reach_with_arm(actor,i,prop.matrix_world @ contact,1.)
        key(actor[7][i],frame,'rotation_euler')
        key(actor[8][i],frame,'rotation_euler')
    bpy.context.view_layer.update()
    for i, hand in enumerate(actor[9]):
        end = prop.matrix_world @ Vector((.295*(2*i-1),-.61,.728))
        direction = end-hand.matrix_world.translation
        # During the upswing the tip arcs up rather than staying pinned on the head.
        direction.z += .52 * math.sin(math.pi * (((frame-1)/30+i*.5)%1)) ** .7
        hand.rotation_euler = (hand.parent.matrix_world.to_quaternion().inverted() @ direction.to_track_quat('-Y','Z')).to_euler()
        key(hand,frame,'rotation_euler')


if __name__ == '__main__':
    main(json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8')))

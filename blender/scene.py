"""Original ShortForge miniature sets and deterministic shot animation."""

import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector


def material(name, color, metallic=0, roughness=.42, glow=0, subsurf=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Emission Color'].default_value = (*color, 1)
    bsdf.inputs['Emission Strength'].default_value = glow
    if subsurf and 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = subsurf
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = .025
    return m


def place(obj, where, parent=None):
    obj.parent = parent
    obj.location = where
    return obj


def pivot(name, where, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    return place(obj, where, parent)


def box(name, p, d, mat, bevel=.035, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = name
    for vertex in obj.data.vertices:
        vertex.co = Vector(tuple(vertex.co[i] * d[i] for i in range(3)))
    if bevel:
        modifier = obj.modifiers.new('Molded edge', 'BEVEL')
        modifier.width = bevel
        modifier.segments = 2
        obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
    obj.data.materials.append(mat)
    return place(obj, p, parent)


def ellipsoid(name, p, d, mat, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1)
    obj = bpy.context.object
    obj.name = name
    obj.scale = d
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return place(obj, p, parent)


def disk(name, p, radius, depth, mat, parent=None, front=False, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth)
    obj = bpy.context.object
    obj.name = name
    if front:
        obj.rotation_euler.x = math.pi / 2
    obj.data.materials.append(mat)
    return place(obj, p, parent)


def cone(name, p, radius, depth, mat, parent=None, vertices=24):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=.002, depth=depth)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return place(obj, p, parent)


def torus(name, p, major_r, minor_r, mat, parent=None, front=False):
    bpy.ops.mesh.primitive_torus_add(major_radius=max(.01, major_r), minor_radius=max(.004, minor_r))
    obj = bpy.context.object
    obj.name = name
    if front:
        obj.rotation_euler.x = math.pi / 2
    obj.data.materials.append(mat)
    return place(obj, p, parent)


def decal_glyph(kind, p, scale, mat, parent=None):
    """Build crisp 3D surface strokes for drawn edits (e.g. smiley face on a lunch bag, heart, cross, crack)."""
    root = pivot(f'Decal {kind}', p, parent)
    s = max(.045, scale)
    stroke = max(.009, s * .135)
    if kind == 'smiley':
        for sx in (-1, 1):
            ellipsoid(f'Smiley eye {sx}', (sx * s * .34, -.010, s * .24), (stroke * .9, stroke * .7, stroke * 1.1), mat, root)
        pts = [(s * .50 * math.cos(a), -.010, -s * .06 - s * .34 * math.sin(a))
               for a in (math.pi * k / 6 for k in range(1, 6))]
        for k in range(len(pts) - 1):
            rod(f'Smiley arc {k}', pts[k], pts[k + 1], stroke, mat, root)
    elif kind == 'heart':
        for sx in (-1, 1):
            ellipsoid('Heart lobe', (sx * s * .24, -.010, s * .18), (s * .26, stroke, s * .26), mat, root)
        c = cone('Heart tip', (0, -.010, -s * .14), s * .42, s * .56, mat, root, vertices=12)
        c.rotation_euler.x = math.pi
        c.scale.y = .15
    elif kind == 'cross':
        rod('Cross a', (-s * .42, -.010, -s * .42), (s * .42, -.010, s * .42), stroke * 1.1, mat, root)
        rod('Cross b', (-s * .42, -.010, s * .42), (s * .42, -.010, -s * .42), stroke * 1.1, mat, root)
    elif kind == 'check':
        rod('Check a', (-s * .45, -.010, -.02 * s), (-s * .10, -.010, -s * .38), stroke * 1.2, mat, root)
        rod('Check b', (-s * .10, -.010, -s * .38), (s * .48, -.010, s * .42), stroke * 1.2, mat, root)
    elif kind == 'star':
        for k in range(5):
            ang = math.tau * k / 5
            rod(f'Star {k}', (0, -.010, 0), (s * .52 * math.sin(ang), -.010, s * .52 * math.cos(ang)), stroke, mat, root)
    elif kind == 'arrow':
        rod('Arrow shaft', (0, -.010, -s * .45), (0, -.010, s * .35), stroke, mat, root)
        cone('Arrow tip', (0, -.010, s * .42), s * .28, s * .30, mat, root, vertices=12).scale.y = .2
    elif kind == 'crack':
        pts = [(0, -.010, s * .5), (-s * .18, -.010, s * .15), (s * .14, -.010, -s * .12), (-s * .10, -.010, -s * .5)]
        for k in range(len(pts) - 1):
            rod(f'Crack {k}', pts[k], pts[k + 1], stroke * .85, mat, root)
    return root


def label(body, p, size, mat, parent=None):
    curve = bpy.data.curves.new(body, 'FONT')
    curve.body = body
    curve.size = size
    curve.align_x = 'CENTER'
    curve.align_y = 'CENTER'
    curve.extrude = .0015
    obj = bpy.data.objects.new(body, curve)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler.x = math.pi / 2
    obj.data.materials.append(mat)
    return place(obj, p, parent)


def rod(name, a, b, width, mat, parent=None):
    a, b = Vector(a), Vector(b)
    difference = b - a
    obj = box(name, (a + b) / 2, (width, width, difference.length), mat, width / 4, parent)
    obj.rotation_euler = difference.to_track_quat('Z', 'Y').to_euler()
    return obj


def palette():
    return {
        'ink': material('Inky blue', (.024, .042, .077)),
        'slate': material('Charcoal enamel', (.055, .095, .12), .25),
        'cream': material('Warm porcelain', (.86, .76, .56)),
        'white': material('Ivory', (.93, .91, .78)),
        'brass': material('Brushed bronze', (.54, .24, .072), .52),
        'orange': material('Burnished coral', (.70, .142, .048)),
        'red': material('Berry red', (.47, .056, .067)),
        'mint': material('Petrol enamel', (.033, .31, .29), .1),
        'fern': material('Fern leaves', (.094, .34, .184)),
        'pool': material('Turquoise glass', (.038, .49, .69), .05, .31, .25),
        'light': material('Apricot lamp', (1, .52, .17), 0, .4, 2.2),
        'aqua': material('Aqua indicator', (.035, .83, .73), 0, .4, 3.1),
        'wood': material('Rosewood', (.22, .084, .055)),
        'sand': material('Clay mesh', (.53, .33, .24)),
        'plum': material('Oxide violet', (.19, .092, .22)),
    }


def character(side, m):
    left = side == 'left'
    x = -.64 if left else .65
    skin = material(f'{side} face', (.66, .337, .198) if left else (.61, .389, .26))
    hair = material(f'{side} hair', (.084, .033, .045) if left else (.22, .13, .085))
    coat = m['orange'] if left else m['mint']
    root = pivot(side, (x, 0, 0))
    for s in (-1, 1):
        leg_x = s * .136
        box('Trouser leg', (leg_x, 0, .34), (.235, .25, .47), m['ink'], .045, root)
        box('Boot', (leg_x, -.06, .10), (.245, .38, .19), m['slate'], .048, root)
        box('Boot sole', (leg_x, -.066, .037), (.249, .38, .073), m['cream'], .018, root)
        box('Boot eyelet', (leg_x, -.236, .12), (.095, .014, .028), m['brass'], .005, root)
    torso = pivot('Body', (0, 0, .53), root)
    box('Tailored canvas coat', (0, 0, .296), (.66, .37, .64), coat, .085, torso)
    box('Hem', (0, 0, .04), (.612, .36, .105), coat, .036, torso)
    box('Contrast placket', (0, -.192, .29), (.064, .032, .545), m['ink'], .015, torso)
    for z in (.13, .25, .37):
        disk('Rivet button', (.012, -.216, z), .019, .013, m['brass'], torso, front=True, vertices=12)
    for s in (-1, 1):
        collar = box('Turned collar', (s * .126, -.151, .568), (.20, .22, .085), m['cream'], .025, torso)
        collar.rotation_euler.y = s * .34
        box('Patch pocket', (s * .194, -.193, .174), (.16, .03, .13), coat, .018, torso)
        box('Pocket welt', (s * .194, -.215, .239), (.15, .018, .024), m['ink'], .007, torso)
    disk('Enamel pin', ((-.2 if left else .19), -.216, .438), .048, .025, m['light'] if left else m['brass'], torso, front=True, vertices=12)
    if left:
        strap = box('Satchel strap', (.04, -.219, .311), (.073, .037, .612), m['wood'], .014, torso)
        strap.rotation_euler.y = -.62
        box('Courier satchel', (-.30, .065, .115), (.28, .29, .32), m['wood'], .053, torso)
        box('Satchel flap', (-.304, -.084, .202), (.25, .047, .14), m['sand'], .027, torso)
    else:
        box('Name plate', (-.143, -.218, .43), (.18, .021, .053), m['brass'], .012, torso)
    head = pivot('Head', (0, -.006, .674), torso)
    disk('Neck', (0, 0, .004), .13, .24, skin, head, vertices=16)
    box('Beveled face', (0, -.012, .23), (.544, .454, .471), skin, .109, head)
    for s in (-1, 1):
        ellipsoid('Ear', (s * .269, -.018, .22), (.059, .068, .085), skin, head)
        if not left:
            disk('Brass earring', (s * .285, -.066, .167), .031, .017, m['brass'], head, front=True)
    if left:
        box('Side-swept crown', (0, .019, .462), (.58, .50, .212), hair, .092, head)
        tuft = box('Side-swept fringe', (.054, -.205, .418), (.50, .123, .144), hair, .054, head)
        tuft.rotation_euler.y = -.19
        box('Sideburn', (-.241, -.032, .356), (.10, .303, .14), hair, .045, head)
    else:
        box('Silver bob', (0, .135, .243), (.566, .24, .482), hair, .10, head)
        disk('Work cap crown', (0, .015, .47), .304, .139, m['plum'], head, vertices=20)
        box('Cap brim', (0, -.172, .417), (.61, .36, .084), m['plum'], .041, head)
        box('Cap band', (0, -.263, .475), (.34, .044, .052), m['cream'], .014, head)
    brows, eyes, pupils = [], [], []
    for s in (-1, 1):
        ex = s * .115
        eyes.append(ellipsoid('Eye white', (ex, -.242, .269), (.058, .021, .052), m['white'], head))
        pupils.append(ellipsoid('Pupil', (ex + .012, -.263, .268), (.026, .014, .036), m['ink'], head))
        ellipsoid('Catchlight', (ex + .02, -.276, .284), (.008, .006, .009), m['white'], head)
        brows.append(box('Expressive brow', (ex, -.247, .348), (.103, .028, .032), hair, .012, head))
        ellipsoid('Cheek', (ex * 1.63, -.244, .185), (.033, .009, .019), m['sand'], head)
    box('Nose', (0, -.252, .213), (.062, .058, .06), skin, .024, head)
    mouth = ellipsoid('Mouth', (0, -.242, .133), (.073, .018, .014), m['ink'], head)
    arms, elbows = [], []
    for s in (-1, 1):
        shoulder = pivot('Shoulder', (s * .356, .007, .522), torso)
        shoulder.rotation_euler.y = -s * .12
        box('Upper sleeve', (0, 0, -.15), (.219, .29, .34), coat, .05, shoulder)
        elbow = pivot('Elbow', (0, 0, -.296), shoulder)
        box('Lower sleeve', (0, 0, -.098), (.193, .25, .249), coat, .044, elbow)
        box('Contrast cuff', (0, 0, -.194), (.191, .251, .072), m['ink'], .022, elbow)
        box('Mitten', (0, -.003, -.26), (.164, .191, .157), skin, .053, elbow)
        arms.append(shoulder)
        elbows.append(elbow)
    return root, torso, head, brows, eyes, pupils, mouth, arms, elbows


def plant(p, m, rng, height=.72):
    x, y, z = p
    disk('Terracotta pot', (x, y, z + .14), .21, .28, m['sand'], vertices=10)
    disk('Pot lip', (x, y, z + .26), .23, .06, m['orange'], vertices=10)
    disk('Soil', (x, y, z + .294), .184, .014, m['wood'], vertices=12)
    for i in range(7):
        a = i * 2.4
        dx, dy = math.cos(a), math.sin(a)
        tip = x + dx * .27, y + dy * .25, z + rng.uniform(.63, .99) * height + .23
        rod('Leaf stem', (x, y, z + .29), tip, .024, m['fern'])
        leaf = ellipsoid('Broad leaf', tip, (.106, .049, .19), m['fern'] if i % 2 else m['mint'])
        leaf.rotation_euler = (dy * .6, dx * .7, a)


def station(m, rng):
    box('Limestone facade', (0, 2.25, 1.82), (10, .26, 3.64), m['sand'])
    for ix in range(-3, 4):
        x = ix * 1.65
        box('Turquoise inset', (x, 2.108, 1.63), (1.5, .10, 2.8), m['mint'])
        box('Window casing', (x, 2.03, 1.71), (1.25, .15, 1.88), m['ink'])
        box('Ticket office glazing', (x, 1.944, 1.71), (1.10, .025, 1.70), m['pool'])
        for z in (1.14, 1.72, 2.27):
            box('Window crossbar', (x, 1.915, z), (1.12, .045, .054), m['cream'])
        box('Window mullion', (x, 1.908, 1.73), (.052, .048, 1.71), m['cream'])
        box('Window sill', (x, 1.92, .775), (1.33, .28, .105), m['cream'])
        box('Cast pillar', (x + .82, 1.88, 1.76), (.125, .30, 3.52), m['ink'])
        for z in (.23, 2.91, 3.32):
            box('Pillar cap', (x + .82, 1.85, z), (.20, .37, .11), m['brass'])
    box('Cornice', (0, 1.98, 3.31), (10.4, .60, .27), m['ink'])
    box('Upper facade', (0, 2.37, 4.1), (12, .24, 1.61), m['ink'])
    for i in range(-5, 6):
        x = i * 1.07
        box('Attic window surround', (x, 2.216, 4.02), (.79, .09, .88), m['wood'])
        box('Attic glazing', (x, 2.164, 4.02), (.65, .019, .73), m['brass'] if i % 3 else m['pool'])
        for dx in (-.205, 0, .205):
            box('Upper mullion', (x + dx, 2.135, 4.02), (.019, .026, .72), m['ink'], .005)
        for z in (3.84, 4.14):
            box('Upper crossbar', (x, 2.135, z), (.65, .026, .024), m['ink'], .005)
    box('Station name board', (0, 1.61, 3.23), (2.51, .145, .47), m['ink'], .06)
    label('ALDER STATION', (0, 1.53, 3.245), .195, m['cream'])
    disk('Clock casing', (0, 1.88, 2.63), .34, .14, m['brass'], front=True)
    disk('Clock face', (0, 1.796, 2.63), .299, .035, m['cream'], front=True)
    for i in range(12):
        a = i * math.pi / 6
        x, z = .25 * math.sin(a), 2.63 + .25 * math.cos(a)
        hand = box('Clock index', (x, 1.773, z), (.018, .014, .052), m['ink'], .004)
        hand.rotation_euler.y = a
    rod('Minute hand', (0, 1.758, 2.63), (.023, 1.758, 2.844), .026, m['ink'])
    rod('Hour hand', (0, 1.754, 2.63), (-.131, 1.754, 2.646), .031, m['ink'])
    for x in (-2.14, 2.17):
        box('Bench plank', (x, 1.28, .47), (1.09, .44, .10), m['wood'])
        box('Bench back', (x, 1.46, .70), (1.09, .09, .25), m['wood'])
        for dx in (-.41, .41):
            box('Bench frame', (x + dx, 1.28, .23), (.08, .38, .47), m['ink'])
    plant((-1.48, 1.2, 0), m, rng)
    plant((1.55, 1.13, 0), m, rng)
    for x in (-2.7, 2.7):
        rod('Pendant cable', (x, 1.27, 2.88), (x, 1.27, 3.50), .032, m['ink'])
        disk('Pendant shade', (x, 1.28, 2.92), .23, .127, m['brass'])
        disk('Pendant bulb', (x, 1.28, 2.826), .158, .083, m['light'])
    box('Platform coping', (0, -1.76, -.01), (10, .25, .21), m['cream'])
    for x in range(-20, 21):
        box('Rail sleeper', (x * .27, -2.42, -.22), (.132, .91, .09), m['wood'], .012)
    for y in (-2.75, -2.1):
        box('Brushed rail', (0, y, -.153), (12, .072, .127), m['slate'], .018)


def departing_car(m, frames):
    train = pivot('Departing carriage', (-5.5, -2.46, -.15))
    box('Enamel carriage body', (0, 0, .48), (3.22, .65, .77), m['red'], .095, train)
    box('Carriage roof', (0, 0, .85), (3.32, .68, .17), m['ink'], .076, train)
    for z in (.29, .72):
        box('Carriage pinstripe', (0, .331, z), (3.03, .022, .037), m['brass'], .006, train)
        box('Carriage pinstripe', (0, -.331, z), (3.03, .022, .037), m['brass'], .006, train)
    for x in (-1.19, -.59, .01, .61, 1.21):
        for y in (-.338, .338):
            box('Amber carriage window', (x, y, .566), (.411, .03, .25), m['light'], .038, train)
    for x in (-1.06, 1.06):
        for y in (-.26, .26):
            disk('Carriage wheel', (x, y, .142), .165, .12, m['ink'], train, front=True, vertices=20)
    for time, x in ((0, -5.25), (.28, -.72), (.64, 5.2)):
        train.location.x = x
        key(train, round(1 + time * (frames - 1)), 'location')


def roof(m, rng):
    sky = material('Dusk cyclorama', (.20, .11, .29), glow=.28)
    box('Dusk', (0, 6.5, 4), (28, .2, 11), sky)
    disk('Low orange sun', (2.25, 6.34, 3.39), .82, .025, m['light'], front=True, vertices=48)
    for i in range(23):
        x = (i - 11) * .51
        h = rng.uniform(.7, 3.0)
        y = 4.15 + rng.random()
        b = m['plum'] if i % 2 else m['slate']
        box('Rooftop skyline', (x, y, h / 2), (.47, .73, h), b)
        for level in range(1, int(h / .26)):
            for dx in [-.115, .115]:
                if rng.random() < .72:
                    box('Lit apartment', (x + dx, y - .37, level * .26), (.10, .021, .072), m['light'], .005)
    box('Rooftop parapet', (0, 1.64, .27), (9, .25, .55), m['red'])
    box('Parapet coping', (0, 1.64, .56), (9, .33, .12), m['cream'])
    for x in (-2.20, 1.37):
        box('Painted planter', (x, 1.02, .20), (1.07, .47, .41), m['mint'], .055)
        for i in range(3):
            plant((x + (i - 1) * .35, 1.02, .26), m, rng, .65)
    for x in (-2.7, 2.25):
        disk('Steel pole', (x, 1.28, 1.42), .051, 2.84, m['slate'], vertices=12)
        ellipsoid('Festoon globe', (x, 1.28, 2.85), (.105, .105, .13), m['light'])
    for i in range(12):
        x = -2.70 + i * .45
        z = 2.85 - .4 * math.sin(math.pi * i / 11)
        ellipsoid('Festoon bulb', (x, 1.28, z), (.052, .052, .071), m['light'])
        if i:
            rod('Festoon wire', (x - .45, 1.28, previous_z + .07), (x, 1.28, z + .07), .017, m['ink'])
        previous_z = z


def archive(m, rng):
    box('Archive wall', (0, 2.56, 1.86), (9, .24, 3.72), m['plum'])
    colors = ['cream', 'orange', 'mint', 'red', 'pool', 'plum']
    for j in range(-2, 3):
        x = j * 1.34
        box('Shelf cabinet', (x, 2.27, 1.55), (1.26, .44, 3.10), m['wood'])
        for i in range(4):
            z = .37 + i * .68
            box('Shelf bay', (x, 2.033, z + .275), (1.132, .08, .55), m['ink'])
            box('Brass shelf lip', (x, 1.99, z), (1.25, .145, .064), m['brass'])
            for n in range(8):
                xx = x + (n - 3.5) * .134
                h = rng.uniform(.25, .46)
                box('Book spine', (xx, 1.967, z + .035 + h / 2), (.112, .17, h), m[rng.choice(colors)], .012)
                box('Spine tooling', (xx, 1.87, z + .10), (.085, .018, .023), m['brass'], .004)
    for x in (-1.78, 1.75):
        plant((x, 1.1, 0), m, rng)
    for x in (-2.85, 2.87):
        box('Archive column', (x, 1.75, 1.7), (.20, .29, 3.4), m['sand'])
        ellipsoid('Wall lamp', (x, 1.51, 2.66), (.18, .10, .33), m['light'])


def set_dressing(setting, m, rng):
    box('Seamless floor', (0, 0, -.195), (200, 200, .18), m['slate'], 0)
    floor = m[{'station': 'sand', 'roof': 'plum', 'archive': 'wood'}[setting]]
    box('Stage subfloor', (0, .39, -.08), (10, 4.22, .14), floor)
    for ix in range(-8, 9):
        for iy in range(-2, 4):
            if setting == 'station' and iy == -2:
                continue
            box('Inlaid floor tile', (ix * .54 + .27 * (iy % 2), iy * .50 + .07, -.026), (.524, .482, .051), floor, .011)
    {'station': station, 'roof': roof, 'archive': archive}[setting](m, rng)


def counter(setting, sign, m):
    color = m[{'station': 'mint', 'roof': 'red', 'archive': 'plum'}[setting]]
    box('Service cabinet', (0, -.17, .46), (.60, .51, .90), color, .067)
    box('Countertop', (0, -.175, .91), (.74, .60, .128), m['wood'], .051)
    box('Brass kick plate', (0, -.431, .14), (.52, .042, .12), m['brass'], .019)
    box('Inlaid sign', (0, -.435, .67), (.50, .045, .212), m['ink'], .021)
    label(sign, (0, -.46, .673), min(.091, .53 / max(3, len(sign))), m['cream'])
    for x in (-.215, .215):
        disk('Sign corner rivet', (x, -.466, .715), .013, .014, m['brass'], front=True, vertices=12)
    disk('Status lamp base', (0, -.391, 1.004), .053, .043, m['brass'], vertices=16)
    ellipsoid('Status lamp', (0, -.391, 1.035), (.038, .038, .025), m['aqua'])


def make_prop(kind, m):
    p = pivot(kind, (0, -.08, 1.06))
    wings = []
    if kind == 'bird':
        ellipsoid('Tin bird body', (0, .014, .082), (.139, .099, .095), m['pool'], p)
        ellipsoid('Tin bird head', (.114, -.005, .153), (.071, .067, .067), m['pool'], p)
        disk('Button eye', (.13, -.068, .165), .019, .01, m['ink'], p, front=True, vertices=12)
        beak = box('Folded beak', (.18, .002, .133), (.079, .068, .042), m['brass'], .015, p)
        beak.rotation_euler.y = .20
        for s in (-1, 1):
            wing = pivot('Wing hinge', (-.019, s * .061, .09), p)
            ellipsoid('Embossed tin wing', (-.035, s * .048, 0), (.115, .055, .044), m['mint'], wing)
            wings.append(wing)
        for x in (-.039, .041):
            rod('Tiny bird foot', (x, -.037, .082), (x + .029, -.05, -.025), .02, m['brass'], p)
        box('Tail feather', (-.145, .018, .105), (.12, .061, .032), m['brass'], .014, p).rotation_euler.y = .48
    elif kind == 'ticket':
        obj = box('Ivory rail ticket', (0, 0, .011), (.385, .075, .196), m['cream'], .019, p)
        obj.rotation_euler.x = -.38
        label('2 HOME', (0, -.052, .022), .062, m['ink'], p)
        for x in (-.148, .148):
            for z in (-.056, -.022, .012, .046):
                disk('Perforation', (x, -.046, z), .009, .006, m['brass'], p, front=True, vertices=8)
    elif kind in ('parcel', 'book'):
        book = kind == 'book'
        box(kind, (0, 0, .053), (.36, .24, .176), m['plum'] if book else m['sand'], .029, p)
        box('Pages' if book else 'Paper seal', (0, -.124, .056), (.294, .018, .121), m['cream'], .012, p)
        box('Spine' if book else 'Belly band', (0, -.139, .067), (.048, .018, .134), m['brass'], .008, p)
    elif kind == 'cloud':
        for i, (x, y, z) in enumerate(((-.10, 0, .06), (0, .03, .08), (.10, 0, .034), (-.025, .017, .155))):
            ellipsoid('Cloud puff', (x, y, z), (.112, .094, .095), m['white'] if i != 2 else m['pool'], p)
        for i in range(3):
            ellipsoid('Suspended raindrop', ((i - 1) * .072, 0, -.032 - (i % 2) * .027), (.012, .014, .025), m['aqua'], p)
    elif kind == 'bell':
        disk('Service bell base', (0, 0, .005), .142, .034, m['wood'], p)
        ellipsoid('Brass bell dome', (0, 0, .055), (.112, .112, .093), m['brass'], p)
        disk('Brass bell plunger', (0, 0, .163), .034, .047, m['cream'], p, vertices=16)
    return p, wings


def area(name, where, target, watts, color, size):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = watts
    data.color = color
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = where
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


CAMERAS = {
    'wide': ((2.92, -7.65, 3.78), (0, .25, 1.38), 54),
    'two': ((.17, -5.32, 2.16), (0, .03, 1.28), 45),
    'left': ((-1.51, -3.82, 1.94), (-.58, -.01, 1.37), 61),
    'right': ((1.59, -3.97, 1.90), (.58, 0, 1.38), 61),
    'insert': ((.73, -2.55, 1.99), (0, -.11, 1.04), 71),
    'overhead': ((1.6, -5.20, 5.63), (0, .15, 1.03), 49),
}


def key(obj, frame, *channels):
    for channel in channels:
        obj.keyframe_insert(channel, frame=frame)


def animate_actor(rig, side, shot, frames, energy):
    root, torso, head, brows, eyes, pupils, mouth, arms, elbows = rig
    left = side == 'left'
    direction = 1 if left else -1
    active = shot['speaker'] == side
    acting = shot['actor'] == side
    expression = shot['expression'] if acting else 'neutral'
    action = shot['action'] if acting else 'idle'
    for frame in range(1, frames + 1, 2):
        t = (frame - 1) / max(1, frames - 1)
        wave = math.sin(t * math.tau)
        emphasis = math.sin(math.pi * t) ** 1.6
        beat = math.sin(t * 11.5) * emphasis
        blink = .12 if (frame % 91) in range(60 if left else 23, 64 if left else 27) else 1
        vocal = energy[frame - 1] if active else 0
        root.rotation_euler.z = direction * (.20 + .14 * emphasis)
        torso.rotation_euler.x = -.036 + .044 * wave
        torso.rotation_euler.y = direction * (.025 + (.16 if action == 'celebrate' else .05) * beat)
        head.rotation_euler.x = .03 + (.23 if action == 'nod' else .06) * beat
        if expression == 'surprised':
            head.rotation_euler.x -= .13 * emphasis
        if action == 'ponder':
            head.rotation_euler.x += .18 * emphasis
        head.rotation_euler.z = direction * (.16 + .07 * wave) + (.26 * beat if action == 'shake' else 0)
        for i, (brow, eye, pupil) in enumerate(zip(brows, eyes, pupils)):
            s = 2 * i - 1
            brow.rotation_euler.y = s * {'worried': -.36, 'surprised': .06, 'happy': .13, 'neutral': -.05}[expression]
            brow.location.z = .348 + (.037 if expression == 'surprised' else .013) * emphasis + vocal * .013
            eye.scale.z = .052 * blink * (1.15 if expression == 'surprised' else 1)
            pupil.scale.z = .036 * blink
            pupil.location.x = s * .115 + direction * (.006 + .008 * emphasis)
            key(brow, frame, 'rotation_euler', 'location')
            key(eye, frame, 'scale')
            key(pupil, frame, 'scale', 'location')
        mouth.scale.x = .079 if expression == 'happy' else .063
        mouth.scale.z = .012 + .041 * vocal + (.025 if expression == 'surprised' else .003) * emphasis
        for i, (arm, elbow) in enumerate(zip(arms, elbows)):
            s = 2 * i - 1
            inner = s == direction
            reach = {'offer': .72, 'press': .69, 'reveal': .46, 'ponder': .27, 'celebrate': .30}.get(action, .13)
            arm.rotation_euler.x = -.11 - reach * emphasis * (1 if inner else .28) + .057 * beat
            arm.rotation_euler.y = -s * (.12 + (.50 if action == 'celebrate' else .075) * emphasis) + (direction * .48 * emphasis if inner and action in ('offer', 'press', 'reveal') else 0)
            elbow.rotation_euler.x = -.13 - (.64 if inner and action != 'idle' else .15) * emphasis + vocal * .07
            key(arm, frame, 'rotation_euler')
            key(elbow, frame, 'rotation_euler')
        key(root, frame, 'rotation_euler')
        key(torso, frame, 'rotation_euler')
        key(head, frame, 'rotation_euler')
        key(mouth, frame, 'scale')


def animate_camera(scene, shot, frames, prop, wings, park_prop):
    data = bpy.data.cameras.new('Cinematic lens')
    data.sensor_fit = 'HORIZONTAL'
    data.lens = CAMERAS[shot['camera']][2]
    cam = bpy.data.objects.new('Shot camera', data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    origin, target, _ = CAMERAS[shot['camera']]
    origin, target = Vector(origin), Vector(target)
    focus = pivot('Focus mark', target)
    data.dof.focus_object = focus
    data.dof.use_dof = shot['camera'] in ('left', 'right', 'insert')
    data.dof.aperture_fstop = 5.6
    for t, frame in ((0, 1), (1, frames)):
        cam.location = origin.lerp(target, .055 * t)
        cam.location.x += (.10 if shot['camera'] != 'insert' else -.08) * t
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        key(cam, frame, 'location', 'rotation_euler')
    for frame in range(1, frames + 1, 2):
        t = (frame - 1) / max(1, frames - 1)
        ease = t * t * (3 - 2 * t)
        if shot['action'] == 'reveal' and shot['prop'] in ('bird', 'cloud'):
            lift = max(0, (ease - .20) / .8)
            prop.location = (.17 * lift, -.085 + .27 * lift, 1.05 + .50 * lift)
            prop.rotation_euler.z = -.27 * lift
            for s, wing in zip((-1, 1), wings):
                wing.rotation_euler.x = s * .8 * math.sin(t * math.tau * 5) * min(1, lift * 3)
                key(wing, frame, 'rotation_euler')
        elif shot['action'] == 'offer' and not park_prop:
            side = -1 if shot['actor'] == 'left' else 1
            prop.location = (side * .27 * (1 - ease), -.13 + .045 * ease, 1.05 + .066 * math.sin(math.pi * t))
        elif shot['prop'] == 'cloud':
            prop.location.z = 1.11 + .035 * math.sin(t * math.tau)
        key(prop, frame, 'location', 'rotation_euler')


def main(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = job['samples']
    scene.render.resolution_x = job['width']
    scene.render.resolution_y = job['height']
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 91
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    world = bpy.data.worlds.new('Ambient world')
    world.use_nodes = True
    world.node_tree.nodes.get('Background').inputs[0].default_value = (.38, .49, .73, 1)
    world.node_tree.nodes.get('Background').inputs[1].default_value = .26
    scene.world = world
    shot = job['shot']
    setting = job['setting']
    m = palette()
    rng = random.Random(job['seed'])
    set_dressing(setting, m, rng)
    counter(setting, shot['sign'], m)
    if setting == 'station' and shot['camera'] == 'wide' and job.get('first', False):
        departing_car(m, job['frames'])
    for side in ('left', 'right'):
        animate_actor(character(side, m), side, shot, job['frames'], job['energy'])
    prop, wings = make_prop(shot['prop'], m)
    animate_camera(scene, shot, job['frames'], prop, wings, shot['camera'] == 'insert')
    key_color = (1, .76, .53) if setting != 'roof' else (1, .49, .44)
    area('Motivated key', (-3.6, -3.8, 5.3), (0, 0, 1), 690, key_color, 4.2)
    area('Window fill', (3.4, -2.1, 3.9), (0, 0, 1), 470, (.48, .74, 1), 4.0)
    area('Edge separation', (1, 2, 4.65), (0, 0, 1), 810, (1, .54, .28), 3.1)
    area('Facade wash', (-2.3, .3, 3.7), (0, 2.3, 1.8), 260, (.47, .72, 1), 3.0)
    area('Foot bounce', (.3, -3, .68), (0, 0, 1.2), 37, (1, .79, .62), 3.0)
    scene.frame_start = job.get('start', 1)
    scene.frame_end = job.get('end', job['frames'])
    scene.render.filepath = str(Path(job['output']) / 'frame-')
    bpy.ops.render.render(animation=True)


if __name__ == '__main__':
    main(json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8')))

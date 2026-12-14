"""Anime only: R15-style avatars (capsule head, anime eyes, chunky limbs) with layered UGC-style hair.
Keeps the lit materials and every animated pivot, so act() and the cameras work unchanged. Classic never imports this."""
import math

import bpy
from mathutils import Vector

from scene import box, ellipsoid, material, torus

FACE = ('Eye white', 'Iris', 'Pupil', 'Upper eyelid', 'Brow', 'Brow outer', 'Mouth', 'Teeth', 'Tear stream',
        'Sweat drop', 'Glass', 'Hair band')
OLD_HAIR = {'Squared curl cap', 'Curl', 'Low ponytail', 'Dark hair', 'Short swept hair', 'Side part', 'Sleek crown',
            'Forehead bangs', 'High ponytail', 'Parted crown', 'Top bun', 'Bob top', 'Bob cheek lock', 'Bob back',
            'Spiky base', 'Hair spike', 'Wild base', 'Wild spike', 'Wild bang', 'Twin crown', 'Twin bangs', 'Twin tail',
            'Slick crown', 'Topknot', 'Shoulder-length back', 'Side lock', 'Center part', 'Hair band', 'Ponytail tie',
            'Tail tie', 'Knot tie'}
HATS = {'cap', 'beanie', 'fedora', 'hood', 'mohawk', 'custom'}
CROWD_HAIR = ('short', 'swept', 'long', 'bob', 'ponytail', 'bun', 'curls', 'spiky', 'topknot', 'twin_tails')
CROWD_COLORS = ('black', 'black', 'brown', 'brown', 'chestnut', 'blonde', 'ash', 'red', 'blue', 'white')
WIDER = {'Upper sleeve': .27, 'Lower sleeve': .25, 'Palm': .17, 'Upper trouser leg': .29, 'Lower trouser leg': .28,
         'Laced boot': .31, 'Boot sole': .315, 'Armband': .285}


def widen(ob, width):
    """Scale a part's mesh across x only, so the animated object transforms are untouched."""
    xs = [v.co.x for v in ob.data.vertices]
    k = width / max(1e-6, max(xs) - min(xs))
    for v in ob.data.vertices:
        v.co.x *= k


def strand(head, mat, root, way, side, length, width, thick=.04, bend=(0, 0, 0), segs=7):
    """One anime hair clump: a flat, lens-shaped ribbon that tapers to a point and curves along bend."""
    root, way, side, bend = Vector(root), Vector(way).normalized(), Vector(side), Vector(bend)
    verts, faces = [], []
    for k in range(segs + 1):
        t = k / segs
        centre = root + way * length * t + bend * length * t * t
        along = (way + bend * 2 * t).normalized()
        across = (side - along * side.dot(along)).normalized()
        normal = along.cross(across)
        w, h = width * (1 - t) ** .8 + .002, thick * (1 - .7 * t)
        for x, y in ((1, 0), (.45, 1), (-.45, 1), (-1, 0), (-.45, -1), (.45, -1)):
            verts.append(centre + across * w * x + normal * h * y)
    for k in range(segs):
        for j in range(6):
            faces.append((k * 6 + j, k * 6 + (j + 1) % 6, (k + 1) * 6 + (j + 1) % 6, (k + 1) * 6 + j))
    faces += [tuple(range(5, -1, -1)), tuple(range(segs * 6, segs * 6 + 6))]
    mesh = bpy.data.meshes.new('Hair clump')
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = True
    ob = bpy.data.objects.new('Hair clump', mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = head
    return ob


def profile(s, d):
    """(radius, z) at arc length s from the crown, on the head capsule pushed out by d."""
    k = .12 + d  # the capsule's rounded edge: radius .12 around (r .148, z .34)
    if s < .148:
        return s, .46 + d
    if s < .148 + k * math.pi / 2:
        u = (s - .148) / k
        return .148 + k * math.sin(u), .34 + k * math.cos(u)
    return .268 + d, .34 - (s - .148 - k * math.pi / 2)


def reach(z, d):
    """Arc length from the crown down to height z."""
    k = .12 + d
    if z >= .34:
        return .148 + k * math.acos(min(1, (z - .34) / k))
    return .148 + k * math.pi / 2 + .34 - z


def smoothstep(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def cap(head, mat, locks, tooth, hairline, d=.05, point=1.3, flare=.02, sweep=0.0, ridge=.012):
    """The hair mass: one shell over the whole skull, split into locks with grooves between them, each lock
    ending in a point. No gaps on the crown or the back. tooth(front) and hairline(front) give each lock's
    length past the hairline and the hairline height; front is 0 at the nape and 1 over the face."""
    rows, sub = 18, 6
    cols = locks * sub
    verts, faces = [(0, -.013, .46 + d)], []
    for j in range(cols):
        a = (j + .5 * sub) / cols * math.tau + math.pi / locks  # a lock centre faces straight forward
        u = ((j % sub) / sub) * 2 - 1  # -1..1 across the lock
        front = (1 - math.cos(a)) / 2
        base = reach(hairline(front), d)
        tip = tooth(front) * (1 - abs(u)) ** point
        for i in range(1, rows + 1):
            t = i / rows
            s = (base + tip) * t
            past = max(0, s - base) / max(1e-6, tooth(front))
            part = smoothstep(.12, base, s)  # a smooth crown; the locks part only toward their ends
            r, z = profile(s, d + .016 * (1 - part) + ridge * (1 - u * u) * (.3 + .7 * part) + flare * past * past)
            turn = a + sweep * front * front * past
            verts.append((r * math.sin(turn), -.013 + r * math.cos(turn), z))
    for j in range(cols):
        n = (j + 1) % cols
        faces.append((0, 1 + n * rows, 1 + j * rows))
        for i in range(rows - 1):
            faces.append((1 + j * rows + i, 1 + n * rows + i, 1 + n * rows + i + 1, 1 + j * rows + i + 1))
    mesh = bpy.data.meshes.new('Hair cap')
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = True
    ob = bpy.data.objects.new('Hair cap', mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = head
    shell = ob.modifiers.new('Hair thickness', 'SOLIDIFY')
    shell.thickness, shell.offset = .035, -1
    return ob


def lerp3(front, back, side, face):
    """A value by direction: back of the head, side, and over the face."""
    return back + (side - back) * smoothstep(0, .5, front) + (face - side) * smoothstep(.55, 1, front)


def hairdo(head, mat, style):
    shine = material('Hair tie', (.85, .72, .30), metallic=.6, roughness=.3)
    line = {'long': lambda f: lerp3(f, .02, .22, .44), 'bob': lambda f: lerp3(f, .05, .18, .44)}.get(
        style, lambda f: lerp3(f, .02, .20, .43))
    if style in ('spiky', 'wild'):
        big = 1.2 if style == 'wild' else 1.0
        cap(head, mat, 11, lambda f: lerp3(f, .14, .12, .15) * big, line, point=1.1, flare=.03 * big)
        spikes = [(-.09, .00, .45, (-.25, .45, 1), .30), (.09, .00, .45, (.25, .45, 1), .30),
                  (0, .05, .47, (0, .55, 1), .34), (-.15, .14, .40, (-.45, .45, .85), .30),
                  (.15, .14, .40, (.45, .45, .85), .30), (0, .20, .38, (0, .55, .85), .30),
                  (-.22, .06, .36, (-.6, .6, .55), .22), (.22, .06, .36, (.6, .6, .55), .22)]
        if style == 'wild':
            spikes += [(-.14, .20, .32, (-.65, .45, .6), .25), (.14, .20, .32, (.65, .45, .6), .25)]
        for x, y, z, way, length in spikes:  # rooted inside the hair mass so each spike grows out of it
            way = Vector(way).normalized()
            strand(head, mat, (x, y - .013, z), way, way.cross(Vector((0, 0, 1))) if abs(way.z) < .99 else (1, 0, 0),
                   length * big, .12, .085, Vector((0, .35, -.25)) * .5)
        return
    if style == 'curls':
        cap(head, mat, 18, lambda f: .05, line, point=.5, ridge=.02)
        for ring, (s_, n) in enumerate(((.10, 4), (.26, 7), (.40, 9), (.54, 10))):
            r, z = profile(s_, .045)
            for k in range(n):
                a = (k + .5 * ring) / n * math.tau
                if ring and math.cos(a) > (.55 if ring < 3 else .2):
                    continue  # the face stays clear
                ellipsoid('Curl puff', (r * math.sin(a), -r * math.cos(a) - .013, z), (.11, .11, .10), mat, head)
        return
    if style == 'long':
        cap(head, mat, 15, lambda f: lerp3(f, .62, .28, .12), line, flare=.10, point=.9)
    elif style == 'bob':
        cap(head, mat, 16, lambda f: lerp3(f, .10, .12, .10), line, point=.6, flare=.03)
    elif style in ('ponytail', 'topknot', 'bun', 'twin_tails'):  # sleek, pulled back
        cap(head, mat, 14, lambda f: lerp3(f, .05, .09, .12), line, ridge=.008, flare=.02)
    else:  # short, swept and the rest
        cap(head, mat, 14, lambda f: lerp3(f, .11, .12, .13), line, flare=.06,
            sweep=.9 if style == 'swept' else 0)
    if style == 'ponytail':
        ellipsoid('Ponytail tie', (0, .33, .40), (.06, .06, .06), shine, head)
        for x, dz in ((-.05, 0), (.05, 0), (0, .025), (-.02, -.02), (.02, -.02)):  # hangs down the back
            strand(head, mat, (x, .35, .40 + dz), (x * 2, .5, -.7), (1, 0, 0), .58, .14, .09, (0, -.2, -.35))
    elif style == 'twin_tails':
        for side in (-1, 1):
            ellipsoid('Tail tie', (side * .30, .10, .40), (.055, .055, .055), shine, head)
            for dy, dx in ((-.03, 0), (.03, 0), (0, .02)):
                strand(head, mat, (side * (.31 + dx), .10 + dy, .40), (side * .45, .12, -1), (0, 1, 0), .52, .15,
                       .10, (side * .18, .05, .05))
    elif style == 'bun':
        ellipsoid('Hair bun', (0, .17, .58), (.14, .14, .13), mat, head)
        ellipsoid('Bun tie', (0, .13, .51), (.08, .05, .04), shine, head)
    elif style == 'topknot':
        ellipsoid('Topknot bun', (0, .06, .62), (.11, .11, .10), mat, head)
        ellipsoid('Topknot tie', (0, .06, .54), (.06, .06, .03), shine, head)


def fit_items(head):
    """Head items were placed on the Classic box head; seat them on the rounder hair instead of inside it."""
    for ob in list(head.children):
        name = ob.name.split('.')[0]
        mat = ob.data.materials[0] if ob.type == 'MESH' and ob.data.materials else None
        if name in ('Headband', 'Goggle strap'):  # a box band hides in round hair: a ring round the hair instead
            z = ob.location.z
            ob.hide_render = True
            band = torus(name, (0, -.013, z), profile(reach(z + .03, .05), .05)[0] + .01, .024, mat, head)
            band.scale.z, band.rotation_euler.x = 1.4, -.2  # a sports band: low on the brow, up behind the crown
        elif name == 'Headband tail':
            ob.location.y += .07
        elif name in ('Goggle rim', 'Goggle lens'):
            ob.location.y -= .07
        elif name == 'Circlet':
            ob.scale = (1.04, 1.04, 1)
        elif name == 'Circlet gem':
            ob.location.y -= .02
        elif name == 'Earpiece':
            ob.location.x *= 1.25
        elif name in ('Mic boom', 'Mic tip'):
            ob.location.x += .04
        elif name == 'Cap crown':  # a rounded crown over the hair, not a box floating on it
            ob.hide_render = True
            ellipsoid('Cap crown', (0, -.013, .43), (.35, .35, .17), mat, head)
        elif name == 'Cap bill':
            ob.location.y, ob.location.z = -.37, .45


def lash(eye, mat, side):
    """An anime upper lash on the eye white: it rides the eye's own scale, so blinks and wide eyes carry it."""
    sx, sy, sz = eye.scale
    w, h = .0775 + .006, .0864 + .002
    verts = []
    for k in range(13):
        th = math.radians(8 + 164 * k / 12)
        x, z = w * math.cos(th), h * math.sin(th)
        outer = max(0, x * side) / w  # thicker toward the outer corner
        thick = .008 + .010 * outer
        verts += [(x, -.022, z - .002), (x * 1.04 + side * .012 * outer ** 3, -.022, z + thick)]
    faces = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(12)]
    mesh = bpy.data.meshes.new('Lash ink')
    mesh.from_pydata([(x / sx, y / sy, z / sz) for x, y, z in verts], [], faces)
    mesh.materials.append(mat)
    ob = bpy.data.objects.new('Lash ink', mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = eye


def sparkle(pupil, mat):
    """The white catch-light that makes anime eyes read as alive; it rides the pupil through blinks and glances."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=1)
    dot = bpy.context.object
    dot.name = 'Eye sparkle'
    dot.data.materials.append(mat)
    dot.parent, dot.location, dot.scale = pupil, (.55, -1.3, .75), (.6, .5, .5)


def avatarize(rig, look):
    """Turn the block figure into a rounded avatar wearing the universe's hair."""
    _, torso, head, eyes, pupils, brows, mouth, arms, elbows, hands, legs, feet, knees = rig
    style = (look or {}).get('silhouette') or 'long'
    hair = None
    for ob in list(head.children):
        name = ob.name.split('.')[0]
        if name == 'Block-shaped face':
            skin = ob.data.materials[0]
            bpy.data.objects.remove(ob)
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=.268, depth=.47)
            capsule = bpy.context.object
            capsule.name = 'Avatar head'
            bevel = capsule.modifiers.new('Rounded head', 'BEVEL')
            bevel.width, bevel.segments, bevel.limit_method = .12, 5, 'ANGLE'
            for face in capsule.data.polygons:
                face.use_smooth = True
            capsule.data.materials.append(skin)
            capsule.parent, capsule.location = head, (0, -.013, .225)
        elif name.startswith(('Glass', 'Glasses')) and (look or {}).get('anime_hair'):
            ob.hide_render = True  # Classic bob and bun bring glasses; an anime model wears only its own item
        elif name in ('Ear', 'Nose', 'Lower eyelid'):
            ob.hide_render = True
        elif style not in HATS and name in OLD_HAIR:
            if name not in ('Hair band', 'Ponytail tie', 'Tail tie', 'Knot tie'):
                hair = hair or ob.data.materials[0]
            ob.hide_render = True
        elif name.startswith(FACE):
            ob.location.y -= .032  # sit the face on the rounder, deeper head
    ink = material('Lash ink', (.02, .018, .03), roughness=.6)
    catch = material('Eye catch-light', (1, 1, 1), roughness=.2, glow=1.5)
    centers = [ob.location.copy() for ob in head.children if ob.name.startswith('Eye white')]
    for ob in head.children:  # tall anime eyes, baked into the mesh: blinks key the object scale absolutely
        name = ob.name.split('.')[0]
        if name.startswith('Glass ') and centers:  # frames and rims grow with the eye they surround
            c = min(centers, key=lambda p: abs(p.x - ob.location.x))
            ob.location.x = c.x + (ob.location.x - c.x) * 1.25
            ob.location.z = c.z + (ob.location.z - c.z) * 1.6
        if name in ('Eye white', 'Iris', 'Pupil', 'Glass frame', 'Glass rim h', 'Glass rim v'):
            for v in ob.data.vertices:
                v.co.x *= 1.25
                v.co.z *= 1.65 if name in ('Iris', 'Pupil') else 1.6
        elif name == 'Upper eyelid':
            ob.hide_render = True  # the lash rides the eye instead; a skin lid across the iris read as sleepy
        elif name in ('Brow', 'Brow outer'):
            for v in ob.data.vertices:  # brows sit clear of the taller eyes (act keys their location absolutely)
                v.co.z += .036
    for ob in list(head.children):
        if ob.name.startswith('Eye white'):
            lash(ob, ink, 1 if ob.location.x > 0 else -1)
        elif ob.name.startswith('Pupil'):
            sparkle(ob, catch)
    if hair:
        glossy = hair.copy()
        node = glossy.node_tree.nodes.get('Principled BSDF')
        if node:
            node.inputs['Roughness'].default_value = .34
        hairdo(head, glossy, style)
        fit_items(head)
    head.scale *= .9  # less chibi: an R15-like head to body ratio
    for side, leg in zip((-1, 1), legs):
        leg.location.x = side * .152  # R15 legs fill the tapered hips
    for root in (torso, *legs):
        for ob in root.children_recursive:
            width = WIDER.get(ob.name.split('.')[0])
            if width and ob.type == 'MESH':
                widen(ob, width)
    taper(torso)


def taper(torso):
    """A light V taper: full shoulders, narrower waist. Parts stay crisp R15 blocks."""
    for ob in torso.children:  # V taper: full shoulders, narrower waist; shared meshes and tilted parts stay
        if ob.type == 'MESH' and ob.data.users == 1 and not any(ob.rotation_euler):
            for v in ob.data.vertices:
                z = ob.location.z + v.co.z
                v.co.x = (ob.location.x + v.co.x) * (.88 + .12 * min(1, max(0, z / .6))) - ob.location.x

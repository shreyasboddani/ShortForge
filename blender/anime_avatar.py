"""Anime only: R15-style avatars (capsule head, anime eyes, chunky limbs) with layered UGC-style hair.
Keeps the lit materials and every animated pivot, so act() and the cameras work unchanged. Classic never imports this."""
import math

import bpy
from mathutils import Vector

from scene import ellipsoid, material

FACE = ('Eye white', 'Iris', 'Pupil', 'Upper eyelid', 'Brow', 'Brow outer', 'Mouth', 'Teeth', 'Tear stream',
        'Sweat drop', 'Glass', 'Hair band')
OLD_HAIR = {'Squared curl cap', 'Curl', 'Low ponytail', 'Dark hair', 'Short swept hair', 'Side part', 'Sleek crown',
            'Forehead bangs', 'High ponytail', 'Parted crown', 'Top bun', 'Bob top', 'Bob cheek lock', 'Bob back',
            'Spiky base', 'Hair spike', 'Wild base', 'Wild spike', 'Wild bang', 'Twin crown', 'Twin bangs', 'Twin tail',
            'Slick crown', 'Topknot', 'Shoulder-length back', 'Side lock', 'Center part', 'Hair band', 'Ponytail tie',
            'Tail tie', 'Knot tie'}
HATS = {'cap', 'beanie', 'fedora', 'hood', 'mohawk', 'custom'}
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


def crown(head, mat, count, length, width, droop=1.4, flare=-.3, start=0.0, sweep=0.0):
    """Clumps that start at the top of the head and wrap round it, outside the skull, to the nape and ears.
    The front ones stop at the hairline so the fringe and face stay clear. droop < 0 makes them spike upward."""
    for k in range(count):
        a = start + k / count * math.tau
        out = Vector((math.sin(a), math.cos(a), 0))
        front = math.cos(a) < -.55
        reach = (.17 if front else length) * (.88 + .24 * ((k * 7) % 5) / 4)  # uneven lengths look hand-styled
        strand(head, mat, Vector((0, .03, .565)) + out * .11, out + Vector((sweep, 0, .12)),
               (math.cos(a), -math.sin(a), 0), reach, width, .05, out * flare + Vector((0, 0, -droop)))


def fringe(head, mat, xs, lengths, swept=0.0, width=.10):
    """Front bangs from the hairline: short over the eyes, longer framing locks at the sides."""
    for x, length in zip(xs, lengths):
        strand(head, mat, (x, -.2, .53), (x * .9 + swept, -.7, -1), (1, 0, 0), length, width, .04,
               (swept * .5, -.25, 0))


def hairdo(head, mat, style):
    shine = material('Hair tie', (.85, .72, .30), metallic=.6, roughness=.3)
    ellipsoid('Hair crown', (0, .03, .40), (.30, .30, .15), mat, head)
    ellipsoid('Hair back', (0, .10, .31), (.29, .21, .21), mat, head)
    if style == 'curls':
        for k in range(18):
            a = k / 18 * math.tau
            ellipsoid('Curl puff', (.27 * math.sin(a), .25 * math.cos(a) + .03, .41 + .05 * math.cos(a)),
                      (.09, .09, .09), mat, head)
        return
    if style == 'topknot':
        crown(head, mat, 12, .26, .15)
        ellipsoid('Topknot bun', (0, .08, .62), (.11, .11, .10), mat, head)
        ellipsoid('Topknot tie', (0, .08, .55), (.06, .06, .03), shine, head)
        return
    if style in ('spiky', 'wild'):
        big = 1.3 if style == 'wild' else 1.0
        crown(head, mat, 12, .28, .15, start=.26)  # a short base layer, then shonen spikes rising up and back
        for k in range(9):
            a = math.pi * (.35 + 1.3 * k / 8)  # from one side over the back to the other; the face stays clear
            out = Vector((math.sin(a), math.cos(a), 0))
            strand(head, mat, Vector((0, .05, .50)) + out * .16, out * .55 + Vector((0, .25, 1)),
                   (math.cos(a), -math.sin(a), 0), (.30 + .06 * (k % 3)) * big, .12, .05, out * .9 + Vector((0, .5, -.2)))
        fringe(head, mat, (-.2, -.1, 0, .1, .2), (.24, .17, .15, .17, .24), width=.11)
        return
    long = style in ('long', 'twin_tails', 'bob')
    crown(head, mat, 14, .36 if long else .30, .16, start=.22)
    swept = .45 if style == 'swept' else 0
    fringe(head, mat, (-.21, -.11, 0, .11, .21), (.30, .18, .15, .18, .30), swept, .11)
    for side in (-1, 1):  # sidelocks past the ears
        strand(head, mat, (side * .27, -.06, .42), (side * .2, -.15, -1), (0, 1, 0), .44 if long else .27, .10,
               .04, (side * .05, -.1, 0))
    if style in ('long', 'bob'):
        for x in (-.2, -.1, 0, .1, .2):
            strand(head, mat, (x, .24, .40), (x * .6, .25, -1), (1, 0, 0), .72 if style == 'long' else .30, .13,
                   .045, (0, .1, 0))
    elif style == 'ponytail':
        ellipsoid('Ponytail tie', (0, .31, .40), (.06, .06, .06), shine, head)
        for x in (-.04, 0, .04):
            strand(head, mat, (x, .33, .41), (x, .7, -.4), (1, 0, 0), .62, .12, .05, (0, -.3, -.5))
    elif style == 'twin_tails':
        for side in (-1, 1):
            ellipsoid('Tail tie', (side * .30, .08, .44), (.055, .055, .055), shine, head)
            for dy in (-.03, .03):
                strand(head, mat, (side * .32, .08 + dy, .44), (side * .8, 0, .2), (0, 1, 0), .70, .13, .05,
                       (-side * .45, 0, -1.2))
    elif style == 'bun':
        ellipsoid('Hair bun', (0, .18, .56), (.13, .13, .12), mat, head)
        ellipsoid('Bun tie', (0, .14, .50), (.08, .05, .04), shine, head)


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
        elif name in ('Ear', 'Nose', 'Lower eyelid'):
            ob.hide_render = True
        elif style not in HATS and name in OLD_HAIR:
            if name not in ('Hair band', 'Ponytail tie', 'Tail tie', 'Knot tie'):
                hair = hair or ob.data.materials[0]
            ob.hide_render = True
        elif name.startswith(FACE):
            ob.location.y -= .032  # sit the face on the rounder, deeper head
    lash = material('Lash ink', (.02, .018, .03), roughness=.6)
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
            ob.data.materials[0] = lash
            for v in ob.data.vertices:
                v.co.z *= .55
                v.co.x *= 1.2
    if hair:
        glossy = hair.copy()
        node = glossy.node_tree.nodes.get('Principled BSDF')
        if node:
            node.inputs['Roughness'].default_value = .34
        hairdo(head, glossy, style)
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

"""The story's threat, built from the same toy blocks as the cast: a liquid blob, a hulking giant or a beast.

The writer marks the lines that are about the monster (`blocking.creature`): 'attack' looms behind the cast with
glowing eyes and moving limbs, 'still' is the beaten creature turned to stone, rust or ice. It stands at the back
of the set so the people stay in front of it and every wide or low angle shows them against it.
"""

import math

import bpy
from mathutils import Vector

from scene import box, ellipsoid, key, material, pivot, rod, torus

SKINS = {  # body color, metal, roughness, eye/glow color
    'silver': ((.62, .64, .68), .95, .12, (1, .25, .15)),
    'black': ((.025, .022, .035), .1, .55, (.7, .2, 1)),
    'red': ((.42, .05, .03), .2, .45, (1, .55, .1)),
    'blue': ((.14, .34, .62), .3, .2, (.6, .95, 1)),
    'green': ((.1, .36, .12), .1, .35, (.85, 1, .2)),
    'purple': ((.24, .07, .36), .2, .4, (1, .3, .8)),
    'gold': ((.72, .5, .12), .9, .25, (1, .95, .6)),
    'white': ((.78, .8, .84), .1, .4, (.4, .8, 1)),
}
STILL = {'stone': (.36, .35, .33), 'rust': (.42, .19, .07), 'ice': (.62, .78, .9)}


def glow(name, color, power):
    m = material(name, color, 0, .3, power)
    return m


def build(look, state, interior, frames, still_skin='stone', where=(.35, 2.5)):
    """Make the creature and key its motion over the shot. Returns the root object."""
    color, metal, rough, eye = SKINS.get(look.get('color'), SKINS['purple'])
    if state == 'still' and look.get('shape') != 'vortex':
        color, metal, rough = STILL.get(still_skin, STILL['stone']), .1, .9
    elif sum(color) < .3:  # a black monster is a deep bruise purple, or it disappears into the night
        color = (.1, .06, .14)
    # never a mirror: chrome or black at night would vanish, so the skin is satin and faintly lit from within
    metal, rough = min(metal, .45), max(rough, .38)
    skin = material(f"Creature {look.get('shape')} skin", color, metal, rough, 0 if state == 'still' else .35)
    eyes = glow('Creature eyes', eye, 0 if state == 'still' else 14)
    dark = material('Creature mouth', (.01, .005, .01), 0, .6)
    height = 2.75 if interior else 4.4
    root = pivot('Creature', (where[0], where[1], 0))
    shape = look.get('shape', 'blob')
    limbs, spin = [], []
    if shape == 'vortex':  # anime: a runaway spell, a spinning bubble that drags the air and debris round it
        h = height * .82
        import rules  # the aura's rim-only shell: clear in the middle so the cast behind it still reads
        tint = {'purple': 'violet', 'silver': 'white', 'black': 'violet'}.get(look.get('color'), look.get('color'))
        shell = rules.veil(tint if tint in rules.GLOW else 'violet', .9, 6)
        ellipsoid('Vortex bubble', (0, 0, h * .55), (h * .5, h * .5, h * .5), shell, root)
        ellipsoid('Vortex core', (0, 0, h * .55), (h * .12,) * 3, glow('Vortex core glow', eye, 25), root)
        band = glow('Vortex band', eye, 3.5)
        for k in range(4):  # tilted swirl bands, each spinning at its own speed
            ring = pivot('Vortex swirl', (0, 0, h * .55), root)
            ring.rotation_euler = (.5 + .35 * k, .3 * k, 0)
            torus('Vortex band', (0, 0, 0), h * (.42 + .05 * k), .025, band, ring)
            spin.append((ring, 1.6 + .7 * k))
        orbit = pivot('Vortex debris', (0, 0, h * .3), root)  # socks, a bucket, a shingle swept round the base
        junk = material('Vortex debris', (.7, .66, .58), 0, .6)
        for k in range(9):
            a = k * 2.4
            box('Debris', (math.cos(a) * h * (.62 + .05 * (k % 3)), math.sin(a) * h * .62, (k % 4) * .3),
                (.18, .1, .06 + .04 * (k % 2)), junk, .02, orbit).rotation_euler = (a, a * .5, a)
        spin.append((orbit, 2.4))
        floor = torus('Vortex ground swirl', (0, 0, .05), h * .7, .05, band, root)
        floor.scale.z = .2
        if state == 'still':  # a stopped spell pops: the bubble shrinks away over the first half of the shot
            root.scale = (1, 1, 1)
            key(root, 1, 'scale')
            root.scale = (.01, .01, .01)
            key(root, max(2, frames // 2), 'scale')
    elif shape == 'blob':  # one towering, heaving body with a glowing maw, spines and thick reaching tendrils
        h = height
        ellipsoid('Creature body', (0, 0, h * .42), (h * .34, h * .28, h * .44), skin, root)
        ellipsoid('Creature base', (0, .05, h * .1), (h * .46, h * .38, h * .14), skin, root)
        ellipsoid('Creature hood', (0, .05, h * .8), (h * .25, h * .22, h * .2), skin, root)
        for k in range(7):
            a = -1.2 + k * .4
            spike = box('Creature spine', (math.sin(a) * h * .2, .1 + math.cos(a) * .05, h * (.78 + .12 * math.cos(a))),
                        (.12, .12, .5), dark, .03, root)
            spike.rotation_euler.y = a * .6
        maw = ellipsoid('Creature maw', (0, -h * .26, h * .5), (h * .17, .08, h * .1), glow('Creature throat', eye, 6), root)
        for k in range(6):
            box('Creature fang', (-h * .13 + k * h * .052, -h * .3, h * (.56 if k % 2 else .44)), (.05, .05, .14),
                material('Creature fang', (.9, .88, .8), 0, .3), .01, root)
        for side in (-1, 1):
            ellipsoid('Creature eye', (side * h * .1, -h * .24, h * .72), (.16, .08, .11), eyes, root)
        for k, side in enumerate((-1, 1, -1, 1)):
            arm = pivot('Creature tendril', (side * h * (.26 + .06 * (k // 2)), -.25, h * (.35 + .18 * (k // 2))), root)
            for j in range(6):
                ellipsoid('Tendril bead', (side * j * .2, -j * .22, j * .1 - j * j * .02), (.26 - j * .03,) * 3, skin, arm)
            limbs.append((arm, side))
    elif shape == 'beast':  # a low prowling beast with a heavy head and spines
        body = box('Creature body', (0, .3, .95), (1.6, 2.2, 1.1), skin, .2, root)
        for dx in (-.6, .6):
            for dy in (-.6, 1.2):
                box('Creature leg', (dx, dy, .4), (.38, .4, .8), skin, .1, root)
        head = pivot('Creature head', (0, -.95, 1.35), root)
        box('Creature skull', (0, 0, 0), (.95, .8, .7), skin, .15, head)
        box('Creature jaw', (0, -.32, -.32), (.8, .45, .18), skin, .06, head)
        for side in (-1, 1):
            ellipsoid('Creature eye', (side * .26, -.41, .12), (.1, .05, .07), eyes, head)
            box('Creature horn', (side * .38, .1, .48), (.1, .1, .45), dark, .03, head).rotation_euler.y = side * -.4
        for j in range(5):
            box('Creature spine', (0, -.2 + j * .45, 1.6), (.14, .2, .38), dark, .03, root)
        limbs.append((head, 0))
    else:  # giant: a hulking block figure, arms raised
        s = height / 3.1
        for dx in (-.4, .4):
            box('Creature leg', (dx * s, 0, .55 * s), (.45 * s, .5 * s, 1.1 * s), skin, .08, root)
        box('Creature torso', (0, 0, 1.6 * s), (1.5 * s, .9 * s, 1.1 * s), skin, .12, root)
        head = pivot('Creature head', (0, -.1 * s, 2.45 * s), root)
        box('Creature skull', (0, 0, 0), (.75 * s, .7 * s, .6 * s), skin, .1, head)
        for side in (-1, 1):
            ellipsoid('Creature eye', (side * .18 * s, -.36 * s, .05 * s), (.08, .04, .06), eyes, head)
        box('Creature maw', (0, -.36 * s, -.15 * s), (.4 * s, .03, .08), dark, .02, head)
        for side in (-1, 1):
            arm = pivot('Creature arm', (side * .8 * s, 0, 2.05 * s), root)
            box('Creature upper arm', (side * .1 * s, -.12 * s, -.4 * s), (.42 * s, .42 * s, 1.0 * s), skin, .08, arm)
            box('Creature fist', (side * .2 * s, -.45 * s, -.95 * s), (.5 * s, .5 * s, .5 * s), skin, .1, arm)
            limbs.append((arm, side))
        limbs.append((head, 0))
    rim = bpy.data.lights.new('Creature rim', 'AREA')  # a hard colored edge so the shape reads against any sky
    rim.energy, rim.color, rim.size = 900 if state != 'still' else 350, eye if state != 'still' else (1, .85, .7), 2.5
    rim_obj = bpy.data.objects.new('Creature rim', rim)
    bpy.context.collection.objects.link(rim_obj)
    rim_obj.parent = root
    rim_obj.location = (0, 2.2, height * .75)
    rim_obj.rotation_euler = (math.radians(-75), 0, 0)
    if state != 'still':
        light = bpy.data.lights.new('Creature glow', 'POINT')
        light.energy, light.color, light.shadow_soft_size = 220, eye, .6
        obj = bpy.data.objects.new('Creature glow', light)
        bpy.context.collection.objects.link(obj)
        obj.parent = root
        obj.location = (0, -1.1, height * .55)
    for frame in range(1, frames + 1, 3):  # breathing, looming and reaching; a beaten creature does not move
        t = frame / 30
        for ring, speed in spin:
            ring.rotation_euler.z = t * speed * (1 if state != 'still' else .3)
            key(ring, frame, 'rotation_euler')
        if state == 'still' or shape == 'vortex':
            continue
        root.scale = (1 + .025 * math.sin(t * 3.1), 1, 1 + .05 * math.sin(t * 3.1 + .6))
        root.rotation_euler.x = -.06 - .04 * math.sin(t * 1.7)
        key(root, frame, 'scale', 'rotation_euler')
        for limb, side in limbs:
            limb.rotation_euler = (.35 * math.sin(t * 2.3 + side), .25 * side * math.sin(t * 1.9), .2 * math.sin(t * 2.7))
            key(limb, frame, 'rotation_euler')
    for obj in [root, *root.children_recursive]:
        obj['creature'] = True
    return root


def head(root, interior):
    """Where the camera should look to have the creature in the picture with the cast."""
    return root.location + Vector((0, 0, 1.75 if interior else 2.35))


def clear_spot(root, radius=1.45):
    """Hide set pieces standing where the creature stands, so it never grows out of a wall or a lamp."""
    base = root.location
    for obj in bpy.data.objects:
        if obj.get('piece') is not None and (Vector((obj.location.x, obj.location.y, 0)) -
                                              Vector((base.x, base.y, 0))).length < radius:
            obj.hide_render = True

"""Story-specific sets assembled from a procedural block kit the local writer can describe.

The writer names a floor, walls or backdrop, a mood and a list of pieces at named spots. Every
piece is built here from simple block geometry in the same miniature style as the cast, so each
episode can invent its own bedroom, attic, mansion, forest or hospital without stock assets.
"""

import math
import random
import re
import zlib

import bpy
from mathutils import Vector

from scene import area, box, cone, disk, ellipsoid, label, material, rod, torus

KIT_COLORS = {
    'white': (.82, .80, .76), 'cream': (.80, .72, .56), 'gray': (.34, .35, .37), 'black': (.03, .03, .035),
    'red': (.62, .09, .07), 'orange': (.85, .36, .08), 'yellow': (.92, .72, .14), 'green': (.13, .38, .16),
    'teal': (.05, .38, .40), 'blue': (.09, .20, .55), 'navy': (.03, .06, .18), 'purple': (.30, .12, .45),
    'pink': (.86, .45, .55), 'brown': (.30, .15, .07), 'wood': (.42, .23, .11), 'gold': (.85, .58, .16),
}
SPOTS = {
    'center': (.27, 1.25), 'back_left': (-1.55, 2.2), 'back_center': (.3, 2.45), 'back_right': (2.05, 2.2),
    'mid_left': (-1.85, .85), 'mid_right': (2.35, .85), 'front_left': (-1.75, -1.0),
    'front_right': (2.2, -1.0), 'far_left': (-2.8, 4.4), 'far_right': (3.2, 4.4),
}
_cache = {}


def paint(name, rough=.6, metal=0, glow=0):
    tag = (name, rough, metal, glow)
    if tag not in _cache:
        _cache[tag] = material(f'Kit {name}', KIT_COLORS.get(name, (.5, .5, .5)), metal, rough, glow)
    return _cache[tag]


def lamp_light(where, color=(1, .72, .42), power=60, radius=.25):
    light = bpy.data.lights.new('Kit practical', 'POINT')
    light.energy, light.color, light.shadow_soft_size = power, color, radius
    obj = bpy.data.objects.new('Kit practical', light)
    bpy.context.collection.objects.link(obj)
    obj.location = where
    return obj


# Each builder makes a piece at (x, y) facing the camera (-Y) and returns nothing.

def bed(x, y, c, text, rng):
    box('Bed frame', (x, y, .22), (1.1, 1.9, .3), paint('wood'))
    box('Mattress', (x, y, .45), (1.0, 1.8, .2), paint('white', .8))
    box('Blanket', (x, y - .25, .57), (1.04, 1.25, .08), paint(c, .9))
    box('Pillow', (x, y + .62, .6), (.7, .32, .14), paint('white', .9))
    box('Headboard', (x, y + .95, .6), (1.1, .1, .95), paint('wood'))


def hospital_bed(x, y, c, text, rng):
    box('Hospital bed base', (x, y, .5), (1.0, 1.9, .14), paint('gray', .3, .6))
    for dx in (-.42, .42):
        for dy in (-.8, .8):
            rod('Bed leg', (x + dx, y + dy, 0), (x + dx, y + dy, .45), .05, paint('gray', .3, .6))
    box('Sheet', (x, y, .62), (.96, 1.86, .12), paint('white', .9))
    box('Raised back', (x, y + .7, .85), (.92, .38, .42), paint('white', .9))
    box('Side rail', (x + .5, y, .78), (.04, 1.1, .2), paint('gray', .3, .6))


def monitor(x, y, c, text, rng):
    rod('Monitor pole', (x, y, 0), (x, y, 1.3), .05, paint('gray', .3, .6))
    box('Heart monitor', (x, y, 1.45), (.55, .2, .42), paint('black', .3))
    box('Monitor screen', (x, y - .105, 1.47), (.46, .02, .32), paint('green', .3, 0, 3))
    label(text or '92', (x + .12, y - .12, 1.52), .1, paint('white', .5, 0, 4))


def table(x, y, c, text, rng):
    box('Table top', (x, y, .74), (1.3, .8, .07), paint(c if c != 'white' else 'wood'))
    for dx in (-.58, .58):
        for dy in (-.33, .33):
            box('Table leg', (x + dx, y + dy, .36), (.07, .07, .72), paint('wood'))


def chair(x, y, c, text, rng):
    box('Seat', (x, y, .45), (.48, .48, .06), paint(c))
    box('Chair back', (x, y + .22, .75), (.48, .06, .6), paint(c))
    for dx in (-.2, .2):
        for dy in (-.2, .2):
            box('Chair leg', (x + dx, y + dy, .22), (.05, .05, .44), paint('wood'))


def sofa(x, y, c, text, rng):
    box('Sofa base', (x, y, .25), (1.8, .8, .4), paint(c, .9))
    box('Sofa back', (x, y + .33, .62), (1.8, .22, .55), paint(c, .9))
    for dx in (-.85, .85):
        box('Armrest', (x + dx, y, .5), (.2, .8, .35), paint(c, .9))
    for dx in (-.45, .45):
        box('Cushion', (x + dx, y - .05, .5), (.8, .62, .12), paint(c, .95))


def desk(x, y, c, text, rng):
    box('Desk top', (x, y, .76), (1.3, .65, .06), paint('wood'))
    box('Drawer stack', (x + .45, y, .38), (.36, .6, .74), paint(c))
    box('Desk leg', (x - .58, y, .38), (.06, .6, .74), paint('wood'))
    box('Laptop', (x - .15, y, .8), (.42, .3, .02), paint('gray', .3, .5))
    box('Laptop screen', (x - .15, y + .14, .95), (.42, .02, .28), paint('blue', .3, 0, 1.5))


def bookshelf(x, y, c, text, rng):
    box('Shelf frame', (x, y, 1.0), (1.0, .35, 2.0), paint('wood'))
    for z in (.35, .8, 1.25, 1.7):
        for i in range(6):
            h = rng.uniform(.22, .36)
            box('Book', (x - .38 + i * .15, y - .05, z + h / 2 - .14), (.11, .32, h),
                paint(rng.choice(('red', 'blue', 'green', 'yellow', 'navy', 'cream'))))


def fridge(x, y, c, text, rng):
    box('Fridge', (x, y, .95), (.8, .7, 1.9), paint(c if c != 'black' else 'white', .3))
    box('Fridge handle', (x + .3, y - .37, 1.2), (.04, .05, .5), paint('gray', .3, .7))
    box('Photo on fridge', (x - .1, y - .36, 1.35), (.22, .01, .16), paint('cream', .5, 0, .3))


def counter(x, y, c, text, rng):
    box('Kitchen counter', (x, y, .45), (1.8, .65, .9), paint(c))
    box('Counter top', (x, y, .92), (1.84, .7, .05), paint('white', .3))
    box('Sink', (x - .4, y, .93), (.5, .4, .03), paint('gray', .2, .8))
    for dx in (-.6, 0, .6):
        box('Cabinet door', (x + dx, y - .33, .45), (.52, .02, .72), paint(c, .5))


def stove(x, y, c, text, rng):
    box('Stove', (x, y, .45), (.75, .65, .9), paint('white', .3))
    for dx in (-.17, .17):
        for dy in (-.15, .15):
            disk('Burner', (x + dx, y + dy, .91), .09, .02, paint('black', .4))
    box('Oven window', (x, y - .33, .4), (.5, .02, .3), paint('black', .2))


def tv(x, y, c, text, rng):
    box('TV stand', (x, y, .25), (1.3, .45, .5), paint('wood'))
    box('TV', (x, y, .95), (1.2, .08, .7), paint('black', .3))
    box('TV glow', (x, y - .05, .95), (1.1, .02, .6), paint(c if c != 'black' else 'blue', .3, 0, 2))


def door(x, y, c, text, rng):
    box('Door frame', (x, y, 1.1), (1.05, .15, 2.2), paint('white'))
    box('Door', (x, y - .04, 1.05), (.9, .1, 2.05), paint(c))
    disk('Door knob', (x + .33, y - .12, 1.0), .05, .05, paint('gold', .3, .8), front=True)


def window(x, y, c, text, rng):
    box('Window frame', (x, y, 1.5), (1.2, .12, 1.1), paint('white'))
    box('Window glass', (x, y - .02, 1.5), (1.05, .05, .95), paint('blue', .1, 0, 1.6))
    box('Window cross', (x, y - .07, 1.5), (1.05, .03, .05), paint('white'))
    box('Window sill', (x, y - .1, .93), (1.3, .2, .05), paint('white'))


def stairs(x, y, c, text, rng):
    for i in range(8):
        h = (i + 1) * .2
        box('Stair step', (x, y + i * .3, h / 2), (1.0, .3, h), paint(c if c != 'white' else 'wood'), .01)
    rod('Handrail', (x + .52, y - .15, .9), (x + .52, y + 2.2, 2.5), .05, paint('wood'))


def ladder(x, y, c, text, rng):
    for dx in (-.25, .25):
        rod('Ladder rail', (x + dx, y, 0), (x + dx, y + .5, 2.6), .06, paint('wood'))
    for i in range(1, 9):
        z = i * .29
        box('Rung', (x, y + z * .19, z), (.5, .05, .05), paint('wood'))
    box('Attic hatch', (x, y + .55, 2.65), (.9, .9, .06), paint('black', .8))


def boxes(x, y, c, text, rng):
    for i, (dx, dy, z, s) in enumerate(((-.3, 0, 0, .55), (.32, .05, 0, .5), (0, .02, .53, .45), (.45, .4, 0, .4))):
        box('Cardboard box', (x + dx, y + dy, z + s / 2), (s, s * .9, s), paint('brown' if i % 2 else 'cream', .9))
        box('Box tape', (x + dx, y + dy - s * .46, z + s * .8), (s * .9, .01, .05), paint('cream', .6))
    if text:
        label(text, (x + .32, y - .22, .25), .1, paint('black', .5))


def crate(x, y, c, text, rng):
    box('Crate', (x, y, .35), (.7, .7, .7), paint('wood', .9))
    for z in (.15, .55):
        box('Crate slat', (x, y - .36, z), (.72, .02, .08), paint('brown', .9))


def plant(x, y, c, text, rng):
    box('Plant pot', (x, y, .22), (.35, .35, .44), paint(c if c != 'green' else 'orange', .7))
    for i in range(5):
        a = i / 5 * math.tau
        ellipsoid('Leaf cluster', (x + .15 * math.cos(a), y + .15 * math.sin(a), .65 + .1 * (i % 2)),
                  (.2, .2, .26), paint('green', .8))


def tree(x, y, c, text, rng):
    s = rng.uniform(.9, 1.25)
    box('Tree trunk', (x, y, 1.0 * s), (.28 * s, .28 * s, 2.0 * s), paint('brown', .9))
    leaf = paint(c if c in ('green', 'orange', 'red', 'yellow', 'pink') else 'green', .85)
    for dx, dy, dz, r in ((0, 0, 2.3, .95), (-.5, .1, 1.9, .65), (.5, -.1, 2.0, .7), (0, .3, 2.8, .6)):
        box('Leaf block', (x + dx * s, y + dy * s, dz * s), (r * 1.4 * s, r * 1.4 * s, r * 1.1 * s), leaf, .12)


def pine(x, y, c, text, rng):
    s = rng.uniform(.9, 1.3)
    box('Pine trunk', (x, y, .4 * s), (.22, .22, .8 * s), paint('brown', .9))
    for i, w in enumerate((1.4, 1.05, .7, .38)):
        box('Pine tier', (x, y, (.9 + i * .55) * s), (w * s, w * s, .55 * s), paint('green', .85), .06)


def bush(x, y, c, text, rng):
    for dx in (-.3, .2, .05):
        ellipsoid('Bush', (x + dx, y + rng.uniform(-.1, .1), .3), (.42, .38, .34), paint('green', .9))


def fence(x, y, c, text, rng):
    for i in range(7):
        box('Picket', (x - 1.5 + i * .5, y, .45), (.12, .06, .9), paint(c if c != 'black' else 'white'))
    for z in (.3, .65):
        box('Fence rail', (x, y + .04, z), (3.2, .05, .08), paint(c if c != 'black' else 'white'))


def house(x, y, c, text, rng):
    w = rng.uniform(2.4, 3.0)
    box('House wall', (x, y + .8, 1.4), (w, 1.6, 2.8), paint(c, .8))
    box('Roof', (x, y + .8, 3.1), (w + .3, 1.9, .5), paint(rng.choice(('red', 'navy', 'gray', 'brown')), .8))
    box('Porch', (x, y - .2, .1), (w * .8, .5, .2), paint('wood'))
    door(x - .5, y - .02, rng.choice(('red', 'navy', 'green', 'wood')), '', rng)
    box('House window', (x + .65, y - .02, 1.6), (.6, .06, .6), paint('yellow', .2, 0, 1.6))
    box('Upper window', (x - .4, y - .02, 2.35), (.55, .06, .45), paint('yellow', .2, 0, 1.2))


def shop(x, y, c, text, rng):
    box('Shop wall', (x, y + .7, 1.4), (2.6, 1.4, 2.8), paint('cream', .8))
    awning = box('Awning', (x, y - .2, 2.15), (2.7, .7, .1), paint(c))
    awning.rotation_euler.x = .3
    box('Shop window', (x + .4, y - .02, 1.1), (1.3, .06, 1.1), paint('yellow', .2, 0, 1.2))
    box('Shop door', (x - .8, y - .02, .95), (.65, .06, 1.9), paint('wood'))
    box('Shop sign', (x, y - .06, 2.55), (2.0, .05, .35), paint('navy'))
    if text:
        label(text, (x, y - .1, 2.55), .2, paint('white', .5, 0, 2))


def car(x, y, c, text, rng):
    body = paint(c, .25, .4)
    box('Car body', (x, y, .42), (2.1, .95, .5), body)
    box('Car cabin', (x - .1, y, .85), (1.2, .85, .42), paint('black', .1, .3))
    for dx in (-.68, .68):
        for dy in (-.48, .48):
            disk('Wheel', (x + dx, y + dy, .22), .22, .16, paint('black', .7), front=True)
    for dy in (-.3, .3):
        box('Headlight', (x - 1.06, y + dy, .48), (.03, .18, .1), paint('white', .2, 0, 4))


def bus(x, y, c, text, rng):
    box('Bus body', (x, y, 1.0), (3.6, 1.2, 1.7), paint(c if c != 'black' else 'yellow', .4))
    box('Bus windows', (x, y - .61, 1.35), (3.2, .02, .5), paint('navy', .1))
    for dx in (-1.2, 1.2):
        disk('Bus wheel', (x + dx, y - .5, .3), .3, .2, paint('black', .7), front=True)


def streetlamp(x, y, c, text, rng):
    rod('Lamp post', (x, y, 0), (x, y, 2.6), .08, paint('black', .4, .5))
    box('Lamp head', (x, y, 2.7), (.3, .3, .3), paint('yellow', .2, 0, 6))
    lamp_light((x, y - .2, 2.4), power=90)


def bench(x, y, c, text, rng):
    box('Bench seat', (x, y, .45), (1.5, .45, .07), paint(c if c != 'black' else 'wood'))
    box('Bench back', (x, y + .2, .75), (1.5, .06, .4), paint(c if c != 'black' else 'wood'))
    for dx in (-.6, .6):
        box('Bench leg', (x + dx, y, .22), (.07, .4, .44), paint('black', .4, .5))


def fountain(x, y, c, text, rng):
    disk('Fountain basin', (x, y, .25), .9, .5, paint('gray', .6))
    disk('Fountain water', (x, y, .47), .82, .05, paint('blue', .05, 0, .8))
    rod('Fountain spout', (x, y, .5), (x, y, 1.2), .15, paint('gray', .6))


def pool(x, y, c, text, rng):
    box('Pool edge', (x, y, .05), (3.0, 1.6, .1), paint('white', .5))
    box('Pool water', (x, y, .08), (2.7, 1.3, .06), paint('teal', .05, 0, 1.5))


def sign(x, y, c, text, rng):
    rod('Sign post', (x, y, 0), (x, y, 1.6), .07, paint('wood'))
    box('Sign board', (x, y - .05, 1.75), (1.2, .06, .55), paint(c))
    if text:
        label(text, (x, y - .1, 1.75), .2, paint('white' if c not in ('white', 'yellow', 'cream') else 'black', .5))


def wall_clock(x, y, c, text, rng):
    disk('Clock face', (x, y, 2.1), .3, .05, paint('white', .4), front=True)
    disk('Clock rim', (x, y + .02, 2.1), .33, .04, paint(c), front=True)
    rod('Hour hand', (x, y - .04, 2.1), (x, y - .04, 2.3), .025, paint('black'))
    rod('Minute hand', (x, y - .045, 2.1), (x + .2, y - .045, 2.1), .02, paint('black'))


def telescope(x, y, c, text, rng):
    for a in (0, 2.1, 4.2):
        rod('Tripod leg', (x + .3 * math.cos(a), y + .3 * math.sin(a), 0), (x, y, 1.0), .04, paint('black', .4))
    tube = box('Telescope tube', (x, y, 1.25), (.18, .18, 1.1), paint(c, .3, .3))
    tube.rotation_euler.x = -.9


def cake(x, y, c, text, rng):
    table(x, y, 'wood', '', rng)
    disk('Cake', (x, y, .9), .3, .26, paint('brown', .7))
    disk('Icing', (x, y, 1.04), .31, .04, paint(c if c != 'brown' else 'pink', .5))
    for i in range(6):
        a = i / 6 * math.tau
        rod('Candle', (x + .18 * math.cos(a), y + .18 * math.sin(a), 1.05),
            (x + .18 * math.cos(a), y + .18 * math.sin(a), 1.2), .025, paint(rng.choice(('blue', 'yellow', 'pink'))))
        ellipsoid('Flame', (x + .18 * math.cos(a), y + .18 * math.sin(a), 1.25), (.02, .02, .035),
                  paint('orange', .3, 0, 8))
    lamp_light((x, y, 1.4), (1, .6, .3), 25)


def rug(x, y, c, text, rng):
    box('Rug', (x, y, .007), (2.2, 1.5, .014), paint(c, 1))
    box('Rug border', (x, y, .010), (1.8, 1.1, .010), paint('cream', 1))


def frame(x, y, c, text, rng):
    box('Picture frame', (x, y, 1.6), (.7, .05, .55), paint(c if c != 'white' else 'wood'))
    box('Picture', (x, y - .03, 1.6), (.58, .02, .43), paint(rng.choice(('blue', 'teal', 'orange')), .5, 0, .2))


def lamp(x, y, c, text, rng):
    rod('Lamp stand', (x, y, 0), (x, y, 1.4), .04, paint('black', .4, .5))
    box('Lamp shade', (x, y, 1.5), (.45, .45, .35), paint(c if c != 'black' else 'cream', .7, 0, 1.2))
    lamp_light((x, y - .1, 1.45), power=45)


def rock(x, y, c, text, rng):
    for dx, s in ((0, .7), (.5, .45)):
        r = box('Rock', (x + dx, y, s / 2), (s * 1.3, s, s), paint('gray', .9), .12)
        r.rotation_euler.z = rng.uniform(0, 1)


def mailbox(x, y, c, text, rng):
    rod('Mailbox post', (x, y, 0), (x, y, 1.0), .08, paint('wood'))
    box('Mailbox', (x, y, 1.12), (.3, .5, .28), paint(c))
    box('Mail flag', (x + .17, y + .1, 1.25), (.03, .06, .2), paint('red'))


def tent(x, y, c, text, rng):
    for s in (-1, 1):
        panel = box('Tent panel', (x + s * .45, y, .55), (1.0, 1.6, .06), paint(c, .9))
        panel.rotation_euler.y = s * .78


def campfire(x, y, c, text, rng):
    for a in (0, 1.0, 2.1):
        log = box('Fire log', (x, y, .08), (.7, .13, .13), paint('brown', .9))
        log.rotation_euler.z = a
    ellipsoid('Fire', (x, y, .3), (.22, .22, .3), paint('orange', .3, 0, 10))
    lamp_light((x, y, .6), (1, .45, .15), 120, .4)


def boat(x, y, c, text, rng):
    box('Hull', (x, y, .35), (3.0, 1.1, .6), paint(c, .4))
    box('Deck cabin', (x + .3, y, .9), (1.3, .9, .6), paint('white', .4))
    box('Cabin windows', (x + .3, y - .46, .95), (1.1, .02, .25), paint('navy', .1))


def counter_desk(x, y, c, text, rng):
    box('Front desk', (x, y, .55), (2.0, .6, 1.1), paint(c))
    box('Desk top', (x, y, 1.12), (2.05, .65, .05), paint('white', .3))
    if text:
        label(text, (x, y - .32, .7), .18, paint('white', .5, 0, 1.5))


def safe(x, y, c, text, rng):
    box('Safe', (x, y, .45), (.8, .7, .9), paint(c if c != 'white' else 'gray', .3, .6))
    disk('Dial', (x, y - .36, .5), .1, .04, paint('gold', .3, .8), front=True)


def statue(x, y, c, text, rng):
    box('Plinth', (x, y, .5), (.7, .7, 1.0), paint('white', .5))
    box('Statue body', (x, y, 1.45), (.35, .3, .9), paint(c, .4, .3))
    box('Statue head', (x, y, 2.05), (.3, .3, .3), paint(c, .4, .3))


# Story places beyond home and town: scrapyards, armories, training grounds, forges, gates, shrines, battle spots,
# offices and classrooms, so a power story or an adventure never borrows a suburban street.

def scrap_pile(x, y, c, text, rng):
    rust = [paint(k, .85, .35) for k in ('orange', 'brown', 'gray', 'red')]
    for i in range(9):
        s = rng.uniform(.35, .7)
        piece = box('Scrap', (x + rng.uniform(-.75, .75), y + rng.uniform(-.3, .4), s * .45 + (i // 4) * .38),
                    (s, s * rng.uniform(.5, 1), s * .6), rust[i % 4], .02)
        piece.rotation_euler = (rng.uniform(-.4, .4), rng.uniform(-.4, .4), rng.uniform(0, 3))
    for i in range(3):
        a = rng.uniform(0, math.tau)
        rod('Scrap pipe', (x + .6 * math.cos(a), y + .3 * math.sin(a), .1),
            (x - .5 * math.cos(a), y - .2 * math.sin(a), rng.uniform(.8, 1.4)), .09, paint('gray', .7, .6))
    disk('Old tire', (x + .55, y - .35, .28), .3, .16, paint('black', .9), front=True)


def barrel(x, y, c, text, rng):
    body = paint(c if c not in ('white', 'cream') else 'blue', .55, .3)
    disk('Barrel', (x, y, .45), .3, .9, body)
    for z in (.18, .72):
        disk('Barrel band', (x, y, z), .31, .05, paint('black', .6, .5))
    disk('Barrel lid', (x, y, .91), .27, .02, paint('gray', .5, .5))


def tire_stack(x, y, c, text, rng):
    for i in range(4):
        disk('Tire', (x + rng.uniform(-.04, .04), y, .1 + i * .19), .34, .18, paint('black', .9))
        disk('Tire hole', (x, y, .1 + i * .19), .17, .19, paint('gray', .9))


def weapon_rack(x, y, c, text, rng):
    wood = paint('wood', .8)
    for dx in (-.75, .75):
        box('Rack post', (x + dx, y, .8), (.1, .1, 1.6), wood)
    for z in (.35, 1.35):
        box('Rack bar', (x, y, z), (1.6, .08, .08), wood)
    steel = paint('white', .2, .9)
    for k in range(4):
        dx = -.5 + k * .33
        box('Blade', (x + dx, y - .06, .9), (.07, .02, 1.05), steel, .01)
        box('Guard', (x + dx, y - .07, 1.45), (.22, .04, .05), paint('gold', .4, .7))
        box('Grip', (x + dx, y - .07, 1.58), (.05, .05, .22), paint(c if c != 'white' else 'red', .7))
    rod('Spear', (x + .85, y + .1, 0), (x + .8, y + .1, 2.1), .04, wood)
    box('Spear head', (x + .8, y + .1, 2.18), (.08, .02, .2), steel, .01)


def training_dummy(x, y, c, text, rng):
    straw = paint('yellow', .95)
    box('Dummy post', (x, y, .55), (.1, .1, 1.1), paint('wood', .8))
    disk('Dummy body', (x, y, 1.15), .24, .7, straw)
    ellipsoid('Dummy head', (x, y, 1.68), (.17, .17, .19), straw)
    box('Dummy arms', (x, y, 1.3), (.95, .1, .1), paint('wood', .8))
    for z in (.95, 1.35):
        disk('Dummy rope', (x, y, z), .25, .04, paint('brown', .9))
    disk('Dummy target', (x, y - .24, 1.15), .12, .02, paint(c if c != 'yellow' else 'red', .6), front=True)


def anvil(x, y, c, text, rng):
    iron = paint('black', .45, .8)
    box('Anvil stump', (x, y, .3), (.5, .5, .6), paint('wood', .9))
    box('Anvil body', (x, y, .72), (.62, .26, .24), iron, .02)
    box('Anvil horn', (x - .4, y, .76), (.3, .14, .12), iron, .04)
    rod('Hammer', (x + .15, y - .05, .86), (x + .45, y - .2, .9), .04, paint('wood'))


def forge(x, y, c, text, rng):
    brick = paint('red', .9)
    box('Forge', (x, y, .7), (1.4, 1.0, 1.4), brick, .03)
    box('Forge mouth', (x, y - .51, .75), (.7, .04, .45), paint('orange', .3, 0, 9))
    box('Chimney', (x, y + .2, 2.2), (.5, .5, 1.6), brick, .02)
    lamp_light((x, y - .9, .8), (1, .45, .12), 160, .2)


def gate(x, y, c, text, rng):
    stone = paint('gray', .9)
    for dx in (-1.35, 1.35):
        box('Gate pillar', (x + dx, y, 1.5), (.55, .55, 3.0), stone, .03)
        box('Pillar cap', (x + dx, y, 3.08), (.7, .7, .16), stone, .02)
    iron = paint(c if c in ('black', 'gold', 'red') else 'black', .5, .7)
    for k in range(9):
        rod('Gate bar', (x - 1.0 + k * .25, y, 0), (x - 1.0 + k * .25, y, 2.5), .05, iron)
    for z in (.4, 1.4, 2.4):
        box('Gate rail', (x, y, z), (2.1, .06, .07), iron)
    box('Gate arch', (x, y, 2.85), (3.2, .3, .3), stone, .03)
    if text:
        label(text, (x, y - .17, 2.85), .18, paint('gold', .4, .6))


def stone_wall(x, y, c, text, rng):
    for row in range(5):
        for k in range(6):
            w = .52 + rng.uniform(-.05, .05)
            box('Wall stone', (x - 1.4 + k * .56 + (row % 2) * .28, y, .17 + row * .34), (w, .45, .32),
                paint('gray' if (row + k) % 3 else 'cream', .95), .03)
    for k in range(3):
        box('Battlement', (x - 1.1 + k * 1.1, y, 1.86), (.5, .45, .35), paint('gray', .95), .03)


def pillar(x, y, c, text, rng):
    stone = paint(c if c in ('white', 'cream', 'gray', 'red', 'gold') else 'cream', .7)
    box('Pillar base', (x, y, .1), (.62, .62, .2), stone, .02)
    disk('Pillar', (x, y, 1.55), .22, 2.7, stone, vertices=16)
    box('Pillar top', (x, y, 2.96), (.6, .6, .16), stone, .02)


def banner(x, y, c, text, rng):
    rod('Banner pole', (x, y, 0), (x, y, 2.9), .05, paint('black', .5, .6))
    box('Banner bar', (x, y - .04, 2.75), (.9, .05, .05), paint('gold', .4, .7))
    cloth = box('Banner', (x, y - .06, 2.0), (.8, .02, 1.45), paint(c if c != 'black' else 'red', .9), .01)
    cloth.rotation_euler.x = .03
    box('Banner emblem', (x, y - .08, 2.15), (.3, .01, .3), paint('gold', .4, .6), .01)
    if text:
        label(text[:6], (x, y - .09, 1.6), .12, paint('white', .5))


def lantern(x, y, c, text, rng):
    stone = paint('gray', .9)
    box('Lantern base', (x, y, .25), (.4, .4, .5), stone, .03)
    box('Lantern post', (x, y, .65), (.16, .16, .4), stone)
    box('Lantern light', (x, y, .98), (.36, .36, .3), paint('yellow', .3, 0, 5), .02)
    box('Lantern roof', (x, y, 1.2), (.6, .6, .14), stone, .05)
    lamp_light((x, y - .3, 1.0), (1, .62, .3), 45, .1)


def torii_gate(x, y, c, text, rng):
    red = paint('red', .6)
    for dx in (-1.0, 1.0):
        disk('Torii post', (x + dx, y, 1.4), .14, 2.8, red, vertices=16)
    box('Torii beam', (x, y, 2.35), (2.5, .2, .18), red)
    top = box('Torii top', (x, y, 2.8), (3.0, .26, .2), paint('black', .7), .04)
    top.rotation_euler.y = 0
    box('Torii plaque', (x, y - .05, 2.58), (.4, .08, .32), paint('black', .6))


def cherry_tree(x, y, c, text, rng):
    tree(x, y, 'pink', text, rng)
    for _ in range(6):
        box('Petal', (x + rng.uniform(-1, 1), y + rng.uniform(-1, .5), .01), (.06, .06, .01), paint('pink', .8), 0)


def filing_cabinet(x, y, c, text, rng):
    metal = paint(c if c in ('gray', 'green', 'blue', 'cream') else 'gray', .45, .5)
    for k, dx in enumerate((-.32, .32)):
        box('Filing cabinet', (x + dx, y, .7), (.58, .6, 1.4), metal, .02)
        for z in (.25, .6, .95, 1.28):
            box('Drawer handle', (x + dx, y - .31, z), (.18, .03, .04), paint('white', .3, .8))
            box('Drawer label', (x + dx, y - .305, z + .08), (.12, .01, .06), paint('cream', .8))


def chalkboard(x, y, c, text, rng):
    box('Board frame', (x, y, 1.55), (2.3, .06, 1.15), paint('wood', .8))
    box('Chalkboard', (x, y - .03, 1.55), (2.15, .02, 1.0), paint('green', .95))
    for k in range(4):
        box('Chalk line', (x - .5 + rng.uniform(-.2, .2), y - .045, 1.85 - k * .2), (rng.uniform(.6, 1.2), .005, .03),
            paint('white', .9))
    if text:
        label(text, (x, y - .05, 1.3), .14, paint('white', .9))


def locker(x, y, c, text, rng):
    metal = paint(c if c not in ('wood', 'brown') else 'blue', .4, .5)
    for k in range(3):
        box('Locker', (x - .42 + k * .42, y, .95), (.4, .45, 1.9), metal, .01)
        for z in (1.6, 1.68, 1.76):
            box('Vent', (x - .42 + k * .42, y - .23, z), (.24, .01, .03), paint('black', .6))
        box('Locker handle', (x - .3 + k * .42, y - .24, 1.0), (.03, .03, .14), paint('white', .3, .8))


def vending_machine(x, y, c, text, rng):
    box('Vending machine', (x, y, .95), (.9, .75, 1.9), paint(c if c not in ('wood', 'brown') else 'red', .4), .03)
    box('Vending glass', (x - .1, y - .38, 1.15), (.6, .02, 1.2), paint('white', .2, 0, 2.2))
    for row in range(4):
        for k in range(3):
            box('Can', (x - .3 + k * .2, y - .4, .7 + row * .28), (.09, .02, .16),
                paint(('red', 'blue', 'green', 'yellow')[(row + k) % 4], .4, 0, .6))
    lamp_light((x, y - .9, 1.2), (.75, .9, 1), 25, .2)


def rubble(x, y, c, text, rng):
    for i in range(12):
        s = rng.uniform(.18, .55)
        chunk = box('Rubble', (x + rng.uniform(-1.1, 1.1), y + rng.uniform(-.5, .5), s * .4), (s, s * .8, s * .7),
                    paint(rng.choice(('gray', 'cream', 'brown')), .95), .03)
        chunk.rotation_euler = (rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(0, 3))
    slab = box('Cracked slab', (x, y + .2, .3), (1.4, .25, .9), paint('gray', .95), .02)
    slab.rotation_euler = (.5, .2, .3)
    disk('Scorch mark', (x, y, .005), 1.2, .01, paint('black', .95))


def piano(x, y, c, text, rng):
    box('Piano body', (x, y, .55), (1.35, .65, .9), paint(c if c != 'wood' else 'black', .25), .03)
    box('Piano fallboard', (x, y - .32, .68), (1.28, .22, .12), paint('white', .3), .01)
    for k in range(10):
        box('Key', (x - .54 + k * .12, y - .38, .75), (.08, .12, .03), paint('white' if k % 3 else 'black', .3), 0)
    box('Piano bench', (x, y - .72, .25), (.85, .36, .45), paint('brown', .6), .02)


def aquarium(x, y, c, text, rng):
    box('Tank stand', (x, y, .35), (1.5, .7, .7), paint('navy', .5), .02)
    box('Aquarium glass', (x, y, 1.1), (1.45, .65, .85), paint('teal', .15, 0, .9), .02)
    for k in range(-2, 3):
        ellipsoid('Coral', (x + k * .26, y, .82 + .08 * abs(k)), (.11, .11, .22), paint(('pink', 'orange', 'purple', 'gold')[abs(k) % 4], .6, 0, .4))
    lamp_light((x, y - .3, 1.2), (.3, .85, 1), 35, .35)


def turnstile(x, y, c, text, rng):
    for dx in (-.65, 0, .65):
        box('Turnstile gate', (x + dx, y, .52), (.18, .9, 1.04), paint('gray', .3, .7), .02)
        box('Gate reader', (x + dx, y - .42, 1.02), (.16, .12, .08), paint('teal', .3, 0, 1.4), .01)
    for dx in (-.32, .32):
        rod('Turnstile bar', (x + dx - .22, y - .2, .72), (x + dx + .22, y - .2, .72), .03, paint('gold', .3, .8))


def arcade(x, y, c, text, rng):
    box('Arcade cab', (x, y, .92), (.78, .75, 1.84), paint(c if c != 'wood' else 'purple', .4), .03)
    box('Arcade screen', (x, y - .34, 1.25), (.62, .04, .52), paint('teal', .2, 0, 2.2), .01)
    box('Marquee', (x, y - .36, 1.72), (.68, .08, .22), paint('yellow', .3, 0, 2.5), .01)
    if text:
        label(text[:8], (x, y - .42, 1.72), .16, paint('white', .3, 0, 1))
    lamp_light((x, y - .6, 1.3), (.4, .8, 1), 30, .25)


def lighthouse(x, y, c, text, rng):
    disk('Tower base', (x, y, 1.4), .68, 2.8, paint('white', .7), vertices=14)
    disk('Red stripe', (x, y, 1.4), .70, .65, paint('red', .7), vertices=14)
    disk('Beacon glass', (x, y, 3.0), .48, .55, paint('yellow', .15, 0, 3.5), vertices=14)
    disk('Lantern cap', (x, y, 3.45), .55, .35, paint('black', .4, .6), vertices=14)
    lamp_light((x, y - .3, 3.0), (1, .88, .55), 80, .35)


def gazebo(x, y, c, text, rng):
    disk('Gazebo deck', (x, y, .08), 1.4, .16, paint(c, .8), vertices=8)
    for a in range(6):
        ang = a * math.tau / 6
        rod('Gazebo post', (x + 1.15 * math.cos(ang), y + 1.15 * math.sin(ang), .16),
            (x + 1.15 * math.cos(ang), y + 1.15 * math.sin(ang), 2.1), .06, paint('white', .7))
    disk('Gazebo roof', (x, y, 2.3), 1.55, .45, paint('teal' if c == 'wood' else c, .7), vertices=8)


def mirror(x, y, c, text, rng):
    box('Mirror frame', (x, y, 1.15), (.9, .1, 1.9), paint(c if c != 'white' else 'gold', .4, .5), .02)
    box('Mirror glass', (x, y - .05, 1.15), (.72, .03, 1.7), paint('teal', .05, .95, .3), 0)


def easel(x, y, c, text, rng):
    for dx, dz in ((-.32, -.1), (.32, .1)):
        leg = rod('Easel leg', (x + dx, y - .15, 0), (x, y + .15, 1.65), .035, paint('wood', .8))
    box('Canvas', (x, y - .18, 1.18), (.78, .05, .64), paint('cream', .8), .01)
    box('Paint blot', (x - .08, y - .21, 1.2), (.36, .02, .28), paint(c if c != 'cream' else 'blue', .6), 0)


def cello(x, y, c, text, rng):
    ellipsoid('Cello body', (x, y, .72), (.26, .12, .45), paint('brown', .4), None)
    rod('Cello neck', (x, y, 1.1), (x, y, 1.58), .035, paint('wood', .5))
    rod('Standpin', (x, y, 0), (x, y, .32), .02, paint('gray', .3, .8))


def hourglass(x, y, c, text, rng):
    for z in (.12, 1.38):
        disk('Cap', (x, y, z), .42, .12, paint('wood', .6), vertices=12)
    ellipsoid('Top bulb', (x, y, 1.0), (.32, .32, .34), paint('cream', .2, 0, .5))
    ellipsoid('Bottom bulb', (x, y, .48), (.32, .32, .34), paint('gold', .4, 0, .6))


def radio_console(x, y, c, text, rng):
    box('Console desk', (x, y, .45), (1.6, .75, .9), paint('gray', .5, .4), .02)
    box('Radio dial', (x - .3, y - .38, .7), (.7, .04, .32), paint('yellow', .3, 0, 1.8), .01)
    rod('Antenna', (x + .6, y + .2, .9), (x + .6, y + .2, 2.3), .025, paint('white', .3, .8))
    ellipsoid('Beacon tip', (x + .6, y + .2, 2.34), (.05, .05, .05), paint('red', .2, 0, 4))


def windmill(x, y, c, text, rng):
    disk('Mill body', (x, y, 1.5), .75, 3.0, paint(c if c != 'wood' else 'cream', .8), vertices=10)
    disk('Mill roof', (x, y, 3.15), .82, .5, paint('red', .7), vertices=10)
    for ang in (0, math.pi * .5, math.pi, math.pi * 1.5):
        blade = box('Mill blade', (x + 1.0 * math.cos(ang), y - .78, 2.5 + 1.0 * math.sin(ang)), (1.8, .05, .28), paint('white', .8), .01)
        blade.rotation_euler.y = -ang


def train_seat(x, y, c, text, rng):
    for dx in (-.55, .55):
        box('Seat cushion', (x + dx, y, .26), (.85, .55, .42), paint(c if c != 'wood' else 'teal', .8), .04)
        box('Seat back', (x + dx, y + .24, .65), (.85, .14, .58), paint(c if c != 'wood' else 'teal', .8), .04)


def control_panel(x, y, c, text, rng):
    box('Control bay', (x, y, .65), (1.7, .7, 1.3), paint('slate' if 'slate' in KIT_COLORS else 'gray', .4, .6), .02)
    for dx, col in ((-.5, 'teal'), (0, 'yellow'), (.5, 'red')):
        box('Display', (x + dx, y - .36, .95), (.4, .03, .36), paint(col, .2, 0, 2.0), .01)
    lamp_light((x, y - .5, 1.0), (.4, .85, 1), 25, .2)


def microscope(x, y, c, text, rng):
    box('Lab bench', (x, y, .45), (1.3, .7, .9), paint('white', .5), .02)
    box('Scope base', (x, y - .05, .96), (.26, .3, .08), paint('gray', .3, .8), .01)
    rod('Scope tube', (x, y - .05, 1.05), (x, y - .12, 1.42), .045, paint('white', .2, .7))


def stage_mic(x, y, c, text, rng):
    disk('Mic base', (x, y, .03), .24, .06, paint('black', .4, .7), vertices=14)
    rod('Mic stand', (x, y, .06), (x, y, 1.45), .025, paint('gray', .3, .9))
    ellipsoid('Mic head', (x, y - .04, 1.48), (.07, .09, .07), paint('gold', .3, .8))


def display_case(x, y, c, text, rng):
    box('Case pedestal', (x, y, .45), (.8, .8, .9), paint(c, .6), .02)
    box('Case glass', (x, y, 1.25), (.72, .72, .7), paint('teal', .1, 0, .5), .01)
    ellipsoid('Artifact', (x, y, 1.22), (.16, .16, .16), paint('gold', .3, .8, .8))


def bell(x, y, c, text, rng):
    for sx in (-.48, .48):
        rod('Bell post', (x + sx, y, 0), (x + sx, y, 1.9), .08, paint('wood', .8))
    rod('Bell beam', (x - .55, y, 1.9), (x + .55, y, 1.9), .09, paint('wood', .8))
    disk('Bronze bell', (x, y, 1.45), .32, .48, paint('gold', .3, .85), vertices=14)


def bar_counter(x, y, c, text, rng):
    box('Counter', (x, y, .52), (2.2, .75, 1.04), paint(c, .6), .02)
    for dx in (-.65, 0, .65):
        disk('Stool', (x + dx, y - .62, .38), .22, .08, paint('red', .6), vertices=12)
        rod('Stool leg', (x + dx, y - .62, 0), (x + dx, y - .62, .36), .04, paint('gray', .4, .8))


def neon_sign(x, y, c, text, rng):
    box('Sign back', (x, y, 1.45), (1.6, .12, .75), paint('black', .6), .02)
    col = c if c not in ('black', 'wood', 'brown') else 'pink'
    box('Neon rim', (x, y - .07, 1.45), (1.5, .04, .65), paint(col, .2, 0, 3.0), .02)
    if text:
        label(text[:9], (x, y - .11, 1.45), .18, paint('yellow', .2, 0, 2.2))
    lamp_light((x, y - .4, 1.45), (1, .4, .8), 45, .3)


def projector(x, y, c, text, rng):
    box('Tripod block', (x, y, .65), (.28, .28, 1.3), paint('black', .5, .6), .02)
    box('Projector', (x, y, 1.38), (.45, .65, .35), paint('gray', .3, .7), .02)
    disk('Reel', (x - .25, y + .12, 1.65), .22, .06, paint('gold', .4, .8), vertices=14, front=False)


def cauldron(x, y, c, text, rng):
    ellipsoid('Pot', (x, y, .48), (.52, .52, .42), paint('black', .4, .7))
    disk('Brew glow', (x, y, .82), .42, .05, paint(c if c not in ('black', 'wood') else 'green', .2, 0, 2.4), vertices=14)
    lamp_light((x, y, .95), (.4, 1, .5), 35, .25)


def pedestal(x, y, c, text, rng):
    box('Pedestal', (x, y, .62), (.7, .7, 1.24), paint(c if c != 'wood' else 'cream', .7), .02)
    ellipsoid('Relic', (x, y, 1.4), (.2, .2, .24), paint('gold', .3, .8, 1.0))


def gear_wheel(x, y, c, text, rng):
    disk('Gear rim', (x, y, 1.15), .85, .18, paint('gold' if c == 'wood' else c, .35, .8), vertices=16, front=True)
    for k in range(8):
        ang = k * math.tau / 8
        box('Tooth', (x + .92 * math.cos(ang), y, 1.15 + .92 * math.sin(ang)), (.18, .2, .18), paint('gold', .35, .8), .01)


def bridge(x, y, c, text, rng):
    box('Deck', (x, y, .28), (2.8, 1.4, .18), paint(c, .8), .02)
    for dy in (-.62, .62):
        for dx in (-1.2, 0, 1.2):
            rod('Rail post', (x + dx, y + dy, .35), (x + dx, y + dy, 1.05), .05, paint('wood', .7))
        rod('Rail', (x - 1.25, y + dy, 1.05), (x + 1.25, y + dy, 1.05), .045, paint('wood', .7))


def arch(x, y, c, text, rng):
    for sx in (-.9, .9):
        box('Arch pier', (x + sx, y, 1.2), (.45, .5, 2.4), paint(c if c != 'wood' else 'cream', .8), .03)
    box('Arch lintel', (x, y, 2.55), (2.3, .55, .45), paint(c if c != 'wood' else 'cream', .8), .04)
    if text:
        label(text[:8], (x, y - .3, 2.55), .18, paint('gold', .4, .6))


def kiln(x, y, c, text, rng):
    disk('Kiln dome', (x, y, .85), .85, 1.7, paint('brown', .9), vertices=12)
    box('Kiln mouth', (x, y - .75, .65), (.55, .25, .65), paint('orange', .2, 0, 3.2), .02)
    lamp_light((x, y - 1.0, .65), (1, .45, .12), 55, .3)


def ramen_cart(x, y, c, text, rng):
    box('Cart base', (x, y, .52), (1.7, .85, 1.04), paint(c, .7), .02)
    for sx in (-.75, .75):
        rod('Cart pole', (x + sx, y - .35, 1.0), (x + sx, y - .35, 2.15), .04, paint('wood', .8))
    box('Canopy', (x, y - .05, 2.2), (1.9, 1.1, .18), paint('red', .7), .02)
    lantern(x - .95, y - .42, 'red', '', rng)
    if text:
        label(text[:8], (x, y - .62, 2.2), .16, paint('cream', .3, 0, 1))


def bus_seat_row(x, y, c, text, rng):
    """Padded double vinyl bus seats with grab handles."""
    seat_mat = paint('navy' if c in ('wood', 'brown') else c, .55)
    for dy in (-.45, .55):
        box('Bus seat base', (x, y + dy, .24), (.82, .44, .44), paint('slate', .6), .02)
        box('Bus cushion', (x, y + dy - .02, .48), (.84, .46, .10), seat_mat, .02)
        box('Bus seatback', (x, y + dy + .19, .86), (.84, .11, .72), seat_mat, .03)
        rod('Grab bar', (x - .36, y + dy + .21, 1.24), (x + .36, y + dy + .21, 1.24), .02, paint('gray', .3, .8))


def bus_driver_cab(x, y, c, text, rng):
    box('Bus dash', (x, y, .58), (1.3, .5, .95), paint('slate', .5), .03)
    rod('Steering column', (x - .25, y - .15, .65), (x - .25, y - .38, 1.05), .035, paint('black', .6))
    disk('Steering wheel', (x - .25, y - .40, 1.08), .22, .04, paint('black', .5), front=True)


def cafeteria_table(x, y, c, text, rng):
    """Long school cafeteria folding table with attached round bench stools."""
    top = paint('cream' if c == 'wood' else c, .35)
    box('Cafeteria table', (x, y, .74), (2.25, .86, .08), top, .02)
    box('Table frame', (x, y, .37), (1.9, .14, .70), paint('slate', .4, .7), .01)
    for dy in (-.56, .56):
        for sx in (-.72, 0, .72):
            rod('Stool post', (x + sx, y + dy, .02), (x + sx, y + dy, .45), .035, paint('slate', .4, .7))
            disk('Cafeteria stool', (x + sx, y + dy, .47), .17, .06, paint('orange' if sx == 0 else 'blue', .45), vertices=14)
    for sx, tc in ((-.55, 'orange'), (.45, 'blue')):
        box('Lunch tray', (x + sx, y - .12, .795), (.38, .26, .03), paint(tc, .4), .006)
        box('Milk carton', (x + sx + .11, y - .15, .845), (.06, .06, .08), paint('white', .5), .005)


def serving_counter(x, y, c, text, rng):
    box('Serving counter', (x, y, .46), (2.4, .74, .92), paint('gray', .35, .6), .02)
    box('Steel top', (x, y, .94), (2.44, .78, .06), paint('white', .2, .7), .01)
    box('Sneeze guard', (x, y - .24, 1.24), (2.35, .03, .45), paint('teal', .08), 0)
    for dx in (-.65, 0, .65):
        box('Food tray', (x + dx, y, 1.0), (.45, .36, .08), paint('orange' if dx == 0 else 'yellow', .4), .01)


def pastry_case(x, y, c, text, rng):
    """Glass bakery display cabinet stocked with layered pastries and cakes."""
    box('Case base', (x, y, .36), (1.95, .74, .72), paint(c if c != 'black' else 'cream', .55), .02)
    box('Glass hood', (x, y, 1.04), (1.9, .68, .62), paint('cream', .08), .01)
    for row_z, pc in ((.78, 'gold'), (1.06, 'pink'), (1.24, 'brown')):
        for k in range(-2, 3):
            disk('Pastry', (x + k * .32, y - .04, row_z), .11, .08, paint(pc, .65), vertices=12)


def bank_counter(x, y, c, text, rng):
    """Bank teller partition with brass bars and glass security pane."""
    box('Marble bank base', (x, y, .52), (2.3, .76, 1.04), paint('cream' if c == 'wood' else c, .35), .02)
    box('Security glass', (x, y - .12, 1.48), (2.2, .05, .86), paint('teal', .08), 0)
    for sx in (-.9, -.3, .3, .9):
        rod('Teller bar', (x + sx, y - .14, 1.04), (x + sx, y - .14, 1.92), .028, paint('gold', .25, .8))
    if text:
        label(text[:8], (x, y - .40, .82), .14, paint('gold', .3, .7))


def vault_door(x, y, c, text, rng):
    """Heavy steel circular bank vault door with locking spokes."""
    box('Vault frame', (x, y, 1.35), (2.1, .35, 2.5), paint('gray', .3, .7), .04)
    disk('Vault wheel door', (x, y - .16, 1.28), .86, .18, paint('slate', .25, .85), front=True, vertices=24)
    torus('Vault wheel ring', (x, y - .30, 1.28), .28, .04, paint('gold', .25, .85), front=True)


def cash_register(x, y, c, text, rng):
    box('Register drawer', (x, y, .46), (.85, .62, .90), paint('wood'), .02)
    box('Register body', (x, y, 1.06), (.48, .38, .28), paint('slate', .3, .7), .02)
    box('Register screen', (x - .08, y - .12, 1.26), (.28, .05, .18), paint('teal', .2, 0, 1.4), .01)


def whiteboard(x, y, c, text, rng):
    box('Board frame', (x, y, 1.45), (1.9, .10, 1.05), paint('gray', .4, .5), .02)
    box('Dry erase board', (x, y - .06, 1.45), (1.76, .03, .92), paint('white', .25), 0)
    if text:
        label(text[:10], (x, y - .09, 1.50), .13, paint('blue', .5))


def mars_rover(x, y, c, text, rng):
    box('Rover chassis', (x, y, .42), (1.1, .75, .36), paint('white', .4, .5), .02)
    box('Solar deck', (x, y + .12, .62), (1.25, .62, .06), paint('navy', .2, .7), .01)
    for dx in (-.48, 0, .48):
        for dy in (-.42, .42):
            wheel = disk('Rover wheel', (x + dx, y + dy, .16), .16, .10, paint('black', .8), vertices=14)
            wheel.rotation_euler.y = math.pi / 2
    rod('Mast neck', (x - .3, y - .25, .58), (x - .3, y - .25, 1.15), .045, paint('gray', .3, .7))
    box('Mast cam', (x - .3, y - .28, 1.18), (.24, .16, .14), paint('cream', .3, .4), .02)


def rocket(x, y, c, text, rng):
    disk('Rocket hull', (x, y, 1.45), .42, 2.3, paint('white', .3, .4), vertices=18)
    cone('Nose cone', (x, y, 2.95), .43, .75, paint('red' if c == 'wood' else c, .4), vertices=18)
    for ang in (0, math.tau / 3, 2 * math.tau / 3):
        box('Rocket fin', (x + .45 * math.cos(ang), y + .45 * math.sin(ang), .45), (.28, .08, .55), paint('red', .5), .02)
    cone('Engine glow', (x, y, .18), .26, .35, paint('orange', .2, 0, 3.5), vertices=14).rotation_euler.x = math.pi


def cat_statue(x, y, c, text, rng):
    tone = 'orange' if c in ('wood', 'brown') else c
    box('Cat body', (x, y + .05, .18), (.26, .42, .22), paint(tone, .8), .05)
    ellipsoid('Cat head', (x, y - .18, .32), (.13, .12, .11), paint(tone, .8))
    for sx in (-.08, .08):
        cone('Cat ear', (x + sx, y - .18, .44), .045, .10, paint(tone, .8), vertices=10)
    rod('Cat tail', (x, y + .24, .22), (x + .06, y + .42, .44), .04, paint(tone, .8))


def dog_statue(x, y, c, text, rng):
    tone = 'gold' if c in ('wood', 'brown') else c
    box('Dog body', (x, y + .06, .24), (.30, .54, .26), paint(tone, .8), .06)
    ellipsoid('Dog head', (x, y - .22, .40), (.14, .16, .13), paint(tone, .8))
    for sx in (-.13, .13):
        box('Floppy ear', (x + sx, y - .22, .35), (.05, .09, .15), paint('brown', .85), .02)
    rod('Dog tail', (x, y + .32, .28), (x, y + .48, .44), .045, paint(tone, .8))


def pencil_prop(x, y, c, text, rng):
    rod('Pencil shaft', (x - .35, y, .12), (x + .35, y, .12), .08, paint('yellow' if c == 'wood' else c, .5))
    cone('Pencil tip', (x + .42, y, .12), .042, .14, paint('cream', .7), vertices=12).rotation_euler.z = -math.pi / 2


def lunchbox(x, y, c, text, rng):
    box('Lunchbox body', (x, y, .20), (.52, .34, .28), paint('red' if c == 'wood' else c, .45), .03)
    torus('Lunchbox handle', (x, y, .38), .10, .025, paint('slate', .5), front=True)


def lunch_bag(x, y, c, text, rng):
    box('Brown lunch bag', (x, y, .26), (.42, .26, .48), paint('cream' if c == 'wood' else c, .88), .02)
    box('Folded bag top', (x, y, .52), (.40, .14, .10), paint('brown', .9), .01)


def bicycle(x, y, c, text, rng):
    for dx in (-.52, .52):
        w = torus('Bike wheel', (x + dx, y, .34), .30, .035, paint('black', .7), front=True)
        w.rotation_euler = (math.pi / 2, 0, 0)
    rod('Bike frame', (x - .50, y, .34), (x + .48, y, .58), .04, paint('red' if c == 'wood' else c, .3, .6))
    rod('Bike fork', (x + .42, y, .34), (x + .38, y, .82), .04, paint('gray', .3, .7))


def dumpster(x, y, c, text, rng):
    box('Dumpster bin', (x, y, .52), (1.7, 1.0, 1.0), paint('green' if c == 'wood' else c, .65, .3), .03)
    box('Dumpster lid', (x, y + .05, 1.06), (1.76, 1.04, .10), paint('black', .75), .02)


def spiral_stairs(x, y, c, text, rng):
    """Curved stone & brass spiral steps wrapping a central tower column."""
    rod('Center spire', (x, y, 0), (x, y, 2.8), .14, paint('black', .4, .7))
    for k in range(10):
        ang = k * .48 - 1.2
        r = .78
        step = box('Stair tread', (x + r * math.cos(ang), y + r * math.sin(ang), .14 + k * .22), (.92, .38, .12), paint('gray', .8), .02)
        step.rotation_euler.z = ang
        rod('Stair baluster', (x + 1.15 * math.cos(ang), y + 1.15 * math.sin(ang), .18 + k * .22),
            (x + 1.15 * math.cos(ang), y + 1.15 * math.sin(ang), .95 + k * .22), .025, paint('gold', .3, .8))


def crosswalk_stripe(x, y, c, text, rng):
    for k in range(-3, 4):
        box('Crosswalk stripe', (x + k * .58, y - .3, .012), (.32, 1.85, .02), paint('white', .75), .004)


def traffic_light(x, y, c, text, rng):
    rod('Signal pole', (x, y, 0), (x, y, 2.75), .06, paint('black', .4, .6))
    box('Signal housing', (x, y - .12, 2.45), (.28, .24, .72), paint('black', .5), .02)
    for z, lc, on in ((2.65, 'red', 3.0), (2.45, 'yellow', .2), (2.25, 'green', .2)):
        disk('Signal lamp', (x, y - .25, z), .07, .03, paint(lc, .2, 0, on), front=True, vertices=12)


def printing_press(x, y, c, text, rng):
    box('Press bed', (x, y, .52), (1.6, .9, 1.04), paint('gray', .4, .7), .02)
    disk('Roller', (x, y - .1, 1.18), .25, 1.2, paint('gold', .35, .8), vertices=14)
    box('Paper stack', (x + .45, y - .2, 1.12), (.4, .35, .18), paint('white', .9), 0)


def hoop(x, y, c, text, rng):
    steel = paint('gray', .28, .72)
    box('Basket support', (x, y + .25, 1.48), (.11, .11, 2.96), steel)
    box('Backboard', (x, y, 2.58), (1.36, .10, .86), paint('white'), .025)
    for dx in (-.25, .25):
        box('Target side', (x + dx, y - .065, 2.54), (.034, .02, .34), paint('orange'), 0)
    for z in (2.37, 2.71):
        box('Target edge', (x, y - .065, z), (.53, .02, .034), paint('orange'), 0)
    torus('Hoop rim', (x, y - .32, 2.34), .25, .027, paint('orange', .3, .3))
    for i in range(10):
        a = math.tau * i / 10
        for twist in (-.68, .68):
            rod('Woven net', (x + .24 * math.cos(a), y - .32 + .24 * math.sin(a), 2.34),
                (x + .14 * math.cos(a + twist), y - .32 + .14 * math.sin(a + twist), 2.04),
                .008, paint('white'))


def art_wall(x, y, c, text, rng):
    box('Gallery panel', (x, y, 1.25), (1.58, .095, 2.5), paint('navy'), .025)
    for i in range(6):
        u, v = x + (i % 2 - .5) * .72, .62 + (i // 2) * .71
        box('Mounted print', (u, y - .06, v), (.62, .04, .61), paint('cream'), .008)
        color = rng.choice(('blue', 'pink', 'gold', 'green', 'red'))
        disk('Ink circle', (u - .08, y - .09, v + .06), .155, .018, paint(color), front=True)
        box('Ink stroke', (u + .08, y - .111, v - .07), (.15, .02, .34),
            paint('orange' if color != 'gold' else 'teal'), 0).rotation_euler.y = .65


def shelter(x, y, c, text, rng):
    for side in (-1, 1):
        box('Canopy post', (x + side, y, 1.21), (.09, .09, 2.42), paint('navy'))
    box('Tinted rain shield', (x, y + .07, 1.37), (1.94, .05, 1.75), paint('teal', .15, .32))
    box('Canopy', (x, y - .28, 2.42), (2.24, .98, .11), paint('gold'), .035)
    bench(x, y - .35, 'navy', '', rng)


def custom_piece(kind, x, y, c, text, rng):
    """Synthesize a crisp, readable 3D silhouette for any story-invented object name."""
    low = kind.casefold()
    if low in ('drum_kit','drum_set','snare_drum','drums'):
        return drum_kit(x,y,'red',text,rng)
    if 'balloon' in low:
        return party_balloons(x,y,c,text,rng)
    if low in ('mixing_desk','computer_screen','recording_display','audio_console'):
        return music_desk(x,y,c,text,rng)
    if low.endswith('_door'):
        return door(x, y, c, text, rng)
    for keys, fn in (
        (('basketball_hoop', 'basketball_net', 'backboard'), hoop),
        (('bus_shelter', 'shelter', 'tram_stop'), shelter),
        (('art_panel', 'display_board', 'gallery_wall', 'poster_wall', 'drawing_board', 'art_wall'), art_wall),
        (('piano', 'organ', 'synth', 'harp'), piano),
        (('aquarium', 'coral', 'fish', 'tank', 'terrarium'), aquarium),
        (('turnstile', 'subway', 'ticket_gate'), turnstile),
        (('arcade', 'kiosk', 'slot'), arcade),
        (('lighthouse', 'beacon', 'prism'), lighthouse),
        (('gazebo', 'pavilion', 'Bandstand'), gazebo),
        (('mirror', 'vanity'), mirror),
        (('easel', 'canvas', 'painting'), easel),
        (('cello', 'violin', 'guitar'), cello),
        (('hourglass', 'timer', 'sundial'), hourglass),
        (('radio', 'broadcast', 'tower', 'dish'), radio_console),
        (('windmill', 'turbine', 'propeller'), windmill),
        (('train', 'tram', 'booth', 'carriage'), train_seat),
        (('console', 'panel', 'radar', 'sonar', 'terminal', 'switchboard'), control_panel),
        (('microscope', 'lab', 'centrifuge'), microscope),
        (('mic', 'podium', 'stage'), stage_mic),
        (('case', 'trophy', 'cabinet', 'vitrine'), display_case),
        (('bell', 'gong', 'chime'), bell),
        (('bar', 'counter', 'cafe', 'tea_bar', 'espresso'), bar_counter),
        (('neon', 'billboard', 'marquee'), neon_sign),
        (('projector', 'cinema', 'camera'), projector),
        (('cauldron', 'vat', 'still', 'kettle'), cauldron),
        (('pedestal', 'altar', 'shrine', 'plinth'), pedestal),
        (('gear', 'clockwork', 'orrery', 'cog'), gear_wheel),
        (('bridge', 'walkway', 'overpass', 'dock', 'pier'), bridge),
        (('arch', 'portal', 'gatehouse'), arch),
        (('kiln', 'furnace', 'foundry', 'smelter'), kiln),
        (('cart', 'stall', 'ramen', 'noodle', 'bakery_cart'), ramen_cart),
        (('press', 'loom', 'lathe'), printing_press),
        (('toll', 'booth', 'kiosk', 'ticket'), counter_desk),
        (('kettle', 'teapot', 'coffee', 'tea'), bar_counter),
        (('drawer', 'dresser', 'nightstand', 'closet', 'wardrobe'), desk),
        (('bus_seat', 'aisle_seat', 'passenger_seat'), bus_seat_row),
        (('driver', 'wheel', 'cab'), bus_driver_cab),
        (('cafeteria', 'lunch', 'canteen', 'booth'), cafeteria_table),
        (('serving', 'salad', 'steam_table'), serving_counter),
        (('pastry', 'croissant', 'pie', 'cupcake', 'bakery'), pastry_case),
        (('spiral', 'stairwell', 'stairs', 'step'), spiral_stairs),
        (('crosswalk', 'zebra'), crosswalk_stripe),
        (('traffic', 'signal'), traffic_light),
        (('bank', 'teller', 'cashier_desk'), bank_counter),
        (('vault', 'safe_door'), vault_door),
        (('register', 'pos', 'checkout'), cash_register),
        (('whiteboard', 'dry_erase', 'bulletin'), whiteboard),
        (('rover', 'mars', 'probe', 'lander'), mars_rover),
        (('rocket', 'shuttle', 'spaceship', 'capsule'), rocket),
        (('cat', 'kitten', 'feline'), cat_statue),
        (('dog', 'puppy', 'hound'), dog_statue),
        (('pencil', 'crayon', 'marker'), pencil_prop),
        (('lunchbox', 'bento'), lunchbox),
        (('lunch_bag', 'trash_bag', 'paper_bag'), lunch_bag),
        (('bike', 'bicycle', 'scooter'), bicycle),
        (('dumpster', 'trash_bin', 'bin'), dumpster),
        (('chair', 'stool', 'armchair', 'recliner'), chair),
        (('bench', 'bleacher', 'pew', 'seating'), bench),
        (('table', 'dining', 'worktable', 'workbench'), table),
        (('shelf', 'bookcase', 'rack', 'standing_shelf'), bookshelf),
        (('board', 'schedule', 'bulletin', 'chart', 'menu'), whiteboard),
        (('clock', 'watch_face'), wall_clock),
        (('plant', 'fern', 'succulent', 'flower'), plant),
        (('cubby', 'cabinet', 'cupboard', 'wardrobe'), locker),
    ):
        if any('_'+k.lower()+'_' in '_'+low+'_' for k in keys):
            return fn(x, y, c, text, rng)
    # Map meaningful compound nouns to real kit geometry. Never invent a cabinet
    # simply because an unfamiliar object was named.
    for noun in reversed(low.split('_')):
        for candidate in (noun, noun.removesuffix('s')):
            if candidate in BUILDERS:
                return BUILDERS[candidate](x, y, c, text, rng)


STORY_BUILDERS = {
    'scrap_pile': scrap_pile, 'barrel': barrel, 'tire_stack': tire_stack, 'weapon_rack': weapon_rack,
    'training_dummy': training_dummy, 'anvil': anvil, 'forge': forge, 'gate': gate, 'stone_wall': stone_wall,
    'pillar': pillar, 'banner': banner, 'lantern': lantern, 'torii_gate': torii_gate, 'cherry_tree': cherry_tree,
    'filing_cabinet': filing_cabinet, 'chalkboard': chalkboard, 'locker': locker,
    'vending_machine': vending_machine, 'rubble': rubble,
}


def porch_sconce(x,y,c,text,rng):
    box('Sconce mounting plate',(x,y,.19),(.18,.055,.32),paint('black',.4,.6),.015)
    box('Sconce bracket',(x,y-.14,.17),(.10,.27,.07),paint('black',.4,.6),.012)
    box('Lantern warm glass',(x,y-.26,.37),(.21,.19,.30),paint('cream',.25,0,1.1),.015)
    for dx in (-.115,.115):
        for dy in (-.10,.10):
            box('Lantern frame',(x+dx,y-.26+dy,.37),(.025,.025,.35),paint(c,.4,.5),.006)
    box('Lantern cap',(x,y-.26,.55),(.28,.26,.06),paint(c,.35,.5),.012)
    box('Lantern base',(x,y-.26,.18),(.27,.25,.06),paint(c,.35,.5),.012)


def woven_doormat(x,y,c,text,rng):
    box('Woven mat base',(x,y,.025),(.88,.49,.05),paint(c,.88),.018)
    for j in range(15):
        box('Woven mat rib',(x-.39+j*.055,y,.053),(.021,.43,.008),paint('wood',.9),.003)
    for dy in (-.21,.21):
        box('Mat binding',(x,y+dy,.055),(.84,.024,.012),paint('brown',.85),.003)


def flower_planter(x,y,c,text,rng):
    box('Planter body',(x,y,.17),(.70,.30,.32),paint(c,.8),.025)
    box('Planter rim',(x,y,.34),(.74,.34,.055),paint(c,.65),.015)
    box('Potting soil',(x,y,.37),(.62,.23,.035),paint('brown',.95),.01)
    for j in range(5):
        dx=-.24+j*.12
        rod('Plant stem',(x+dx,y,.37),(x+dx,y,.58),.014,paint('green'))
        ellipsoid('Leaf',(x+dx-.045,y,.48),(.065,.035,.024),paint('green'))
        ellipsoid('Bloom',(x+dx,y,.60),(.055,.055,.045),paint(('pink','cream','yellow')[j%3]))


def siding_panel(x,y,c,text,rng):
    for i in range(8):
        box('Siding plank',(x,y,.15+i*.30),(1.5,.10,.285),paint(c,.78),.009)
        box('Siding edge',(x,y-.055,.025+i*.30),(1.5,.035,.035),paint(c,.72),.006)


BUILDERS = {
    'porch_sconce': porch_sconce, 'woven_doormat': woven_doormat, 'flower_planter': flower_planter, 'siding_panel': siding_panel,
    'bed': bed, 'hospital_bed': hospital_bed, 'heart_monitor': monitor, 'table': table, 'chair': chair,
    'sofa': sofa, 'desk': desk, 'bookshelf': bookshelf, 'fridge': fridge, 'kitchen_counter': counter,
    'stove': stove, 'tv': tv, 'door': door, 'window': window, 'stairs': stairs, 'ladder_hatch': ladder,
    'boxes': boxes, 'crate': crate, 'potted_plant': plant, 'tree': tree, 'pine_tree': pine, 'bush': bush,
    'fence': fence, 'house': house, 'shop': shop, 'car': car, 'bus': bus, 'streetlamp': streetlamp,
    'bench': bench, 'fountain': fountain, 'pool': pool, 'signpost': sign, 'wall_clock': wall_clock,
    'telescope': telescope, 'birthday_cake': cake, 'rug': rug, 'picture_frame': frame, 'floor_lamp': lamp,
    'rock': rock, 'mailbox': mailbox, 'tent': tent, 'campfire': campfire, 'boat': boat,
    'front_desk': counter_desk, 'safe': safe, 'statue': statue,
    'piano': piano, 'aquarium': aquarium, 'turnstile': turnstile, 'arcade': arcade, 'lighthouse': lighthouse,
    'gazebo': gazebo, 'mirror': mirror, 'easel': easel, 'cello': cello, 'hourglass': hourglass,
    'radio_console': radio_console, 'windmill': windmill, 'train_seat': train_seat, 'control_panel': control_panel,
    'microscope': microscope, 'stage_mic': stage_mic, 'display_case': display_case, 'bell': bell,
    'bar_counter': bar_counter, 'neon_sign': neon_sign, 'projector': projector, 'cauldron': cauldron,
    'pedestal': pedestal, 'gear_wheel': gear_wheel, 'bridge': bridge, 'arch': arch, 'kiln': kiln,
    'ramen_cart': ramen_cart, 'printing_press': printing_press,
    'bus_seat_row': bus_seat_row, 'bus_driver_cab': bus_driver_cab,
    'cafeteria_table': cafeteria_table, 'serving_counter': serving_counter,
    'pastry_case': pastry_case, 'spiral_stairs': spiral_stairs,
    'crosswalk_stripe': crosswalk_stripe, 'traffic_light': traffic_light,
    'bank_counter': bank_counter, 'vault_door': vault_door, 'cash_register': cash_register,
    'whiteboard': whiteboard, 'mars_rover': mars_rover, 'rocket': rocket,
    'cat': cat_statue, 'dog': dog_statue, 'pencil': pencil_prop,
    'lunchbox': lunchbox, 'lunch_bag': lunch_bag, 'bicycle': bicycle, 'dumpster': dumpster,
    **STORY_BUILDERS,
}
WALL_HUNG = {'window', 'wall_clock', 'picture_frame'}


def floor(kind, interior):
    if kind == 'wood':
        for i in range(-12, 13):
            box('Floor plank', (i * .36, 1, -.05), (.35, 12, .1), paint('wood' if i % 3 else 'brown', .7), .005)
    elif kind == 'tile':
        for i in range(-10, 11):
            for j in range(-8, 9):
                box('Floor tile', (i * .5, j * .5, -.05), (.49, .49, .1),
                    paint('white' if (i + j) % 2 else 'gray', .3), .004)
    elif kind == 'street':
        box('Asphalt', (0, 1, -.06), (20, 14, .12), paint('navy', .35, .2), 0)
        box('Sidewalk', (0, 2.0, .04), (20, 1.6, .12), paint('gray', .7), .01)
        for i in range(-8, 9):
            box('Lane mark', (i * 1.2, -1.4, .002), (.6, .1, .01), paint('white', .5), 0)
    else:
        tone = {'carpet': 'purple', 'grass': 'green', 'sand': 'cream', 'snow': 'white', 'stone': 'gray',
                'dirt': 'brown', 'concrete': 'gray'}.get(kind, 'gray')
        box('Ground', (0, 1.5, -.06), (22, 16, .12), paint(tone, .95), 0)
        if kind == 'grass':
            rng = random.Random(4)
            for _ in range(60):
                box('Grass tuft', (rng.uniform(-6, 6), rng.uniform(-2, 8), .03), (.12, .12, .08),
                    paint('green', .9), .01)


WALL_TONES = {  # lived-in wall colors; pale kit colors read as a gray wash once the room is lit for mood
    'cream': (.58, .43, .27), 'white': (.55, .53, .49), 'gray': (.30, .32, .35), 'black': (.08, .08, .09),
}


ROOM_STYLES = (  # what kind of room a set's name describes, so a bus or lighthouse never looks like a living room
    ('sound', r'recording|control room|practice booth|sound booth|music store|mixing|music room'),
    ('bus', r'school bus|city bus|\bbus\b|transit car|subway car|train car|shuttle'),
    ('lighthouse', r'lighthouse|lantern tower|watchtower|stairwell|beacon'),
    ('raw', r'basement|cellar|garage|workshop|workbench|storage|bunker|boiler|shed|warehouse|crawl'),
    ('attic', r'attic|loft|rafter'),
    ('tiled', r'kitchen|bath|bakery|diner|caf|cafeteria|restaurant|laundry|locker|shower|pantry'),
    ('hall', r'armou?ry|arsenal|dojo|temple|shrine|castle|throne|arena|guild|barracks|great hall|training|keep\b|'
             r'chapel|sanctum|fortress|palace|tower hall|war room|vault'),
    ('gallery', r'gallery|exhibit|art room|print room|drawing room|art supply|museum|display room'),
    ('library', r'library|reading room|bookshop|bookstore|book corner'),
    ('theater', r'theatre|theater|stage|auditorium|performance|comedy|cinema|concert'),
    ('plain', r'school|class|office|hospital|clinic|ward|shop|store|station|lobby|library|gym|hall\b|museum|bank|'
              r'police|court|church|lab|studio|corridor|counter|archive|records|headquarters'),
)


def room_style(name):
    """raw, attic, tiled, plain or home (wallpaper), from the set's name."""
    name = str(name or '').casefold()
    return next((style for style, pattern in ROOM_STYLES if re.search(pattern, name)), 'home')


def shell(wall, rng, name=''):
    """A room the size of a real bedroom or kitchen, dressed for what it is: wallpaper over wainscoting at home,
    a tiled splashback in a kitchen, painted block in a school or shop, bare concrete and joists in a basement,
    planks and rafters in an attic."""
    style = room_style(name)
    tone = WALL_TONES.get(wall) or tuple(v * .85 for v in KIT_COLORS.get(wall, (.5, .45, .4)))
    if style == 'raw':
        tone = (.27, .27, .28)
    elif style == 'attic':
        tone = (.36, .22, .12)
    w = material(f'Room wall {style} {wall}', tone, 0, .9)
    line = material(f'Room line {style} {wall}', tuple(v * .72 for v in tone), 0, .9)
    trim = paint('white', .5)
    if style == 'bus':  # narrow bus aisle with passenger windows along both sides, overhead poles & dash
        cabin = paint('yellow' if 'school' in name.casefold() else 'cream', .5)
        trim_b = paint('blue', .5)
        box('Bus back bulkhead', (0, 2.95, 1.55), (2.7, .18, 2.8), cabin, .02)
        box('Rear emergency glass', (0, 2.85, 1.65), (.9, .04, .95), paint('teal', .08, 0, .8), .01)
        box('Rubber aisle mat', (0, .8, .008), (.88, 6.2, .016), paint('black', .85), 0)
        for side in (-1, 1):
            box('Bus lower wall', (side * 1.42, -.2, .52), (.14, 7.6, 1.04), cabin, .01)
            box('Bus trim stripe', (side * 1.34, -.2, .95), (.04, 7.6, .10), trim_b, 0)
            box('Bus roof pillar', (side * 1.42, -.2, 2.35), (.14, 7.6, .52), paint('cream', .5), .01)
            for yw in (-1.5, .1, 1.7):
                box('Bus window pillar', (side * 1.40, yw - .75, 1.55), (.12, .12, 1.08), paint('black', .5), .01)
                box('Bus side glass', (side * 1.43, yw, 1.55), (.04, 1.32, .96), paint('teal', .08, 0, .9), 0)
            rod('Overhead grab rail', (side * .62, -2.5, 2.25), (side * .62, 2.5, 2.25), .024, paint('gray', .2, .8))
        box('Ceiling', (0, -.2, 2.65), (2.8, 7.8, .12), paint('cream', .7), .02)
        for yw in (-1.2, .6, 2.0):
            box('Bus dome lamp', (0, yw, 2.58), (.35, .18, .04), paint('white', .2, 0, 3.2), 0)
        return
    box('Back wall', (0, 3.05, 1.6), (7, .2, 3.2), w, .01)
    for side in (-1, 1):
        box('Side wall', (side * 3.4, -.8, 1.6), (.2, 8.0, 3.2), w, .01)
    if style == 'lighthouse':  # curved stone tower walls + brass beam accents (no living room wallpaper)
        stone = material(f'Lighthouse stone {wall}', (.46, .45, .43), 0, .92)
        for obj in [o for o in bpy.data.objects if o.name.startswith(('Back wall', 'Side wall'))]:
            obj.data.materials.clear()
            obj.data.materials.append(stone)
        for k in range(1, 10):
            box('Tower stone ring', (0, 2.945, k * .32), (7, .012, .02), line, 0)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('slate', .85), 0)
        lamp_light((0, 1.2, 2.6), (1, .72, .35), 95, .25)
        return
    if style == 'raw':  # concrete block courses, open joists, a bare bulb
        for k in range(1, 11):
            box('Block course', (0, 2.945, k * .3), (7, .012, .018), line, 0)
            for side in (-1, 1):
                box('Block course', (side * 3.29, .9, k * .3), (.012, 4.6, .018), line, 0)
        for k in range(-3, 4):
            box('Joist', (k * .95, .9, 3.08), (.1, 4.6, .22), paint('wood', .8), .005)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('brown', .9), 0)
        rod('Bulb cord', (.3, 1.4, 3.2), (.3, 1.4, 2.62), .006, paint('black'))
        ellipsoid('Bare bulb', (.3, 1.4, 2.56), (.06, .06, .08), paint('yellow', .2, 0, 6))
        lamp_light((.3, 1.4, 2.45), power=70, radius=.05)
        return
    if style == 'hall':  # dressed stone, pillars, banners and torches: an armory, a dojo, a temple, a castle
        stone = material(f'Hall stone {wall}', (.42, .38, .33), 0, .95)
        for obj in [o for o in bpy.data.objects if o.name.startswith(('Back wall', 'Side wall'))]:
            obj.data.materials.clear()
            obj.data.materials.append(stone)
        for k in range(1, 10):
            box('Stone course', (0, 2.945, k * .34), (7, .012, .02), line, 0)
            for side in (-1, 1):
                box('Stone course', (side * 3.29, .9, k * .34), (.012, 4.6, .02), line, 0)
        banner_color = rng.choice(('red', 'navy', 'purple', 'green', 'gold'))
        for x in (-2.4, -.8, .8, 2.4):
            box('Hall pillar', (x, 2.75, 1.6), (.4, .4, 3.2), paint('cream', .8), .02)
        for x in (-1.6, 1.6):
            box('Hall banner', (x, 2.9, 2.0), (.75, .03, 1.5), paint(banner_color, .9), .01)
            box('Hall banner emblem', (x, 2.87, 2.15), (.28, .01, .28), paint('gold', .4, .6), .01)
            box('Torch', (x * 1.75, 2.85, 1.9), (.08, .12, .3), paint('black', .5, .6))
            ellipsoid('Torch flame', (x * 1.75, 2.82, 2.1), (.06, .06, .11), paint('orange', .3, 0, 12))
            lamp_light((x * 1.75, 2.5, 2.1), (1, .5, .18), 70, .08)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('brown', .9), 0)
        for k in range(-3, 4):
            box('Beam', (k * .95, .9, 3.12), (.16, 4.6, .2), paint('wood', .8), .005)
        return
    if style == 'attic':  # plank walls under sloping rafters
        for k in range(-11, 12):
            box('Wall plank', (k * .3, 2.945, 1.6), (.012, .012, 3.2), line, 0)
        for side in (-1, 1):
            for k in range(8):
                box('Wall plank', (side * 3.29, -1.2 + k * .6, 1.6), (.012, .012, 3.2), line, 0)
            slope = box('Roof slope', (side * 2.2, -.8, 2.75), (2.6, 8.0, .1), paint('wood', .8), .005)
            slope.rotation_euler.y = side * .62
        for k in range(-2, 3):
            box('Rafter', (k * 1.3, .9, 3.0), (.12, 4.6, .16), paint('brown', .8), .005)
        box('Ceiling', (0, -.8, 3.42), (2.4, 8.0, .1), paint('wood', .8), 0)  # keeps the high camera under the roof
        disk('Attic bulb', (.3, 1.4, 3.0), .07, .07, paint('yellow', .2, 0, 6))
        lamp_light((.3, 1.4, 2.85), power=60, radius=.05)
        return
    if style == 'tiled':  # a tiled splashback below painted wall
        tile = paint('white', .25)
        box('Splashback', (0, 2.93, .7), (7, .04, 1.4), tile, .004)
        for k in range(1, 7):
            box('Tile joint', (0, 2.905, k * .2), (7, .008, .012), paint('gray', .5), 0)
        for k in range(-17, 18):
            box('Tile joint', (k * .2, 2.905, .7), (.012, .008, 1.4), paint('gray', .5), 0)
        box('Crown', (0, 2.92, 3.13), (7, .08, .1), trim, .004)
    elif style == 'plain':  # painted block with a bulletin board and a dado line
        box('Dado line', (0, 2.92, 1.0), (7, .05, .08), paint(rng.choice(('blue', 'teal', 'red', 'green')), .6), .004)
        box('Notice board', (1.3, 2.93, 1.65), (1.1, .04, .7), paint('brown', .9), .01)
        for k, color in enumerate(('cream', 'yellow', 'white', 'pink')):
            box('Notice', (.95 + k * .24, 2.9, 1.62 + (k % 2) * .12), (.18, .01, .22), paint(color, .8), 0)
        box('Baseboard', (0, 2.9, .07), (7, .05, .14), paint('gray', .5), .004)
    else:  # home: wallpaper stripes over wood wainscoting
        panel = paint(rng.choice(('wood', 'brown', 'white')), .7)
        for side in (-1, 1):
            box('Side wainscot', (side * 3.29, -.8, .47), (.04, 8.0, .94), panel, .004)
            for k in range(13):
                box('Wallpaper stripe', (side * 3.29, -4.4 + k * .62, 2.05), (.012, .09, 2.2), line, 0)
        box('Wainscot', (0, 2.93, .47), (7, .04, .94), panel, .004)
        box('Chair rail', (0, 2.91, .95), (7, .06, .05), trim, .004)
        box('Crown', (0, 2.92, 3.13), (7, .08, .1), trim, .004)
        box('Baseboard', (0, 2.9, .07), (7, .05, .14), trim, .004)
        for k in range(-11, 12):
            box('Wallpaper stripe', (k * .3, 2.945, 2.05), (.09, .012, 2.2), line, 0)
    box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('white', .9), 0)
    disk('Ceiling light', (.3, 1.6, 3.18), .16, .04, paint('white', .3, 0, 3))


def dress_room(spec, night, rng):
    """Every interior gets a window, a warm practical and a rug unless the writer already placed them, so no
    room reads as an empty box. A basement gets a small high window and no rug; an attic a round window."""
    style = room_style(spec.get('name'))
    kinds = {piece['kind'] for piece in spec['pieces']}
    spots = {piece['spot'] for piece in spec['pieces']}
    glass = material('Window night' if night else 'Window day', (.04, .08, .22) if night else (.75, .85, 1),
                     0, .1, .8 if night else 2.4)
    x = 2.0 if 'back_left' not in spots and 'back_right' in spots else -1.9
    if style == 'bus':
        return
    if style == 'sound':
        for col in range(12):
            for row in range(4):
                box('Acoustic treatment', ((col-5.5)*.56,2.864,.52+.67*row),(.53,.104,.637),
                    paint(('navy','blue','teal')[(col//3+row//2)%3]),.036)
            box('Wood diffuser',((col-5.5)*.56,2.76,1.56),(.056,.11,2.98),paint('wood'),.008)
        for x in (-2,0,2):
            lamp_light((x,2,2.67),power=28)
        return
    if style in ('gallery', 'library', 'theater'):
        if style == 'gallery':
            for u in (-2.25, 0, 2.25):
                art_wall(u, 2.82, 'navy', '', rng)
                lamp_light((u, 2.32, 2.69), power=30)
        elif style == 'library':
            for u in (-2.35, -.8, .8, 2.35):
                bookshelf(u, 2.68, 'wood', '', rng)
        else:
            for k in range(-12, 13):
                box('Velvet pleat', (k * .28, 2.74 + .07 * (k % 2), 1.56),
                    (.31, .20, 3.12), paint('red' if k % 2 else 'brown'), .07)
            for u in (-2, 0, 2):
                disk('Footlight', (u, 2.50, .15), .115, .10, paint('gold', .2, 0, 3), front=True)
                lamp_light((u, 2.23, .33), power=28)
        return
    if style == 'lighthouse':
        disk('Tower porthole frame', (x, 2.92, 1.85), .36, .08, paint('brass', .3, .8), front=True)
        disk('Tower porthole glass', (x, 2.89, 1.85), .28, .04, glass, front=True)
        return
    if style == 'hall':  # a tall arched slit of light, no rug or sconce
        box('Arrow window', (x, 2.93, 2.1), (.3, .1, 1.1), paint('gray'), .01)
        box('Window glass', (x, 2.9, 2.1), (.22, .04, 1.0), glass, 0)
        return
    if style == 'raw':
        box('High window', (x, 2.93, 2.7), (.9, .1, .4), paint('gray'), .01)
        box('Window glass', (x, 2.9, 2.7), (.8, .04, .3), glass, 0)
        return
    if 'window' not in kinds:
        if style == 'attic':
            disk('Round window', (x, 2.9, 2.1), .34, .06, glass, front=True)
        else:
            box('Window frame', (x, 2.93, 1.75), (1.3, .1, 1.15), paint('white'), .01)
            box('Window glass', (x, 2.9, 1.75), (1.15, .04, 1.0), glass, 0)
            box('Window cross', (x, 2.87, 1.75), (1.15, .03, .05), paint('white'), 0)
            box('Window cross', (x, 2.87, 1.75), (.05, .03, 1.0), paint('white'), 0)
            box('Window sill', (x, 2.84, 1.17), (1.4, .16, .05), paint('white'), 0)
    if style in ('home', 'tiled') and not kinds & {'floor_lamp', 'tv', 'campfire'}:
        x = -2.6 if 'back_left' in spots and 'back_right' not in spots else 2.7
        box('Wall sconce', (x, 2.9, 1.95), (.22, .1, .3), paint('cream', .6, 0, 2.2), .02)
        lamp_light((x, 2.6, 1.9), power=55 if night else 30)
    if style in ('home', 'attic') and 'rug' not in kinds:
        rug(.27, .55, rng.choice(('red', 'navy', 'teal', 'brown', 'purple')), '', rng)
    if style in ('home', 'attic', 'plain') and 'picture_frame' not in kinds:
        frame(-.2 if x > 0 else .2, 2.92, rng.choice(('wood', 'brown', 'gold')), '', rng)


def backdrop(kind, night, rng):
    if kind == 'houses':
        for i in range(-3, 4):
            house(i * 3.1, 6.5 + rng.uniform(0, .6), rng.choice(('blue', 'cream', 'pink', 'teal', 'white')), '', rng)
            if i % 2 == 0:
                tree(i * 3.1 + 1.55, 7.6 + rng.uniform(0, .8), 'green', '', rng)
        for i in range(-4, 5):  # expansive second street + distant tree ridge
            house(i * 3.2 + 1.4, 13.8 + rng.uniform(0, 1.4), rng.choice(('cream', 'navy', 'brown', 'gray')), '', rng)
            ellipsoid('Distant hill', (i * 4.2, 21.5, -.8), (4.6, 3.2, 3.2), paint('green', .95))
    elif kind == 'city':
        for i in range(-6, 7):
            h = rng.uniform(4, 9)
            x = i * 1.5
            box('City block', (x, 8 + rng.uniform(0, 2), h / 2), (1.3, 1.3, h), paint(rng.choice(('navy', 'gray', 'blue'))), .02)
            for k in range(int(h / .8)):
                if rng.random() < .6:
                    box('Lit window', (x + rng.uniform(-.4, .4), 7.3, .5 + k * .8), (.25, .02, .3),
                        paint('yellow', .2, 0, 2.5 if night else .5), 0)
        for i in range(-7, 8):  # deep outer skyscraper skyline for parallax
            tall = rng.uniform(6.5, 12.5)
            x = i * 1.85 + .8
            box('Far skyline', (x, 15.5 + rng.uniform(0, 2), tall / 2), (1.5, 1.5, tall), paint('navy', .7), .02)
            for k in range(2, int(tall / 1.1)):
                if rng.random() < .45:
                    box('Far window', (x + rng.uniform(-.35, .35), 14.7, k * 1.05), (.22, .02, .26),
                        paint('yellow', .2, 0, 1.8 if night else .3), 0)
    elif kind == 'trees':
        for i in range(-7, 8):
            (pine if i % 2 else tree)(i * 1.3 + rng.uniform(-.3, .3), 5.5 + rng.uniform(0, 3), 'green', '', rng)
        for i in range(-8, 9):  # deep conifer treeline + distant hills
            pine(i * 1.45 + .5, 11.2 + rng.uniform(0, 2.4), 'green', '', rng)
        for i in range(-3, 4):
            ellipsoid('Forest ridge', (i * 5.0, 19.5, -.6), (5.2, 3.4, 3.6), paint('green', .95))
    elif kind == 'hills':
        for i in range(-3, 4):
            ellipsoid('Hill', (i * 4.5, 14, -1), (4.5, 3, 3.4), paint('green', .95))
            ellipsoid('Far hill', (i * 5.5 + 2.0, 22, -.5), (5.5, 3.5, 4.4), paint('teal', .95))
    elif kind == 'sea':
        box('Sea', (0, 12, -.1), (60, 18, .1), paint('teal', .1, .2, .3), 0)
        for i in range(-3, 4):
            ellipsoid('Far coast', (i * 6.5, 23, -.6), (5.0, 2.8, 2.5), paint('gray', .9))
    elif kind == 'walls':  # a fortress or academy wall with towers behind the courtyard
        for i in range(-6, 7):
            box('Rampart', (i * 1.6, 7.5, 1.6), (1.6, 1.0, 3.2), paint('gray', .95), .02)
            if i % 2:
                box('Merlon', (i * 1.6, 7.5, 3.45), (.7, 1.0, .5), paint('gray', .95), .02)
        for x in (-7.5, 7.5):
            disk('Watch tower', (x, 8.5, 3), 1.2, 6, paint('cream', .9), vertices=12)
            box('Tower roof', (x, 8.5, 6.3), (2.6, 2.6, .6), paint(rng.choice(('red', 'navy')), .8), .05)
        for i in range(-3, 4):
            box('Wall banner', (i * 3.2, 6.95, 2.2), (.6, .03, 1.2), paint(rng.choice(('red', 'navy', 'gold')), .9))
        for i in range(-3, 4):
            ellipsoid('Distant keep hill', (i * 5.5, 19, -.4), (5.2, 3.2, 3.8), paint('gray', .95))
    elif kind == 'yard':  # corrugated fence, a crane and junk silhouettes
        for i in range(-8, 9):
            box('Corrugated sheet', (i * 1.2, 7, 1.2), (1.18, .08, 2.4), paint(('gray', 'brown', 'orange')[i % 3], .8, .5))
        rod('Crane mast', (4.5, 9, 0), (4.5, 9, 7), .35, paint('yellow', .6, .4))
        rod('Crane arm', (4.5, 9, 6.8), (-1.5, 9, 6.2), .25, paint('yellow', .6, .4))
        rod('Crane cable', (-1.2, 9, 6.2), (-1.2, 9, 3.6), .03, paint('black'))
        box('Crane magnet', (-1.2, 9, 3.5), (.9, .9, .25), paint('black', .5, .7))
        for i in range(-5, 6):
            h = rng.uniform(1.4, 3.2)
            box('Junk heap', (i * 1.9, 9.5 + rng.uniform(0, 1.5), h / 2), (1.8, 1.4, h), paint(rng.choice(('brown', 'gray', 'orange')), .9, .3), .1)
        for i in range(-4, 5):
            box('Yard warehouse', (i * 3.6, 16.5, 2.6), (3.1, 2.4, 5.2), paint('gray', .85), .05)
    elif kind == 'ruins':  # broken buildings after the attack, smoke columns
        for i in range(-4, 5):
            h = rng.uniform(2.0, 6.0)
            box('Broken building', (i * 2.6, 8 + rng.uniform(0, 1), h / 2), (2.2, 1.6, h), paint(rng.choice(('gray', 'cream', 'brown')), .95), .02)
            box('Broken top', (i * 2.6 + .5, 7.95, h - .2), (1.0, 1.7, .7), paint('black', .95), .02)
        for x in (-3.5, 2.5):
            for k in range(5):
                ellipsoid('Smoke', (x + k * .25, 9, 4 + k * 1.1), (.9 + k * .2, .9, .7 + k * .15), paint('gray', .99))
        for i in range(-5, 6):
            box('Far ruin', (i * 3.0 + 1.2, 16, rng.uniform(2.5, 6.0) / 2), (2.4, 2.0, 5.0), paint('gray', .95), .05)
    elif kind == 'mountains':
        for i in range(-3, 4):
            peak = box('Mountain', (i * 6, 20, 2), (7, 7, 7), paint(rng.choice(('gray', 'navy', 'purple')), .95), 0)
            peak.rotation_euler = (math.radians(45), math.radians(35), 0)
            box('Snow cap', (i * 6, 19.2, 6.3), (2.2, 2.2, 1.0), paint('white', .9), .1)
    elif kind == 'desert':
        for i in range(-4, 5):
            ellipsoid('Sand dune', (i * 4.5, 11.5 + rng.uniform(0, 3), -.5), (4.8, 3.2, 2.6), paint('sand' if 'sand' in KIT_COLORS else 'cream', .95))
            if i % 2:
                rod('Saguaro', (i * 3.1, 7.2, 0), (i * 3.1, 7.2, 2.4), .16, paint('green', .9))
        for i in range(-3, 4):
            box('Desert mesa', (i * 6.5, 20.5, 2.4), (4.2, 2.8, 4.8), paint('orange', .95), .08)
    elif kind == 'canyon':
        for i in range(-4, 5):
            h = rng.uniform(4.0, 9.0)
            box('Canyon cliff', (i * 3.4, 9.5 + rng.uniform(0, 2.5), h / 2), (3.1, 2.4, h), paint(rng.choice(('orange', 'brown', 'red')), .95), .06)
            box('Far mesa', (i * 5.2 + 1.4, 18.5, 4.5), (4.5, 3.0, 9.0), paint('brown', .95), .08)
    elif kind == 'neon':
        for i in range(-6, 7):
            h = rng.uniform(4.5, 9.5)
            x = i * 1.6
            box('Neon tower', (x, 8 + rng.uniform(0, 2), h / 2), (1.35, 1.35, h), paint('navy', .6), .02)
            box('Neon billboard', (x, 7.25, 2.2 + (i % 3) * 1.1), (.95, .05, .42),
                paint(('pink', 'teal', 'yellow', 'purple')[abs(i) % 4], .2, 0, 2.8 if night else 1.1), .01)
        for i in range(-6, 7):
            tall = rng.uniform(7.5, 13.0)
            box('Deep tower', (i * 2.0 + .7, 16.0, tall / 2), (1.6, 1.5, tall), paint('black', .7), .02)
    elif kind == 'harbor':
        box('Harbor sea', (0, 12, -.12), (60, 18, .1), paint('teal', .12, .2, .3), 0)
        for i in range(-3, 4):
            boat(i * 4.2, 7.5 + rng.uniform(0, 2), 'wood', '', rng)
        lighthouse(6.2, 13.5, 'red', '', rng)
        for i in range(-3, 4):
            ellipsoid('Coast ridge', (i * 6.5, 22, -.5), (5.2, 3.0, 2.8), paint('gray', .95))
    elif kind == 'forest_mist':
        for i in range(-6, 7):
            (cherry_tree if i % 3 == 0 else pine)(i * 1.5 + rng.uniform(-.3, .3), 5.8 + rng.uniform(0, 3), 'green', '', rng)
        for i in range(-7, 8):
            pine(i * 1.6 + .6, 12.0 + rng.uniform(0, 2.5), 'green', '', rng)
        for i in range(-3, 4):
            ellipsoid('Misty ridge', (i * 5.4, 20.5, -.5), (5.5, 3.5, 4.0), paint('teal', .95))
    elif kind == 'mars':
        for i in range(-4, 5):
            ellipsoid('Red crater rim', (i * 4.2, 10.5 + rng.uniform(0, 2.5), -.4), (3.8, 2.6, 1.9), paint('orange', .92))
            box('Mars basalt ridge', (i * 5.2 + 1.1, 18.0, 2.2), (3.6, 2.5, 4.4), paint('red', .94), .12)
        ellipsoid('Habitat dome', (-5.5, 11.5, .2), (2.4, 2.4, 1.9), paint('cream', .35))
        mars_rover(4.5, 8.2, 'white', '', rng)
        ellipsoid('Mars moon', (-3.2, 24, 9.5), (1.1, 1.1, 1.1), paint('cream', .4, 0, .8))
    elif kind in ('space', 'orbit', 'moon'):
        for i in range(-18, 19):
            ellipsoid('Star', (i * .9 + rng.uniform(-.3, .3), 24, rng.uniform(2.5, 11.0)), (.05, .05, .05),
                      paint('white', .1, 0, 4.0))
        ellipsoid('Planet curve', (0, 22, -9.5), (14, 14, 14), paint('teal' if kind != 'moon' else 'gray', .5, 0, .35))
        torus('Orbital ring', (4.8, 17, 4.6), 2.4, .09, paint('gold', .3, .6), front=False)
    elif kind in ('suburban', 'schoolyard'):
        for i in range(-3, 4):
            house(i * 3.4, 7.2, rng.choice(('cream', 'blue', 'pink', 'white')), '', rng)
            fence(i * 2.1, 5.2, 'white', '', rng)
        for i in range(-3, 4):
            tree(i * 3.8 + 1.5, 11.2, 'green', '', rng)
    elif kind == 'plaza':
        # A pedestrian square with shops at street level and staggered rooflines above.
        for i in range(-4, 5):
            x, y = i * 3.08, 7.1 + .12 * i * i
            h = rng.choice((4.4, 5.9, 7.4))
            tone = rng.choice(('cream', 'pink', 'teal', 'orange', 'white'))
            stripe = rng.choice(('red', 'navy', 'green', 'purple'))
            glass = paint('yellow' if night else 'blue', .18, .28, 1.3 if night else .13)
            box('Shop house', (x, y, h / 2), (3.04, 1.6, h), paint(tone), .04)
            box('Cornice', (x, y, h), (3.13, 1.87, .19), paint('cream'))
            box('Shop glazing', (x, y - .84, 1.15), (2.68, .10, 2.02), glass)
            for dx in (-.76, .76):
                for j in range(round((h - 2.9) / 1.5)):
                    z = 3.36 + 1.5 * j
                    box('Window recess', (x + dx, y - .85, z), (.85, .1, 1), glass)
                    box('Sill', (x + dx, y - .93, z - .54), (1, .27, .105), paint('cream'))
            for j in range(9):
                box('Canvas awning', (x + (j - 4) * .31, y - 1.22, 2.35), (.314, .97, .12),
                    paint(stripe if j % 2 else 'white'), .01).rotation_euler.x = .32
    elif kind in ('bank_street', 'alley'):
        for i in range(-5, 6):
            h = rng.uniform(4.5, 8.5)
            x = i * 2.1
            box('Stone facade', (x, 8.2 + rng.uniform(0, 1.2), h / 2), (1.8, 1.5, h),
                paint('cream' if kind == 'bank_street' else 'gray' if kind == 'alley' else 'brown', .75), .03)
            box('Shopfront beam', (x, 7.4, 2.3), (1.6, .08, .25), paint('gold' if kind == 'bank_street' else 'navy', .4), 0)


def line_wall(made, x, y, wall=3.2):
    """Stand a courtside piece against the side wall: turned lengthwise along it, its outer edge at the wall."""
    tops = [o for o in made if o.parent is None]

    def extent():
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in made if o.type == 'MESH' for c in o.bound_box]
        return (min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts)) if pts else None
    box_ = extent()
    if box_ and box_[1] - box_[0] > box_[3] - box_[2]:
        for o in tops:
            dx, dy = o.location.x - x, o.location.y - y
            o.location.x, o.location.y = x - dy, y + dx
            o.rotation_euler.z += math.pi / 2
        box_ = extent()
    if box_:
        shift = wall - box_[1] if x > 0 else -wall - box_[0]
        for o in tops:
            o.location.x += shift


def build(spec, phase, seed, arch=None, accent='red'):
    """Build one story set. Returns True when it is enclosed (dimmer exterior lights). arch (anime only) swaps
    the Classic room shells and skylines for the universe's own architecture."""
    rng = random.Random(seed)
    night = phase == 'night'
    interior = spec['kind'] == 'interior'
    floor(spec['floor'], interior)
    if arch:
        import anime_sets  # anime only; keeps Classic imports unchanged
        if interior:
            anime_sets.interior(arch, spec.get('walls') or 'cream', night, rng, accent, spec.get('name', ''))
        else:
            anime_sets.exterior(arch, spec.get('backdrop', 'none'), night, rng, accent, spec.get('name', ''))
    elif interior:
        shell(spec.get('walls') or 'cream', rng, spec.get('name', ''))
    else:
        backdrop(spec.get('backdrop', 'none'), night, rng)
    kinds = {p['kind'] for p in spec['pieces']}
    if 'court_lines' in kinds or 'basketball_hoop' in kinds:
        for z, radius, tone in ((.012, 1.22, 'white'), (.017, 1.15, 'orange')):
            disk('Painted center circle', (0, 0, z), radius, .005, paint(tone))
        box('Half court stripe', (0, 0, .022), (.064, 8, .006), paint('white'), 0)
    used = set()
    for number, piece in enumerate(spec['pieces'], 1):
        if piece['kind'] == 'court_lines':
            continue
        kind = piece['kind']
        builder = (arch and anime_sets.piece(kind)) or BUILDERS.get(kind)  # anime: sport and kitchen props first
        spot = piece['spot']
        x, y = SPOTS[spot]
        if interior and spot.startswith('far'):
            x, y = x * .7, 2.4
        if spot in used:
            x += rng.uniform(-.5, .5)
            y += .9
        used.add(spot)
        if interior and kind in WALL_HUNG:
            y = 2.92
        courtside = (arch and interior and not spot.startswith(('back', 'far')) and not re.search(r'net|score|hoop', kind)
                     and anime_sets.room_use(arch, spec.get('name', '')) in ('sports', 'arena'))
        if courtside:  # a court is for play: furniture lines the side wall, out of the rally
            x = math.copysign(2.85, x or 1)
        before = set(bpy.data.objects)
        if builder:
            builder(x, y, piece.get('color', 'wood'), piece.get('text', ''), rng)
        else:
            custom_piece(kind, x, y, piece.get('color', 'wood'), piece.get('text', ''), rng)
        if courtside:
            line_wall(set(bpy.data.objects) - before, x, y)
        for obj in set(bpy.data.objects) - before:
            obj['piece'] = number
    if interior and not arch:
        dress_room(spec, night, rng)
    mood = spec.get('mood', 'warm')
    tint ={'warm': (1, .7, .45), 'cool': (.55, .7, 1), 'neon': (.8, .3, 1), 'pastel': (1, .82, .86),
            'gloomy': (.5, .55, .7)}[mood]
    if interior:
        area('Room light', (.3, .5, 3.0), (.3, .5, 0), 180 if not night else 110, tint, 2.5)
    else:
        sun = bpy.data.lights.new('Sun', 'SUN')
        sun.energy = .25 if night else 3.2
        sun.color = (.5, .6, 1) if night else tint
        obj = bpy.data.objects.new('Sun', sun)
        bpy.context.collection.objects.link(obj)
        obj.rotation_euler = (math.radians(50), 0, math.radians(30))
    return interior


def drum_kit(x, y, c, text, rng, parent=None):
    metal, head = paint('gray', .28, .72), paint('cream')
    disk('Kick drum', (x,y-.24,.308), .31,.39,paint('navy'),parent,front=True)
    disk('Resonant head', (x,y-.446,.308), .288,.03,head,parent,front=True)
    disk('Kick emblem', (x,y-.47,.308), .132,.024,paint(c),parent,front=True)
    for side in (-1, 1):
        xx=x+side*.295
        disk('Snare stand',(xx,y,.301),.024,.594,metal,parent)
        disk('Lacquered tom',(xx,y,.61),.212,.191,paint(c),parent)
        for z in (.516,.701):
            disk('Chrome hoop',(xx,y,z),.22,.026,metal,parent)
        disk('Tom skin',(xx,y,.718),.201,.016,head,parent)
        disk('Cymbal stand',(x+side*.612,y-.09,.51),.018,1.02,metal,parent)
        disk('Brass cymbal',(x+side*.612,y-.09,1.024),.227,.022,paint('gold',.26,.58),parent)
        disk('Cymbal cap',(x+side*.612,y-.09,1.05),.041,.047,metal,parent)


def party_balloons(x, y, c, text, rng):
    for i,tone in enumerate(('yellow','blue','red','teal','pink')):
        px=x+.29*(i-2)
        pz=1.62+(.33 if i%2 else 0)+.1*rng.random()
        rod('Balloon thread',(x,y,.2),(px,y,pz),.008,paint('white'))
        ellipsoid('Festival balloon',(px,y,pz),(.198,.19,.258),paint(tone,.25))
    box('Balloon weight',(x,y,.12),(.31,.29,.24),paint('navy'))


def music_desk(x, y, c, text, rng):
    box('Sound desk',(x,y,.52),(1.54,.65,1.04),paint('navy'))
    for i in range(9):
        box('Channel',(x-.56+i*.14,y,1.05),(.028,.39,.02),paint('gray'))
        box('Fader',(x-.56+i*.14,y+.14*math.cos(i),1.081),(.084,.065,.04),paint('cream'))
    box('Meter panel',(x,y+.28,1.36),(1.45,.11,.62),paint('black'))
    for i in range(16):
        h=.095+.34*abs(math.sin(i*3.43))
        box('EQ bar',(x-.598+.08*i,y+.204,1.116+h/2),(.054,.026,h),paint('green' if i<11 else 'orange'))

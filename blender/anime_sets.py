"""Anime-only set architecture: one world style per universe (render_map.architecture), so a fantasy square reads
as a timber-and-spire town, an old-Japan street as machiya under tiled eaves, a school as a Japanese school.
Reached only from kit.build when the job carries an anime snapshot; Classic sets never import this module."""

import math
import re

import kit
from kit import lamp_light, paint, pine, tree
from scene import box, cone, disk, ellipsoid, material, rod, torus

STYLES = ('medieval_fantasy', 'feudal_japan', 'modern_japan', 'japanese_school', 'scifi_city',
          'victorian_industrial', 'imperial_china', 'wild_frontier')
NATURE = {'trees', 'hills', 'sea', 'mountains', 'desert', 'canyon', 'forest_mist', 'mars', 'space', 'orbit', 'moon',
          'harbor', 'none'}


def glow(color, night, day=.4, dark=3.0):
    return paint(color, .3, 0, dark if night else day)


def gable(x, y, z, w, d, rise, mat, name='Roof slope'):
    """Two pitched slopes over a facade that faces the camera (ridge along x)."""
    a = math.atan2(rise, d / 2)
    for s in (-1, 1):
        box(name, (x, y + s * d / 4, z + rise / 2), (w + .3, math.hypot(rise, d / 2) + .2, .1), mat, .01
            ).rotation_euler.x = -s * a


def tiered_roof(x, y, z, w, d, mat, ridge, tiers=2):
    """Wide eaves stacked upward, each tier narrower, with upturned corner tips (East Asian halls, pagodas)."""
    for k in range(tiers):
        tw, td, tz = w + .6 - k * w * .3, d + .6 - k * d * .3, z + k * .55
        box('Eave', (x, y, tz), (tw, td, .14), mat, .03)
        box('Eave rise', (x, y, tz + .2), (tw * .82, td * .82, .26), mat, .03)
        for sx in (-1, 1):
            cone('Eave tip', (x + sx * tw / 2, y - td / 2, tz + .12), .09, .3, ridge, vertices=6)
    box('Roof ridge', (x, y, z + tiers * .55 + .02), (w * .5, .14, .16), ridge, .02)


def tower(x, y, h, r, wall, roof, spire=1.6):
    disk('Tower', (x, y, h / 2), r, h, wall, vertices=16)
    cone('Spire', (x, y, h + spire / 2), r * 1.25, spire, roof, vertices=16)


# ---------- exterior facades ----------

def medieval_house(x, y, w, h, rng, night):
    timber = paint('brown', .8)
    box('Plaster wall', (x, y, h / 2), (w, 1.8, h), paint(rng.choice(('cream', 'white')), .9), .02)
    box('Stone footing', (x, y - .02, .45), (w + .06, 1.86, .9), paint('gray', .95), .02)
    fy, bays = y - .92, max(2, round(w / .8))
    for k in range(bays + 1):
        box('Timber post', (x - w / 2 + k * w / bays, fy, (h + .9) / 2), (.1, .04, h - .9), timber, 0)
    for z in (h * .55, h - .06):
        box('Timber beam', (x, fy, z), (w, .05, .1), timber, 0)
    for k in range(bays):
        bx = x - w / 2 + (k + .5) * w / bays
        rod('Brace', (bx - w / bays / 2, fy, .95), (bx + w / bays / 2, fy, h * .55 - .05), .04, timber)
        box('Lattice window', (bx, fy - .01, h * .76), (.36, .03, .5), glow('yellow' if night else 'navy', night, .05, 2), 0)
    gable(x, y, h, w, 1.8, rng.uniform(1.1, 1.6), paint(rng.choice(('red', 'brown', 'navy', 'teal')), .85))
    if rng.random() < .5:
        box('Chimney', (x + w * .3, y + .3, h + 1.0), (.3, .3, 1.0), paint('gray', .9), .02)


def medieval(kind, night, rng, accent):
    for i in range(-3, 4):
        medieval_house(i * 3.0, 6.6 + rng.uniform(0, .4), 2.8, rng.uniform(3.4, 4.6), rng, night)
        if i % 2:
            box('Shop banner', (i * 3.0 + .9, 5.62, 2.4), (.4, .03, .9), paint(accent, .9), .01)
    for x in (-2.9, 3.3):  # iron lantern posts on the square
        rod('Lantern post', (x, 4.4, 0), (x, 4.4, 2.6), .06, paint('black', .5, .6))
        box('Lantern cage', (x, 4.4, 2.75), (.22, .22, .3), glow('orange', night, .8, 4), .02)
        lamp_light((x, 4.1, 2.7), (1, .62, .3), 40 if night else 12, .1)
    castle(17, rng)
    cobbles(rng)


def castle(y, rng):
    stone = paint('white', .85)
    roof = paint(rng.choice(('navy', 'blue', 'red')), .7)
    box('Castle wall', (0, y, 2.6), (14, 1.4, 5.2), stone, .03)
    for i in range(-6, 7, 2):
        box('Merlon', (i, y - .3, 5.45), (.8, .8, .5), stone, .02)
    tower(0, y + 1.5, 10, 1.3, stone, roof, 3.2)
    for x in (-4.5, 4.5, -7.5, 7.5):
        tower(x, y + .6, 7 - abs(x) * .25, .9, stone, roof, 2.2)
    for i in range(-3, 4):
        ellipsoid('Castle hill', (i * 5.5, y + 3, -.6), (5.4, 3.4, 3.0), paint('green', .95))


def flagstones():
    """Big worn slabs over a stone floor, so a hall never reads as a shiny empty slab."""
    tones = [paint(t, .97) for t in ('gray', 'cream', 'gray', 'white')]
    for i in range(-4, 5):
        for j in range(-5, 4):
            box('Flagstone', (i * .78 + (j % 2) * .39, j * .78, .006), (.74, .74, .03), tones[(i * 5 + j * 2) % 4], .03)


def cobbles(rng):
    tones = [paint(t, .95) for t in ('gray', 'cream', 'gray')]
    for i in range(-11, 12):
        for j in range(-12, 11):  # reaches past the high wide cameras, so no bare ground shows
            box('Cobble', (i * .44 + (j % 2) * .22, j * .44, .005), (.4, .4, .03), tones[(i * 7 + j * 3) % 3], .04)


def machiya(x, y, w, h, rng, night):
    dark, tile = paint('black', .7), paint('navy', .8)
    box('Plaster upper', (x, y, h / 2), (w, 1.8, h), paint('cream', .9), .02)
    box('Dark timber front', (x, y - .91, h * .3), (w, .04, h * .6), paint('brown', .85), .005)
    for k in range(int(w / .12)):
        box('Lattice slat', (x - w / 2 + .06 + k * .12, y - .95, h * .3), (.035, .03, h * .56), dark, 0)
    box('Pent roof', (x, y - 1.1, h * .62), (w + .3, .9, .09), tile, .01).rotation_euler.x = .3
    gable(x, y, h, w, 1.8, .9, tile)
    box('Noren curtain', (x - w * .15, y - 1.0, 1.55), (w * .35, .02, .55), paint(rng.choice(('navy', 'red', 'teal')), .9), 0)
    ellipsoid('Paper lantern', (x + w * .32, y - 1.15, 1.85), (.13, .13, .19), glow('red', night, .9, 3.5))


def feudal(kind, night, rng, accent):
    for i in range(-3, 4):
        machiya(i * 2.9, 6.6, 2.75, rng.uniform(2.8, 3.4), rng, night)
    for i in range(-6, 7):
        box('Bamboo fence', (i * .9, 4.9, .45), (.85, .06, .9), paint('wood', .9), .01)
    kit.cherry_tree(-3.6, 5.6, 'pink', '', rng)
    pagoda(4.5, 15, rng)
    for i in range(-3, 4):
        ellipsoid('Misty hill', (i * 5.4, 21, -.5), (5.5, 3.5, 4.4), paint('teal', .95))


def pagoda(x, y, rng):
    tile, ridge = paint('black', .7), paint('gold', .4, .6)
    for k in range(4):
        box('Pagoda storey', (x, y, .9 + k * 1.3), (1.6 - k * .22, 1.6 - k * .22, 1.0), paint('red', .7), .02)
        tiered_roof(x, y, 1.45 + k * 1.3, 2.1 - k * .25, 2.1 - k * .25, tile, ridge, 1)
    rod('Finial', (x, y, 6.2), (x, y, 7.6), .05, ridge)


def apartment(x, y, w, h, rng, night):
    box('Concrete block', (x, y, h / 2), (w, 2, h), paint(rng.choice(('white', 'cream', 'gray')), .85), .02)
    for k in range(1, int(h / 1.1)):
        z = k * 1.1
        box('Balcony slab', (x, y - 1.12, z), (w - .2, .3, .08), paint('gray', .8), 0)
        box('Balcony rail', (x, y - 1.25, z + .28), (w - .2, .03, .5), paint('white', .6), 0)
        for dx in (-w / 4, w / 4):
            box('Sliding window', (x + dx, y - 1.01, z + .5), (w / 2.6, .02, .7),
                glow('yellow' if rng.random() < .5 else 'blue', night, .08, 1.6), 0)
    box('Vertical sign', (x + w / 2 - .1, y - 1.2, h * .6), (.3, .12, h * .5), glow(rng.choice(('red', 'yellow', 'teal')), night, .6, 2.4), .01)


def utility_poles(night):
    for x in (-3.6, 1.2, 6.0):
        rod('Utility pole', (x, 4.6, 0), (x, 4.6, 5.4), .1, paint('gray', .8))
        box('Crossarm', (x, 4.6, 5.0), (1.2, .08, .08), paint('gray', .8), 0)
    for z in (4.9, 5.1):
        rod('Power line', (-3.6, 4.6, z), (6.0, 4.6, z - .1), .012, paint('black', .5))


def modern(kind, night, rng, accent):
    for i in range(-3, 4):
        apartment(i * 3.1, 6.8 + rng.uniform(0, .6), 2.9, rng.uniform(4.5, 7.5), rng, night)
    utility_poles(night)
    kit.vending_machine(-2.4, 4.6, 'red', '', rng)
    for i in range(-6, 7):
        tall = rng.uniform(8, 14)
        box('Far tower', (i * 2.2, 16, tall / 2), (1.8, 1.6, tall), paint('navy', .7), .02)


def school_building(y, night, rng):
    wall = paint('white', .85)
    box('School wing', (0, y, 3.4), (14, 2.4, 6.8), wall, .02)
    for row in range(3):
        for col in range(-6, 7):
            box('Class window', (col * 1.05, y - 1.22, 1.3 + row * 2.0), (.85, .03, 1.1), glow('blue', night, .1, 1.4), 0)
    box('Clock tower', (0, y - .2, 7.6), (2.0, 2.0, 2.2), wall, .02)
    disk('School clock', (0, y - 1.22, 7.7), .6, .06, paint('white', .3), front=True)
    for a in (0, 1.2):
        box('Clock hand', (0, y - 1.27, 7.7), (.05, .02, .45), paint('black', .4), 0).rotation_euler.y = a


def school(kind, night, rng, accent):
    school_building(9, night, rng)
    for i in range(-7, 8):
        rod('Fence post', (i * .8, 5.4, 0), (i * .8, 5.4, 1.6), .03, paint('green', .5, .5))
    box('Fence mesh', (0, 5.4, .85), (12, .02, 1.5), material('Fence mesh', (.1, .3, .15), .5, .5), 0)
    for x in (-4.2, -1.4, 2.6, 5.2):
        kit.cherry_tree(x, 6.6, 'pink', '', rng)


def scifi(kind, night, rng, accent):
    for i in range(-5, 6):
        h, x = rng.uniform(5, 11), i * 1.9
        box('Sleek tower', (x, 7.5 + rng.uniform(0, 2), h / 2), (1.6, 1.6, h), paint(rng.choice(('navy', 'white', 'gray')), .25, .5), .05)
        for s in (-.55, .55):
            box('Light strip', (x + s, 6.65, h / 2), (.05, .05, h * .9), glow(accent, night, 1.5, 4), 0)
        if i % 3 == 0:
            box('Holo panel', (x, 6.6, 3.0), (1.1, .03, .7), glow(rng.choice(('teal', 'pink')), night, 1.2, 3), 0)
    rod('Sky bridge', (-5.7, 8, 4.5), (5.7, 8, 5.2), .18, paint('white', .3, .4))
    for i in range(-6, 7):
        tall = rng.uniform(9, 16)
        box('Far spire', (i * 2.3, 17, tall / 2), (1.4, 1.4, tall), paint('navy', .5, .3), .02)


def brick_house(x, y, w, h, rng, night):
    brick = material('Brick', (.42, .14, .08), 0, .9)
    box('Brick facade', (x, y, h / 2), (w, 1.8, h), brick, .02)
    for k in range(1, int(h / .35)):
        box('Mortar', (x, y - .91, k * .35), (w, .01, .02), paint('gray', .9), 0)
    for row in range(int((h - 1) / 1.4)):
        for dx in (-w / 4, w / 4):
            z = 1.3 + row * 1.4
            box('Tall window', (x + dx, y - .92, z), (.45, .03, .8), glow('yellow', night, .1, 2), 0)
            disk('Window arch', (x + dx, y - .92, z + .4), .225, .03, paint('cream', .8), front=True)
    box('Cornice', (x, y - .05, h), (w + .1, 1.9, .16), paint('cream', .8))
    for dx in (-w * .3, w * .25):
        box('Chimney stack', (x + dx, y + .3, h + .6), (.3, .3, 1.2), brick, .01)


def victorian(kind, night, rng, accent):
    for i in range(-3, 4):
        brick_house(i * 3.0, 6.6, 2.85, rng.uniform(4.2, 6.0), rng, night)
    for x in (-2.8, 3.2):
        rod('Gas lamp post', (x, 4.4, 0), (x, 4.4, 2.8), .05, paint('black', .5, .7))
        box('Gas lamp', (x, 4.4, 2.95), (.25, .25, .35), glow('yellow', night, .7, 4), .02)
        lamp_light((x, 4.1, 2.9), (1, .7, .35), 40 if night else 10, .1)
    for x in (-6, -2, 3.5):  # factory stacks and their smoke
        disk('Smokestack', (x, 16, 4.5), .45, 9, material('Brick', (.42, .14, .08), 0, .9), vertices=12)
        for k in range(4):
            ellipsoid('Smoke', (x + k * .4, 16, 9.4 + k * .9), (.8 + k * .3, .8, .6 + k * .2), paint('gray', .99))
    cobbles(rng)


def palace_hall(x, y, w, h, night, rng):
    red, gold = paint('red', .55), paint('gold', .4, .6)
    box('Hall wall', (x, y, h / 2), (w, 2, h), paint('cream', .85), .02)
    for k in range(5):
        disk('Lacquer pillar', (x - w / 2 + .25 + k * (w - .5) / 4, y - 1.1, h / 2), .14, h, red, vertices=14)
    box('Lattice screen', (x, y - 1.02, h * .45), (w * .6, .03, h * .6), paint('wood', .7), .01)
    tiered_roof(x, y - .2, h, w, 2.4, paint(rng.choice(('green', 'gold', 'navy')), .5, .3), gold, 2)
    for dx in (-w / 3, w / 3):
        ellipsoid('Red lantern', (x + dx, y - 1.4, h - .5), (.2, .2, .26), glow('red', night, 1, 4))


def imperial(kind, night, rng, accent):
    palace_hall(0, 7.5, 6.5, 3.4, night, rng)
    for x in (-6.2, 6.2):
        palace_hall(x, 9, 4.5, 3.0, night, rng)
    for i in range(-6, 7):
        box('Courtyard wall', (i * 1.4, 5.2, .7), (1.38, .3, 1.4), paint('red', .7), .01)
        box('Wall tiles', (i * 1.4, 5.2, 1.5), (1.45, .5, .14), paint('green', .6), .02)
    pagoda(8.5, 16, rng)


def hut(x, y, rng):
    disk('Hut wall', (x, y, .8), 1.0, 1.6, paint('wood', .9), vertices=12)
    cone('Thatch roof', (x, y, 2.2), 1.35, 1.3, paint('yellow', .95), vertices=12)
    box('Hut door', (x, y - .98, .6), (.45, .04, 1.1), paint('brown', .8), 0)


def wild(kind, night, rng, accent):
    for x in (-4.8, -1.5, 3.5):
        hut(x, 7 + rng.uniform(0, 1.2), rng)
    for i in range(-6, 7):
        (pine if i % 2 else tree)(i * 1.6 + rng.uniform(-.4, .4), 10 + rng.uniform(0, 2), 'green', '', rng)
    for i in range(-4, 5):
        rock = box('Crag', (i * 3.5, 18, 2.5), (3.2, 2.6, rng.uniform(4, 8)), paint(rng.choice(('gray', 'brown')), .95), .2)
        rock.rotation_euler.z = rng.uniform(-.3, .3)


EXTERIOR = {'medieval_fantasy': medieval, 'feudal_japan': feudal, 'modern_japan': modern, 'japanese_school': school,
            'scifi_city': scifi, 'victorian_industrial': victorian, 'imperial_china': imperial, 'wild_frontier': wild}
SKYLINE = {  # what tells you the world from a field or a beach: one landmark far back
    'medieval_fantasy': lambda night, rng: castle(19, rng),
    'feudal_japan': lambda night, rng: pagoda(5, 16, rng),
    'modern_japan': lambda night, rng: [box('Far tower', (i * 2.4, 22, 5), (1.8, 1.6, 10), paint('navy', .7), .02)
                                        for i in range(-5, 6)],
    'japanese_school': lambda night, rng: school_building(30, night, rng),  # far back: the sea or hills stay in view
    'scifi_city': lambda night, rng: [box('Far spire', (i * 2.6, 22, 7), (1.4, 1.4, 14), paint('navy', .5, .3), .02)
                                      for i in range(-5, 6)],
    'victorian_industrial': lambda night, rng: [disk('Smokestack', (x, 20, 4.5), .45, 9, paint('brown', .9), vertices=12)
                                                for x in (-5, 0, 4)],
    'imperial_china': lambda night, rng: pagoda(6, 17, rng),
    'wild_frontier': lambda night, rng: None,
}


SETTLED = r'village|town|square|market|street|plaza|city|capital|district|port|alley|station|gate|yard|campus'


def exterior(arch, kind, night, rng, accent, name=''):
    """Built-up backdrops and named settlements become the world's own street; open land keeps its nature and
    gains one far landmark."""
    if kind in NATURE and not re.search(SETTLED, name.casefold()):
        kit.backdrop(kind, night, rng)
        SKYLINE[arch](night, rng)
    else:
        EXTERIOR[arch](kind, night, rng, accent)


# ---------- interiors ----------

def walls(tone, name='Room wall'):
    w = material(f'{name} {tone}', tone, 0, .9)
    box('Back wall', (0, 3.05, 1.6), (7, .2, 3.2), w, .01)
    for side in (-1, 1):
        box('Side wall', (side * 3.4, -.8, 1.6), (.2, 8.0, 3.2), w, .01)
    return w


MODERN = ('japanese_school', 'modern_japan', 'scifi_city')  # worlds that have gyms and steel kitchens
ROOMS = (('kitchen', r'kitchen|cook|canteen|cafeteria|dining hall|restaurant|diner|bakery'),
         ('arena', r'arena|stadium|dome|coliseum|tournament|championship|nationals?\b'),  # before 'sports': a court inside
         ('sports', r'gym|court|rink|velodrome|sports hall|field house'),
         ('locker', r'club ?room|locker'))
SCHOOLROOM = r'class|school|homeroom|lecture|study|exam|academy|library|lab|student|council|teacher'


def room_use(arch, name):
    """What a modern world's room is for, from its name: a gym is not a classroom with a chalkboard."""
    return next((use for use, pattern in ROOMS if re.search(pattern, name or '', re.I)), None) if arch in MODERN else None


def sports_hall(night, rng, accent):
    walls((.80, .78, .72), 'Gym wall')
    pad = paint('blue', .8)
    box('Wall pad', (0, 2.93, .6), (7, .06, 1.2), pad, .01)
    for side in (-1, 1):
        box('Side wall pad', (side * 3.28, -.8, .6), (.06, 8, 1.2), pad, .01)
    glass = material('Gym window', (.04, .08, .22) if night else (.75, .85, 1), 0, .1, .8 if night else 2.0)
    for k in range(-3, 4):
        box('High window', (k * .95, 2.93, 2.75), (.75, .04, .5), glass, 0)
    for x in (-2.2, 2.2):
        box('Team banner', (x, 2.89, 1.85), (.8, .03, .9), paint(accent, .9), .01)
        box('Banner stripe', (x, 2.87, 1.65), (.8, .01, .1), paint('white', .6), 0)
    box('Court floor', (0, .4, .006), (6.7, 8.6, .012), material('Court maple', (.78, .55, .30), 0, .35), 0)
    line = paint('white', .5)
    for y in (.3, 2.6):
        box('Court line', (0, y, .014), (5.8, .06, .004), line, 0)
    for side in (-1, 1):
        box('Court line', (side * 2.9, -.4, .014), (.06, 6.0, .004), line, 0)
    box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('gray', .7), 0)
    for k in range(-3, 4):
        rod('Roof truss', (k * .95, -3.5, 3.15), (k * .95, 2.9, 3.15), .04, paint('gray', .4, .7))
    for x in (-1.6, 1.6):
        disk('Gym light', (x, .8, 3.16), .3, .05, paint('white', .3, 0, 5), vertices=16)
    lamp_light((0, .8, 2.9), (1, .95, .85), 120, .5)


def arena_hall(night, rng, accent):
    """A tournament hall, not the school gym: dark walls and stands packed with fans, glowing courtside boards,
    a hanging scoreboard and spotlights, so the court and the ball are the brightest things in frame."""
    walls((.05, .06, .11), 'Arena wall')
    box('Free zone floor', (0, .4, .005), (6.7, 8.6, .01), material('Arena free zone', (.06, .16, .34), 0, .3), 0)
    box('Arena court', (0, -.3, .009), (5.8, 4.4, .01), material('Arena court', (.80, .42, .16), 0, .32), 0)
    line = paint('white', .5)
    for y in (-2.5, -.3, 1.9):
        box('Court line', (0, y, .015), (5.8, .06, .004), line, 0)
    for side in (-1, 1):
        box('Court line', (side * 2.9, -.3, .015), (.06, 4.4, .004), line, 0)
    riser = paint('black', .8)
    skins = [material('Fan skin', tone, 0, .7) for tone in ((.96, .80, .66), (.85, .64, .48), (.62, .44, .30), (.98, .86, .74))]
    shirts = (accent, 'white', 'navy', 'red', 'yellow', accent, 'gray')
    eye = paint('navy', .3)
    fans = 0
    for tier in range(4):  # stands rise against the back wall behind the far court, one row per tier
        y, z = 2.62 + tier * .1, .55 + tier * .42
        box('Stand riser', (0, y, z / 2), (6.6, .12, z), riser, .005)
        for k in range(15):
            if rng.random() < .12:
                continue  # an empty seat now and then reads as a real crowd
            x = -3.0 + k * .43 + rng.uniform(-.06, .06)
            body = box('Fan', (x, y - .02, z + .17), (.24, .1, .32), paint(rng.choice(shirts), .8), .02)
            # a mini avatar, not a peg: a rounded block head, a hair slab with a back, two dark eyes toward the court
            box('Fan head', (x, y - .02, z + .44), (.2, .18, .2), rng.choice(skins), .04)
            hair = paint(rng.choice(('black', 'black', 'brown', 'brown', 'yellow', 'orange', 'white', accent)), .9)
            box('Fan hair', (x, y - .02, z + .545), (.22, .2, .07), hair, .02)
            box('Fan hair', (x, y + .055, z + .47), (.22, .06, .17), hair, .02)
            for dx in (-.045, .045):
                box('Fan eye', (x + dx, y - .112, z + .44), (.035, .01, .055), eye, 0)
            if rng.random() < .25:
                rod('Cheering arm', (x + .1, y - .02, z + .3), (x + .16, y - .05, z + .58), .03, body.active_material)
            fans += 1
    for k in range(-3, 4):  # dark courtside boards with a glowing team stripe: a bright ball reads against them
        box('Courtside board', (k * .95, 2.56, .2), (.9, .04, .32), paint('black', .5), .01)
        box('Board stripe', (k * .95, 2.535, .3), (.86, .01, .05), paint(accent if k % 2 else 'white', .4, 0, 3), 0)
    for side in (-1, 1):
        for tier in range(3):  # side stands, angled toward the court
            z = .5 + tier * .4
            box('Side stand', (side * (3.05 + tier * .1), -.2, z / 2), (.18, 4.4, z), riser, .005)
    box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('black', .9), 0)
    for k in range(-3, 4):
        rod('Roof truss', (k * .95, -3.5, 3.12), (k * .95, 2.9, 3.12), .035, paint('gray', .4, .8))
    box('Hanging scoreboard', (0, 1.6, 2.92), (1.4, .5, .4), paint('black', .5), .02)
    for dx, tone in ((-.36, accent), (.36, 'white')):
        box('Scoreboard face', (dx, 1.34, 2.92), (.6, .02, .3), paint(tone, .4, 0, 3), 0)
    for x in (-2.4, -.8, .8, 2.4):
        disk('Arena light', (x, .3, 3.18), .22, .05, paint('white', .3, 0, 8), vertices=16)
        spot = kit.lamp_light((x, .3, 3.1), (1, .97, .92), 260, .35)
        spot.data.type = 'SPOT'
        spot.data.spot_size, spot.data.spot_blend = 1.1, .5  # the light pools on the court; the stands fall dark
    return fans


def kitchen_room(night, rng, accent):
    walls((.86, .86, .84), 'Kitchen wall')
    grout = paint('gray', .6)
    for k in range(-17, 18):
        box('Tile grout', (k * .2, 2.94, 1.4), (.008, .01, 1.0), grout, 0)
    for z in range(6):
        box('Tile grout', (0, 2.94, .9 + z * .2), (7, .01, .008), grout, 0)
    steel = material('Kitchen steel', (.72, .73, .75), .8, .3)
    box('Back counter', (0, 2.62, .45), (6.6, .6, .9), paint('white', .4), .01)
    box('Counter top', (0, 2.6, .92), (6.7, .66, .05), steel, .005)
    for x in (-2.2, -1.0):
        for dx in (-.2, .2):
            disk('Burner', (x + dx, 2.55, .955), .1, .02, paint('black', .4))
        disk('Stock pot', (x - .2, 2.55, 1.1), .17, .28, steel)
        disk('Fry pan', (x + .2, 2.5, .98), .16, .04, paint('black', .3, .6))
    box('Range hood', (-1.6, 2.75, 2.45), (2.0, .5, .45), steel, .01)
    box('Plate shelf', (1.8, 2.86, 1.95), (1.6, .22, .04), steel, 0)
    for k in range(7):
        disk('Shelf plate', (1.25 + k * .18, 2.84, 2.1), .11, .02, paint('white', .3), front=True)
    rod('Pan rail', (.4, 2.85, 2.3), (2.9, 2.85, 2.3), .015, steel)
    for k in range(4):
        disk('Hanging pan', (.7 + k * .6, 2.83, 2.05), .13, .03, paint('gray', .3, .7), front=True)
    box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('white', .8), 0)
    for x in (-1.5, 1.5):
        ellipsoid('Pendant lamp', (x, 1.2, 2.75), (.18, .18, .12), glow('cream', night, 1.5, 4))
        lamp_light((x, 1.2, 2.6), (1, .85, .65), 70, .2)


def locker_room(night, rng, accent):
    walls((.62, .70, .74), 'Painted block')
    for k in range(1, 10):
        box('Block course', (0, 2.945, k * .32), (7, .012, .016), paint('gray', .8), 0)
    for x in (-2.3, -1.0, 1.4, 2.7):
        kit.locker(x, 2.65, accent, '', rng)
    box('Notice board', (.2, 2.92, 1.7), (.9, .03, .7), paint('wood', .8), .01)
    for k in range(3):
        box('Pinned sheet', (-.05 + k * .25, 2.9, 1.72 + (k % 2) * .12), (.18, .01, .24), paint('white', .7), 0)
    box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('white', .9), 0)
    for x in (-1.6, 1.6):
        box('Fluorescent tube', (x, .6, 3.17), (1.2, .12, .04), paint('white', .3, 0, 4), 0)


ROOM = {'arena': arena_hall, 'sports': sports_hall, 'kitchen': kitchen_room, 'locker': locker_room}


def interior(arch, wall, night, rng, accent, name=''):
    use = room_use(arch, name)
    if use:
        return ROOM[use](night, rng, accent)
    if arch == 'japanese_school' and name and not re.search(SCHOOLROOM, name, re.I):
        return kit.shell(wall, rng, name)  # a bike shop or a home in a school world is not a classroom
    glass = material('Window night' if night else 'Window day', (.04, .08, .22) if night else (.75, .85, 1),
                     0, .1, .8 if night else 2.4)
    if arch == 'feudal_japan':
        walls((.80, .76, .66), 'Shoji paper')
        dark = paint('brown', .8)
        for k in range(-11, 12):
            box('Shoji bar', (k * .3, 2.94, 1.75), (.03, .02, 2.5), dark, 0)
        for z in range(1, 9):
            box('Shoji rail', (0, 2.94, .5 + z * .3), (7, .02, .03), dark, 0)
        box('Wainscot', (0, 2.93, .25), (7, .04, .5), dark, .004)
        for x in (-3.25, -1.1, 1.1, 3.25):
            box('Post', (x, 2.9, 1.6), (.14, .14, 3.2), dark, .01)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('wood', .8), 0)
        for i in range(-3, 4):
            for j in range(-1, 6):
                box('Tatami', (i * .95, j * 1.9 - 3.2 + (i % 2) * .95, .006), (.92, 1.86, .02), paint('yellow', .95), .01)
                box('Tatami border', (i * .95 - .46, j * 1.9 - 3.2 + (i % 2) * .95, .018), (.03, 1.86, .01), paint('black', .8), 0)
        box('Hanging scroll', (-.2, 2.9, 1.85), (.5, .02, 1.2), paint('cream', .8), 0)
        box('Scroll ink', (-.2, 2.88, 1.95), (.08, .01, .7), paint('black', .6), 0)
        ellipsoid('Paper lantern', (1.2, 1.4, 2.6), (.2, .2, .28), glow('cream', night, 1.5, 4))
        lamp_light((1.2, 1.4, 2.4), (1, .75, .45), 60, .2)
    elif arch == 'imperial_china':
        walls((.62, .52, .38))
        red, gold = paint('red', .5), paint('gold', .4, .6)
        for x in (-2.9, -1.0, 1.0, 2.9):
            disk('Lacquer pillar', (x, 2.7, 1.6), .16, 3.2, red, vertices=14)
        torus('Moon gate', (0, 2.92, 1.4), 1.0, .09, gold, front=True)
        for x in (-2.0, 2.0):
            for k in range(-3, 4):
                box('Lattice bar', (x + k * .18, 2.93, 1.6), (.03, .02, 1.8), paint('wood', .7), 0)
            box('Lattice rail', (x, 2.93, 1.6), (1.2, .02, .03), paint('wood', .7), 0)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('navy', .8), 0)
        for k in range(-3, 4):
            box('Gilded beam', (k * .95, .9, 3.12), (.14, 4.6, .16), gold, .005)
        for x in (-1.6, 1.6):
            ellipsoid('Red lantern', (x, 1.6, 2.6), (.2, .2, .27), glow('red', night, 1.2, 4))
            lamp_light((x, 1.4, 2.4), (1, .45, .3), 50, .2)
    elif arch == 'japanese_school':
        walls((.74, .70, .60))
        box('Chalkboard', (0, 2.93, 1.55), (4.2, .04, 1.25), paint('green', .9), .01)
        box('Chalk tray', (0, 2.86, .9), (4.2, .12, .05), paint('wood', .8), 0)
        for k in range(-2, 3):
            box('Chalk writing', (k * .7, 2.9, 1.6 + (k % 2) * .25), (.5, .01, .04), paint('white', .8), 0)
        disk('Wall clock', (2.7, 2.9, 2.6), .22, .04, paint('white', .3), front=True)
        for y in (-1.8, .2, 2.0):  # a wall of windows on the left, as in every classroom
            box('Side window', (-3.29, y, 1.7), (.03, 1.5, 1.4), glass, 0)
            box('Window frame', (-3.27, y, 1.0), (.05, 1.6, .06), paint('white', .5), 0)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('white', .9), 0)
        for y in (-1.0, 1.0):
            for x in (-1.6, 1.6):
                box('Fluorescent tube', (x, y, 3.17), (1.2, .12, .04), paint('white', .3, 0, 4), 0)
    elif arch == 'scifi_city':
        walls((.30, .33, .38), 'Panel')
        for k in range(-5, 6):
            box('Panel seam', (k * .62, 2.94, 1.6), (.02, .01, 3.2), paint('black', .4, .5), 0)
        for z in (.6, 2.6):
            box('Light strip', (0, 2.92, z), (7, .03, .05), glow(accent, night, 2, 4), 0)
            for side in (-1, 1):
                box('Light strip', (side * 3.28, -.8, z), (.03, 8, .05), glow(accent, night, 2, 4), 0)
        box('Wall screen', (1.4, 2.92, 1.6), (1.6, .03, .9), glow('teal', night, 1.2, 2), .01)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('gray', .4, .5), 0)
        for x in (-1.5, 1.5):
            box('Ceiling panel', (x, .8, 3.18), (1.0, 1.0, .03), paint('white', .2, 0, 3), 0)
        box('Deck plate', (0, 1, .004), (7, 9, .01), paint('gray', .35, .6), 0)
    elif arch == 'victorian_industrial':
        walls((.20, .26, .20), 'Wallpaper')
        box('Wood panelling', (0, 2.93, .55), (7, .04, 1.1), paint('brown', .6), .004)
        for side in (-1, 1):
            box('Side panelling', (side * 3.29, -.8, .55), (.04, 8, 1.1), paint('brown', .6), .004)
        box('Tall window', (-1.9, 2.92, 1.9), (.9, .04, 1.7), glass, 0)
        for x in (-2.45, -1.35):
            box('Drape', (x, 2.86, 1.9), (.3, .05, 2.0), paint('red', .9), .02)
        for x in (.8, 2.6):
            rod('Gas sconce', (x, 2.92, 1.8), (x, 2.8, 2.0), .03, paint('gold', .4, .7))
            ellipsoid('Gas flame', (x, 2.78, 2.08), (.07, .07, .1), glow('yellow', night, 2, 5))
            lamp_light((x, 2.5, 2.0), (1, .7, .35), 30, .05)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('brown', .8), 0)
    elif arch == 'wild_frontier':
        walls((.32, .22, .14), 'Log wall')
        for z in range(10):
            box('Log course', (0, 2.94, .16 + z * .32), (7, .1, .3), paint('wood', .9), .06)
        for x in (-2.6, 2.6):
            rod('Rough post', (x, 2.7, 0), (x, 2.7, 3.2), .14, paint('brown', .95))
            ellipsoid('Torch flame', (x * .9, 2.8, 2.2), (.07, .07, .12), glow('orange', night, 3, 8))
            lamp_light((x * .9, 2.5, 2.2), (1, .5, .2), 50, .08)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('brown', .9), 0)
    elif arch == 'modern_japan':
        kit.shell(wall, rng, 'apartment')
        box('Sliding door', (2.2, 2.92, 1.1), (1.4, .03, 2.2), paint('cream', .7), .01)
        for x in (1.8, 2.6):
            box('Door frame bar', (x, 2.9, 1.1), (.04, .02, 2.2), paint('brown', .7), 0)
    else:  # medieval_fantasy: dressed stone, timber beams, an arched window, a candle wheel, the crest banners
        stone = walls((.45, .40, .33), 'Castle stone')
        flagstones()
        line = paint('gray', .9)
        for k in range(1, 10):
            box('Stone course', (0, 2.945, k * .34), (7, .012, .02), line, 0)
            for side in (-1, 1):
                box('Stone course', (side * 3.29, .9, k * .34), (.012, 4.6, .02), line, 0)
        box('Arched window', (-1.9, 2.94, 1.75), (.8, .04, 1.2), glass, 0)
        disk('Window arch', (-1.9, 2.94, 2.35), .4, .04, glass, front=True)
        for x in (.9, 2.5):
            box('Crest banner', (x, 2.9, 2.0), (.7, .03, 1.6), paint(accent, .9), .01)
            box('Banner point', (x, 2.9, 1.1), (.5, .03, .5), paint(accent, .9), .01).rotation_euler.y = .785
            disk('Crest', (x, 2.87, 2.2), .17, .02, paint('gold', .4, .6), front=True)
        box('Ceiling', (0, -.8, 3.25), (7, 8.0, .1), paint('brown', .9), 0)
        for k in range(-3, 4):
            box('Beam', (k * .95, .9, 3.12), (.16, 4.6, .2), paint('wood', .8), .005)
        torus('Candle wheel', (.3, 1.2, 2.55), .55, .04, paint('black', .5, .6))
        for k in range(6):
            a = k * math.pi / 3
            ellipsoid('Candle flame', (.3 + .55 * math.cos(a), 1.2 + .55 * math.sin(a), 2.66), (.03, .03, .06),
                      glow('orange', night, 3, 6))
        lamp_light((.3, 1.2, 2.4), (1, .6, .3), 70, .3)


# ---------- pieces the Classic kit lacks: sport and kitchen props named by anime writers ----------
def sport_net(x, y, c, text, rng):
    y, post, mesh = max(y, 1.9), paint('gray', .3, .7), paint('black', .8)
    for side in (-1, 1):
        rod('Net post', (side * 2.7, y, 0), (side * 2.7, y, 2.15), .045, post)
    box('Net top band', (0, y, 2.0), (5.4, .02, .07), paint('white', .5), 0)
    box('Net bottom band', (0, y, 1.25), (5.4, .02, .04), paint('white', .5), 0)
    for k in range(-26, 27):
        box('Net cord', (k * .1, y, 1.62), (.008, .01, .72), mesh, 0)
    for z in range(1, 7):
        box('Net cord', (0, y, 1.25 + z * .107), (5.4, .01, .008), mesh, 0)


def ball_cart(x, y, c, text, rng):
    metal = paint('gray', .3, .7)
    for dx in (-.4, .4):
        for dy in (-.25, .25):
            rod('Cart leg', (x + dx, y + dy, .08), (x + dx, y + dy, .95), .02, metal)
            disk('Cart wheel', (x + dx, y + dy, .05), .05, .04, paint('black', .6))
    for z in (.35, .95):
        for dy in (-.25, .25):
            box('Cart rail', (x, y + dy, z), (.84, .02, .02), metal, 0)
        for dx in (-.4, .4):
            box('Cart rail', (x + dx, y, z), (.02, .52, .02), metal, 0)
    for i in range(10):
        ellipsoid('Ball', (x - .28 + (i % 4) * .19, y - .12 + (i // 4 % 2) * .24, .5 + i // 8 * .2 + .05 * (i % 2)),
                  (.105, .105, .105), paint(('yellow', 'blue', 'white')[i % 3], .5))


def scoreboard(x, y, c, text, rng):
    box('Scoreboard', (x, 2.85, 2.35), (1.5, .12, .8), paint('black', .4), .02)
    for dx, tone in ((-.38, 'red'), (.38, 'yellow')):
        box('Score panel', (x + dx, 2.78, 2.35), (.5, .02, .5), paint('white', .5), 0)
        kit.label(str(rng.randint(8, 24)), (x + dx, 2.76, 2.35), .32, paint(tone, .4, 0, 2))


def bleachers(x, y, c, text, rng):
    if any(o.name.startswith('Stand riser') for o in kit.bpy.data.objects):
        return  # an arena already seats its crowd: no loose stair block on the court
    seat = paint(c if c not in ('wood', 'brown') else 'blue', .6)
    for tier in range(3):
        box('Bleacher riser', (x, y + tier * .45, .22 + tier * .4), (2.6, .45, .44 + tier * .8), paint('gray', .7), .01)
        box('Bleacher seat', (x, y + tier * .45 - .12, .46 + tier * .4 * 2), (2.6, .2, .05), seat, .01)


def cookpot(x, y, c, text, rng):
    kit.stove(x, y, c, text, rng)
    steel = material('Kitchen steel', (.72, .73, .75), .8, .3)
    disk('Stock pot', (x - .17, y, 1.06), .15, .28, steel)
    disk('Pot lid', (x - .17, y, 1.21), .155, .02, steel)
    disk('Fry pan', (x + .17, y, .94), .14, .04, paint('black', .3, .6))
    rod('Pan handle', (x + .3, y, .95), (x + .6, y - .05, .96), .02, paint('black', .5))


def plates(x, y, c, text, rng, n=3, width=1.0):
    for k in range(n):
        px = x + (k - (n - 1) / 2) * width / n
        disk('Plate', (px, y, .79), .17, .02, paint('white', .3))
        ellipsoid('Plated food', (px, y, .83), (.1, .08, .05), paint(rng.choice(('orange', 'gold', 'green', 'brown')), .6))


def judge_table(x, y, c, text, rng):
    box('Judge table', (x, y, .74), (2.4, .7, .07), paint('wood', .6), .01)
    box('Table cloth', (x, y - .3, .55), (2.4, .04, .4), paint('white', .8), 0)
    for dx in (-1.1, 1.1):
        box('Table leg', (x + dx, y, .36), (.07, .6, .72), paint('wood'), 0)
    plates(x, y, c, text, rng, 3, 2.1)
    for k in range(3):
        box('Name card', (x - .7 + k * .7, y - .25, .82), (.22, .02, .1), paint('cream', .6), 0)


def dish(x, y, c, text, rng):
    kit.table(x, y, c, text, rng)
    plates(x, y, c, text, rng, 2, .9)


def bike_rollers(x, y, c, text, rng):
    frame = paint('gray', .3, .7)
    for dy in (-.2, .2):
        box('Roller rail', (x, y + dy, .04), (1.5, .04, .04), frame, 0)
    for dx in (-.52, .42, .62):
        drum = disk('Roller drum', (x + dx, y, .06), .055, .38, paint('black', .4, .3))
        drum.rotation_euler = (math.pi / 2, 0, 0)
    kit.bicycle(x, y, c, text, rng)


def bike_rack(x, y, c, text, rng):
    metal = paint('gray', .3, .7)
    for k in range(4):
        torus('Rack loop', (x - .75 + k * .5, y + .25, .45), .3, .025, metal, front=True)
    kit.bicycle(x - .5, y, c, text, rng)
    kit.bicycle(x + .6, y + .12, 'blue' if c in ('wood', 'red') else 'red', text, rng)


PIECES = ((('volleyball_net', 'tennis_net', 'net'), sport_net), (('ball_cart', 'ball_basket', 'ball_bin', 'balls'), ball_cart),
          (('scoreboard', 'score_board', 'score'), scoreboard), (('bleachers', 'bleacher', 'stands', 'grandstand'), bleachers),
          (('judge', 'judges', 'tasting'), judge_table), (('pot', 'pan', 'wok', 'saucepan', 'cookware'), cookpot),
          (('dish', 'plate', 'platter', 'meal'), dish), (('rollers', 'roller', 'trainer'), bike_rollers),
          (('bike_rack',), bike_rack))


def piece(kind):
    """An anime piece builder for a writer's object name ("scoreboard_flip", "judge_table"), or None."""
    if re.search(r'flower|plant|satellite|radar', kind):  # a flower pot is not cookware, a satellite dish not a meal
        return None
    return next((fn for keys, fn in PIECES for k in keys if re.search(rf'(?:^|_){k}(?:_|$)', kind)), None)

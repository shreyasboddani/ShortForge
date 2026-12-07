"""Outdoor and indoor miniature sets for the four additional story worlds."""

import math

import bpy

from scene import box, disk, ellipsoid, label, material, rod


def rock(name, position, scale, paint):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=position)
    piece = bpy.context.object
    piece.name, piece.scale = name, scale
    piece.data.materials.append(paint)
    return piece


def slab(name, paint):
    box(name, (0, .35, -.15), (17, 15, .29), paint, .02)


def alpine(location, phase, rng, m):
    snow = material('Packed snow', (.67, .80, .89), 0, .90)
    slate = material('Glacial shadow', (.14, .26, .39), 0, .88)
    log = material('Honey cedar', (.30, .143, .063), 0, .75)
    amber = material('Shelter amber', (.89, .42, .13), 0, .42, 2.2)
    slab('Packed alpine floor', snow if location != 'snow_lodge' else log)
    if location == 'weather_station':
        box('Raised paved observation deck', (0, -.12, -.045), (9.4, 5.7, .15), slate, .035)
        box('Corrugated weather station', (-1.38, 2.8, 1.18), (3.32, 1.55, 2.38), m['paint'], .06)
        box('Weather station roof', (-1.38, 2.7, 2.43), (3.72, 1.94, .22), m['cream'], .07)
        for x in (-2.52, -1.42, -.32):
            box('Amber station window', (x, 1.99, 1.75), (.77, .07, .53), amber, .028)
        for x in (1.35, 3.37):
            rod('Instrument mast', (x, 1.72, 0), (x, 1.72, 3.70), .093, m['ink'])
            disk('Wind gauge hub', (x, 1.72, 3.43), .18, .16, m['brass'], vertices=16)
            for j in range(3):
                angle = j * math.tau / 3
                cup = (x + .44 * math.cos(angle), 1.72 + .44 * math.sin(angle), 3.48)
                rod('Wind gauge arm', (x, 1.72, 3.48), cup, .032, m['slate'])
                ellipsoid('Wind gauge cup', cup, (.12, .09, .067), amber)
        box('Weather chart board', (1.95, .98, 1.05), (.96, .11, 1.31), m['ink'])
        box('Weather chart', (1.95, .906, 1.26), (.83, .014, .66), m['cream'])
        return
    if location == 'ice_cave':
        for row in range(2):
            for i in range(-6, 7):
                x = i * .84 + .20 * row
                ice = rock('Angled ice chamber', (x, 3.2 + row, 1.30 + row * 1.10),
                           (1.07, .52, rng.uniform(1.32, 2.8)), m['glass'] if (i + row) % 3 == 0 else slate)
                ice.rotation_euler.y = rng.uniform(-.23, .23)
        for x, y in ((-2.3, 1.18), (2.45, .88), (-3.2, -.84)):
            rod('Ice needle', (x, y, .10), (x + .22, y, 1.7), .25, snow)
        disk('Ice pool', (.52, 1.60, .004), 1.21, .013, m['glass'], vertices=32)
        for x in (-3.0, -2.2, -.9, 1.45, 2.52, 3.4):
            tip = rng.uniform(1.95, 3.15)
            rock('Hanging ice at cave entrance', (x, 1.78, 4.1), (.26, .35, 4.1 - tip), m['glass'])
        for x, y in ((-1.4, .42), (1.68, .70), (2.45, -.70), (-2.8, -.9)):
            rock('Ice fragments on the cave floor', (x, y, .04), (.24, .14, .13), slate)
        return
    if location == 'snow_lodge':
        box('Enclosed lodge ceiling', (0, -.60, 3.38), (15, 9.8, .25), log)
        box('Thick cedar back wall', (0, 2.52, 2.28), (12, .23, 4.6), log)
        for j in range(15):
            box('Chinked log', (0, 2.37, .20 + j * .29), (12, .15, .255), log, .07)
        box('Frosted panoramic window', (.9, 2.22, 1.78), (3.5, .11, 1.5), snow)
        for j in range(5):
            rod('Window mullion', (-.84 + j * .87, 2.13, 1.04),
                (-.84 + j * .87, 2.13, 2.58), .08, m['wood'])
        box('Park bench', (2.1, 1.58, .48), (2.3, .54, .15), m['wood'])
        box('Cottage hearth', (-2.46, 2.03, .73), (1.42, .63, 1.46), slate)
        box('Hearth embers', (-2.46, 1.70, .56), (.68, .08, .53), m['gold'])
        for i in range(21):
            y = -4.5 + i * .43
            box('Cedar floorboard joint', (0, y, .001), (13.7, .016, .007), m['wood'], 0)
        box('Long woven lodge runner', (0, -.02, .015), (1.91, 4.6, .026), m['brick'], .02)
        for side in (-1, 1):
            box('Runner border', (side * .84, -.02, .030), (.059, 4.52, .007), m['brass'], 0)
        for x in (-3.0, 2.45):
            box('Lodge table', (x, .44, .75), (1.06, .71, .13), log)
            for dx in (-.39, .39):
                for y in (.19, .69):
                    rod('Splayed table leg', (x + dx, y, 0), (x + dx * .8, .44 + (y - .44) * .75, .73), .063, m['wood'])
            disk('Enamel cup on table', (x - .15, .39, .90), .08, .17, m['cream'], vertices=16)
        for x in (-3.55, 2.76):
            box('Lodge wall sconce back', (x, 2.23, 2.55), (.19, .19, .27), m['ink'])
            box('Lodge sconce glass', (x, 2.08, 2.55), (.15, .17, .22), amber)
    else:
        for j in range(9):
            x = (j - 4) * 3.0
            height = rng.uniform(2.8, 5.5)
            rock('Blue ridge outcrop', (x, 9.4, -.42), (3.4, 3.35, height), slate)
            rock('Sunlit mountain crown', (x - .35, 9.6, height * .55), (2.25, 1.83, height * .46), snow)
        for j in range(11):
            x = (j - 5) * 1.23
            if j % 5:
                disk('Pine trunk', (x, 3.58, .55), .055, 1.1, log, vertices=10)
                for k in range(3):
                    rock('Snow-laden pine tier', (x, 3.58, .78 + k * .38), (.45 - k * .09, .41 - k * .08, .57),
                         snow if k == 2 else m['green'])
        if location == 'rope_station':
            box('Ropeway stone platform', (0, 1.48, .035), (12, 1.61, .18), slate, .04)
            box('Platform edge paint', (0, .71, .132), (12, .12, .025), m['brass'], .01)
            for x in (-3.15, 3.40):
                rod('Ropeway canopy upright', (x, 1.40, .12), (x, 1.40, 3.0), .091, m['ink'])
                box('Canopy warm lamp', (x, 1.22, 2.87), (.34, .23, .16), amber)
            box('Ropeway canopy', (.15, 1.46, 3.04), (7.05, 2.85, .22), m['slate'], .048)
            for x in (-2.3, 1.7):
                rod('Ropeway support', (x, 2.15, 0), (x, 2.15, 3.42), .19, m['ink'])
            rod('Suspension cable', (-7, 2.13, 3.40), (7, 2.13, 3.82), .034, m['ink'])
            box('Orange gondola cabin', (1.6, 2.35, 1.34), (1.77, 1.05, 1.38), m['red'], .18)
            box('Gondola windows', (1.6, 1.80, 1.48), (1.52, .054, .61), m['glass'], .03)
            rod('Gondola hanger', (1.6, 2.19, 2.05), (1.6, 2.19, 3.72), .08, m['brass'])
        else:
            for side in (-1, 1):
                x = side * 2.35
                for y in (-1.60, -.45, .70, 1.85):
                    rod('Weathered trail fence post', (x, y, 0), (x, y, .75), .067, log)
                    disk('Snow on trail post', (x, y, .77), .085, .035, snow, vertices=10)
                for z in (.30, .59):
                    rod('Uphill trail rail', (x, -1.60, z), (x, 1.85, z + .08), .043, log)
            for j in range(8):
                box('Wind drift', (-5.0 + j * 1.45, 1.4 + rng.random(), .06),
                    (.95, .48, .14), snow, .07)


def metro(location, phase, rng, m):
    steel = material('Blue-black rainwater', (.035, .063, .095), .25, .16)
    concrete = material('Metro concrete', (.29, .34, .43), .05, .53)
    signal = material('Violet station glow', (.47, .23, .84), .08, .31, 2.8)
    amber = material('Transit amber', (.96, .45, .17), .05, .45, .60)
    slab('Dark concrete footing', steel)
    if location == 'signal_room':
        box('Old signal room wall', (0, 2.30, 2.15), (14, .24, 4.3), concrete)
        for x in (-3.30, -.45, 2.54):
            box('Tall relay cabinet', (x, 1.78, 1.19), (1.17, .78, 2.35), m['slate'], .06)
            box('Walnut instrument front', (x, 1.377, 1.52), (1.07, .078, 1.44), m['wood'])
            for j in range(3):
                disk('Analog signal gauge', (x + (j - 1) * .30, 1.313, 1.80), .093, .029,
                     m['cream'], front=True, vertices=20)
                disk('Small relay bulb', (x + (j - 1) * .28, 1.328, 1.23), .051, .042,
                     amber if j != 1 else signal, front=True, vertices=16)
            rod('Conduit', (x, 1.85, 2.3), (x, 2.18, 3.70), .063, steel)
        box('Signal room runner', (0, .0, .011), (8, 1.53, .024), m['brick'])
        return
    if location == 'concourse':
        box('Underground tile wall', (0, 3.0, 2), (15, .27, 4), concrete)
        for j in range(-12, 13):
            for k in range(4):
                box('Porcelain subway tile', (j * .45, 2.84, .22 + .40 * k), (.42, .046, .37),
                    concrete if (j + k) % 7 else m['slate'], .008)
        for x in (-4.15, -1.65, 2.05, 4.55):
            box('Station column', (x, 2.42, 1.65), (.31, .42, 3.3), m['slate'])
        box('Platform stripe', (0, .95, .016), (14, .14, .034), amber, .005)
        box('Departure wall display', (0.58, 2.78, 2.36), (2.85, .09, .45), m['ink'])
        label('LOWER CONCOURSE', (.58, 2.71, 2.36), .19, signal)
    else:
        for j in range(-7, 8):
            x, floors = j * 1.33, rng.randint(3, 7)
            height = floors * .78
            box('City tower', (x, 4.7, height / 2), (1.18, 1.32, height), m['slate'])
            for k in range(floors):
                box('Window row', (x, 4.02, .49 + k * .76), (.84, .036, .29),
                    amber if (j + k) % 3 else signal, .008)
        for j in range(-8, 9):
            box('Reflective paver seam', (j * .53, -.42, .001), (.013, 2.3, .006), concrete, 0)
        if location == 'rooftop':
            box('Parapet', (0, 2.26, .40), (13, .37, .84), concrete)
            for x in (-2.28, 2.67):
                box('Rooftop ventilation', (x, 1.48, .54), (.88, .67, 1.08), concrete)
                for j in range(5):
                    box('Vent louvre', (x, 1.13, .26 + j * .14), (.68, .039, .031), steel)
        else:
            for x in (-2.78, 2.87):
                rod('Street light post', (x, 1.64, 0), (x, 1.64, 2.60), .061, concrete)
                box('Backlit street sign', (x, 1.62, 2.61), (.64, .22, .09), signal)
            for j in range(7):
                box('Rain-glazed crosswalk', (-1.25 + j * .42, 1.02, .016), (.29, .82, .021), concrete, .004)


def garden(location, phase, rng, m):
    ground, foliage, bloom = rng.choice((
        ((.14, .29, .086), (.21, .43, .09), (.94, .40, .35)),
        ((.13, .21, .079), (.47, .24, .08), (.94, .65, .17)),
        ((.105, .24, .112), (.14, .33, .24), (.69, .30, .62)),
    ))
    moss = material('Orchard floor', ground, 0, .92)
    leaf = material('Bright leaves', foliage, 0, .68)
    blossom = material('Orchard blossom', bloom, 0, .56)
    clay = material('Fired garden clay', (.43, .19, .084), 0, .77)
    water = material('Canal water', (.07, .31, .31), .42, .22)
    slab('Garden earth', moss)
    box('Walking path', (0, 0, -.021), (12, 2.5, .07), m['sand'], .02)
    if location == 'seed_market':
        box('Seed exchange floor', (0, -.32, .002), (9.5, 5.2, .04), clay)
        for row in range(6):
            for tile in range(15):
                x = (tile - 7) * .56 + (row % 2) * .28
                shade = (m['sand'], m['wood'], clay)[rng.randrange(3)]
                box('Worn clay paver', (x, -2.22 + row * .23, .024), (.55, .22, .021), shade, .012)
        for index, x in enumerate((-2.62, .04, 2.68)):
            color = (m['brick'], m['paint'], m['green'])[index]
            box('Painted seed counter', (x, 1.62, .55), (2.17, .89, 1.10), color, .06)
            box('Seed counter top', (x, 1.49, 1.10), (2.28, 1.04, .13), m['wood'], .038)
            box('Counter sign', (x, 1.15, .78), (1.02, .036, .22), m['cream'], .024)
            label(('HERBS', 'SWAP', 'FLOWERS')[index], (x, 1.12, .78), .11, m['ink'])
            for side in (-1, 1):
                rod('Awning timber post', (x + side * .98, 1.41, .12), (x + side * .98, 1.41, 2.89), .064, m['wood'])
            for stripe in range(7):
                stripe_x = x + (stripe - 3) * .33
                fabric = color if stripe % 2 else m['cream']
                canopy = box('Striped canvas awning', (stripe_x, 1.34, 2.80), (.337, 1.42, .06), fabric, .011)
                canopy.rotation_euler.x = .32
                box('Awning valance', (stripe_x, .65, 2.50), (.335, .064, .25), fabric, .027)
            for j in range(4):
                packet_x = x + (j - 1.5) * .42
                box('Paper seed packet', (packet_x, 1.28, 1.26), (.21, .09, .22), m['cream'], .012)
                box('Printed packet label', (packet_x, 1.226, 1.26), (.14, .02, .078), color, .008)
                disk('Lidded seed jar', (packet_x, 1.81, 1.31), .10, .28, m['sand'], vertices=12)
                disk('Seed jar lid', (packet_x, 1.81, 1.46), .108, .041, color, vertices=12)
        box('Seed exchange sign', (0, 1.76, 3.27), (2.37, .12, .39), m['green'], .026)
        label('SEED EXCHANGE', (0, 1.68, 3.27), .169, m['cream'])
        return
    if location == 'garden_shed':
        box('Painted potting shed wall', (0, 2.15, 2.06), (13, .24, 4.2), m['green'])
        for x in range(-10, 11):
            box('Potting shed plank', (x * .49, 1.99, 1.99), (.445, .14, 4), m['wood'], .018)
        for rack in (.86, 1.80):
            box('Potting shelf', (.07, 1.65, rack), (6.7, .53, .10), m['sand'])
            for j in range(10):
                x = (j - 4.5) * .59
                radius = rng.uniform(.09, .18)
                disk('Pots in the shed', (x, 1.64, rack + .20), radius, .28, clay, vertices=16)
        for x in (-3.48, 3.61):
            box('Shed window light', (x, 1.99, 2.61), (1.22, .045, .89), m['gold'], .018)
        return
    if location == 'greenhouse':
        for x in (-3.7, -1.85, 0, 1.85, 3.7):
            for j in range(8):
                a, b = math.pi * j / 8, math.pi * (j + 1) / 8
                rod('Greenhouse rib', (x, 1.65 + 2.18 * math.cos(a), 2.15 * math.sin(a)),
                    (x, 1.65 + 2.18 * math.cos(b), 2.15 * math.sin(b)), .07, m['brass'])
        for y, z in ((3.20, 1.29), (1.65, 2.15), (2.58, 1.87)):
            rod('Greenhouse crossbar', (-4.3, y, z), (4.3, y, z), .05, m['paint'])
        for j in range(12):
            x = (j - 5.5) * .63
            disk('Terracotta pot', (x, 2.40, .21), .23, .41, clay, vertices=14)
            ellipsoid('Greenhouse foliage', (x, 2.40, .61), (.26, .26, .39), leaf)
            ellipsoid('Garden flower', (x + .09, 2.34, .87), (.105, .105, .09), blossom)
    else:
        for j in range(10):
            x = (j - 4.5) * 1.43
            y = 3.2 + (j % 2) * .69
            rod('Orchard tree trunk', (x, y, 0), (x, y, 1.37), .14, m['wood'])
            for k in range(3):
                ellipsoid('Fruit tree crown', (x + (k - 1) * .37, y + .12 * k, 1.78 + .21 * (k % 2)),
                          (.56, .58, .69), leaf if j % 2 else moss)
                ellipsoid('Fruit', (x + (k - 1) * .35, y - .54, 1.79 + .18 * (k % 2)),
                          (.095, .087, .09), blossom)
        if location == 'garden_bridge':
            box('Turquoise canal', (0, 1.97, .001), (19, .98, .022), water)
            for j in range(-8, 9):
                box('Bridge board', (j * .38, -.10, .027), (.364, 2.10, .081), m['wood'], .017)
            for x in (-3.10, -1.57, 0, 1.57, 3.10):
                rod('Bridge rail post', (x, 1.11, .02), (x, 1.11, .79), .09, clay)
            rod('Bridge handrail', (-3.26, 1.11, .79), (3.26, 1.11, .79), .09, clay)


def orbital(location, phase, rng, m):
    hull = material('Ivory pressure panels', (.50, .63, .74), .30, .29)
    shadow = material('Black orbital sky', (.008, .013, .041), 0, 1, .34)
    teal = material('Cerulean status light', (.102, .63, .83), .08, .28, 2.6)
    planet = material('Observed planet', rng.choice(((.10, .22, .55), (.38, .13, .28), (.06, .36, .42))),
                      .11, .44, .30)
    slab('Station deck', m['slate'])
    if location == 'machine_bay':
        box('Machine bay pressure wall', (0, 2.92, 2.38), (16, .26, 4.8), m['ink'])
        for i, x in enumerate((-3.4, -1.6, .33, 2.33, 4.2)):
            disk('Coolant column', (x, 2.24, 1.34), .30, 2.63, hull, vertices=20)
            for z in (.32, 1.08, 1.83, 2.49):
                disk('Column clamps', (x, 2.24, z), .335, .104, m['slate'], vertices=20)
            box('Machine status bar', (x, 1.91, 1.47), (.116, .049, .68), teal if i % 2 else m['gold'], .019)
        for z in (2.81, 3.17):
            rod('Bay overhead piping', (-8, 2.38, z), (8, 2.38, z), .18, hull)
        return
    if location == 'observatory':
        box('Starlight window void', (0, 5.55, 3.4), (27, .15, 10), shadow, 0)
        ellipsoid('Blue planet', (2.71, 5.18, 2.83), (1.64, .25, 1.43), planet)
        for j in range(40):
            x, z = rng.uniform(-8, 8), rng.uniform(1.0, 5.2)
            disk('Distant star', (x, 5.43, z), rng.uniform(.014, .041), .015, teal, front=True, vertices=8)
        for x in (-3.03, -.93, 1.17, 3.27):
            rod('Octagonal view deck brace', (x, 2.46, .12), (x + .56, 2.46, 3.37), .10, hull)
        box('View deck sill', (0, 2.47, .20), (13, .55, .41), hull, .12)
    else:
        box('Ceramic bulkhead', (0, 2.78, 2.13), (13.7, .23, 4.28), hull)
        for j in range(-6, 7):
            box('Sealed bulkhead joint', (j * .66, 2.64, 1.82), (.033, .027, 2.89), m['slate'], 0)
        if location == 'airlock':
            disk('Circular airlock flange', (1.37, 2.56, 1.35), 1.10, .23, m['ink'], front=True)
            disk('Pressure hatch', (1.37, 2.38, 1.35), .89, .16, hull, front=True)
            disk('Hatch porthole', (1.37, 2.28, 1.51), .26, .075, teal, front=True)
            for j in range(8):
                angle = math.tau * j / 8
                disk('Hatch bolt', (1.37 + math.cos(angle) * .94, 2.31, 1.35 + math.sin(angle) * .94),
                     .05, .053, m['brass'], front=True)
        else:
            for x in (-2.05, 1.46):
                box('Habitat bench', (x, 2.07, .41), (1.82, .85, .37), hull, .14)
                box('Padded seat', (x, 2.05, .61), (1.79, .79, .13), m['paint'], .10)
            box('Crew storage display', (-.29, 2.58, 1.7), (1.29, .10, .33), m['ink'])
            label('CREW QUARTERS', (-.29, 2.49, 1.7), .118, teal)
    for x in (-2.62, 2.76):
        box('Glowing deck guide', (x, 1.28, .018), (.027, 4.3, .025), teal, .008)


BUILDERS = {'alpine': alpine, 'metro': metro, 'garden': garden, 'orbital': orbital}

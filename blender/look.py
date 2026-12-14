"""Procedural sky, surface finishes, scene depth and character detail."""

import math
import random

import bpy

from scene import area, box, disk, ellipsoid, material, rod


OUTDOORS = {
    'village', 'market', 'pier', 'cliff', 'snow_pass', 'rope_station', 'street',
    'rooftop', 'orchard', 'garden_bridge', 'seed_market', 'weather_station',
}


def ramp(nodes, name, low, high):
    node = nodes.new('ShaderNodeValToRGB')
    node.label = name
    node.color_ramp.interpolation = 'EASE'
    node.color_ramp.elements[0].position, node.color_ramp.elements[0].color = low[0], (*low[1], 1)
    node.color_ramp.elements[1].position, node.color_ramp.elements[1].color = high[0], (*high[1], 1)
    return node


def sky(scene, world, setting, phase):
    palettes = {
        'coast': ((.52, .49, .56), (.037, .16, .46)),
        'alpine': ((.44, .62, .83), (.051, .19, .48)),
        'metro': ((.58, .31, .38), (.057, .105, .285)),
        'garden': ((.35, .62, .80), (.043, .23, .58)),
        'orbital': ((.035, .087, .19), (.006, .017, .064)),
    }
    horizon, zenith = palettes[setting]
    if phase == 'night':
        horizon, zenith = ((.16, .25, .51), (.009, .025, .106)) if setting != 'orbital' else palettes[setting]
    elif phase == 'memory':
        horizon, zenith = (.74, .78, .86), (.42, .48, .58)
    elif phase == 'dawn' and setting != 'orbital':
        horizon = tuple(.55 * a + .45 * b for a, b in zip(horizon, (.93, .28, .14)))

    nodes, links = world.node_tree.nodes, world.node_tree.links
    ray = nodes.new('ShaderNodeTexCoord')
    xyz = nodes.new('ShaderNodeSeparateXYZ')
    elevation = nodes.new('ShaderNodeMath')
    elevation.operation = 'ABSOLUTE'
    color = ramp(nodes, 'Horizon to zenith', (.008, horizon), (.38, zenith))
    links.new(ray.outputs['Normal'], xyz.inputs[0])
    links.new(xyz.outputs['Z'], elevation.inputs[0])
    links.new(elevation.outputs[0], color.inputs['Fac'])

    clouds = nodes.new('ShaderNodeTexNoise')
    stretch = nodes.new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (1.7, 2.4, 7.2)
    clouds.inputs['Scale'].default_value = 3.5
    clouds.inputs['Detail'].default_value = 4
    cloud_edge = ramp(nodes, 'Cloud banks', (.50, (0, 0, 0)), (.74, (1, 1, 1)))
    veil = nodes.new('ShaderNodeMath')
    veil.operation = 'MULTIPLY'
    veil.inputs[1].default_value = .67 if phase != 'night' else .31
    mist = nodes.new('ShaderNodeMixRGB')
    mist.blend_type = 'SCREEN'
    mist.inputs[2].default_value = (.72, .77, .84, 1) if phase != 'night' else (*horizon, 1)
    links.new(ray.outputs['Normal'], stretch.inputs[0])
    links.new(stretch.outputs['Vector'], clouds.inputs['Vector'])
    links.new(clouds.outputs['Fac'], cloud_edge.inputs['Fac'])
    links.new(cloud_edge.outputs['Color'], veil.inputs[0])
    links.new(veil.outputs[0], mist.inputs[0])
    links.new(color.outputs['Color'], mist.inputs[1])
    background = nodes.get('Background')
    links.new(mist.outputs['Color'], background.inputs['Color'])
    background.inputs['Strength'].default_value = .64 if phase == 'night' else .76
    for mesh in bpy.context.collection.objects:
        if mesh.name.startswith('Distant air'):
            mesh.hide_render = True
    scene.view_settings.exposure = -.18 if phase == 'night' else .07


def finish_surfaces(only_authored=False):
    for mat in bpy.data.materials:
        name = mat.name.casefold()
        if only_authored and not name.startswith(('authored surface','authored fabric','authored trousers','authored shoes','kit wood','kit brown','kit cream','kit gray')):
            continue
        if not mat.use_nodes or any(word in name for word in ('animated prop', 'glass', 'mist', 'sky', 'gold', 'spark', 'teal',
                                                             'glow', 'star', 'eye', 'face clay', 'hair clay')):
            continue
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shade = nodes.get('Principled BSDF')
        if not shade or shade.inputs['Normal'].is_linked or (only_authored and (shade.inputs['Base Color'].is_linked or shade.inputs['Emission Strength'].default_value>0)):
            continue
        color = tuple(shade.inputs['Base Color'].default_value)[:3]
        coords = nodes.new('ShaderNodeTexCoord')
        grain = nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value = 14 if 'wood' in name or 'cedar' in name else 29
        grain.inputs['Detail'].default_value = 3.0
        grain.inputs['Roughness'].default_value = .65
        grain.inputs['Distortion'].default_value = .20
        stretch = nodes.new('ShaderNodeVectorMath')
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (1, 5, .65) if any(k in name for k in ('wood', 'cedar')) else (1, 1, 1)
        tones = ramp(nodes, 'Subtle material variation', (.12, tuple(c * .79 for c in color)),
                     (.87, tuple(min(1, c * 1.15) for c in color)))
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .11
        bump.inputs['Distance'].default_value = .013
        links.new(coords.outputs['Object'], stretch.inputs[0])
        links.new(stretch.outputs['Vector'], grain.inputs['Vector'])
        links.new(grain.outputs['Fac'], tones.inputs['Fac'])
        links.new(tones.outputs['Color'], shade.inputs['Base Color'])
        links.new(grain.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], shade.inputs['Normal'])


def practical(name, location, tint, power, radius=.30):
    bulb = bpy.data.lights.new(name, 'POINT')
    bulb.color, bulb.energy, bulb.shadow_soft_size = tint, power, radius
    obj = bpy.data.objects.new(name, bulb)
    bpy.context.collection.objects.link(obj)
    obj.location = location


def haze(seed, night):
    if not night:
        return  # Daytime scenes use horizon sky + distant aerial colors; skip expensive 4D volume march
    mat = bpy.data.materials.new('Soft air between the sets')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    scatter = nodes.new('ShaderNodeVolumeScatter')
    scatter.inputs['Color'].default_value = (.42, .56, .84, 1)
    scatter.inputs['Anisotropy'].default_value = .21
    scatter.inputs['Density'].default_value = .018
    links.new(scatter.outputs['Volume'], out.inputs['Volume'])
    box('Low distance haze', (0, 8.5, 1.23), (34, 15.0, 3.2), mat, 0)


def night_glow(scene):
    graph = bpy.data.node_groups.new('Lamp and window glow', 'CompositorNodeTree')
    scene.compositing_node_group = graph
    graph.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    render = graph.nodes.new('CompositorNodeRLayers')
    glow = graph.nodes.new('CompositorNodeGlare')
    glow.inputs['Type'].default_value = 'Fog Glow'
    glow.inputs['Threshold'].default_value = 1.18
    glow.inputs['Strength'].default_value = .38
    result = graph.nodes.new('NodeGroupOutput')
    graph.links.new(render.outputs['Image'], glow.inputs['Image'])
    graph.links.new(glow.outputs['Image'], result.inputs['Image'])


def exterior(setting, location, phase, rng, m, seed):
    night = phase == 'night'
    if setting == 'metro':
        wet = material('Wet inset asphalt', (.044, .075, .14), .31, .21)
        glass = material('Lavender window', (.27, .32, .78), .2, .22, .97)
        stone = material('Weathered limestone trim', (.29, .26, .26), .07, .62)
        brass = material('Window grille metal', (.19, .17, .21), .42, .37)
        for j, facade in enumerate(sorted((obj for obj in bpy.context.collection.objects
                                          if obj.name.startswith('City tower')), key=lambda obj: obj.location.x)):
            x, y, height = facade.location.x, facade.location.y, facade.dimensions.z
            for row in range(round(height / .78)):
                z = .49 + row * .76
                for offset in (-.26, .03, .29):
                    box('Window mullion', (x + offset, y - .71, z), (.038, .032, .30), brass, .006)
                box('Narrow window sill', (x, y - .72, z - .16), (1.02, .12, .048), stone, .008)
            for offset in (-.56, .56):
                box('Stone pilaster', (x + offset, y - .68, height * .5), (.065, .12, height), stone, .010)
            box('Rooftop cornice', (x, y - .02, height + .05), (1.27, 1.38, .11), stone, .026)
            if j % 3 == 0:
                box('Roof service housing', (x - .16, y + .21, height + .26), (.53, .51, .42), m['slate'])
            if j % 3 == 1 and location == 'street':
                awning = box('Street awning', (x, y - .84, 1.08), (1.15, .54, .069), m['brick'], .012)
                awning.rotation_euler.x = .21
        for i in range(-6, 7):
            x = 1.72 * i
            tall = rng.uniform(3.6, 8.1)
            box('Far skyline block', (x, 9.3, tall / 2), (1.48, 1.21, tall), m['ink'], .043)
            for row in range(1, round(tall / .78)):
                for offset in (-.40, 0, .40):
                    if rng.random() > .33:
                        box('Individual distant window', (x + offset, 8.66, row * .78), (.16, .024, .23),
                            glass if (row + i) % 4 else m['gold'], .005)
        for i, x in enumerate((-4.35, -2.4, 2.6, 4.5)):
            y = 1.45 if i % 3 else 2.25
            rod('Streetlamp support', (x, y, 0), (x, y, 2.80), .071, m['ink'])
            box('Porch warm glass', (x, y, 2.65), (.15, .20, .26), m['gold'], .035)
            practical('Amber lamp pool', (x, y - .14, 2.42), (1, .46, .20), 54 if night else 24, .24)
        for i in range(15):
            x, y = rng.uniform(-7, 7), rng.uniform(-2.0, 2.4)
            pool = ellipsoid('Asphalt puddle', (x, y, .001), (.18 + .28 * rng.random(), .08 + .22 * rng.random(), .008), wet)
            pool.rotation_euler.z = rng.random() * math.pi
        for x, y in ((-2.9, -.86), (2.4, -1.03), (-4.9, 1.34), (4.1, 1.18)):
            box('Rain-dark planter', (x, y, .24), (.55, .60, .47), stone, .079)
            for offset in (-.19, .0, .19):
                ellipsoid('City flower foliage', (x + offset, y, .51), (.17, .18, .19), m['green'])
    elif setting == 'alpine':
        crust = material('Snowdrift crust', (.40, .61, .80), .04, .85)
        for i in range(28):
            x, y = rng.uniform(-8.5, 8.5), rng.choice((rng.uniform(-4.2, -1.4), rng.uniform(1.4, 6.0)))
            ellipsoid('Wind bank', (x, y, -.07), (rng.uniform(.23, .88), rng.uniform(.14, .72), .17), crust)
        for i in range(14):
            x, y = rng.uniform(-9, 9), rng.uniform(7, 10)
            h = rng.uniform(.9, 2.2)
            rod('Distant spruce trunk', (x, y, 0), (x, y, h), .049, m['wood'])
            for level in range(3):
                r = (.25 - .049 * level) * h
                ellipsoid('Spruce foliage', (x, y, h * (.69 + level * .16)), (r, r, .35 * h), m['green'])
        for x, y in ((-3.0, -.93), (2.78, -1.03), (-4.2, 1.79), (4.8, 1.89)):
            for j in range(3):
                h = .19 + .16 * j
                rod('Dry alpine grass near the path', (x + .12 * j, y, 0),
                    (x + .12 * j + .10, y, h), .037, m['wood'])
    elif setting == 'garden':
        sprout = material('Meadow grass', (.20, .37, .069), 0, .84)
        shrubs = material('Distant windbreak', (.08, .19, .11), 0, .91)
        for j in range(12):
            x = (j - 5.5) * 1.65
            y = 7.7 + rng.uniform(-1.1, 1.4)
            h = rng.uniform(1.45, 3.50)
            rod('Windbreak trunk', (x, y, 0), (x, y, .82 * h), .099, m['wood'])
            ellipsoid('Uneven windbreak canopy', (x, y, h), (.82, .78, h * .61), shrubs)
        for i in range(47):
            x, y = rng.uniform(-7.5, 7.5), rng.choice((rng.uniform(-2.7, -1.3), rng.uniform(1.4, 5.6)))
            h = rng.uniform(.12, .35)
            rod('Wild leaf', (x, y, .01), (x + .08, y + .043, h), .032, sprout)
            if i % 3 == 1:
                ellipsoid('Pathside flower', (x + .08, y + .043, h), (.053, .05, .03),
                          m['gold'] if i % 7 == 1 else m['brick'])
        rail = -1 if location == 'orchard' else 1
        for x in (-4.8, -3.8, 3.8, 4.8):
            rod('Orchard fence post', (x, 1.4 * rail, 0), (x, 1.4 * rail, .57), .072, m['wood'])
    else:
        for x in (-4.25, -3.15, 2.9, 4.20):
            y = 1.29 if location != 'cliff' else .88
            rod('Seawall timber bollard', (x, y, 0), (x, y, .76), .135, m['wood'])
            disk('Riveted bollard cap', (x, y, .77), .096, .07, m['brass'], vertices=12)
        for i in range(18):
            x, y = rng.uniform(-7.1, 7.1), rng.uniform(1.3, 1.72)
            ellipsoid('Seawall edge moss', (x, y, .007), (.16, .063, .052), m['green'])
    if night or setting in ('alpine', 'metro'):
        haze(seed, night)


def interior(setting, location, m):
    if location == 'ice_cave':
        practical('Blue refraction at ice pool', (.5, 1.42, .62), (.16, .69, 1), 105, .72)
        practical('Blue edge behind the entrance', (-2.8, 1.63, 2.45), (.15, .43, 1), 180, .90)
    elif location == 'snow_lodge':
        area('Lodge reflected window light', (1.75, .4, 2.85), (.2, 0, 1), 185, (.78, .83, 1), 3.6)
        practical('Lodge amber left', (-3.55, 1.92, 2.50), (1, .42, .16), 80, .30)
        practical('Lodge amber right', (2.76, 1.92, 2.50), (1, .49, .24), 90, .31)
        practical('Hearth bounce', (-2.46, 1.17, .72), (1, .30, .10), 68, .54)
    elif setting == 'orbital':
        if location != 'observatory':
            box('Upper pressure wall', (0, 3.0, 5.30), (17.2, .29, 3.3), m['slate'], .035)
            for x in (-4.0, -2.85, 2.85, 4.0):
                box('Crew equipment locker', (x, 2.42, 1.04), (.70, .38, 2.1), m['paint'], .059)
                box('Recessed locker handle', (x + .19, 2.22, 1.12), (.064, .039, .25), m['ink'], .014)
        for x in (-3.8, .0, 3.8):
            for left, right in (((x, 1.83, 2.14), (x, 1.83, 3.19)),
                                ((x, 1.83, 3.19), (x, -.1, 3.19))):
                rod('Overhead cabin rib', left, right, .13, m['ink'])
            box('Ceiling panel lamp', (x, .74, 3.13), (.12, .72, .045), m['gold'])
            practical('Blue station ambient', (x, .74, 2.95), (.28, .59, 1), 34, .54)
    elif location == 'signal_room':
        for x in (-2.33, 1.98):
            box('Relay work light', (x, .50, 2.85), (.72, .16, .11), m['gold'], .043)
            practical('Warm relay pool', (x, .27, 2.70), (1, .60, .34), 92, .52)
        for x, z in ((-2.15, 1.47), (2.35, 2.36), (3.30, 1.36)):
            rod('Wall cable trunk', (x, .82, z), (x, 1.66, z), .088, m['paint'])
    elif location == 'concourse':
        box('Upper subway wall', (0, 3.15, 5.12), (17, .25, 3.25), m['slate'], .018)
        for x in (-3.8, 2.96):
            box('Waiting bench seat', (x, 1.60, .43), (1.30, .46, .12), m['wood'], .044)
            for dx in (-.48, .48):
                rod('Bench leg', (x + dx, 1.60, 0), (x + dx, 1.60, .40), .082, m['ink'])
        for x in (-4.4, -1.45, 1.5, 4.45):
            box('Station overhead track', (x, .80, 3.16), (.17, 3.1, .18), m['ink'])
            box('Station light strip', (x, .80, 3.05), (.08, 2.65, .027), m['gold'])
            practical('Station strip pool', (x, .7, 2.76), (.51, .62, .96), 73, .64)
    elif location != 'greenhouse':
        back = m['slate'] if location == 'tower' else m['wood']
        box('Upper interior background', (0, 2.97, 5.0), (17, .19, 4.0), back, .030)
        for x in (-4.15, 3.79):
            box('Edge of a thick interior wall', (x, 1.60, 2.07), (.30, 2.2, 4.2), back, .045)
        for x in (-3.9, -.8, 2.65):
            y = 1.40
            box('Upper timber lintel', (x, y, 3.19), (.14, 3.2, .17), m['wood'])
    else:
        for x in (-3.8, -1.9, 1.9, 3.8):
            for level in (1.21, 1.52):
                rod('Greenhouse edge brace', (x, 1.67, level), (x, 2.7, level + .16), .039, m['green'])
        for x, y in ((-3.05, -.61), (3.12, -.32), (-2.90, 1.38), (2.87, 1.35)):
            disk('Large planted pot', (x, y, .23), .26, .45, m['brick'], vertices=16)
            for dx, scale in ((-.14, .34), (.06, .49), (.18, .30)):
                ellipsoid('Fern foliage', (x + dx, y, scale + .33), (.21, .15, scale), m['green'])


def character(rig, m, setting, side, silhouette=None):
    _, torso, head, eyes, pupils, brows, mouth, arms, elbows, hands, legs, feet, knees = rig
    tint = m['sand'] if setting == 'garden' else m['brass'] if setting != 'orbital' else m['paint']
    for s, elbow, hand, leg, foot, pupil, knee in zip((-1, 1), elbows, hands, legs, feet, pupils, knees):
        box('Stitched wrist cuff', (0, -.006, -.199), (.174, .221, .061), m['slate'], .012, elbow)
        box('Inseam thread', (s * .102, -.104, -.11), (.013, .017, .167), m['slate'], .005, leg)
        box('Lower seam thread', (s * .097, -.100, -.11), (.013, .017, .167), m['slate'], .005, knee)
        for j in range(3):
            box('Crossed boot lace', (0, -.185 + j * .031, .014 + j * .011), (.107, .012, .013),
                m['sand'], .004, foot).rotation_euler.z = (-1) ** j * .23
        ellipsoid('Catchlight', (-.30, -.89, .26), (.19, .142, .16), m['cream'], pupil)
        palm = next(child for child in hand.children if child.type == 'MESH' and child.name.startswith('Palm'))
        ellipsoid('Thumb', (-.052 * s, -.029, -.030), (.031, .052, .047), palm.data.materials[0], hand)
    box('Lapel fold', (-.155, -.219, .50), (.103, .034, .209), tint, .014, torso).rotation_euler.y = -.26
    box('Pocket stitch', (.193, -.232, .215), (.10, .015, .012), tint, .004, torso)
    if silhouette not in ('cap', 'beanie', 'hood', 'bun', 'fedora', 'ponytail', 'mohawk', 'wild', 'twin_tails', 'topknot'):
        for j in range(3):
            ellipsoid('Hair texture lock', ((j - 1) * .112, .138, .400 - .019 * j),
                      (.062, .038, .055), m['ink'], head)


def glare(scene, threshold, strength, memory=False):
    """Bloom on bright and glowing things plus pale dream desaturation on flashback cuts."""
    graph = bpy.data.node_groups.new('Story glow', 'CompositorNodeTree')
    scene.compositing_node_group = graph
    graph.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    render = graph.nodes.new('CompositorNodeRLayers')
    glow = graph.nodes.new('CompositorNodeGlare')
    glow.inputs['Type'].default_value = 'Fog Glow'
    glow.inputs['Threshold'].default_value = .95 if memory else threshold
    glow.inputs['Strength'].default_value = .44 if memory else strength
    result = graph.nodes.new('NodeGroupOutput')
    graph.links.new(render.outputs['Image'], glow.inputs['Image'])
    if memory:
        try:
            hsv = graph.nodes.new('CompositorNodeHueSat')
            hsv.inputs['Saturation'].default_value = .58
            hsv.inputs['Value'].default_value = 1.08
            graph.links.new(glow.outputs['Image'], hsv.inputs['Image'])
            graph.links.new(hsv.outputs['Image'], result.inputs['Image'])
            return
        except (RuntimeError, KeyError):
            pass
    graph.links.new(vignette(graph, glow.outputs['Image']), result.inputs['Image'])


def vignette(graph, image, strength=.40):
    """A soft lens falloff that pulls the eye to the centre; returns the plain image if this Blender lacks a node."""
    try:
        mask = graph.nodes.new('CompositorNodeEllipseMask')
        sizes = {sock.name: sock for sock in mask.inputs}
        if 'Size' in sizes:
            sizes['Size'].default_value = (1.05, .98)
        else:
            mask.width, mask.height = 1.05, .98
        soft = graph.nodes.new('CompositorNodeBlur')
        named = {sock.name: sock for sock in soft.inputs}
        if 'Size' in named:
            named['Size'].default_value = (260, 260)
        graph.links.new(mask.outputs[0], soft.inputs[0])
        mix = graph.nodes.new('ShaderNodeMix')
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs['Factor'].default_value = strength
        graph.links.new(image, mix.inputs[6])
        graph.links.new(soft.outputs[0], mix.inputs[7])
        return mix.outputs[2]
    except (RuntimeError, KeyError, AttributeError, TypeError, ValueError):
        return image


def lamp_row(night):
    """Street lamps receding into the haze behind the set, the leading lines of the references' night streets."""
    post = material('Lamp post iron', (.03, .03, .035), .6, .4)
    head = material('Lamp glow', (1, .72, .4), 0, .3, 14 if night else 6)
    for i, x in enumerate((-5.2, -2.6, 2.9, 5.6)):
        y = 4.6 + (i % 2) * 1.3
        rod('Lamp post', (x, y, 0), (x, y, 2.9), .045, post)
        ellipsoid('Lamp head', (x, y, 2.98), (.13, .13, .16), head)
        practical('Kit practical street lamp', (x, y - .1, 2.85), (1, .7, .4), 140 if night else 60, .15)


def wet_ground():
    """Night streets read wet in the references: lamps and glows smear across the ground."""
    for mat in bpy.data.materials:
        shade = mat.node_tree.nodes.get('Principled BSDF') if mat.use_nodes else None
        if shade and any(word in mat.name for word in ('Kit navy', 'Kit gray', 'Kit black', 'Kit stone')):
            shade.inputs['Roughness'].default_value = min(shade.inputs['Roughness'].default_value, .16)


def cinematic_quality(scene):
    """Full-quality ray-traced reflections, bounced light and soft shadows (EEVEE). Each setting is optional so an
    older Blender still renders."""
    eevee = scene.eevee
    for attr, value in (('use_raytracing', True), ('ray_tracing_method', 'SCREEN'), ('use_fast_gi', True),
                        ('fast_gi_method', 'GLOBAL_ILLUMINATION'), ('fast_gi_resolution', '2'),
                        ('fast_gi_step_count', 8), ('fast_gi_distance', 3.0), ('fast_gi_ray_count', 2),
                        ('shadow_ray_count', 2), ('shadow_step_count', 6), ('clamp_surface_direct', 8.0),
                        ('clamp_surface_indirect', 6.0)):
        try:
            setattr(eevee, attr, value)
        except (AttributeError, TypeError, ValueError):
            pass
    options = getattr(eevee, 'ray_tracing_options', None)
    for attr, value in (('resolution_scale', '2'), ('screen_trace_quality', .5), ('trace_max_roughness', .55),
                        ('use_denoise', True)):
        try:
            setattr(options, attr, value)
        except (AttributeError, TypeError, ValueError):
            pass


WET_FLOORS = ('street', 'concrete', 'stone')


def rain_slick(spec, night):
    """Rain-slicked exterior ground: a darker wet surface with fine aggregate grain and scattered mirror puddles
    that pick up the sky, lamps and characters. Night streets get more and glossier puddles."""
    if spec.get('kind') == 'interior' or spec.get('floor') not in WET_FLOORS:
        return
    made = {}
    for obj in [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(('Asphalt', 'Sidewalk', 'Ground'))]:
        source = obj.active_material
        if source is None or not source.use_nodes:
            continue
        if source.name not in made:
            shade = source.node_tree.nodes.get('Principled BSDF')
            if shade is None or shade.inputs['Base Color'].is_linked:
                continue
            base = tuple(shade.inputs['Base Color'].default_value)[:3]
            made[source.name] = wet_material(source.name, base, night, sidewalk=obj.name.startswith('Sidewalk'))
        obj.data.materials.clear()
        obj.data.materials.append(made[source.name])


def polished_floor(spec):
    """Interior tile and wood floors get a sealed, lightly reflective finish so the room and actors mirror in them."""
    if spec.get('kind') != 'interior' or spec.get('floor') not in ('tile', 'wood', 'stone', 'concrete'):
        return
    finish = {'tile': .14, 'wood': .30, 'stone': .26, 'concrete': .32}[spec['floor']]
    made = {}
    for obj in [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(('Floor tile', 'Floor plank', 'Ground'))]:
        source = obj.active_material
        if source is None or not source.use_nodes:
            continue
        if source.name not in made:
            copy = source.copy()
            copy.name = f'Polished {source.name}'
            shade = copy.node_tree.nodes.get('Principled BSDF')
            if shade is not None:
                shade.inputs['Roughness'].default_value = min(shade.inputs['Roughness'].default_value, finish)
                if 'Coat Weight' in shade.inputs:
                    shade.inputs['Coat Weight'].default_value = .35
                    shade.inputs['Coat Roughness'].default_value = .08
            made[source.name] = copy
        if obj.material_slots:
            obj.material_slots[0].material = made[source.name]


def wet_material(name, base, night, sidewalk=False):
    m = bpy.data.materials.new(f'Wet {name}')
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shade = nodes.get('Principled BSDF')
    where = nodes.new('ShaderNodeNewGeometry')
    # big soft patches decide where puddles sit (world space, so every floor piece agrees)
    patches = nodes.new('ShaderNodeTexNoise')
    patches.inputs['Scale'].default_value = .42
    patches.inputs['Detail'].default_value = 5
    patches.inputs['Roughness'].default_value = .62
    links.new(where.outputs['Position'], patches.inputs['Vector'])
    edge = .50 if night else .56
    if sidewalk:
        edge += .05
    puddle = ramp(nodes, 'Puddle mask', (edge, (0, 0, 0)), (edge + .035, (1, 1, 1)))
    links.new(patches.outputs['Fac'], puddle.inputs['Fac'])
    # fine aggregate grain and tonal variation outside the puddles
    grain = nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 95
    grain.inputs['Detail'].default_value = 8
    grain.inputs['Roughness'].default_value = .7
    links.new(where.outputs['Position'], grain.inputs['Vector'])
    wet = tuple(c * (.52 if night else .62) for c in base)
    pool = tuple(c * (.30 if night else .40) for c in base)
    tone = ramp(nodes, 'Wet asphalt tone', (.25, tuple(c * .8 for c in wet)), (.8, tuple(min(1, c * 1.2) for c in wet)))
    links.new(grain.outputs['Fac'], tone.inputs['Fac'])
    color = nodes.new('ShaderNodeMix')
    color.data_type = 'RGBA'
    links.new(puddle.outputs['Color'], color.inputs['Factor'])
    links.new(tone.outputs['Color'], color.inputs[6])
    color.inputs[7].default_value = (*pool, 1)
    links.new(color.outputs[2], shade.inputs['Base Color'])
    rough = nodes.new('ShaderNodeMapRange')
    rough.inputs['To Min'].default_value = .2 if night else .34
    rough.inputs['To Max'].default_value = .06  # mirror-like, but lamps smear instead of burning a white dot
    links.new(puddle.outputs['Color'], rough.inputs['Value'])
    links.new(rough.outputs['Result'], shade.inputs['Roughness'])
    flat = nodes.new('ShaderNodeMath')  # puddles are mirror-flat: no grain bump inside them
    flat.operation = 'MULTIPLY'
    invert = nodes.new('ShaderNodeMath')
    invert.operation = 'SUBTRACT'
    invert.inputs[0].default_value = 1
    links.new(puddle.outputs['Color'], invert.inputs[1])
    links.new(grain.outputs['Fac'], flat.inputs[0])
    links.new(invert.outputs['Value'], flat.inputs[1])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .32
    bump.inputs['Distance'].default_value = .006
    links.new(flat.outputs['Value'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], shade.inputs['Normal'])
    shade.inputs['Metallic'].default_value = 0
    return m


def motes(seed, interior, night):
    """Dust in the distant air and fireflies behind the actors: depth sparkles kept clear of faces."""
    rng = random.Random(seed + 991)
    glow = material('Floating motes', (1, .78, .45) if interior or not night else (.75, .95, .55), 0, .5,
                    1.5 if interior else 2.2)
    for k in range(18 if interior else 28):
        size = rng.uniform(.005, .010)
        if k % 2 == 0:
            x, y = rng.uniform(-3.2, 3.2), rng.uniform(1.6, 5.0)
        else:
            x = rng.choice((-1, 1)) * rng.uniform(1.55, 3.4)
            y = rng.uniform(.4, 4.4)
        ellipsoid('Mote', (x, y, rng.uniform(.4, 2.7)), (size,) * 3, glow)


def story_lighting(scene, world, spec, phase, actors, shot):
    """Light an invented story set the way the references are lit: a clear key on the face, a rim that pulls
    the figure off the background, motivated practicals, and darker surroundings so the eye goes to the actor.

    Day exteriors get a low warm sun; nights get deep blue air, amber lamps and a cold rim; interiors get a
    window light from one side and warm lamps, never an even wash.
    """
    night, memory = phase == 'night', phase == 'memory'
    interior = spec.get('kind') == 'interior'
    tint = {'warm': (1, .74, .5), 'cool': (.62, .74, 1), 'neon': (.85, .4, 1), 'pastel': (1, .84, .86),
            'gloomy': (.62, .66, .8)}.get(spec.get('mood'), (1, .74, .5))
    try:
        scene.eevee.shadow_pool_size = '1024'  # prevent Shadow buffer full (2964/2048) stalls on 16 GB AMD GPUs
        scene.eevee.shadow_step_count = 4
        scene.eevee.use_shadow_jitter_viewport = False
        scene.eevee.use_raytracing = True
        scene.eevee.ray_tracing_options.resolution_scale = '4'
        scene.eevee.fast_gi_step_count = 4
    except (AttributeError, TypeError):
        pass
    for light in [obj for obj in bpy.data.objects if obj.type == 'LIGHT']:
        if light.name.startswith(('Broad sky', 'Soft reflected fill')):
            light.data.energy *= .08 if interior else .25
        elif light.name.startswith('Cold rim'):
            light.data.energy *= .2 if interior else .4
        elif light.name.startswith('Room light'):
            light.data.energy *= .3 if night else .45
    background = world.node_tree.nodes.get('Background')
    if background:
        background.inputs['Strength'].default_value = (.06 if night else .14) if interior else (.3 if night else .62)
    for mat in bpy.data.materials:  # pale walls, floors and ceilings read as a white wash; settle them down
        shade = mat.node_tree.nodes.get('Principled BSDF') if mat.use_nodes else None
        if shade and any(word in mat.name for word in ('Kit white', 'Kit gray', 'Kit cream')) and \
                not shade.inputs['Emission Strength'].default_value:
            base = shade.inputs['Base Color'].default_value
            shade.inputs['Base Color'].default_value = (base[0] * .62, base[1] * .62, base[2] * .62, 1)
    focus = actors.get(shot['actor']) or next(iter(actors.values()), None)
    head = (focus[0].location.x, focus[0].location.y, 1.45) if focus else (0, .5, 1.3)
    if night:
        key_color, rim_color = (1, .62, .32), (.35, .55, 1)
    elif memory:
        key_color, rim_color = (.88, .92, 1.0), (.78, .85, 1.0)
    else:
        key_color, rim_color = tint if interior else (1, .9, .78), (1, .86, .66)
    area('Story key', (head[0] - 2.2, head[1] - 2.6, 3.0), head, 330 if interior else 150, key_color, 1.4)
    area('Story rim', (head[0] + 1.6, head[1] + 2.8, 3.2), head, 540 if night else 420, rim_color, 1.0)
    area('Story fill', (head[0] + 2.3, head[1] - 2.3, 1.4), head, 55 if night else 85 if interior else 75,
         (.62, .74, 1) if night else (.86, .90, 1.0) if memory else (1, .92, .85), 2.4)
    if interior:
        window_color = (.45, .6, 1) if night else (.88, .93, 1.0) if memory else (.98, .72, .45) if phase == 'dawn' else (1, .93, .8)
        from kit import room_style
        enclosed = room_style(spec.get('name')) in ('raw', 'attic')
        area('Window light', (-3.1, .4, 2.3), (0, 1.0, .9), (120 if enclosed else 200) if night else
             (160 if enclosed else 700), window_color, 1.6)
        if night:
            for light in [obj for obj in bpy.data.objects if obj.name.startswith('Kit practical')]:
                light.data.energy *= 2.4
    else:
        for obj in bpy.data.objects:
            if obj.type == 'LIGHT' and obj.data.type == 'SUN':
                # golden hour by default: a low sun that rakes long shadows; noon only when a line says day
                obj.data.energy = .45 if night else 3.0 if memory else 3.4
                obj.data.color = (.55, .65, 1) if night else (1, .58, .3) if memory else (1, .86, .68)
                obj.data.angle = math.radians(3)
                obj.rotation_euler = (math.radians(58 if night else 77 if memory else 56), 0, math.radians(-38))
        if background and memory:
            background.inputs['Strength'].default_value = .38
        if night or memory:
            for light in [obj for obj in bpy.data.objects if obj.name.startswith('Kit practical')]:
                light.data.energy *= 4.0 if night else 2.2
            haze(len(spec.get('name', '')), night)
            if spec.get('backdrop') in ('houses', 'city', 'none'):
                lamp_row(night)
        else:
            haze(len(spec.get('name', '')), False)
        if night:
            wet_ground()
        rain_slick(spec, night)
    polished_floor(spec)
    cinematic_quality(scene)
    if night or memory or not interior:
        motes(len(spec.get('name', '')), interior, night)
    scene.view_settings.exposure = -.12 if night else .12 if memory else 0
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except TypeError:
        pass
    glare(scene, .95 if night else 1.6, .45 if night else .25, memory=memory)


def enhance(scene, world, setting, location, phase, m, actors, seed):
    sky(scene, world, setting, phase)
    rng = random.Random(seed + 728)
    if location in OUTDOORS:
        exterior(setting, location, phase, rng, m, seed)
    else:
        interior(setting, location, m)
    for side, actor in actors.items():
        character(actor, m, setting, side)
    if phase == 'night':
        area('Off-axis blue illumination', (-2.1, 3.7, 4.4), (.3, -.7, .8), 215,
             (.13, .36, 1), 4.8)
        night_glow(scene)
    finish_surfaces()

"""On-screen story rules: marks above heads, glowing trails, auras and townspeople who share the rule."""

import math
import random

import bpy
from mathutils import Vector

from scene import box, disk, key, label, material, torus

GLOW = {
    'red': (1, .05, .04), 'blue': (.08, .35, 1), 'green': (.10, 1, .30), 'gold': (1, .58, .08),
    'yellow': (1, .88, .06), 'orange': (1, .34, .03), 'pink': (1, .24, .65), 'cyan': (.06, .88, 1),
    'white': (.92, .95, 1), 'violet': (.62, .18, 1), 'black': (.02, .02, .03),
}
MOVING = ('walk', 'run', 'climb', 'board')
WIDE = ('wide', 'overhead', 'low', 'follow', 'two', 'shoulder')


def glow(color, strength=6.0):
    return material(f'Rule glow {color}', GLOW[color], 0, .35, 0 if color == 'black' else strength)


def featured_side(blocking):
    """Where a featured townsperson stands: beside the lead in a two-shot, otherwise in the lead's spot."""
    return 'right' if blocking.get('cast') == 'both' else 'left'


def mark_for(rule, side, shot):
    """The mark one figure shows in this shot. A changed shot reveals the actor's hidden mark."""
    state = shot['blocking'].get('rule', 'shown')
    if state == 'hidden':
        return None
    featured = shot['blocking'].get('featured')
    if featured and side == featured_side(shot['blocking']):
        if rule.get('kind') in ('aura', 'trail') and featured.casefold() in GLOW:
            return {'text': '', 'color': featured.casefold()}
        if rule.get('kind') == 'label':
            base = rule.get('crowd') or rule.get(side) or {'color': 'white', 'text': ''}
            return {**base, 'text': featured}
    if state == 'changed' and rule.get('changed'):
        target_side = rule.get('changed_side') or shot['actor']
        if side == target_side:
            return rule['changed']
    return rule.get(side)


def head_mark(actor, mark, camera):
    """A number, word or symbol floating over a character that always faces the lens."""
    if not mark or not mark.get('text'):
        return None
    head = actor[2]
    chars = len(mark['text'])
    size = .30 if chars <= 2 else .2 if chars <= 4 else min(.18, .8 / chars)  # a badge over the head, never a banner
    sign = label(mark['text'], (0, 0, .74), size, glow(mark['color'], 2.2), head)
    sign.data.extrude = .04
    sign.data.bevel_depth = .02
    sign.rotation_euler = (0, 0, 0)
    aim = sign.constraints.new('TRACK_TO')
    aim.target = camera
    aim.track_axis = 'TRACK_Z'
    aim.up_axis = 'UP_Y'
    return sign


def mark_rgb(mark):
    return GLOW[mark['color']] if mark['color'] != 'black' else (1, 1, 1)


def veil(color, alpha, strength):
    """A rim-only glow for the aura shell: clear where it faces the lens, bright at the silhouette edge, so the
    face inside always reads (an evenly tinted shell looked like an egg over the character)."""
    rgb = GLOW[color]
    m = bpy.data.materials.get(f'Aura veil {color}')
    if m:
        return m
    m = bpy.data.materials.new(f'Aura veil {color}')
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    edge = nodes.new('ShaderNodeLayerWeight')
    edge.inputs['Blend'].default_value = .35
    curve = nodes.new('ShaderNodeMath')
    curve.operation, curve.inputs[1].default_value = 'POWER', 2.2
    scale = nodes.new('ShaderNodeMath')
    scale.operation, scale.inputs[1].default_value = 'MULTIPLY', alpha * 2.2
    scale.use_clamp = True
    clear = nodes.new('ShaderNodeBsdfTransparent')
    light = nodes.new('ShaderNodeEmission')
    light.inputs['Color'].default_value = (*(rgb if strength else (.01, .01, .012)), 1)
    light.inputs['Strength'].default_value = strength or 1
    mix = nodes.new('ShaderNodeMixShader')
    links.new(edge.outputs['Facing'], curve.inputs[0])
    links.new(curve.outputs[0], scale.inputs[0])
    links.new(scale.outputs[0], mix.inputs['Fac'])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(light.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs['Surface'])
    for attribute, value in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
        try:
            setattr(m, attribute, value)
        except (AttributeError, TypeError):
            pass
    try:
        m.use_backface_culling = True
    except AttributeError:
        pass
    return m


def aura(actor, mark):
    """The rule's colour as light on the character: a coloured rim light and a thin glowing ring at the feet.

    The old egg-shaped shell and solid floor disk read as render artifacts and hid faces, so neither is built.
    Black is the exception look: a thin dark ring and no light.
    """
    if not mark:
        return
    dark = mark['color'] == 'black'
    root = actor[0]
    torus('Aura ring', (0, 0, .03), .5, .022, material('Aura void', (.01, .01, .012), 0, .9) if dark
          else glow(mark['color'], 1.6), root)
    if dark:
        return
    for name, where, energy in (('Aura rim', (0, .55, 1.25), 70), ('Aura fill', (0, -.45, .9), 18)):
        light = bpy.data.lights.new(name, 'POINT')
        light.energy, light.color, light.shadow_soft_size = energy, mark_rgb(mark), .5
        lamp = bpy.data.objects.new(name, light)
        bpy.context.collection.objects.link(lamp)
        lamp.parent, lamp.location = root, where


def trail(actor, mark, path):
    """Glowing footprints left wherever a figure walks, like the footsteps reference.

    path is a list of (world position, frame) recorded from the animation. A standing figure gets
    a trail leading in from behind it so the rule still reads in a still shot.
    """
    if not mark:
        return
    m = glow(mark['color'], 3.2)
    if len(path) > 2:
        dense = []
        for (a, fa), (b, fb) in zip(path, path[1:]):
            pieces = max(1, int((b - a).length / .3))
            dense += [(a.lerp(b, k / pieces), int(fa + (fb - fa) * k / pieces)) for k in range(pieces)]
        path = dense + [path[-1]]
        for i, (where, frame) in enumerate(path):
            ahead = path[min(i + 1, len(path) - 1)][0] - path[max(i - 1, 0)][0]
            heading = math.atan2(ahead.y, ahead.x) if ahead.length > 1e-4 else 0
            side = .12 * (1 if i % 2 else -1)
            offset = Vector((-math.sin(heading) * side, math.cos(heading) * side, 0))
            step = box('Glowing footprint', (where.x + offset.x, where.y + offset.y, .028),
                       (.27, .15, .016), m, 0)
            step.rotation_euler.z = heading
            if frame > 2:
                step.scale = (.001,) * 3
                key(step, frame - 1, 'scale')
                step.scale = (1, 1, 1)
                key(step, frame, 'scale')
        return
    base = actor[0].location
    for i in range(8):
        side = .12 * (1 if i % 2 else -1)
        box('Glowing footprint', (base.x + side, base.y + .45 + .32 * i, .028), (.15, .27, .016), m, 0)


POWER_COLORS = ('red', 'blue', 'green', 'gold', 'yellow', 'orange', 'pink', 'cyan', 'white', 'violet')


def power_color(mark):
    """The color a power shows in effects. An empty (black) power still has to read on screen."""
    return 'violet' if not mark or mark['color'] == 'black' else mark['color']


def at(t, frames):
    return max(1, min(frames, round(1 + t * (frames - 1))))


def power_fx(actor, mark, move, frames):
    """Anime drama effects: a glowing blast that leaves the hands (cast) or a power rising (power)."""
    color = power_color(mark)
    root = actor[0]
    if move == 'cast':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=.17)
        orb = bpy.context.object
        orb.name = 'Power blast'
        orb.data.materials.append(glow(color, 16))
        bpy.ops.object.shade_smooth()
        orb.parent = root
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=.38)
        halo = bpy.context.object
        halo.name = 'Power blast halo'
        halo.data.materials.append(veil(color, .32, 4))
        bpy.ops.object.shade_smooth()
        halo.parent = orb
        light = bpy.data.lights.new('Power blast', 'POINT')
        light.energy, light.color, light.shadow_soft_size = 260, GLOW[color], .3
        lamp = bpy.data.objects.new('Power blast', light)
        bpy.context.collection.objects.link(lamp)
        lamp.parent = orb
        for t, y, size in ((0, -.55, .001), (.33, -.55, .001), (.37, -.6, 1.0), (.72, -5.2, 1.25), (.78, -5.6, .001),
                           (1, -5.6, .001)):
            orb.location = (0, y, 1.02)
            orb.scale = (size,) * 3
            key(orb, at(t, frames), 'location', 'scale')
        burst = disk('Power burst', (0, -.6, 1.02), .5, .02, glow(color, 8), root, vertices=40)
        burst.rotation_euler.x = math.pi / 2
        for t, size in ((0, .001), (.34, .001), (.4, 1.6), (.5, .001), (1, .001)):
            burst.scale = (size,) * 3
            key(burst, at(t, frames), 'scale')
        return
    if move != 'power':
        return
    ring = disk('Power ring', (0, 0, .02), .6, .02, glow(color, 5), root, vertices=48)
    for t, size in ((0, .3), (.15, .8), (.6, 2.6), (.75, .001), (1, .001)):
        ring.scale = (size, size, 1)
        key(ring, at(t, frames), 'scale')
    rng = random.Random(len(root.name) * 13 + frames)
    spark_glow = glow(color, 10)
    for i in range(16):
        angle, radius = rng.uniform(0, math.tau), rng.uniform(.35, .75)
        spark = box('Power spark', (math.cos(angle) * radius, math.sin(angle) * radius, .1), (.06, .06, .06),
                    spark_glow, 0, root)
        start = rng.uniform(.05, .45)
        for t, z, size in ((0, .1, .001), (start, .1, .001), (start + .05, .2, 1), (min(1, start + .5), 2.8, .001),
                           (1, 2.8, .001)):
            spark.location.z = z
            spark.scale = (size,) * 3
            key(spark, at(t, frames), 'location', 'scale')
    light = bpy.data.lights.new('Power surge', 'POINT')
    light.color, light.shadow_soft_size = GLOW[color], .8
    lamp = bpy.data.objects.new('Power surge', light)
    bpy.context.collection.objects.link(lamp)
    lamp.parent, lamp.location = root, (0, -.5, 1.1)
    for t, energy in ((0, 0), (.15, 120), (.5, 520), (.9, 260), (1, 200)):
        light.energy = energy
        light.keyframe_insert('energy', frame=at(t, frames))


def townsfolk(rig, m, seed, setting, rule, frames, count, camera, varied=False, camera_kind='wide'):
    """Background residents. Each carries the town's ordinary mark so the rule reads as universal.

    In an anime drama everyone has a different power, so their glows come in different colors.
    """
    rng = random.Random(seed * 31 + 7)
    looks = [{'silhouette': s, 'jacket': j}
             for s in ('curls', 'cap', 'swept', 'long', 'beanie', 'ponytail', 'hood', 'bun', 'bob',
                       'mohawk', 'fedora', 'spiky')
             for j in ('cream', 'slate', 'red', 'brass', 'green', 'paint', 'wood', 'navy', 'purple',
                       'orange', 'teal', 'coral', 'charcoal', 'gold')]
    rng.shuffle(looks)
    spots = ([(-2.3, .9), (2.5, 1.0), (-1.6, 1.7), (3.0, 1.8), (-3.2, .2), (3.4, .3)]
             if camera_kind in ('wide', 'low', 'overhead', 'follow')
             else [(-2.4, 2.3), (2.4, 2.5), (-1.4, 3.1), (1.7, 3.3), (-3.1, 2.9), (3.2, 3.6)])
    rng.shuffle(spots)
    kind = rule.get('kind')
    mark = rule.get('crowd')
    for i in range(count):
        actor = rig('right', m, seed + 17 * (i + 1), setting, looks[i])
        root, head, legs, knees = actor[0], actor[2], actor[10], actor[12]
        start = Vector((*spots[i], 0))
        size = rng.uniform(.84, 1.0)
        root.scale = (size,) * 3
        walking = i % 2 == 0
        heading = rng.choice((-1, 1))
        root.rotation_euler.z = heading * 1.35 if walking else rng.uniform(-.45, .45)
        route = []
        for frame in range(1, frames + 1, 3):
            t = (frame - 1) / max(1, frames - 1)
            phase = t * frames / 30 * math.tau * 1.4
            if walking:
                root.location = start + Vector((heading * -.9 * t, 0, .015 * abs(math.sin(phase))))
                for s, (leg, knee) in enumerate(zip(legs, knees)):
                    leg.rotation_euler.x = (1 if s else -1) * .33 * math.sin(phase)
                    knee.rotation_euler.x = max(0, .32 * math.sin(phase + s * math.pi))
                    key(leg, frame, 'rotation_euler')
                    key(knee, frame, 'rotation_euler')
                route.append((root.location.copy(), frame))
            else:
                root.location = start
            head.rotation_euler.z = .28 * math.sin(t * 2.5 + i)
            key(head, frame, 'rotation_euler')
            key(root, frame, 'location')
        if kind == 'label':
            head_mark(actor, mark, camera)
        elif kind == 'aura':
            aura(actor, {'color': POWER_COLORS[(i + seed) % len(POWER_COLORS)]} if varied else mark)
        elif kind == 'trail':
            trail(actor, mark, route[::2])


def dress(rig, m, job, actors, paths, camera):
    """Apply the episode rule to the cast and add townspeople when the shot asks for them."""
    rule = job.get('rule') or {}
    shot = job['shot']
    kind = rule.get('kind')
    if kind:
        for side, actor in actors.items():
            mark = mark_for(rule, side, shot)
            if side == featured_side(shot['blocking']) and shot['blocking'].get('featured') is not None and rule.get('kind') == 'label':
                mark = dict(rule.get('crowd') or {}, text=shot['blocking']['featured'] or (rule.get('crowd') or {}).get('text', ''))
            if kind == 'label':
                head_mark(actor, mark, camera)
            elif kind == 'aura':
                aura(actor, mark)
            elif kind == 'trail':
                moving = shot['actor'] == side and shot['action'] in MOVING
                trail(actor, mark, paths.get(side, [])[::2] if moving else [])
    if shot['action'] in ('cast', 'power') and shot['actor'] in actors:
        power_fx(actors[shot['actor']], mark_for(rule, shot['actor'], shot) if kind else None, shot['action'],
                 job['frames'])
    count = shot['blocking'].get('crowd', 0)
    if count and shot['camera'] != 'insert':
        townsfolk(rig, m, job['seed'], job['setting'], rule, job['frames'], min(6, count), camera,
                  varied=job.get('mode') == 'anime_drama', camera_kind=shot['camera'])

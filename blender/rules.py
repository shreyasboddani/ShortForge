"""On-screen story rules: marks above heads, glowing trails, auras and townspeople who share the rule."""

import math
import random

import bpy
from mathutils import Vector

from scene import box, disk, key, label, material, pivot, rod, torus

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
    if featured is not None and side == featured_side(shot['blocking']):
        if not featured and rule.get('kind') in ('aura', 'trail'):
            crowd = rule.get('crowd')
            return crowd if crowd and crowd.get('text') not in ('NONE', 'OFF', 'BLANK') else None
        if rule.get('kind') in ('aura', 'trail') and featured.casefold() in GLOW:
            return {'text': '', 'color': featured.casefold()}
        if rule.get('kind') == 'label':
            base = rule.get('crowd') or rule.get(side) or {'color': 'white', 'text': ''}
            return {**base, 'text': featured}
    if rule.get('kind') in ('trail', 'aura'):
        active = rule.get('changed') if state == 'changed' and (rule.get('changed_side') or shot['actor']) == side else rule.get(side)
        if active and active.get('text') in ('NONE', 'OFF', 'BLANK'):
            return None
    if state == 'changed' and rule.get('changed'):
        target_side = rule.get('changed_side') or shot['actor']
        if side == target_side:
            return rule['changed']
    return rule.get(side)


def head_mark(actor, mark, camera):
    """A number, word or symbol floating over a character that always faces the lens."""
    if not mark or not mark.get('text'):
        return None
    # Keep the sign above the skull even when the chin tips up or the actor turns.
    head = actor[1]
    chars = len(mark['text'])
    size = .30 if chars <= 2 else .2 if chars <= 4 else min(.18, .8 / chars)  # a badge over the head, never a banner
    sign = label(mark['text'], (0, -.09, 1.62), size, glow(mark['color'], 1.9), head)
    sign.data.extrude = .012
    sign.data.bevel_depth = .006
    sign.rotation_euler = (0, 0, 0)
    outline = label(mark['text'], (0, 0, -.024), size,
                    glow('white' if mark['color'] == 'black' else 'black', 1.4), sign)
    outline.rotation_euler = (0, 0, 0)
    outline.data.offset = .018
    aim = sign.constraints.new('TRACK_TO')
    aim.target = camera
    aim.track_axis = 'TRACK_Z'
    aim.up_axis = 'UP_Y'
    return sign


def timed_labels(actor, side, job, camera, mark):
    shot, rule = job['shot'], job['rule']
    b = shot['blocking']
    cues = [c for c in b.get('marks', ()) if c['side'] == side]
    if not cues or (b.get('featured') is not None and side == featured_side(b)):
        head_mark(actor, mark, camera)
        return
    words, frames = job.get('words', []), job['frames']
    count = max(1, len(shot['text'].split()))
    starts = {}
    for cue in cues:
        word = cue['word']
        if 0 < word <= len(words):
            frame = 1 + round(words[word - 1][1] * 30)
        else:
            frame = 1 + round(max(0, word - 1) * frames / count)
        starts[min(frames, frame)] = cue['text']
    times = sorted(starts)
    for start, stop in zip(times, times[1:] + [frames + 1]):
        value = starts[start]
        final = rule.get('changed') or {}
        color = final.get('color') if final.get('text') == value and rule.get('changed_side') == side else rule[side]['color']
        sign = head_mark(actor, {'text': value, 'color': color}, camera)
        for frame in sorted({1, max(1, start - 1), start, stop - 1, stop}):
            sign.hide_render = not start <= frame < stop
            key(sign, frame, 'hide_render')
            for child in sign.children:
                child.hide_render = sign.hide_render
                key(child, frame, 'hide_render')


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
    a short trail approaching it across the visible floor.
    """
    if not mark:
        return
    m = glow(mark['color'], 3.2)

    def print_at(x, y, heading, frame):
        # Separate heel and forefoot. Anchor each print once, in world space.
        for distance, length, width in ((-.10, .078, .115), (.055, .17, .145)):
            step = box('Glowing footprint', (x + distance * math.cos(heading), y + distance * math.sin(heading), .029),
                       (length, width, .014), m, .006)
            step.rotation_euler.z = heading
            if frame > 2:
                step.scale = (.001,) * 3
                key(step, frame - 1, 'scale')
                step.scale = (1, 1, 1)
                key(step, frame, 'scale')
    # Show where the character arrived from even in a front-facing two-shot.
    # Angle the approach across the visible floor, ending at the first planted foot.
    base = path[0][0] if path else actor[0].location
    direction = -1 if base.x > 0 else 1
    heading_in = math.atan2(.86, direction * .51)
    for i in range(4 if len(path) <= 2 else 0):
        offset = .105 * (1 if i % 2 else -1)
        distance = .44 + .34 * i
        print_at(base.x - distance * math.cos(heading_in) - offset * math.sin(heading_in),
                 base.y - distance * math.sin(heading_in) + offset * math.cos(heading_in), heading_in, 1)
    if len(path) > 2:
        walked, next_step, foot = 0., 0., 1
        for (a, fa), (b, fb) in zip(path, path[1:]):
            delta = b - a
            length = math.hypot(delta.x, delta.y)
            if length < .001:
                continue
            heading = math.atan2(delta.y, delta.x)
            while next_step <= walked + length:
                u = (next_step - walked) / length
                pos = a.lerp(b, u)
                print_at(pos.x - .12 * foot * math.sin(heading), pos.y + .12 * foot * math.cos(heading),
                         heading, round(fa + (fb - fa) * u))
                next_step += .34
                foot *= -1
            walked += length


POWER_COLORS = ('red', 'blue', 'green', 'gold', 'yellow', 'orange', 'pink', 'cyan', 'white', 'violet')


def power_color(mark):
    """The color a power shows in effects. An empty (black) power still has to read on screen."""
    return 'violet' if not mark or mark['color'] == 'black' else mark['color']


def at(t, frames):
    return max(1, min(frames, round(1 + t * (frames - 1))))


def styled_fx(root, color, move, style, frames, target=None):
    """Anime-universe variants of power_fx: slash, beam or ring casts, and ring or flare power-ups."""
    light = bpy.data.lights.new(f'Power {style}', 'POINT')
    light.color, light.shadow_soft_size = GLOW[color], .5
    lamp = bpy.data.objects.new(f'Power {style}', light)
    bpy.context.collection.objects.link(lamp)
    lamp.parent, lamp.location = root, (0, -.7, 1.05)
    for t, energy in ((0, 0), (.34, 0), (.4, 420), (.75, 220), (1, 0) if move == 'cast' else (1, 200)):
        light.energy = energy
        light.keyframe_insert('energy', frame=at(t, frames))
    if move == 'cast' and style == 'orb':  # a tight glowing shot from the hands to the other person, never into the lens
        aim = root.matrix_basis.inverted() @ (target + Vector((0, 0, 1.0)) if target is not None
                                              else root.matrix_basis @ Vector((0, -1.4, 2.4)))
        hands = Vector((0, -.45, 1.0))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=.09)
        orb = bpy.context.object
        orb.name = 'Power orb'
        orb.data.materials.append(glow(color, 18))
        bpy.ops.object.shade_smooth()
        orb.parent = root
        lamp.parent, lamp.location = orb, (0, 0, 0)
        for t, where, size in ((0, hands, .001), (.34, hands, .001), (.38, hands, 1.0), (.56, aim, 1.3),
                               (.6, aim, .001), (1, aim, .001)):
            orb.location, orb.scale = where, (size,) * 3
            key(orb, at(t, frames), 'location', 'scale')
        flash = torus('Power hit ring', aim, .2, .03, glow(color, 12), root, front=True)
        for t, size in ((0, .001), (.55, .001), (.57, .6), (.68, 2.4), (.7, .001), (1, .001)):
            flash.scale = (size,) * 3
            key(flash, at(t, frames), 'scale')
    elif move == 'cast' and style == 'slash':  # a tilted crescent that flies out of the swing
        arc = pivot('Power slash', (0, -.6, 1.0), root)
        arc.rotation_euler.y = .55
        edge = glow(color, 14)
        points = [(.6 * math.sin(a), 0, .6 * math.cos(a) - .3) for a in (math.radians(d) for d in range(-75, 76, 15))]
        for i, (a, b) in enumerate(zip(points, points[1:])):
            rod('Slash edge', a, b, .02 + .06 * math.sin(math.pi * (i + .5) / (len(points) - 1)), edge, arc)
        for t, y, size in ((0, -.6, .001), (.34, -.6, .001), (.4, -.8, 1.0), (.75, -5, 1.6), (.8, -5, .001), (1, -5, .001)):
            arc.location.y = y
            arc.scale = (size * 1.4, size, size * .7)
            key(arc, at(t, frames), 'location', 'scale')
    elif move == 'cast' and style == 'beam':  # a solid column of light that grows from the hands
        core = disk('Power beam', (0, -.6, 1.02), .09, 1, glow(color, 16), root, front=True)
        disk('Power beam glow', (0, 0, 0), .22, 1, veil(color, .3, 4), core)
        for t, length in ((0, .001), (.34, .001), (.45, 6), (.8, 6), (.9, .001), (1, .001)):
            core.location.y = -.6 - length / 2
            core.scale.z = length
            key(core, at(t, frames), 'location', 'scale')
    elif move == 'cast' and style == 'ring':  # a widening ring pushed forward
        ring = torus('Power ring cast', (0, -.6, 1.02), .3, .04, glow(color, 12), root, front=True)
        for t, y, size in ((0, -.6, .001), (.34, -.6, .001), (.4, -.7, .6), (.75, -4.5, 3), (.8, -4.5, .001), (1, -4.5, .001)):
            ring.location.y = y
            ring.scale = (size,) * 3
            key(ring, at(t, frames), 'location', 'scale')
    elif move == 'power' and style == 'ring':  # rings climbing the body one after another
        for i in range(3):
            ring = torus('Power climb ring', (0, 0, .1), .5, .03, glow(color, 10), root)
            start = .1 + .18 * i
            for t, z, size in ((0, .1, .001), (start, .1, .001), (start + .05, .1, 1.3), (start + .45, 2.4, 2.6),
                               (min(1, start + .5), 2.4, .001), (1, 2.4, .001)):
                ring.location.z = z
                ring.scale = (size,) * 3
                key(ring, at(t, frames), 'location', 'scale')
    elif move == 'power' and style == 'flare':  # a pillar of light bursting up around the hero
        pillar = disk('Power pillar', (0, 0, 1.4), .55, 2.8, veil(color, .35, 6), root, vertices=40)
        core = disk('Power pillar core', (0, 0, 1.4), .16, 2.8, glow(color, 14), root, vertices=24)
        for obj in (pillar, core):
            for t, w in ((0, .001), (.12, .001), (.25, 1.3), (.7, 1), (.9, .001), (1, .001)):
                obj.scale = (w, w, 1 if w > .01 else .001)
                key(obj, at(t, frames), 'scale')


def power_fx(actor, mark, move, frames, style=None, target=None):
    """Anime drama effects: a glowing blast that leaves the hands (cast) or a power rising (power).
    style comes from the anime universe (cast_style or power_style); orb and sparks keep the original look."""
    color = power_color(mark)
    root = actor[0]
    if style in (('slash', 'beam', 'ring', 'orb') if move == 'cast' else ('ring', 'flare') if move == 'power' else ()):
        styled_fx(root, color, move, style, frames, target)
        return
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
                root.location = start + Vector((heading * .9 * t, 0, .015 * abs(math.sin(phase))))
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
        elif kind == 'aura' and mark.get('text') not in ('NONE', 'OFF', 'BLANK'):
            aura(actor, {'color': POWER_COLORS[(i + seed) % len(POWER_COLORS)]} if varied else mark)
        elif kind == 'trail' and mark.get('text') not in ('NONE', 'OFF', 'BLANK'):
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
                timed_labels(actor, side, job, camera, mark)
            elif kind == 'aura':
                aura(actor, mark)
            elif kind == 'trail':
                moving = shot['action'] in MOVING and (shot['actor'] == side or shot.get('_together'))
                trail(actor, mark, paths.get(side, [])[::2] if moving else [])
    hidden = shot['blocking'].get('rule') == 'hidden'  # anime only: the tag is off this shot, the power color is not
    if shot['action'] in ('cast', 'power') and shot['actor'] in actors:
        styles = job.get('anime') or {}
        mark = mark_for(rule, shot['actor'], shot) or (rule.get(shot['actor']) if hidden else None)
        power_fx(actors[shot['actor']], mark if kind else None, shot['action'],
                 job['frames'], styles.get('cast_style' if shot['action'] == 'cast' else 'power_style'),
                 next((a[0].location for s, a in actors.items() if s != shot['actor']), None))
    count = shot['blocking'].get('crowd', 0)
    if count and shot['camera'] != 'insert':
        townsfolk(rig, m, job['seed'], job['setting'], dict(rule, kind='') if hidden else rule, job['frames'], min(6, count), camera,
                  varied=job.get('mode') == 'anime_drama', camera_kind=shot['camera'])

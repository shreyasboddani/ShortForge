"""Anime only: play a shot's storyboard direction in Blender. Camera moves and hits reshape the existing camera
keys, so blocking and framing logic stay as they are; effects are extra objects. Classic never imports this."""
import math
import random

import bpy
from mathutils import Vector

from scene import box, cone, ellipsoid, key, material, torus

COLORS = {'red': (1, .05, .04), 'blue': (.08, .35, 1), 'green': (.10, 1, .30), 'gold': (1, .58, .08),
          'yellow': (1, .88, .06), 'orange': (1, .34, .03), 'pink': (1, .24, .65), 'cyan': (.06, .88, 1),
          'white': (.92, .95, 1), 'violet': (.62, .18, 1), 'black': (.25, .05, .35)}


def curves(idblock, path, index=None):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    found = list(getattr(ad.action, 'fcurves', ()) or ())
    for layer in getattr(ad.action, 'layers', ()) or ():
        for strip in getattr(layer, 'strips', ()) or ():
            for bag in getattr(strip, 'channelbags', ()) or ():
                found.extend(bag.fcurves)
    return [c for c in found if (path is None or c.data_path == path) and (index is None or c.array_index == index)]


def smooth(t):
    return t * t * (3 - 2 * t)


def reshape(curve, change):
    for kp in curve.keyframe_points:
        kp.co.y = change(kp.co.x, kp.co.y)
    curve.update()


def move_camera(cam, move, frames, target):
    span = max(1, frames - 1)
    lens = {'crash_zoom': lambda f: .42 + .58 * (1 - (1 - min(1, (f - 1) / 9)) ** 3),
            'push_in': lambda f: 1 + .24 * smooth((f - 1) / span),
            'pull_out': lambda f: 1.24 - .24 * smooth((f - 1) / span)}.get(move)
    if lens:
        for c in curves(cam.data, 'lens'):
            reshape(c, lambda f, v: v * lens(f))
    if move == 'dutch':  # roll about the view axis (camera looks along +y)
        for c in curves(cam, 'rotation_euler', 1):
            reshape(c, lambda f, v: v + .17)
    elif move == 'whip_pan':  # the last frames whip sideways; motion blur smears them into the next shot
        for c in curves(cam, 'rotation_euler', 2):
            reshape(c, lambda f, v: v + 1.15 * max(0, (f - frames + 7) / 7) ** 2)
    elif move == 'crane_up':
        for c in curves(cam, 'location', 2):
            reshape(c, lambda f, v: v + .45 * smooth((f - 1) / span))
        for c in curves(cam, 'rotation_euler', 0):
            reshape(c, lambda f, v: v - .14 * smooth((f - 1) / span))
    elif move in ('orbit', 'tracking'):
        orbit(cam, target, .42 if move == 'orbit' else 0, .55 if move == 'tracking' else 0, span)
    if move == 'handheld':
        shake(cam, 1, frames, .022, 16)


def orbit(cam, target, angle, slide, span):
    """Swing the camera round the actor (orbit) or slide it sideways (tracking), turning with it."""
    xs, ys, yaw = curves(cam, 'location', 0), curves(cam, 'location', 1), curves(cam, 'rotation_euler', 2)
    if not (xs and ys):
        return
    for kx, ky in zip(xs[0].keyframe_points, ys[0].keyframe_points):
        t = smooth((kx.co.x - 1) / span) - .5
        a, dx, dy = angle * t, kx.co.y - target.x, ky.co.y - target.y
        kx.co.y = target.x + dx * math.cos(a) - dy * math.sin(a) + slide * t
        ky.co.y = target.y + dx * math.sin(a) + dy * math.cos(a)
    for c in yaw:
        reshape(c, lambda f, v: v + angle * (smooth((f - 1) / span) - .5))
    xs[0].update(), ys[0].update()


def shake(cam, start, length, strength, scale):
    for index in (0, 2):
        for c in curves(cam, 'rotation_euler', index):
            noise = c.modifiers.new('NOISE')
            noise.strength, noise.scale, noise.phase = strength, scale, random.uniform(0, 50)
            noise.use_restricted_range = True
            noise.frame_start, noise.frame_end = start, start + length
            noise.blend_out = length * .6


def glow(name, rgb, strength):
    return material(name, rgb, roughness=.3, glow=strength)


def pop(ob, start, end, size, grow=1.0):
    """Hidden until start, grow from size to size*grow by end, then gone. Relative to the object's own scale."""
    base = ob.scale.copy()
    for f, k in ((max(1, start - 1), .001), (start, size), (end, size * grow), (end + 1, .001)):
        ob.scale = base * k
        key(ob, f, 'scale')


def shockwave(center, rgb, start):
    for delay in (0, 3):  # flat on the ground, born wider than the body and gone fast, so it never hangs round the waist
        ring = torus('Shockwave', (center.x, center.y, center.z + .04), 1, .025, glow('Shock glow', rgb, 14))
        pop(ring, start + delay, start + delay + 8, .6, 8)


def burst(center, rgb, start, rng, count=26, colour=None):
    mat = colour or glow('Burst glow', rgb, 10)
    for i in range(count):
        a, up = rng.uniform(0, math.tau), rng.uniform(-.2, .9)
        way = Vector((math.cos(a), math.sin(a) * .6 - .3, up)).normalized()
        shard = cone('Burst shard', center, .05, .42, mat, vertices=6)
        shard.rotation_euler = way.to_track_quat('Z', 'Y').to_euler()
        end = start + rng.randint(10, 16)
        shard.location = center
        key(shard, start, 'location')
        shard.location = center + way * rng.uniform(1.1, 1.9)
        key(shard, end, 'location')
        pop(shard, start, end, 1, .2)


def debris(center, start, rng):
    stone = material('Debris stone', (.30, .27, .24), roughness=.9)
    for i in range(12):
        chunk = box('Debris', center, (.09, .08, .07), stone, .01)
        vx, vy, vz = rng.uniform(-1.6, 1.6), rng.uniform(-1.2, .4), rng.uniform(2.2, 3.6)
        for step in range(0, 25, 3):
            t = step / 30
            chunk.location = (center.x + vx * t, center.y + vy * t, max(.04, center.z + vz * t - 4.9 * t * t))
            chunk.rotation_euler = (step * .4, step * .3, 0)
            key(chunk, start + step, 'location', 'rotation_euler')
        pop(chunk, start, start + 24, 1)


def aura(actor, rgb, start, frames):
    light = bpy.data.lights.new('Aura flare', 'POINT')
    light.color, light.shadow_soft_size = rgb, .6
    lamp = bpy.data.objects.new('Aura flare', light)
    bpy.context.collection.objects.link(lamp)
    lamp.parent, lamp.location = actor, (0, -.5, 1.0)
    for f, energy in ((1, 0), (start, 0), (start + 4, 1400), (start + 16, 500), (frames, 380)):
        light.energy = energy
        light.keyframe_insert('energy', frame=f)
    rng = random.Random(start)
    mat = glow('Aura spark', rgb, 12)
    for i in range(16):
        a, r = rng.uniform(-.3, math.pi + .3), rng.uniform(.35, .6)  # behind the body (+y): a rim, never over the face
        spark = ellipsoid('Aura spark', (0, 0, 0), (.02, .02, .05), mat, actor)
        begin = start + rng.randint(0, 20)
        for step in range(0, 31, 6):
            spark.location = (r * math.cos(a + step * .08), r * math.sin(a + step * .08) * .6, .2 + step * .055)
            key(spark, begin + step, 'location')
        pop(spark, begin, begin + 30, 1, .3)


WEATHER = {  # colour, glow, size, fall speed per frame, sway
    'petals': ((1, .55, .72), 0, (.035, .012, .028), -.012, .02),
    'embers': ((1, .38, .06), 9, (.016, .016, .016), .016, .012),
    'sparkles': ((1, .86, .45), 12, (.014, .014, .014), .004, .006),
    'snow': ((.95, .97, 1), .4, (.022, .022, .022), -.014, .01),
    'rain': ((.70, .80, 1), .6, (.006, .006, .12), -.12, 0),
}


def weather(kind, target, frames, rng):
    rgb, strength, size, fall, sway = WEATHER[kind]
    mat = glow(f'{kind} fleck', rgb, strength) if strength else material(f'{kind} fleck', rgb, roughness=.5)
    for i in range(70 if kind != 'rain' else 110):
        fleck = ellipsoid(kind.title(), (0, 0, 0), size, mat)
        x, y, z = target.x + rng.uniform(-2.4, 2.4), target.y + rng.uniform(-2.2, 2.2), rng.uniform(0, 3.2)
        phase = rng.uniform(0, math.tau)
        for f in range(1, frames + 1, 6):
            h = (z + fall * f) % 3.2
            fleck.location = (x + sway * 6 * math.sin(f * .07 + phase), y, h)
            fleck.rotation_euler = (f * .05, f * .03, 0)
            key(fleck, f, 'location', 'rotation_euler')
            if kind == 'sparkles':
                fleck.scale = Vector(size) * (1 + math.sin(f * .4 + phase))
                key(fleck, f, 'scale')


def speed_lines(cam, start, end, rng):
    """Anime focus lines: tapered streaks fixed to the lens that frame the action from the edges and leave the
    centre clear. A driver keeps them at the frame edge through any lens change (crash zoom, the event's lens)."""
    scene = bpy.context.scene
    lens0 = cam.data.lens
    corners = cam.data.view_frame(scene=scene)  # the real frame edge at the current lens and sensor fit
    h, v = (max(abs(c[i] / c.z) for c in corners) for i in (0, 1))
    rig = bpy.data.objects.new('Speed line rig', None)
    scene.collection.objects.link(rig)
    rig.parent = cam
    for axis in (0, 1):  # a longer lens narrows the frame: pull the lines in with it
        drive = rig.driver_add('scale', axis).driver
        drive.type = 'SCRIPTED'
        var = drive.variables.new()
        var.name, var.targets[0].id_type, var.targets[0].id = 'lens', 'CAMERA', cam.data
        var.targets[0].data_path = 'lens'
        drive.expression = f'{lens0:.3f} / max(lens, 1)'
    mat = glow('Speed line', (1, 1, 1), 6)
    for i in range(40):
        a = i / 40 * math.tau + rng.uniform(-.05, .05)
        edge = Vector((math.cos(a) * h, math.sin(a) * v, 0))
        base, tip = edge * rng.uniform(1.05, 1.3), edge * rng.uniform(.6, .72)  # the middle stays clear
        line = cone('Speed line', (0, 0, 0), .011 * v, (base - tip).length, mat, rig, 4)  # tapered like ink
        line.location = (base + tip) / 2 + Vector((0, 0, -1))
        line.rotation_euler = (-edge).to_track_quat('Z', 'Y').to_euler()  # tip points at the centre
        for f in range(start, end + 1, 2):
            line.scale = (1, 1, 1) if rng.random() < .7 else (.001,) * 3
            key(line, f, 'scale')
        line.scale = (.001,) * 3
        key(line, end + 2, 'scale')
        if start > 1:
            key(line, start - 1, 'scale')
        for c in curves(line, 'scale'):
            for kp in c.keyframe_points:
                kp.interpolation = 'CONSTANT'


def finish(scene, job):
    """Anime-only render finish, about 1.6x the per-frame time of the plain EEVEE setup: double samples, full-resolution
    screen-space ray traced reflections, horizon-scan ambient occlusion (full GI washed out contact shadows), soft
    ray-marched shadows, then a bloom and vignette grade. Classic jobs never call this."""
    e = scene.eevee
    e.taa_render_samples = job['samples'] * 2
    e.use_raytracing = True
    e.ray_tracing_method = 'SCREEN'
    o = e.ray_tracing_options
    o.resolution_scale = '1'
    o.trace_max_roughness = .6
    o.screen_trace_quality = .5
    e.use_fast_gi = True
    e.fast_gi_method = 'AMBIENT_OCCLUSION_ONLY'
    e.fast_gi_resolution = '2'
    e.fast_gi_quality = .5
    e.fast_gi_step_count = 12
    e.shadow_ray_count = 2
    e.shadow_step_count = 8
    e.use_overscan = True  # screen effects keep data past the frame edge: no dark rims on moving cameras
    e.clamp_surface_indirect = 6  # no fireflies from bright fixtures
    grade(scene)


def grade(scene):
    """Compositor finish: a soft bloom on lamps, sparks and sunlit highlights, and a gentle vignette that pulls the eye in."""
    tree = bpy.data.node_groups.new('Anime finish', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    nodes, link = tree.nodes, tree.links.new
    layers = nodes.new('CompositorNodeRLayers')
    glow = nodes.new('CompositorNodeGlare')
    for key, value in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.6), ('Smoothness', .3),
                       ('Strength', .3), ('Size', .6)):
        glow.inputs[key].default_value = value
    mask = nodes.new('CompositorNodeEllipseMask')
    mask.inputs['Size'].default_value = (1.05, 1.15)
    soft = nodes.new('CompositorNodeBlur')
    width = scene.render.resolution_x * scene.render.resolution_percentage // 100
    soft.inputs['Size'].default_value = (width * .15, width * .15)
    soft.inputs['Type'].default_value = 'Fast Gaussian'  # a plain gaussian this wide costs seconds a frame
    shade = nodes.new('ShaderNodeMapRange')
    shade.inputs['To Min'].default_value = .72  # the corners keep 72% of their light
    tint = nodes.new('ShaderNodeMix')
    tint.data_type, tint.blend_type = 'RGBA', 'MULTIPLY'
    out = nodes.new('NodeGroupOutput')
    link(layers.outputs['Image'], glow.inputs['Image'])
    link(mask.outputs['Mask'], soft.inputs['Image'])
    link(soft.outputs['Image'], shade.inputs['Value'])
    link(glow.outputs['Image'], tint.inputs[6])
    link(shade.outputs['Result'], tint.inputs[7])
    tint.inputs['Factor'].default_value = 1
    link(tint.outputs[2], out.inputs['Image'])
    scene.compositing_node_group = tree


def crisp(scene, cam, frames, jump=.35, turn=.3):
    """A camera that jumps between two frames is a cut: hold the old view to the frame and switch on the next,
    so motion blur never smears one frame across both angles. Returns the cut frames."""
    owners = [o for o in (cam, cam.data, getattr(cam.data, 'dof', None)) if getattr(o, 'animation_data', None)
              and o.animation_data.action]
    views = []
    for f in range(1, frames + 1):
        scene.frame_set(f)
        views.append(cam.matrix_world.copy())
    cuts = [f for f in range(1, frames) if (views[f].translation - views[f - 1].translation).length > jump
            or views[f].to_quaternion().rotation_difference(views[f - 1].to_quaternion()).angle > turn]
    for c in (c for o in owners for c in curves(o, None)):
        for f in cuts:
            before, after = c.evaluate(f), c.evaluate(f + 1)
            c.keyframe_points.insert(f + 1, after, options={'FAST'})
            c.keyframe_points.insert(f, before, options={'FAST'}).interpolation = 'CONSTANT'
        c.update()
    scene.frame_set(1)
    return cuts


def overlaps(a, b, pad=.03):  # tags closer than this read as one stacked clutter
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def declutter(scene, cam, actors, frames):
    """Head tags never stack on screen: where two visible tags overlap in a frame, the cast's tag beats a
    crowd member's and the nearer beats the farther; the loser is hidden for that frame. Returns hidden counts."""
    from bpy_extras.object_utils import world_to_camera_view
    signs = [o for o in scene.objects if o.type == 'FONT' and any(
        c.type == 'TRACK_TO' and c.target == cam for c in o.constraints)]
    if len(signs) < 2:
        return {}
    cast = {a[0] for a in actors.values()}

    def root(ob):
        while ob.parent:
            ob = ob.parent
        return ob
    rank = {s: root(s) not in cast for s in signs}
    shown, hidden = {s: [] for s in signs}, {s: set() for s in signs}
    for f in range(1, frames + 1):
        scene.frame_set(f)
        boxes = []
        for s in signs:
            shown[s].append(not s.hide_render)
            if s.hide_render:
                continue
            pts = [world_to_camera_view(scene, cam, s.matrix_world @ Vector(c)) for c in s.bound_box]
            if min(p.z for p in pts) <= 0:
                continue
            box2 = (min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts))
            boxes.append(((rank[s], pts[0].z), s, box2))
        kept = []
        for _, s, b in sorted(boxes, key=lambda x: x[0]):
            if any(overlaps(b, k) for k in kept):
                hidden[s].add(f)
            else:
                kept.append(b)
    for s in signs:
        if hidden[s]:
            for f in range(1, frames + 1):  # every frame keyed: replaces the tag's own pop-in keys
                for ob in (s, *s.children):
                    ob.hide_render = not shown[s][f - 1] or f in hidden[s]
                    key(ob, f, 'hide_render')
    scene.frame_set(1)
    return {s.name: len(h) for s, h in hidden.items() if h}


def rim_lights(cam, actors, rgb):
    """The genre's two-tone edge light: the hero's colour on one side of each actor and a cool violet on the other,
    both from behind, so heads and shoulders separate from a dark set without lighting the faces flat."""
    tone = tuple(.35 + .65 * c for c in rgb)
    for name, (rig, *_) in actors.items():
        for side, color in ((-1, tone), (1, (.55, .35, 1))):
            data = bpy.data.lights.new(f'Anime rim {name} {side}', 'AREA')
            data.energy, data.color, data.size = 220 * rig.scale.z ** 2, color, .4
            lamp = bpy.data.objects.new(data.name, data)
            bpy.context.collection.objects.link(lamp)
            lamp.location = rig.location + Vector((side * 1.0, 1.1, 1.9)) * rig.scale.z
            lamp.rotation_euler = (rig.location + Vector((0, 0, 1.3)) * rig.scale.z - lamp.location).to_track_quat('-Z', 'Y').to_euler()


def direct(scene, cam, actors, shot, job, frames, plan):
    """Apply one shot's direction: motion blur, the camera move, hits and effects."""
    finish(scene, job)
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = .5
    scene.render.motion_blur_position = 'START'  # the shutter opens on the frame, so it never straddles a cut
    rng = random.Random(job['seed'] * 31 + job.get('index', 0))
    first = job.get('index', 0) == 0
    cue = 6 if first else max(2, round(frames * .38))
    actor = actors.get(shot['actor']) or next(iter(actors.values()), None)
    center = (actor[0].location + Vector((0, -.25, 1.0))) if actor else Vector((0, 0, 1.0))
    color = (job.get('anime') or {}).get('hero_color') or 'white'
    rgb = COLORS.get(color, COLORS['white'])
    if shot.get('camera') == 'shoulder':  # the avatars are smaller than Classic figures: frame the face, not the wall
        for c in curves(cam.data, 'lens'):
            reshape(c, lambda f, v: v * 1.4)
    move_camera(cam, plan.get('move') or 'static', frames, center)
    rim_lights(cam, actors, rgb)
    if actor and not plan.get('events'):  # the speaker's face is sharp, not the wall behind them (f/1.8 close-ups)
        cam.data.dof.focus_object = actor[2]
    fx = plan.get('fx') or []
    if 'shake' in fx or 'impact_frame' in fx:
        shake(cam, cue, 12, .10, 2.5)
    if 'shockwave' in fx:
        shockwave(center - Vector((0, 0, .9)), rgb, cue)
    if 'burst' in fx:
        burst(center, rgb, cue, rng)
    if 'debris' in fx:
        debris(center - Vector((0, 0, .9)), cue, rng)
    if 'aura_flare' in fx and actor:
        aura(actor[0], rgb, cue, frames)
    if 'speed_lines' in fx:
        speed_lines(cam, 1, min(frames, 26) if first else frames, rng)
    for kind in WEATHER:
        if kind in fx:
            weather(kind, center, frames, rng)

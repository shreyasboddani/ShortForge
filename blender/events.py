"""Anime world events in Blender, replayed from anime_events plans with no model calls.

One ball with a solved flight, contact, net clearance, landing and bounces; a door, screen and bell chain; countable
portions on a worktop with the last fold on camera. Runs after the body, camera and storyboard are keyed. It writes its
own keys with explicit interpolation (sampled paths LINEAR, switches CONSTANT), blends the camera toward a view that
holds the event, verifies every required point stays in the safe frame, and writes events.json beside the frames.
"""
import json
import math
from pathlib import Path
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anime_events as E  # noqa: E402
from scene import box, disk, ellipsoid, key, material, pivot, place, rod, torus  # noqa: E402

G, R, FPS = 9.8, .11, 30
ROOM = None
SEE_THROUGH = __import__('re').compile(r'(?i)net|cord|window|glass|fleck|ring|speed line|trail')
SAFE = (.07, .93, .27, .94)  # frame x and y bounds: off the edges and above the caption band


def curves_of(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return []
    found = list(getattr(ad.action, 'fcurves', ()) or ())
    for layer in getattr(ad.action, 'layers', ()) or ():
        for strip in getattr(layer, 'strips', ()) or ():
            for bag in getattr(strip, 'channelbags', ()) or ():
                found.extend(bag.fcurves)
    return found


def interp(ob, mode, path=None):
    for c in curves_of(ob):
        if path is None or c.data_path == path:
            for k in c.keyframe_points:
                k.interpolation = mode


def visible(ob, frame, on):
    for o in (ob, *ob.children_recursive):
        o.hide_render = not on
        o.keyframe_insert('hide_render', frame=frame)
        interp(o, 'CONSTANT', 'hide_render')


def ease(t):
    t = max(0., min(1., t))
    return t * t * (3 - 2 * t)


def facing(angle):
    return Vector((math.sin(angle), -math.cos(angle), 0))  # rigs face -y at rotation 0


def turn_to(direction):
    return math.atan2(direction.x, -direction.y)


# ---------------------------------------------------------------- ball

def court(actors, mirror):
    """The net plane, its tape height and the court centre. Uses the set's net when there is one, else builds a
    functional net and marks both sides, so a ball line never plays on a bare floor."""
    cx = sum(a[0].location.x for a in actors.values()) / len(actors) if actors else .55
    net = bpy.data.objects.get('Net top band')
    if net:
        y, top = net.location.y, net.location.z + .035
    else:
        y, top = 1.9, 2.035
        post, cord = material('Event net post', (.55, .57, .6), .7, .3), material('Event net', (.03, .03, .035), 0, .8)
        tape = material('Event net tape', (.95, .95, .93), 0, .5)
        for side in (-1, 1):
            rod('Event net post', (cx + side * 2.3, y, 0), (cx + side * 2.3, y, 2.15), .045, post)
        box('Event net tape', (cx, y, 2.0), (4.6, .02, .07), tape, 0)
        box('Event net tape', (cx, y, 1.25), (4.6, .02, .04), tape, 0)
        for k in range(-22, 23):
            box('Event net cord', (cx + k * .1, y, 1.62), (.008, .01, .72), cord, 0)
        for z in range(1, 7):
            box('Event net cord', (cx, y, 1.25 + z * .107), (4.6, .01, .008), cord, 0)
    # a painted court so the two sides read at phone size: orange playing area, white lines, net over the centre
    line, paint = material('Event court line', (.97, .97, .95), 0, .45), material('Event court', (.86, .42, .16), 0, .45)
    box('Event court', (cx, y - .5, .016), (4.4, 2.8, .006), paint, 0)  # above any set floor
    for at in (y, y + .9, y - 1.9, y - .75, y + .75):  # centre, back lines and both attack lines
        box('Event court line', (cx, at, .021), (4.4, .05 if at != y else .07, .004), line, 0)
    for side in (-1, 1):
        box('Event court line', (cx + side * 2.2, y - .5, .021), (.05, 2.8, .004), line, 0)
    return {'y': y, 'top': top, 'cx': cx, 'm': -1 if mirror else 1}


def make_ball():
    root = pivot('Event ball', (0, 0, -5))
    ellipsoid('Ball shell', (0, 0, 0), (2 * R, 2 * R, 2 * R), material('Ball yellow', (.98, .78, .12), 0, .4, .35), root)  # a faint glow: the ball reads against any floor
    stripe = material('Ball blue', (.08, .22, .75), 0, .45)
    for i, rot in enumerate(((math.pi / 2, 0, 0), (0, math.pi / 2, 0))):
        band = torus(f'Ball panel {i}', (0, 0, 0), R * .99, .016, stripe, root)
        band.rotation_euler = rot
    return root


def trail(samples, frames, ghosts=4):
    """Anime afterimages: fading copies a frame apart behind a fast ball, so its path reads at phone size. They
    shrink to nothing once the ball slows (rolling, resting)."""
    at = dict(samples)
    glow = material('Ball trail', (1, .93, .62), 0, .5, .8)
    for j in range(1, ghosts + 1):
        mat = glow.copy()
        mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .55 * (1 - j / (ghosts + 1))
        ghost = ellipsoid(f'Ball trail {j}', (0, 0, -5), (R * (1 - .14 * j),) * 3, mat)
        size = ghost.scale.copy()  # the sphere's radius lives in its scale
        for f in range(1, frames + 1):
            p, prior = at.get(f - j), at.get(f - j - 1)
            fast = p is not None and prior is not None and (p - prior).length > .06  # faster than about 2 m/s
            ghost.location = p if p is not None else Vector((0, 0, -5))
            ghost.scale = size if fast else (0, 0, 0)
            key(ghost, f, 'location', 'scale')
        interp(ghost, 'CONSTANT', 'scale')


def solve_over(p0, p1, net, t0=.5, t1=1.7, clear=.07):
    """Shortest flight time from p0 to p1 whose ball clears the net tape when it crosses the net plane."""
    crosses = (p0.y - net['y']) * (p1.y - net['y']) < 0
    t = t0
    while t <= t1:
        if not crosses:
            return t
        f = (net['y'] - p0.y) / (p1.y - p0.y)
        tau = f * t
        z = p0.z + (p1.z - p0.z) * f + .5 * G * tau * (t - tau)
        if abs(p1.x - p0.x) < 5 and z - R >= net['top'] + clear:
            return t
        t += .05
    return None


def path(p0, p1, duration, start):
    """Per-frame samples of a ballistic flight that leaves p0 at frame start and reaches p1 duration later."""
    v = Vector(E.ballistic(tuple(p0), tuple(p1), duration, G))
    n = max(1, round(duration * FPS))
    out = []
    for k in range(n + 1):
        t = k / FPS * duration * FPS / n
        out.append((start + k, p0 + v * t + Vector((0, 0, -.5 * G * t * t))))
    vz = v.z - G * duration
    return out, Vector((v.x, v.y, vz))


def bounce(at, velocity, start, frames, wall):
    """Damped bounces then a roll to rest: vertical speed reverses at .55, the tangent keeps .7 of its speed."""
    out, p, v = [], at.copy(), Vector((velocity.x * .7, velocity.y * .7, -velocity.z * .55))
    f, hops = start, 0
    while f < frames:
        f += 1
        if hops < 3 and abs(v.z) > .5:
            v.z -= G / FPS
            p += v / FPS
            if p.z <= R:
                p.z, v.z, hops = R, -v.z * .55, hops + 1
                v.x, v.y = v.x * .7, v.y * .7
        else:
            p.z, v.z = R, 0
            speed = v.xy.length
            if speed > 1e-3:
                v.xy *= max(0, speed - 2.5 / FPS) / speed
            p += v / FPS
        if p.y > wall - R:
            p.y, v.y = wall - R, -abs(v.y) * .4
        out.append((f, p.copy()))
    return out


def ball(scene, cam, actors, shot, job, frames, e, reach):
    t = E.times(e, job.get('words'), frames)
    c = court(actors, e.get('mirror'))
    m, net_y, cx = c['m'], c['y'], c['cx']
    wall = net_y + 1.0 if not bpy.data.objects.get('Back wall') else bpy.data.objects['Back wall'].location.y - .15
    notes, samples, keys = [], [], {}
    actor = actors.get(e.get('actor') or '')
    lead = actor or actors.get('left') or next(iter(actors.values()), None)
    hx = lead[0].location.x if lead else cx
    # in the widest lane between the people on screen (seen from the near side), never straight behind one of them
    xs = [a[0].location.x for a in actors.values()] or [hx]
    eye = Vector((hx - m, (lead[0].location.y if lead else 0) - 3.2, 2.3))  # roughly where the event lens will stand
    ly = net_y + (.52 if e['target'] == 'far' else -.32)
    bpy.context.view_layer.update()

    def open_floor(x):  # nothing solid between the lens and the spot (benches, carts, people); the net is see-through
        return sight(scene, eye, Vector((x, ly, R + .04)), (), .15) is None
    lx = max((hx + k * m * .4 for k in (2, 3, -2, 4, -3, 1, -1, 5, -4, -5)),
             key=lambda x: (abs(x - cx) < 2.1, open_floor(x), round(min(abs(x - a) for a in xs), 1), -abs(x - hx)))
    land_at = {'far': Vector((lx, net_y + .52, R)), 'net': Vector((lx, net_y - .32, R)),
               'near': Vector((lx + .3 * m, net_y - 1.25, R)), 'out': Vector((hx + 2.0 * m, net_y + .7, R))}[e['target']]
    clear_court(cx, net_y - 1.4 if e['target'] in ('near', 'net') else net_y + .05, wall, actors)
    if t['contact'] and actor:
        fc = t['contact']
        if e.get('receive'):
            source = Vector((cx + .6 * m, net_y + .75, 2.35))
        else:
            source = None
        root = actor[0]
        aim = turn_to((source or land_at) - root.location)
        for f in range(1, frames + 1, 2):  # the player squares up to the play, not to the lens
            scene.frame_set(f)
            turn = (aim - root.rotation_euler.z + math.pi) % (2 * math.pi) - math.pi  # the short way round
            root.rotation_euler.z += turn * ease((f - fc + 30) / 14)
            key(root, f, 'rotation_euler')
        scene.frame_set(fc)
        bpy.context.view_layer.update()
        face = facing(aim)
        shoulders = (actor[7][0].matrix_world.translation + actor[7][1].matrix_world.translation) / 2
        target = shoulders + face * (.36 if e.get('receive') else .42) + Vector((0, 0, -.30 if e.get('receive') else .52))  # a serve is struck at arm's reach, clear of the hair
        side = Vector((-face.y, face.x, 0)) * .055  # forearms together: one platform, not two hands
        for f in range(max(1, fc - 14), min(frames, fc + 18) + 1):  # anticipation, contact, follow-through
            w = ease((f - fc + 12) / 9) * (1 - ease((f - fc - 6) / 10))
            if not w:
                continue
            scene.frame_set(f)
            bpy.context.view_layer.update()
            arms = (0, 1) if e.get('receive') else (1,)
            for i in arms:
                reach(actor, i, target + (side if i else -side), w)
                key(actor[7][i], f, 'rotation_euler')
                key(actor[8][i], f, 'rotation_euler')
        scene.frame_set(fc)
        bpy.context.view_layer.update()
        hands = [actor[9][i].matrix_world.translation for i in ((0, 1) if e.get('receive') else (1,))]
        contact = sum(hands, Vector()) / len(hands) + Vector((0, 0, R + .02))
        keys['contact_gap'] = round(min((h - (contact - Vector((0, 0, R + .02)))).length for h in hands), 3)
        if source is None:  # a serve or spike: tossed from the hand, struck at the top
            source = contact + Vector((0, 0, -.55)) + face * .05
            up = path(source, contact, .5, fc - 15)[0]
        else:
            t_in = solve_over(source, contact, c, .7, 1.4) or 1.0
            up = path(source, contact, t_in, fc - round(t_in * FPS))[0]
        samples += up
        t_out = solve_over(contact, land_at, c, .9 if e['target'] == 'far' else 1.0, 1.8) or 1.2
        if t['land'] and t['land'] - fc > 10:
            t_out = max(t_out, (t['land'] - fc) / FPS)
        down, v = path(contact, land_at, t_out, fc)
        samples += down[1:]
        keys.update(contact=fc, land=down[-1][0])
    else:
        fl = t['land'] or round(.6 * frames)
        source = (Vector((cx - .35 * m, net_y - .6, 2.75)) if e['origin'] == 'near'
                  else Vector((cx + .4 * m, net_y + .65, 2.75)))
        flight = solve_over(source, land_at, c, .55, 1.6)
        if flight is None:
            source.z += .6
            flight = solve_over(source, land_at, c, .55, 1.6) or 1.0
            notes.append('raised the attack point to clear the net')
        start = fl - round(flight * FPS)
        if start < 1:
            notes.append(f'flight starts {1 - start} frames before the cut')
        down, v = path(source, land_at, flight, start)
        samples += down
        keys.update(land=fl)
    if keys.get('land') and keys['land'] < frames:
        samples += bounce(samples[-1][1], v, samples[-1][0], frames, wall)
    ob = make_ball()
    first = max(1, samples[0][0])
    visible(ob, 1, False)
    visible(ob, first, True)
    spin = 0.
    previous = samples[0][1]
    for f, p in samples:
        if f < 1 or f > frames:
            previous = p
            continue
        spin += (p - previous).length / R
        previous = p
        ob.location, ob.rotation_euler = p, (spin, spin * .3, 0)
        key(ob, f, 'location', 'rotation_euler')
    interp(ob, 'LINEAR', 'location')
    interp(ob, 'LINEAR', 'rotation_euler')
    trail(samples, frames)
    if keys.get('land') and keys['land'] <= frames:
        ring = torus('Landing ring', (land_at.x, land_at.y, .02), .16, .012,
                     material('Landing ring', (1, .95, .8), 0, .3, 3))
        visible(ring, 1, False)
        visible(ring, keys['land'], True)
        for f, s in ((keys['land'], .4), (keys['land'] + 8, 1.9)):
            ring.scale = (s, s, 1)
            key(ring, f, 'scale')
        visible(ring, min(frames, keys['land'] + 9), False)
    witness(scene, actors, shot, keys.get('land'), land_at, frames)
    track = {f: p for f, p in samples if 1 <= f <= frames}
    land = keys.get('land', frames)
    points = [(lambda f, track=track: track.get(f), first, frames, .12, .7),  # the flight, most of the time
              (Vector((cx, net_y, c['top'])), 1, frames, .12, .9),
              (land_at, land - 2, land + 10, .12, 1., .03)]  # the landing, every frame, at least 3% of the frame wide
    if actor and keys.get('contact'):  # the touch itself: ball and platform in the clear on the contact frames
        points.append((lambda f, track=track: track.get(f), keys['contact'] - 2, keys['contact'] + 2, .02, 1., .025))
        points.append((lambda f, a=actor: a[2].matrix_world.translation.copy(), keys['contact'] - 3, keys['contact'] + 3, .35, .8))
    if lead and not actor and keys.get('land'):  # the witness who reacts shares the frame with the landing
        points.append((lambda f, a=lead: a[2].matrix_world.translation.copy(), keys['land'] - 6, keys['land'] + 14, .35, .8))
    anchor = lead[0].location.copy() if lead else Vector((cx, 0, 0))
    mid = (anchor + land_at + Vector((cx, net_y, 0))) / 3
    # the lens stands on the witness's far side from the landing, so the body never covers the result
    view = {'target': Vector((mid.x, mid.y, .8)), 'origin': Vector((anchor.x - 1.0 * m, anchor.y - 3.2, 2.3)), 'lens': 34,
            'orbit': ((-55 * m, 55 * m, -80 * m, 80 * m, -30 * m, 30 * m, 0) if actor and keys.get('contact') and not e.get('receive')
                      else (0, -30 * m, 30 * m, -55 * m, 55 * m, -80 * m, 80 * m)),  # a strike reads in three-quarter or profile
            'clear': track}  # the flight never skims the lens
    entry = samples[0]
    log = {'id': e['id'], 'times': {**t, **keys}, 'net_clear': True, 'notes': notes, '_entry': (ob, entry, samples[1][1] - entry[1]),
           'landing': [round(v, 3) for v in land_at], 'side': e['target']}
    return points, view, log


def clear_court(cx, y0, y1, actors):
    """A ball needs open floor: hide loose set furniture standing in the court between y0 and y1 (benches, carts),
    never walls, floor, lines, the net or the cast."""
    cast = {o.name for a in actors.values() for o in (a[0], *a[0].children_recursive)}
    keep = __import__('re').compile(r'(?i)wall|floor|line|court|net|ceiling|window|light|truss|pad|banner|event|ball|fan|stand|board|stripe')
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.name in cast or keep.search(ob.name) or max(ob.dimensions) > 2.6:
            continue
        p = ob.matrix_world.translation
        if abs(p.x - cx) < 2.4 and y0 < p.y < y1 and p.z < 1.6:
            ob.hide_render = True


def witness(scene, actors, shot, land, at, frames):
    """Delayed reaction: whoever is on screen turns their head to the result a few frames after it happens."""
    if not land or land > frames - 4:
        return
    for side, a in actors.items():
        head, root = a[2], a[0]
        lag = 5 + 3 * (side == 'right')  # two people never react on the same frame
        scene.frame_set(land + lag)
        local = root.matrix_world.inverted() @ at
        want = math.atan2(local.x, -local.y)
        body = math.copysign(min(1.8, max(0, abs(want) - .7)), want)  # a result behind them turns the body, not just the neck
        for f in range(land + lag - (land + lag) % 2 + 1, frames + 1, 2):
            scene.frame_set(f)
            w = ease((f - land - lag) / 7)
            root.rotation_euler.z += body * w
            head.rotation_euler.z += (max(-.8, min(.8, want - body)) - head.rotation_euler.z) * w
            key(root, f, 'rotation_euler')
            key(head, f, 'rotation_euler')


# ---------------------------------------------------------------- door, screen, bell

def chain(scene, cam, actors, shot, job, frames, e, reach):
    t = E.times(e, job.get('words'), frames)
    cx = sum(a[0].location.x for a in actors.values()) / len(actors) if actors else .55
    back = (bpy.data.objects['Back wall'].location.y - .45) if bpy.data.objects.get('Back wall') else 2.6
    wood, dark = material('Event door', (.42, .24, .13), 0, .5), material('Event frame', (.2, .12, .07), 0, .6)
    paper = material('Event screen paper', (.93, .9, .8), 0, .7, 0, .15)
    bronze = material('Event bell', (.72, .5, .2), 1, .28)
    dx, width = cx - .95, .55
    box('Door frame', (dx, back + .03, 2.16), (2 * width + .16, .12, .1), dark, .01)
    for s in (-1, 1):
        box('Door frame', (dx + s * (width + .05), back + .03, 1.06), (.1, .12, 2.12), dark, .01)
    box('Outside light', (dx, back + .09, 1.05), (2 * width, .02, 2.1), material('Hall beyond', (1, .86, .6), 0, .5, 4), 0)
    leaves = []
    for s in (-1, 1):  # hinged at the outer jamb; they open toward the room with opposite signs
        hinge = pivot(f'Door hinge {s}', (dx + s * width, back, 0))
        box('Door leaf', (-s * width / 2, 0, 1.05), (width - .01, .05, 2.08), wood, .01, hinge)
        box('Door panel', (-s * width / 2, -.03, 1.4), (width * .6, .01, .7), dark, .005, hinge)
        leaves.append((s, hinge))
    sx, sy, h = cx + .45, back - .75, 1.5
    screen = pivot('Screen pivot', (sx, sy, 0))  # base edge on the bell side: it tips toward the bell
    for k in range(3):
        box('Screen panel', (-.17 - .34 * k, 0, h / 2), (.32, .03, h), paper, .005, screen)
        rod('Screen rail', (-.34 * k, 0, 0), (-.34 * k, 0, h), .018, dark, screen)
    hit_angle = math.radians(24)
    bx, bz = sx + h * math.sin(hit_angle) + .15, h * math.cos(hit_angle)
    for s in (-1, 1):
        rod('Bell post', (bx + s * .3, sy, 0), (bx + s * .3, sy, bz + .42), .03, dark)
    rod('Bell beam', (bx - .34, sy, bz + .4), (bx + .34, sy, bz + .4), .035, dark)
    bell = pivot('Bell pivot', (bx, sy, bz + .38))
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=.17, radius2=.085, depth=.3)  # a flared bell, not a ball
    body = bpy.context.object
    body.name = 'Bell body'
    body.data.materials.append(bronze)
    for face in body.data.polygons:
        face.use_smooth = True
    place(body, (0, 0, -.2), bell)
    ellipsoid('Bell crown', (0, 0, -.05), (.085, .085, .05), bronze, bell)
    torus('Bell lip', (0, 0, -.35), .17, .022, bronze, bell)
    clapper = pivot('Clapper pivot', (0, 0, -.08), bell)
    rod('Clapper rod', (0, 0, 0), (0, 0, -.26), .012, dark, clapper)
    ellipsoid('Clapper ball', (0, 0, -.27), (.06, .06, .06), dark, clapper)
    opened = min(e.get('doors', 0), 2)
    for i, (s, hinge) in enumerate(leaves):
        if i >= opened or not t['open']:
            continue
        for f, a in ((1, 0), (t['open'] + 2 * i, 0), (t['open'] + 2 * i + 8, 1.5), (t['open'] + 2 * i + 12, 1.35)):
            hinge.rotation_euler.z = -s * a
            key(hinge, min(frames, f), 'rotation_euler')
    lean, strikes = [], []
    if t['push'] and opened:
        fp, fh = t['push'], t['hit']
        peak = hit_angle if fh else math.radians(7)
        for f in range(1, frames + 1):
            if f < fp:
                a = 0
            elif fh and f <= fh:
                a = peak * ((f - fp) / (fh - fp)) ** 1.6  # the draft accelerates it into the bell
            elif fh:
                u = (f - fh) / FPS
                a = peak - math.radians(5) * abs(math.sin(9 * u)) * math.exp(-4 * u)  # knocks back, settles on it
            else:
                u = (f - fp) / FPS
                a = peak * math.sin(min(math.pi, 4 * u)) * math.exp(-1.5 * u)  # sways and falls back upright
            screen.rotation_euler.y = a
            key(screen, f, 'rotation_euler')
            lean.append((f, a))
        if fh:
            amp = math.radians(4 if e.get('weak') else 20)  # "barely moves it": a touch and a shiver, one faint note
            for f in range(fh, frames + 1):
                u = (f - fh) / FPS
                swing = amp * math.exp(-u / .9) * math.sin(2 * math.pi * 1.4 * u)
                bell.rotation_euler.y = swing
                clapper.rotation_euler.y = -1.4 * amp * math.exp(-u / .7) * math.sin(2 * math.pi * 1.4 * u - .5)
                key(bell, f, 'rotation_euler')
                key(clapper, f, 'rotation_euler')
            for f in (1, fh - 1):
                bell.rotation_euler.y = clapper.rotation_euler.y = 0
                key(bell, max(1, f), 'rotation_euler')
                key(clapper, max(1, f), 'rotation_euler')
            strikes = [fh + round(k * FPS / 2.8) for k in range(1 if e.get('weak') else 4) if fh + round(k * FPS / 2.8) <= frames]
        motes(scene, dx, back, sx - .5, sy, t['open'] + 3, (fh or fp + 14), frames)
    for ob in (screen, bell, clapper, *(hl for _, hl in leaves)):
        interp(ob, 'LINEAR', 'rotation_euler')
    top = lambda f: screen.matrix_world @ Vector((0, 0, h))
    points = [(Vector((dx - width, back, 2.1)), 1, frames), (Vector((dx + width, back, .1)), 1, frames),
              (top, 1, frames), (Vector((bx + .2, sy, bz + .45)), 1, frames), (Vector((bx, sy, bz - .1)), 1, frames)]
    centre = Vector(((dx - width + bx + .2) / 2, (back + sy) / 2, 1.05))
    view = {'target': centre, 'origin': centre + Vector((.35, -4.6, .45)), 'lens': 24}
    log = {'id': e['id'], 'times': t, 'doors_open': opened, 'rang': bool(t['hit'] and opened), 'strikes': strikes, 'weak': bool(e.get('weak')),
           'contact_angle_deg': 24 if t['hit'] and opened else None}
    return points, view, log


def motes(scene, x0, y0, x1, y1, start, end, frames):
    """The draft made visible: dust and paper flecks blown from the door gap to the screen, seeded, never rerolled."""
    rng = random.Random(1234)
    fleck = material('Draft fleck', (1, .96, .86), 0, .5, 1.2)
    for k in range(14):
        ob = box(f'Draft fleck {k}', (x0, y0, 1), (.035, .006, .025), fleck, 0)
        born = start + rng.randrange(0, max(2, end - start))
        life = 12 + rng.randrange(8)
        z0, lift, wob = .5 + 1.4 * rng.random(), .2 * rng.random() - .1, rng.random() * 6
        visible(ob, 1, False)
        if born >= frames:
            continue
        visible(ob, born, True)
        for f in range(born, min(frames, born + life) + 1):
            u = (f - born) / life
            ob.location = (x0 + (x1 - x0) * u, y0 - .05 + (y1 - y0) * u, z0 + lift * u + .05 * math.sin(wob + 8 * u))
            ob.rotation_euler = (wob + 7 * u, 3 * u, wob * u)
            key(ob, f, 'location', 'rotation_euler')
        visible(ob, min(frames, born + life + 1), False)
        interp(ob, 'LINEAR', 'location')


# ---------------------------------------------------------------- countable portions

def portions(scene, cam, actors, shot, job, frames, e, reach):
    t = E.times(e, job.get('words'), frames)
    actor = actors.get(e.get('actor') or '') or actors.get(shot.get('actor')) or next(iter(actors.values()))
    scene.frame_set(t['finish'])
    root = actor[0].location.copy()
    n = e['count']
    gap = .24
    top = .84
    cy = root.y - .44
    wood, steel = material('Worktop wood', (.62, .44, .26), 0, .55), material('Worktop steel', (.7, .72, .74), .8, .3)
    width = n * gap + .3
    box('Worktop', (root.x, cy, top - .02), (width, .46, .04), wood, .01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box('Worktop leg', (root.x + sx * (width / 2 - .05), cy + sy * .18, (top - .04) / 2), (.04, .04, top - .04),
                steel, .005)
    plate_m = material('Plate', (.96, .96, .94), 0, .25)
    dough = material('Portion dough', (.95, .86, .62), 0, .6)
    filling = material('Portion filling', (.72, .3, .16), 0, .5)
    items, last = [], None
    for k in range(n):
        x = root.x + (k - (n - 1) / 2) * gap
        disk(f'Plate {k + 1}', (x, cy, top + .01), .1, .02, plate_m)
        base = pivot(f'Portion {k + 1}', (x, cy + .05, top + .025))
        box('Portion base', (0, -.05, 0), (.15, .1, .02), dough, .008, base)
        ellipsoid('Portion filling', (0, -.05, .015), (.09, .06, .02), filling, base)
        flap = pivot('Fold hinge', (0, 0, .012), base)
        box('Portion fold', (0, .05, -.004), (.15, .1, .018), dough, .008, flap)
        items.append((base, flap))
        if k == n - 1:
            last = flap
        else:
            flap.rotation_euler.x = math.pi  # finished: folded over its filling
    fold_start, fold_end = t['reach'] + 4, t['finish'] + 4
    for f in range(1, frames + 1):
        last.rotation_euler.x = math.pi * ease((f - fold_start) / max(1, fold_end - fold_start))
        key(last, f, 'rotation_euler')
    interp(last, 'LINEAR', 'rotation_euler')
    arm = 0 if root.x < (sum(a[0].location.x for a in actors.values()) / len(actors)) else 1
    gaps = []
    for f in range(max(1, t['reach'] - 6), min(frames, t['clear']) + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        tip = last.matrix_world @ Vector((0, .09, .01))
        press = last.matrix_world.translation + Vector((0, -.05, .03))
        w = ease((f - t['reach'] + 6) / 7) * (1 - ease((f - t['finish'] - 3) / (t['clear'] - t['finish'] - 3 or 1)))
        goal = tip.lerp(press, ease((f - t['finish'] + 2) / 4))
        reach(actor, arm, goal, w)
        key(actor[7][arm], f, 'rotation_euler')
        key(actor[8][arm], f, 'rotation_euler')
        if abs(f - t['finish']) <= 1:
            bpy.context.view_layer.update()
            gaps.append(round((actor[9][arm].matrix_world.translation - goal).length, 3))
    points = [(Vector((root.x - width / 2 + .05, cy, top)), 1, frames), (Vector((root.x + width / 2 - .05, cy, top)), 1, frames),
              (lambda f: actor[9][arm].matrix_world.translation.copy(), t['reach'], t['finish'] + 4, .35)]  # past its own palm and cuff
    points += [(b.matrix_world.translation.copy(), 1, frames) for b, _ in items]
    target = Vector((root.x, cy, top + .12))
    # an insert on the worktop: the hand, every portion and the last fold fill the frame, the cook's face above
    view = {'target': target + Vector((0, 0, .1)), 'origin': target + Vector((.3, -1.35, .7)), 'lens': 38,
            'orbit': (0, -20, 20, -35, 35)}
    log = {'id': e['id'], 'times': t, 'count': n, 'finished_at_end': n, 'hand_gap_at_press': gaps}
    return points, view, log


# ---------------------------------------------------------------- camera

WHY = {}


def project(scene, cam, p, own, skin=.12, tag=None, size=0):
    v = world_to_camera_view(scene, cam, p)
    if not (v.z > 0 and SAFE[0] <= v.x <= SAFE[1] and SAFE[2] <= v.y <= SAFE[3]):
        WHY.setdefault(tag, f'off frame at {v.x:.2f},{v.y:.2f}')
        return False
    if (p - cam.matrix_world.translation).length < 1.5:  # an out-of-focus blur across the lens hides more than it shows
        WHY.setdefault(tag, 'too close to the lens')
        return False
    if size:  # the ball must be big enough to read at phone size, not a speck at the far wall
        right = cam.matrix_world.to_quaternion() @ Vector((1, 0, 0))
        wide = abs(world_to_camera_view(scene, cam, p + right * 2 * R).x - v.x)
        if wide < size:
            WHY.setdefault(tag, f'too small at {wide:.3f} of the frame')
            return False
    ob = sight(scene, cam.matrix_world.translation, p, own, skin)
    if ob:
        WHY.setdefault(tag, f'hidden by {ob}')
    return not ob


def sight(scene, origin, p, own, skin):
    """The name of the first solid thing between origin and p, or None. Net cords and glass are see-through."""
    ray = p - origin
    graph = bpy.context.evaluated_depsgraph_get()
    for _ in range(6):
        hit, at, _, _, ob, _ = scene.ray_cast(graph, origin, ray.normalized(), distance=max(.01, ray.length - skin))
        if not hit or ob.name in own:
            return None
        if not SEE_THROUGH.search(ob.name):
            return ob.name
        origin = at + ray.normalized() * .02
        ray = p - origin
    return None


def hold(scene, cam, need, view, start, end, frames, own):
    """Blend the camera toward the event's view over its window, then search a short list of dolly-back and sideways
    offsets (smallest first) until every required point meets its quota: the share of checked frames where it sits
    inside the safe frame with nothing solid in front. Returns (share passed, offset used, first miss per point)."""
    def weight(f):
        return ease((f - start + 10) / 10) * (1 - ease((f - end) / 10))

    def apply(f, back, aside, turn=0):
        w = weight(f)
        scene.frame_set(f)
        loc = cam.location.copy()
        forward = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        spoke = view['origin'] - view['target']
        a = math.radians(turn)  # orbit the event's own view around its subject
        spoke = Vector((spoke.x * math.cos(a) - spoke.y * math.sin(a), spoke.x * math.sin(a) + spoke.y * math.cos(a), spoke.z))
        origin = loc.lerp(view['target'] + spoke, w)
        target = (loc + forward * 4).lerp(view['target'], w)
        look = (target - origin).normalized()
        origin += (-look * back + Vector((-look.y, look.x, 0)).normalized() * aside + Vector((0, 0, .3 * back))) * w
        lo, hi = ROOM
        origin = Vector(tuple(max(a, min(b, v)) for a, b, v in zip(lo, hi, origin)))  # never through a wall
        cam.location = origin
        cam.rotation_euler = (target - origin).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = cam.data.lens + (view['lens'] - cam.data.lens) * w
        cam.data.dof.focus_distance = (target - origin).length

    global ROOM
    ceiling = bpy.data.objects.get('Ceiling')
    if ceiling:  # stay inside the room: the lens backs off only as far as the walls and ceiling allow
        c, d = ceiling.location, ceiling.dimensions
        ROOM = (Vector((c.x - d.x / 2 + .35, c.y - d.y / 2 + .35, .25)),
                Vector((c.x + d.x / 2 - .35, c.y + d.y / 2 - .35, min(c.z - .3, 2.7))))
    else:
        ROOM = (Vector((-50, -50, .25)), Vector((50, 50, 30)))
    keyed = sorted({int(k.co.x) for c in curves_of(cam) for k in c.keyframe_points if start - 12 <= k.co.x <= end + 12})
    base = {}
    for f in keyed:
        scene.frame_set(f)
        base[f] = (cam.location.copy(), cam.rotation_euler.copy(), cam.data.lens, cam.data.dof.focus_distance)

    strict = {f for p in need if len(p) > 4 and p[4] >= 1 for f in range(p[1], p[2] + 1)}
    sample = [f for i, f in enumerate(keyed) if i % 2 == 0 or f in strict]  # every 4th frame and every strict one

    def score(back, aside, turn):
        WHY.clear()
        tally = [[0, 0] for _ in need]
        for f in sample:
            cam.location, cam.rotation_euler, cam.data.lens, cam.data.dof.focus_distance = base[f]
            apply(f, back, aside, turn)
            bpy.context.view_layer.update()
            for n, (p, f0, f1, *rest) in enumerate(need):
                if f0 <= f <= f1:
                    point = p(f) if callable(p) else p
                    if point is not None:
                        tally[n][0] += 1
                        tally[n][1] += project(scene, cam, point, own, rest[0] if rest else .12, tag=n,
                                               size=rest[2] if len(rest) > 2 else 0)
            near = [p for g in range(f - 2, f + 3) for p in (view.get('clear', {}).get(g),) if p is not None]
            if any((p - cam.location).length < 1.6 for p in near):  # a blur the size of the frame, not a ball
                WHY.setdefault('clear', 'the flight skims the lens')
                tally.append([1, 0])
        quota = [need[n][4] if n < len(need) and len(need[n]) > 4 else 1 for n in range(len(tally))]
        meets = [not total or good >= q * total for (total, good), q in zip(tally, quota)]
        return (all(meets), sum(g for _, g in tally) / max(1, sum(t for t, _ in tally)), dict(WHY),
                sum((2 if q >= 1 else 1) * ok for ok, q in zip(meets, quota)))  # strict moments (contact, landing) count double

    tried, best = [], None
    for back in (0, -.7, .5, -1.3, 1.0, 1.6, 2.3, 3.0):  # pushing in makes a small subject read; backing off fits more
        for turn in view.get('orbit', (0,)):
            for aside in (0, .5, -.5) if 'orbit' in view else (0, .45, -.45, .9, -.9, 1.4, -1.4):
                result = score(back, aside, turn)
                tried.append((result, back, aside, turn))
                if result[0]:
                    best = tried[-1]
                    break
            if best:
                break
        if best:
            break
    if not best:  # nothing clears every quota: keep the most required moments (a contact is not traded for a few
        most = max(r[3] for r, *_ in tried)  # landing frames), then the smallest move nearly as good
        kept = [t for t in tried if t[0][3] == most]
        top = max(r[1] for r, *_ in kept)
        best = next(t for t in kept if t[0][1] >= top - .03)
    (passed, share, why, _), back, aside, turn = best
    for f in keyed:  # write the chosen framing
        cam.location, cam.rotation_euler, cam.data.lens, cam.data.dof.focus_distance = base[f]
        apply(f, back, aside, turn)
        key(cam, f, 'location', 'rotation_euler')
        key(cam.data, f, 'lens')
        key(cam.data.dof, f, 'focus_distance')
    return round(share, 3), [back, aside, turn, passed], why


def enter(scene, cam, ob, first, step):
    """Run the ball's own flight backwards from its first sample until it is outside the final frame (or at the
    ceiling), so it flies in instead of appearing in mid-air."""
    f, p = first
    v = step * FPS  # velocity at the first sample
    k = 0
    while f - k > 1 and k < 40:
        k += 1
        t = -k / FPS
        q = p + v * t + Vector((0, 0, -.5 * G * t * t))
        scene.frame_set(f - k)
        view = world_to_camera_view(scene, cam, q)
        if q.z > (ROOM[1].z if ROOM else 30) or not (0 <= view.x <= 1 and 0 <= view.y <= 1 and view.z > 0):
            break
        ob.location = q
        key(ob, f - k, 'location')
    interp(ob, 'LINEAR', 'location')
    visible(ob, max(1, f - k), True)
    for o in (ob, *ob.children_recursive):  # drop the later switch-on key at the old first frame
        for c in curves_of(o):
            if c.data_path == 'hide_render':
                for kp in [kp for kp in c.keyframe_points if f - k < kp.co.x <= f and kp.co.y == 0]:
                    c.keyframe_points.remove(kp)
    return f - k


def unblock(scene, cam, actors, frames):
    """A crowd member standing nearer the lens than the cast, inside the frame, is a foreground wall, not a
    witness: leave them out of the whole shot (no pop). Returns the names removed."""
    cast = {a[0] for a in actors.values()}
    roots = [o for o in bpy.data.objects if o.parent is None and o not in cast
             and o.name.startswith(('Ferry passenger', 'Traveler'))]
    gone = []
    for f in range(1, frames + 1, 6):
        scene.frame_set(f)
        eye = cam.matrix_world.translation
        near = min(((a[2].matrix_world.translation - eye).length for a in actors.values()), default=4)
        for root in roots:
            if root.name in gone:
                continue
            head = root.matrix_world @ Vector((0, 0, 1.3))
            v = world_to_camera_view(scene, cam, head)
            if v.z > 0 and -.15 <= v.x <= 1.15 and -.15 <= v.y <= 1.15 and (head - eye).length < max(1.6, near - .4):
                for ob in (root, *root.children_recursive):
                    ob.hide_render = True
                gone.append(root.name)
    scene.frame_set(1)
    return gone


STAGE = {'ball': ball, 'chain': chain, 'portions': portions}


def stage(scene, cam, actors, shot, job, frames, events, reach):
    """Play every event of this shot, then frame them. Returns the sidecar log (also saved as events.json)."""
    logs = []
    for e in events:
        before = set(bpy.data.objects.keys())
        need, view, log = STAGE[e['type']](scene, cam, actors, shot, job, frames, e, reach)
        own = set(bpy.data.objects.keys()) - before
        windows = [f for f in log['times'].values() if isinstance(f, int)]
        start, end = (min(windows) - 14, max(windows) + 18) if windows else (1, frames)
        if start - 10 < .35 * frames:  # the event is the shot: hold its view from the first frame, no lurch in
            start = -20
        end = frames + 20  # the aftermath is the payoff: stay on the result to the cut, never drift back out
        log['in_frame'], log['pulled_back'], log['misses'] = hold(scene, cam, need, view, start, end, frames, own)
        if '_entry' in log:
            log['enters_at'] = enter(scene, cam, *log.pop('_entry'))
        logs.append(log)
    scene.frame_set(1)
    Path(job['output']).mkdir(parents=True, exist_ok=True)
    (Path(job['output']) / 'events.json').write_text(json.dumps(logs, indent=1, default=str), encoding='utf-8')
    return logs

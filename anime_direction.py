"""Anime-only shot direction: camera move, effects, sound effects, transition and intensity for every shot.
The writer may direct any beat; every shot it leaves open gets a default from its action, place and story position."""

MOVES = ('static', 'push_in', 'pull_out', 'crash_zoom', 'whip_pan', 'orbit', 'handheld', 'dutch', 'crane_up', 'tracking')
FX = ('speed_lines', 'impact_frame', 'shockwave', 'burst', 'shake', 'aura_flare', 'debris', 'petals', 'embers',
      'sparkles', 'rain', 'snow')
SFX = ('whoosh', 'impact', 'boom', 'charge', 'sting', 'riser', 'shimmer', 'heartbeat', 'swell', 'slash', 'thunder',
       'crowd', 'footsteps')
TRANSITIONS = ('cut', 'smash', 'whip', 'flash', 'fade_black', 'fade_white')
KEYS = ('move', 'fx', 'sfx', 'transition', 'intensity')


def add(items, *more, limit=3):
    return list(dict.fromkeys([*items, *more]))[:limit]


def default(i, shot, moved, count, reveal):
    """What a shot gets when the writer left it undirected."""
    act, text = shot['action'], shot.get('text', '').casefold()
    d = dict(move='', fx=[], sfx=[], transition='cut', intensity=2)
    if i == 0:  # the hook: open on impact, not on two people standing still
        d.update(move='crash_zoom', fx=['speed_lines'], sfx=['boom', 'whoosh'], transition='flash', intensity=5)
    elif moved:
        d.update(transition='whip', sfx=['whoosh'])
    if act in ('cast', 'power'):
        d.update(move=d['move'] or 'push_in', fx=add(d['fx'], 'shockwave', 'burst'),
                 sfx=add(d['sfx'], 'charge', 'impact'), intensity=max(d['intensity'], 4))
    elif act in ('recoil', 'shout'):
        d.update(fx=add(d['fx'], 'impact_frame', 'shake'), sfx=add(d['sfx'], 'impact'), intensity=max(d['intensity'], 4))
    elif act == 'run':
        d.update(move=d['move'] or 'tracking', fx=add(d['fx'], 'speed_lines'), sfx=add(d['sfx'], 'whoosh'),
                 intensity=max(d['intensity'], 3))
    elif act == 'celebrate':
        d.update(move=d['move'] or 'pull_out', fx=add(d['fx'], 'sparkles'), sfx=add(d['sfx'], 'swell'))
    if reveal and reveal.casefold() in text:  # the reread lands: slow push, a sting and the aura flaring
        d.update(move='push_in', fx=add(d['fx'], 'aura_flare'), sfx=add(d['sfx'], 'sting'), intensity=5)
    if i == count - 1:
        d.update(move=d['move'] or 'pull_out', sfx=add(d['sfx'], 'swell'))
    d['move'] = d['move'] or ('handheld' if d['intensity'] >= 4 else ('static', 'push_in')[i % 2])
    return d


def plan(shots, aligned, told, reveal=''):
    """One direction per shot. told maps a beat's line to the writer's direction; it wins on the beat's first shot."""
    out, last = [], ''
    aligned = [*aligned, *[(None, False)] * (len(shots) - len(aligned))]
    for i, (shot, (hint, first)) in enumerate(zip(shots, aligned)):
        place = getattr(hint, 'place', '') or last  # the writer's place; set ids change every shot
        d = default(i, shot, first and bool(last) and place != last, len(shots), reveal)
        mine = told.get(getattr(hint, 'line', None) or '', {}) if first else {}
        for key in KEYS:
            if mine.get(key):
                d[key] = mine[key]
        out.append(d)
        last = place
    return out

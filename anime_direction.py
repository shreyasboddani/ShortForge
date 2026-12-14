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


# Who else is on screen: the story's threat (a creature or a runaway force) and its villain (a person).
ON_SCREEN = ('threat', 'villain', 'crowd')
FORMS = ('vortex', 'blob', 'giant', 'beast', 'none')
COLORS = ('silver', 'black', 'red', 'blue', 'green', 'purple', 'gold', 'white')
FORM_WORDS = (  # profile threat text -> how it looks when the writer did not say; first match wins
    ('none', r'exam|doubt|debt|exhaustion|injur|yips|error|deadline|grade|fear|slump|rumou?r|scandal|framing'),
    ('beast', r'dragon|beast|wolf|serpent|hound|dungeon|stampede|mutation|chimera|kaiju|creature'),
    ('giant', r'giant|titan|golem|colossus|fortress|mecha|robot|zombie|ogre|demon|devil|reaper|angel|apostle|army|war\b'),
    ('blob', r'swarm|slime|shadow|plant|mimic|ooze|parasite|hive|ghoul|spirit|ghost|hollow|curse'),
    ('vortex', r'spell|storm|fog|tide|rift|vortex|tornado|flood|fire|heat|drain|mist|plague|miasma|void|echo|'
               r'bomb|satellite|quake|wave|lift|gate'),
)
AURA = {'purple': 'VIOLET', 'black': 'VIOLET', 'silver': 'WHITE', 'red': 'RED', 'blue': 'BLUE', 'green': 'GREEN',
        'gold': 'GOLD', 'white': 'WHITE'}  # villain aura -> the rule's featured glow colour
FORM_NOUNS = {'vortex': ('bubble', 'vortex', 'whirlpool', 'whirlwind', 'tornado', 'cyclone', 'maelstrom', 'storm'),
              'blob': ('swarm', 'slime', 'shadow', 'ooze'), 'giant': ('giant', 'golem', 'titan'),
              'beast': ('beast', 'dragon', 'monster', 'creature')}
PERSON = (r'rival|spy|king|queen|tyrant|assassin|thief|boss|cult|gang|hacker|noble|lord|lady|mastermind|genius|'
          r'inquisitor|principal|teacher|champion|captain|raider|squad|corp|schemer|traitor|betray|ace|slugger|'
          r'sorcer|witch|warlord|emperor|general|bandit|pirate|hunter|killer|team|prince|duke|baron|mayor')
BEATEN = (r'\b(?:stops?|stopped|defeat\w*|vanish\w*|collaps\w*|seal\w*|shatter\w*|burst|pops?|popped|gone|'
          r'falls? (?:apart|silent)|dies|died|frozen|petrif\w*|crumbl\w*|dissolv\w*|goes quiet)\b')


def form_for(*texts):
    """A threat's on-screen form from its profile description, when the writer left it blank: its kind decides
    before its longer signature does."""
    import re
    return next((form for text in texts for form, words in FORM_WORDS if re.search(words, text, re.I)), 'vortex')


def find_villain(lines, words):
    """The person behind the threat, from a line that names both: "A noble's cleaning spell" -> ('the noble',
    'spell'). Returns (None, None) when no line says who is behind it."""
    import re
    pat = '|'.join(re.escape(w) for w in words or () if w)
    for line in lines:
        if not words or re.search(rf'\b(?:{pat})', line, re.I):
            found = re.search(rf"\b(?:a|an|the)\s+((?:\w+\s+)?(?:{PERSON})\w*)'s\s+(?:\w+\s+){{0,2}}?(\w+)(?=\s+(?:is|was|are|were|has|had|keeps|starts|turns|sucks|pulls|drags|spins|grows|eats|hits|takes)\b|\s*[,.;:!?]|$)", line, re.I)
            if found:
                return 'the ' + found[1].lower(), found[2].lower()
    return None, None


def is_person(text):
    import re  # "rival gang" is a person; "a noble's runaway spell" is a thing a person made
    return bool(re.search(rf"\b(?:{PERSON})\w*\b(?!'s)", text, re.I))


def stage(shots, aligned, plan, anime):
    """Put the threat and villain on screen where the writer said (on_screen), or where a line names them.
    Close cameras on those shots open up so the threat is in the picture; after a line beats the threat it is
    shown beaten once, then leaves. Returns True when the threat appears at all."""
    import re
    threat, villain = anime.get('threat_look') or {}, anime.get('villain') or {}
    told = anime.get('direction') or {}

    def named(name, text):
        words = [w for w in re.findall(r"[A-Za-z]{4,}", name or '') if w.casefold() not in ('the', 'with', 'from')]
        return any(re.search(rf'\b{re.escape(w)}\b', text, re.I) for w in words)

    aligned = [*aligned, *[(None, False)] * (len(shots) - len(aligned))]
    beaten, shown, last, seen, place, haunts = False, False, False, False, '', set()
    for shot, (hint, _), d in zip(shots, aligned, plan):
        text = shot.get('text', '')
        want = set((told.get(getattr(hint, 'line', None) or '', {}) or {}).get('on_screen') or ())
        if threat and (named(threat.get('name'), text) or threat.get('words') and
                       re.search(rf"\b(?:{threat['words']})", text, re.I) or seen and threat.get('later') and
                       re.search(rf"\b{threat['later']}\b", text, re.I) or last and re.search(r'\bit\b', text, re.I)):
            want.add('threat')  # "it" right after a threat line still means the threat
        if villain and named(villain.get('name'), text):
            want.add('villain')
        place = getattr(hint, 'place', '') or place
        told_here = set(want)
        if last and place in haunts:  # the fight goes on where the threat is, until a line beats it
            want.add('threat')
        if not threat or beaten:
            want.discard('threat')
        if not villain:
            want.discard('villain')
        b = shot['blocking']
        if 'threat' in want:
            beaten = bool(re.search(BEATEN, text, re.I))
            b['creature'] = 'still' if beaten else 'attack'
            shown = True
        if 'crowd' in want:
            b['crowd'] = max(b.get('crowd') or 0, 4)
        if 'villain' in told_here and villain and re.match(rf"\W*(?:(?:the|a|an)\s+)?{re.escape(
                villain['name'].split()[-1])}\b", text, re.I):  # "The noble stops his spell": the villain acts it
            b.update(cast='both', featured=AURA.get(villain.get('aura'), 'VIOLET'))
            shot['actor'] = 'right'
        if want & {'threat', 'villain'}:
            b['cast'] = 'both' if b['cast'] == 'empty' else b['cast']
            if told_here & {'threat', 'villain'} and shot['camera'] in ('left', 'right', 'shoulder', 'insert'):
                shot['camera'] = 'two' if b['cast'] == 'both' else 'low'
                b['object'] = 'none'
        d['on_screen'] = sorted(want)
        last = 'threat' in want and not beaten
        seen = seen or 'threat' in want
        haunts |= {place} if 'threat' in want else set()
    return shown

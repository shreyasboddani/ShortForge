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


def head(name):
    """A name's own noun: "magic beast from a dungeon" -> "beast". Modifiers like "magic" are every line's world words."""
    import re
    words = re.findall(r"[A-Za-z]{3,}", re.split(r'\b(?:from|of|in|with|at|on|under|that|who|which)\b',
                                                  name or '', maxsplit=1, flags=re.I)[0])
    return words[-1] if words else ''


def name_words(name):
    """A villain's distinctive words: "towering read-block team" is cued by "towering", "read", "block" or "team"."""
    import re
    return [w for w in re.findall(r"[A-Za-z]{4,}", name or '') if w.casefold() not in ('the', 'with', 'from')]


def acts(name, text):
    """The villain is the subject of a clause: "The noble stops his spell", "as the rival opens a gap"."""
    import re
    return any(re.search(rf"^\W*(?:(?:the|a|an)\s+)?{w}\b|\b(?:the|their)\s+{w}(?!'s)\s+\w+(?:s|ed)\b", text, re.I)
               for w in map(re.escape, name_words(name)))


def stage(shots, aligned, plan, anime):
    """Put the threat and villain on screen where the writer said (on_screen), or where a line names them.
    Close cameras on those shots open up so the threat is in the picture; after a line beats the threat it is
    shown beaten once, then leaves. Returns True when the threat appears at all."""
    import re
    threat, villain = anime.get('threat_look') or {}, anime.get('villain') or {}
    told = anime.get('direction') or {}

    def named(name, text):
        return bool(head(name) and re.search(rf'\b{re.escape(head(name))}\b', text, re.I))

    leaves = '|'.join(filter(None, (threat.get('words'), head(threat.get('name')), 'it')))
    leaves = rf"\b(?:{leaves})\b\W+(?:\w+\s+)?(?:flies|flew|soars?|retreats?|flees|fled|escapes?|leaves|left|runs? (?:off|away))\b"

    aligned = [*aligned, *[(None, False)] * (len(shots) - len(aligned))]
    beaten, shown, last, seen, place, haunts = False, False, False, False, '', set()
    for shot, (hint, _), d in zip(shots, aligned, plan):
        text = shot.get('text', '')
        want = set((told.get(getattr(hint, 'line', None) or '', {}) or {}).get('on_screen') or ())
        if threat and (named(threat.get('name'), text) or threat.get('words') and
                       re.search(rf"\b(?:{threat['words']})", text, re.I) or seen and threat.get('later') and
                       re.search(rf"\b{threat['later']}\b", text, re.I) or last and re.search(r'\bit\b', text, re.I)):
            want.add('threat')  # "it" right after a threat line still means the threat
        if villain and any(re.search(rf'\b{re.escape(w)}\b', text, re.I) for w in name_words(villain.get('name'))):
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
            beaten = bool(re.search(BEATEN, text, re.I) or re.search(leaves, text, re.I))  # beaten, or the threat itself leaves
            b['creature'] = 'still' if beaten else 'attack'
            shown = True
        if 'crowd' in want:
            b['crowd'] = max(b.get('crowd') or 0, 4)
        if 'villain' in told_here and villain and acts(villain['name'], text):  # the villain plays the line
            b.update(cast='both', featured=AURA.get(villain.get('aura'), 'VIOLET'))
            shot['actor'] = 'right'
        if want & {'threat', 'villain'}:
            b['cast'] = 'both' if b['cast'] == 'empty' else b['cast']
            if told_here & {'threat', 'villain'} and shot['camera'] in ('left', 'right', 'shoulder', 'insert'):
                shot['camera'] = 'two' if b['cast'] == 'both' else 'low'
                if shot.get('action') not in ('give','set_down','pick_up','draw','press') and b.get('state')!='changed':
                    b['object'] = 'none'
        d['on_screen'] = sorted(want)
        last = 'threat' in want and not beaten
        seen = seen or 'threat' in want
        haunts |= {place} if 'threat' in want else set()
    return shown


TAG_WORDS = (r"numbers?|jersey|position|rank\w*|roles?|scor\w*|points?\b(?!\s+(?:at|to|toward|towards|out|up|down))|"
             r"records?|weight class|bount\w*|talent|formula\w*|inventions?|call sign|specialt\w*|stats?|percent\w*|"
             r"meter|coefficient|worldline|hp|trion|life points|labels?|tags?|levels?")


def tags(shots, rule, villain=None):
    """Anime label worlds: the head tags pop in where the story is about them (the rule line, a line that names a
    score, rank or tag, the twist, a featured stranger's tag) instead of hanging over every head in every shot."""
    import re
    if (rule or {}).get('kind') != 'label':
        return
    texts = {(rule.get(k) or {}).get('text', '') for k in ('left', 'right', 'crowd', 'changed')}
    texts = {t for t in texts if re.search(r'\d', t)}  # "L7" is said as a tag; "MAID" or "VANE" is just a noun
    said = rf"\b(?:{TAG_WORDS}|{'|'.join(re.escape(t) for t in texts) or '$^'})\b"
    twist = False
    for i, shot in enumerate(shots):
        b = shot['blocking']
        if b.get('featured') in AURA.values() and villain:  # a villain's glow word is no tag: show who they are
            b['featured'] = head(villain.get('name')).upper()[:7]
        first_change = b.get('rule') == 'changed' and not twist
        twist = twist or b.get('rule') == 'changed'
        if not (i == 0 or first_change or b.get('marks') or b.get('featured') is not None
                or re.search(said, shot.get('text', ''), re.I)):
            b['rule'] = 'hidden'


# Match visible verbs before generic reaction beats. A cue does not authorize inventing a transfer.
PERFORMANCES = (
    (r'\b(?:holds? out (?:her|his|their|a) hand|asks? for|reach(?:es)? for)\b','reach','offer','two'),
    (r'\b(?:tuck|hug|clutch|hold tight|hold on to)\b','reach','clutch','left'),
    (r'\b(?:grabs?|pulls?|catches|catch|drags?|yanks?)\b','reach',None,'two'),
    (r'\b(?:runs?|running|rush(?:es)?|sprint(?:s|ing)?)\b','run',None,'follow'),
    (r'\b(?:climb|climbs|climbing)\b','climb',None,'low'),
    (r'\b(?:walk|walks|head down|follow the|step outside|step sideways)\b','walk',None,'follow'),
    (r'\b(?:laughs?|laughing|giggles?)\b','nod','laugh','two'),
    (r'\b(?:shakes? (?:his|her|my|their) head|refuse|refuses)\b','shake',None,'right'),
    (r'\b(?:sits? down|take a seat)\b','sit',None,'two'),
    (r'\b(?:kneels?|kneeling)\b','kneel',None,'low'),
    (r'\b(?:remember|realize|notice|recognize|work out)\b','ponder','inspect','left'),
    (r'\b(?:listen|hear|sounds like)\b','look','listen','shoulder'),
    (r'\b(?:slide across|slip back|stumbles?|flinch|falls? back)\b','recoil','step_back','wide'),
    (r'\b(?:stops? (?:his|her|the) spell|goes quiet)\b','look','resolve','two'),
    (r'\b(?:see|spot|look up|watch|stare|see where)\b','look','follow_gaze','shoulder'),
)


def perform(shots, aligned, other='', universe=None):
    import re
    from story import Blocking
    from typing import get_args
    gestures = get_args(get_args(Blocking.model_fields['gesture'].annotation)[0])
    categories = []
    if universe:
        import anime_universe as u
        if u.resolve(universe):
            profile=u.load_profile(universe)
            if profile.render_map.mark_kind=='aura':
                categories=profile.power_system.categories
    previous = []
    for i, shot in enumerate(shots):
        text = shot.get('text','').lower()
        if not text or not shot.get('blocking'):
            continue
        b = shot['blocking']
        hint, first = aligned[i] if i < len(aligned) else (None,False)
        cue = hint if first else None
        action = getattr(cue,'action','')
        camera = getattr(cue,'camera','')
        gesture = getattr(cue,'performance','')
        refused = re.search(r'\b(?:holds? out .*? hand for|instead of giving|won.t hand|refuse to give)\b',text)
        if refused:
            action,camera,gesture = 'reach','two','offer'
        elif action in ('cast','power'):
            gesture = ''
        elif action in ('give','pick_up','set_down','draw','press') and b['object']!='none':
            gesture = ''
        elif not gesture and action in ('','idle','look','point','nod','shake','ponder','reach','wave','celebrate'):
            for pattern,verb,pose,view in PERFORMANCES:
                if re.search(pattern,text) and not re.search(r'\b(?:never|not|cannot|can.t|don.t|doesn.t) '+pattern,text):
                    action,gesture,camera = verb,pose,camera or view
                    break
        if not action or action in ('point','wave','celebrate') and not re.search(r'\b'+action,text):
            action = shot['action']
            if action in ('point','wave','celebrate') and not re.search(r'\b'+action,text):
                action,gesture='look','follow_gaze'
        if action in ('give','pick_up','set_down') and b['object']=='none':
            action='reach'
        if action in ('walk','run','board','climb','kneel') and b.get('seated'):
            b['seated']=None
        if action=='give' or refused:
            b['cast']='both'
            camera='two'
        if b['cast']=='empty':
            continue
        name=other.split(',')[0].strip().casefold()
        if name and re.search(r'(?:^|[,.!?] )'+re.escape(name)+r'\s+(?:laughs|comes|runs|sits|grabs|pulls|holds|walks|kneels|offers|shakes)\b',text):
            shot['actor']='right'
            b.update(cast='both',featured=None)
            if camera=='left':
                camera='right'
            if re.search(r'\blaughs?\b',text):
                action,gesture='nod','laugh'
            elif re.search(r'\b(grabs?|pulls?)\b',text):
                action,gesture,camera='reach',None,'two'
        if b['cast'] in ('left','right'):
            shot['actor']=b['cast']
        for cat in categories:
            if (re.search(r'\b'+re.escape(cat.name.casefold())+r'\b',text)
                    and re.search(r'\b(?:uses|tries|hits|pours|casts|fires|blocks|floats)\b',text)
                    and not re.search(r'\b(?:i|my)\s+(?:use|try|cast|fire|block)?\s*'+re.escape(cat.name.casefold()),text)):
                b.update(cast='both',featured=cat.color.upper())
                shot['actor']='right'
                action,gesture=('power' if action=='power' else 'cast'),None
                camera=camera if camera in ('two','wide','low','right') else 'right'
                if camera in previous[-1:]:
                    camera=next(v for v in ('low','wide','right') if v not in previous[-2:])
                break
        if action!=shot['action'] or cue or gesture:
            b['gesture']=gesture if gesture in gestures else None
        shot['action']=action
        camera=camera or shot['camera']
        if camera=='follow' and action not in ('walk','run','board','climb'):
            camera='wide'
        if camera=='insert' and b['object']=='none':
            camera=shot['actor']
        if camera=='shoulder' and b['cast']!='both':
            camera=shot['actor']
        if previous[-2:]==[camera,camera] and action!='give':
            camera=next(v for v in (shot['actor'],'low','wide') if v!=camera)
        shot['camera']=camera
        previous.append(camera)

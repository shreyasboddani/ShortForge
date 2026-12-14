"""Anime-only world events: what a line makes visibly happen, as a track separate from the body verb.

A body verb says what the actor does ("rise"); an event says what the world does ("the ball lands on the far side").
Both play at once. Plans are strict data (allowlisted types, finite numbers, quoted cue words), derived without any
model call, stored in each shot's direction and replayed by blender/events.py. This module is stdlib only, so Blender
and the audio mixer resolve cue timing with the same code.
"""
import math
import re

VERSION = 1
TYPES = ('ball', 'chain', 'portions')
SIDES = ('near', 'far', 'net', 'out')
MAX_COUNT = 8
NUMBERS = {'a': 1, 'an': 1, 'one': 1, 'single': 1, 'two': 2, 'both': 2, 'pair': 2, 'three': 3, 'four': 4, 'five': 5,
           'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'twelve': 12, 'dozen': 12}
ORDINALS = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'last': -1, 'final': -1}
NEGATED = r"\b(?:no|not|never|nobody|nothing|without|almost|nearly|fails? to|can't|cannot|won't|didn't|doesn't|don't|isn't|stays? (?:shut|closed))\b"
UNREAL = (r"\b(?:if|would|could|can|might|should|will|going to|plans? to|wants? to|imagine|remember|recall|used to|"
          r"yesterday|last (?:year|week|time)|every|each|always|usually|whenever|"  # habitual, modal or future
          r"admits?|admitting|explains?|explaining|asks?|asking|tells?|telling|says?|saying|thinks?|thinking|"
          r"wonders?|wondering|knows?|realizes?|realizing|promises?|promising|trust)\b")  # reported, not shown
BALL = r"\b(?:ball|serve|spike|shuttlecock|shuttle)\b"
CONTACT = r"\b(?:receive[sd]?|receiving|dig(?:s|ging)?|bump(?:s|ed)?|pass(?:es|ed)?|serve[sd]?|spike[sd]?|smash(?:es|ed)?|hit(?:s)?|set(?:s)?|tips?|returns?|blocks?)\b"
INCOMING = (r"\b(?:serve|spike|ball|shot|attack)\s+(?:arrives?|comes?|flies|drops|rockets?|screams?)\b|"
            r"\b(?:drops?|dives?|reach(?:es)?|lunges?|goes|go)\s+(?:for|under|after)\b|\bjoined arms\b")  # it comes to us
SCORE_SET = (r"\b(?:a|the|that|this|each|every|one|first|second|third|fourth|fifth|next|last|practice|whole|deciding|"
             r"opening|final)\s+sets?\b")  # the scoring unit ('we lose that practice set'), not the touch
RECEIVE = r"receive[sd]?|receiving|dig(?:s|ging)?|bump(?:s|ed)?|pass(?:es|ed)?|blocks?"
PLACED = (r"\b(?:sets?|puts?|places?|leaves?|lays?|tucks?|stores?|hangs?|tosses?|stacks?)\s+(?:\w+\s+){0,2}balls?\s+"
          r"(?:on|onto|in|into|down|back|beside|by|under|away|aside)\b")  # a ball put on a shelf is a prop, not a rally
LAND = r"\b(?:lands?(?!\s+(?:a|an|his|her|my|our|their)\b)|landed|landing|drops? in|bounces?|hits? the (?:floor|court|ground)|touches down)\b"
DOOR_OPEN = r"\b(?:open(?:s|ed)?|swing(?:s)? open|swung open|burst(?:s)? open|part(?:s|ed)?)\b"
MOVER = r"\b(?:screen|curtain|panel|partition|shutter)\b"
PUSH = r"\b(?:push(?:es|ed)?|brush(?:es|ed)?|blow(?:s|n)?|shove(?:s|d)?|knock(?:s|ed)?|tip(?:s|ped)?|sway(?:s|ed)?|tilt(?:s|ed)?|swing(?:s)?)\b"
RING = r"\bbells?\b"
PORTION = r"\b(portions?|plates?|servings?|dishes|parcels?|dumplings?|rolls?|wraps?|bundles?)\b"
FINISH = r"\b(?:press(?:es|ed)?|fold(?:s|ed)?|finish(?:es|ed|ing)?|wrap(?:s|ped)?|seal(?:s|ed)?|tuck(?:s|ed)?|pinch(?:es|ed)?|close[sd]?)\b"


def clauses(text):
    """Split narration into clauses with flags. Quoted speech is not action; a negated or unreal clause stages
    nothing ("No dragon yet", "if the ball lands")."""
    spoken = re.sub(r'"[^"]*"|“[^”]*”', ' ', text or '')
    parts = re.split(r"[,;:.!?]\s*|\s+(?:and|but|as|while|then|so|until|when)\s+", spoken, flags=re.I)
    return [(p.strip(), bool(re.search(NEGATED, p, re.I)), bool(re.search(UNREAL, p, re.I)))
            for p in parts if p and p.strip()]


def count_before(noun_pattern, text):
    """'three portions' -> 3; 'the doors' -> None. Digits and number words both count."""
    m = re.search(rf"\b(\d+|{'|'.join(NUMBERS)})\s+(?:\w+\s+)?{noun_pattern}", text, re.I)
    if not m:
        return None
    word = m.group(1).casefold()
    return int(word) if word.isdigit() else NUMBERS[word]


def cue(pattern, clause, text, before=0):
    """The spoken word a timing anchor waits for: its stem and which occurrence of it in the whole line."""
    m = re.search(pattern, clause, re.I)
    if not m:
        return None
    word = re.findall(r"[a-z']+", m.group(0).casefold())[0]
    at = text.casefold().find(clause.casefold())
    n = len(re.findall(rf"\b{re.escape(word)}\b", text[:max(0, at)].casefold())) + 1
    return {'word': word, 'n': n, 'lead': before}


def side_of(clause):
    if re.search(r"\b(?:near|into|toward|towards|at|by|under) the net\b|\bnet cord\b", clause, re.I):
        return 'net'
    if re.search(r"\b(?:other|far|their|opposite|enemy) (?:side|court)\b|\b(?:across|over) the net\b", clause, re.I):
        return 'far'
    if re.search(r"\b(?:our|my|this) (?:side|court)\b", clause, re.I):
        return 'near'
    if re.search(r"\bout (?:of bounds|wide|long)\b|\boutside the line\b|\btowards? the (?:doors?|walls?|stands|bleachers|"
                 r"crowd|bench(?:es)?)\b|\binto the (?:stands|crowd|bleachers|seats)\b|\b(?:sails?|flies|shoots?|goes) (?:away|off|wide|long)\b", clause, re.I):
        return 'out'
    return None


def who(clause, shot):
    """The clause's subject: 'I' is the hero (left); 'Hana reaches for my pass' is the shot's actor, not me."""
    if re.search(r"\b(?:I|I'm|I've|I'd)\b", clause) or re.match(r"\s*(?:my|me)\b", clause, re.I):
        return 'left'
    return shot.get('actor') if shot.get('actor') in ('left', 'right') else 'left'


def touches(clause):
    return re.search(CONTACT, re.sub(SCORE_SET, ' ', clause, flags=re.I), re.I)


def ball_event(shot, live, in_play=False):
    """in_play: a ball already crossed this place, so a bare contact verb ("reaches for my pass") is that ball."""
    text, hits, lands, target = shot.get('text', ''), [], None, None
    live = [c for c in live if not re.search(PLACED, c[0], re.I)]
    if not (any(re.search(BALL, c, re.I) for c, *_ in live) or re.search(r"\b(?:receive|serve|spike)\b", text, re.I)
            or in_play and any(touches(c) for c, *_ in live)):
        return None
    for clause, *_ in live:
        target = side_of(clause) or target
        if re.search(LAND, clause, re.I):
            lands = cue(LAND, clause, text)
        elif touches(clause):
            hits.append((who(clause, shot), cue(CONTACT, clause, text)))
    if not hits and not lands:
        return None
    actor, contact = hits[0] if hits else (None, None)
    receive = bool(contact and (re.fullmatch(RECEIVE, contact['word']) or any(re.search(INCOMING, c, re.I) for c, *_ in live)))
    # a receive answers a ball from the far side; a serve or spike starts at the hitter; an untouched landing on
    # the far side is our attack crossing the net, one on our side came from them
    # an untouched ball knocked out off 'their libero' was ours
    origin = 'far' if receive or (not contact and (target == 'near' or target == 'out' and not re.search(r"\btheir\b", text, re.I))) else 'near'
    target = target or ('near' if receive else 'far')
    ordinal = next((v for k, v in ORDINALS.items() if re.search(rf"\b{k}\s+(?:\w+\s+)?ball\b", text, re.I)), None)
    return {'type': 'ball', 'object': 'ball', 'actor': actor, 'contact': contact, 'land': lands, 'receive': receive,
            'origin': origin, 'target': target, 'ordinal': ordinal,
            'result': 'point' if re.search(r"\b(?:winning|point|scores?|match point|ace)\b", text, re.I) else None,
            'frame': [k for k, on in (('contact', contact), ('net', True), ('landing', True), ('witness', True)) if on]}


def chain_event(shot, live, negated):
    text = shot.get('text', '')
    door = next((c for c, *_ in live if re.search(r"\bdoor(?:s|way|ways)?\b", c, re.I) and re.search(DOOR_OPEN, c, re.I)), None)
    shut = any(re.search(r"\bdoor(?:s|way|ways)?\b", c, re.I) for c in negated)
    push = next((c for c, *_ in live if re.search(MOVER, c, re.I) and re.search(PUSH, c, re.I)), None)
    if not (door or push):
        return None
    doors = (count_before(r"doors?\b", text) or (2 if re.search(r"\bdoors\b", door or '', re.I) else 1)) if door else 0
    bell = bool(push and re.search(RING, push, re.I) or any(re.search(r"\bbells?\b.*\brings?\b|\brings?\b.*\bbells?\b", c, re.I)
                                                            for c, *_ in live))
    contact = bool(push) and (doors > 0 or not shut)
    return {'type': 'chain', 'object': 'screen', 'actor': None, 'doors': min(doors, 2),
            'open': cue(DOOR_OPEN, door, text) if door else None, 'push': cue(PUSH, push, text) if push else None,
            'target': 'bell' if bell else None, 'contact': contact and bell,
            'weak': bool(re.search(r"\b(?:barely|hardly|only just|faintly|gently|softly)\b", text, re.I)),
            'frame': ['doors', 'screen'] + (['bell'] if bell else [])}


def portions_event(shot, live):
    text = shot.get('text', '')
    count = count_before(PORTION, text)
    finish = next((c for c, *_ in live if re.search(FINISH, c, re.I)), None)
    if not count or not finish:
        return None
    return {'type': 'portions', 'object': re.search(PORTION, text, re.I).group(1).casefold(), 'actor': who(finish, shot),
            'count': count, 'finish': cue(FINISH, finish, text), 'last_open': True,
            'frame': ['worktop', 'hand', 'portions']}


def plan(shots, places=None):
    """Return (events per shot, issues). Each event carries a stable id, its before and after world state and what
    the camera must hold. State carries across cuts in one place (the story's place name when given, else the shot's
    set) and resets when the place changes."""
    out, issues, state, place = [], [], {}, None
    for i, shot in enumerate(shots):
        here = (places[i] if places and i < len(places) else None) or (shot.get('blocking') or {}).get('location')
        if here != place:
            state, place = {}, here
        parts = clauses(shot.get('text', ''))
        live = [p for p in parts if not p[1] and not p[2]]
        negated = [c for c, neg, _ in parts if neg]
        events = []
        for make in (lambda: ball_event(shot, live, 'ball' in state), lambda: chain_event(shot, live, negated),
                     lambda: portions_event(shot, live)):
            event = make()
            if not event:
                continue
            event['id'] = f"s{i + 1}-{event['type']}"
            event['before'] = dict(state.get(event['type']) or {})
            if event['type'] == 'ball':
                event['after'] = {'at': event['target'], 'airborne': False if event['land'] else True}
            elif event['type'] == 'chain':
                event['after'] = {'doors_open': event['doors'], 'rung': event['contact']}
            else:
                if event['count'] > MAX_COUNT:
                    issues.append(f"shot {i + 1}: '{shot.get('text', '')[:60]}' asks for {event['count']} "
                                  f"{event['object']}; at most {MAX_COUNT} can be staged countably")
                    continue
                event['after'] = {'count': event['count'], 'finished': event['count']}
            state[event['type']] = event['after']
            events.append(event)
        out.append(validate(events))
    return out, issues


def validate(events):
    """Strict internal contract: a malformed plan never reaches Blender."""
    seen = set()
    for e in events:
        if e.get('type') not in TYPES or e.get('id') in seen or len(events) > 3:
            raise ValueError(f"bad event plan: {e.get('type')!r} {e.get('id')!r}")
        seen.add(e['id'])
        for key in ('contact', 'land', 'open', 'push', 'finish'):
            c = e.get(key)
            if isinstance(c, dict) and not (re.fullmatch(r"[a-z']{1,20}", c['word']) and 1 <= c['n'] <= 9):
                raise ValueError(f"bad cue in {e['id']}: {c}")
        if e['type'] == 'ball' and (e['origin'] not in SIDES or e['target'] not in SIDES):
            raise ValueError(f"bad side in {e['id']}")
        if e['type'] == 'portions' and not 1 <= e['count'] <= MAX_COUNT:
            raise ValueError(f"bad count in {e['id']}")
        if e['type'] == 'chain' and not 0 <= e['doors'] <= 2:
            raise ValueError(f"bad door count in {e['id']}")
    return events


def frame_of(c, words, frames, default):
    """The frame a cue word is spoken on (1-based, 30 fps), or the default fraction when the word was not aligned."""
    if c:
        hits = [w for w in words or () if re.sub(r"[^a-z']", '', str(w[0]).casefold()).startswith(c['word'][:5])]
        if len(hits) >= c['n']:
            at = 1 + round(float(hits[c['n'] - 1][1]) * 30) + c.get('lead', 0)
            if math.isfinite(at):
                return max(1, min(frames, at))
    return max(1, min(frames, round(default * frames)))


def ballistic(p0, p1, duration, gravity=9.8):
    """Initial velocity that carries p0 to p1 in duration seconds under gravity (z up): v0 = (dp - g T^2 / 2) / T."""
    return tuple((b - a - (-.5 * gravity * duration ** 2 if k == 2 else 0)) / duration
                 for k, (a, b) in enumerate(zip(p0, p1)))


def times(event, words, frames):
    """Frames of an event's beats from the spoken cue words, shared by Blender and the sound mix so a ring or a
    thump lands on the frame the picture shows it. 'shift' (frames) moves the whole event for timing tests."""
    shift = int(event.get('shift', 0))
    at = lambda c, d: max(1, min(frames, frame_of(c, words, frames, d) + shift))
    if event['type'] == 'ball':
        # every beat keeps its wind-up on screen: a cue spoken in the first words still waits for the reach or flight
        contact = max(min(frames, 18), at(event['contact'], .45)) if event.get('contact') else None
        land = at(event['land'], .62) if event.get('land') else None
        if contact and land and land < contact + 14:
            land = min(frames, contact + 14)
        return {'contact': contact, 'land': land}
    if event['type'] == 'chain':
        opened = at(event['open'], .25) if event.get('open') else None
        push = max((opened or 1) + 8, at(event['push'], .5)) if event.get('push') else None
        hit = push + 9 if push and event.get('contact') else None
        return {'open': opened, 'push': push, 'hit': hit if hit and hit <= frames else None}
    finish = max(min(frames, 22), at(event['finish'], .4))
    return {'reach': max(1, finish - 12), 'finish': finish, 'clear': min(frames, finish + 16)}

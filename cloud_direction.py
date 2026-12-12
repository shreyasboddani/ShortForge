"""Classic cloud story direction. Interpret physical evidence before generic board defaults."""
from hashlib import blake2s
import re

import writer as W


def stable(text):
    return int.from_bytes(blake2s(text.encode(), digest_size=2).digest(), 'big')


SMALL = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()
VALUES = {word: str(i) for i, word in enumerate(SMALL)}
for i, tens in enumerate(TENS, 2):
    VALUES[tens] = str(10 * i)
    for j in range(1, 10):
        VALUES[tens + ' ' + SMALL[j]] = str(10 * i + j)
NUMBER = r'(?:\d{1,7}|' + '|'.join(sorted(VALUES, key=len, reverse=True)).replace(' ', '[- ]') + r')\b'
COLOR = r'(?:(?:a |an )?(?:red|blue|green|gold|yellow|orange|pink|cyan|white|violet|black) )?'
CHANGE = r'(?:turns? (?:in)?to|changes? to|becomes?|jumps? to|drops? to|flips? to|ticks? (?:up |down )?to|goes? (?:up |down )?to|rises? to|falls? to|hits?|reads?|says?|shows?|stays? at|is(?: still)?|was)'
TRANSITION = re.compile(rf"\b(?P<old>{NUMBER}) (?:turns? (?:in)?to|changes? to|becomes?|jumps? to|drops? to) {COLOR}(?P<new>{NUMBER})")
LABEL = re.compile(r'^[A-Z0-9?!+%:.-]{1,7}$')


def numeral(text):
    return VALUES.get(text.replace('-', ' '), text)


def mark_events(text, other, current):
    """Only bind numbers to an owner and a mark, never to tickets, dates or the nearest noun."""
    person = rf"(?:{re.escape(other.lower())}|mom|dad|grandma|grandpa)"
    owner = rf"(?:my|mine|his|her|hers|{person}'s)"
    labeled = re.compile(rf"\b(?P<who>{owner}) (?:own )?(?:(?:number|mark|count|score|label|counter) )?(?:now )?"
                         rf"{CHANGE} {COLOR}(?P<new>{NUMBER})(?! (?:years?|days?|minutes?|tickets?|dollars?|kids?)\b)")
    for match in labeled.finditer(text):
        if not re.search(r'\b(number|mark|count|score|label|counter|mine|hers|his)\b', match[0]):
            continue
        side = 'left' if match['who'] in ('my', 'mine') else 'right'
        yield side, numeral(match['new']), match.start('new')
    for match in TRANSITION.finditer(text):
        before = text[:match.start()].rstrip(' ,')
        who = re.search(rf"\b({owner})(?: head)? (?:{COLOR})$", before + ' ')
        old = numeral(match['old'])
        candidates = [side for side, value in current.items() if value == old]
        if who:
            side = 'left' if who[1] in ('my', 'mine') else 'right'
        elif len(candidates) == 1 and not re.search(r"(?:\w+'s|the|a) *$", before):
            side = candidates[0]
        else:
            continue
        yield side, numeral(match['new']), match.start('new')


def sync_marks(shots, aligned, production):
    rule = production.rule
    if not rule or rule.kind != 'label':
        return
    current = {side: getattr(rule, side).text for side in ('left', 'right')}
    events = []
    previous_extra = False
    for shot, (hint, first) in zip(shots, aligned):
        line = W.plain(shot['text']).lower()
        b = shot['blocking']
        # A bystander's "his number" does not belong to the named co-star.
        bystander = b.get('featured') is not None or (previous_extra and not re.search(
            rf"\b(?:{re.escape(production.other.lower())}|mom|dad|grandma|grandpa)\b", line))
        previous_extra = b.get('featured') is not None
        changes = [(side, value, len(line[:offset].split()) + 1)
                   for side, value, offset in mark_events(line, production.other, current)
                   if current[side].isdigit() and not (side == 'right' and bystander)]
        if hint and first:
            for side in current:
                label = getattr(hint, side + '_mark').strip().upper()
                if LABEL.fullmatch(label) and not any(s == side for s, _, _ in changes):
                    word = hint.mark_word.strip().lower()
                    pos = line.rfind(word) if word else -1
                    changes.append((side, label, len(line[:pos].split()) + 1 if pos >= 0 else 0))
        if rule.changed and rule.changed_side and rule.changed.text and not rule.changed.text.isdigit():
            visible = re.search(rf"\b(?:reads?|says?|turns? (?:in)?to|changes? to|becomes?)\s+['\"“]?({re.escape(rule.changed.text.lower())})\b", line)
            if visible and not any(side == rule.changed_side for side, _, _ in changes):
                changes.append((rule.changed_side, rule.changed.text, len(line[:visible.start(1)].split()) + 1))
        changes.sort(key=lambda entry: entry[2])
        events.append(changes)
        for side, value, _ in changes:
            current[side] = value

    # An explicit timeline supersedes the legacy last-third guess only for that character.
    tracked = {side for changes in events for side, value, _ in changes if value != getattr(rule, side).text}
    if not tracked:
        return
    current = {side: getattr(rule, side).text for side in sorted(tracked)}
    for shot, changes in zip(shots, events):
        b = shot['blocking']
        cues = [dict(side=side, text=value, word=0) for side, value in current.items()]
        for side, value, word in changes:
            if side in current and current[side] != value:
                cues.append(dict(side=side, text=value, word=word))
                current[side] = value
                if b.get('featured') is None:
                    if b['cast'] != side:
                        b['cast'] = 'both'
                        shot['camera'] = 'two'
                    elif b['cast'] == side:
                        shot['camera'] = side
                    if shot['actor'] == side:
                        b['gesture'] = 'glance_up'
                        if shot['action'] == 'point' and re.search(r"\b(?:he|she|he's|she's) pointing", shot['text'], re.I):
                            shot['action'] = 'look'
        b['marks'] = cues


def lighting(place):
    desc = place.lighting.lower()
    if re.search(r'\b(night|moonlit|moonlight|midnight|nighttime|after dark|starlight|neon)\b', desc):
        return 'night'
    if re.search(r'\b(dawn|dusk|sunset|sunrise|golden hour|twilight|evening|late afternoon)\b', desc):
        return 'dawn'
    return 'night' if place.mood == 'neon' else 'day'


# Words that stage a body, not simply an object named "drawing", "steps" or "point".
INTENT = (
    ('shake', r"\b(?:shake[sd]? (?:my|her|his) head|refuse[sd]?|no way|can't be)\b"),
    ('recoil', r"\b(?:trips?|stumbles?|gasp\w*|freeze[sd]?|froze|stomach drops|jump back|flinch\w*|almost trip)\b"),
    ('kneel', r'\b(?:kneel\w*|knelt|crouch\w*|bends? down)\b'),
    ('nod', r'\b(?:nods?|nodded|agree[sd]?|promise[sd]?)\b'),
    ('wave', r'\b(?:waves?|waving) (?:at|to|back|goodbye|hello)\b'),
    ('shout', r'\b(?:shout\w*|yell\w*|scream\w*)\b'),
    ('point', r'\b(?:points?|pointing|pointed) (?:at|to|toward|out|up|down)\b'),
    ('celebrate', r'\b(?:cheer\w*|celebrat\w*|clap\w*|jump for joy)\b'),
    ('reach', r'\b(?:touch\w*|reach\w*|grab\w*|pull[sd]?|rub[bs]?|knock\w*|tap[sp]?)\b'),
    ('ponder', r"\b(?:wonder\w*|think\w*|confus\w*|why|ask[sed]*|remember\w*|realiz\w*|embarrass\w*)\b"),
    ('look', r'\b(?:see|notice|watch|look|spot|read|stare|check|find)\w*\b'),
)
TRAVEL = re.compile(r'\b(?:walk\w*|runs?|ran|rush\w*|chase\w*|cross(?:es|ed)? (?:the|a|our)|enter(?:s|ed)? (?!a (?:skating|singing|dance|talent)|alone|the (?:solo|show|contest|race|competition))|follow\w*|sprint\w*|head(?:s|ed)? (?:to|for)|go(?:es)? to|step[s]? (?:in|out|onto|into)|leads? (?:us|me)|cut through|arrive\w*)\b')
GIVING = re.compile(r"\b(?:hands?|passes|pass|gives?|offers?|slides?) (?:me|my|him|her|us|them|the|a|it|his)\b")
EXTRA = re.compile(r'\b(?:a|an|the|another|one) (?:little |young |old )?(player|kid|boy|girl|student|seller|artist|customer|cashier|buyer|maker|clerk|worker|driver|teacher|stranger|baker|woman|man|child|coach|guard|friend|vendor)\b')


def direct(shots, aligned, story, production, design, history):
    phases = {p.name.strip().casefold()[:26]: lighting(p) for p in story.places if hasattr(p, 'lighting')}
    names = {s.slot: s.name.split('#')[0].strip().casefold() for s in production.sets}
    props = {p.name.casefold(): p.slot for p in design.props} if design else {}
    other = re.escape(production.other.lower())
    recent = [ep.shots[0].camera for ep in list(history)[-2:] if getattr(ep, 'shots', None)]
    seed = stable(story.title)
    for i, (s, (hint, first)) in enumerate(zip(shots, aligned)):
        b = s['blocking']
        text = W.plain(s['text']).lower()
        place = names[b['location']]
        if hint and hint.light in ('memory', 'night', 'dawn', 'day'):
            b['light'] = hint.light
        elif b['light'] != 'memory':
            b['light'] = phases.get(place, b['light'])
        if b['light'] == 'memory':
            b['transition'] = 'memory'
        elif b.get('transition') == 'memory':
            b['transition'] = 'cut'
        extra = EXTRA.search(text)
        if extra and not re.search(rf"\b(?:{other}|mom|dad|grandma|grandpa)\b", text):
            if b.get('featured') is None and not W.NARRATOR.search(text) and not W.WE.search(text):
                b['cast'] = s['actor'] = 'left'
                b['featured'] = production.rule.crowd.text if production.rule.kind == 'label' else ''
            if b.get('featured') is not None:
                b['extra_id'] = stable(place + '/' + extra[1])
        if i and not extra and shots[i - 1]['blocking'].get('extra_id') is not None and re.search(
                r'\b(?:his|her) (?:number|mark|score|label)\b', text) and not re.search(rf'\b{other}\b', text):
            prev = shots[i - 1]['blocking']
            b['cast'] = 'both' if W.NARRATOR.search(text) else 'left'
            s['actor'] = 'right' if b['cast'] == 'both' else 'left'
            b['extra_id'], b['featured'] = prev['extra_id'], prev['featured']
            if production.rule.kind == 'label':
                result = re.search(rf"\b(?:his|her) (?:number|mark|score|label) {CHANGE} ({NUMBER})", text)
                if result:
                    b['featured'] = numeral(result[1])
        if b.get('featured') is None and b['cast'] == 'both':
            if hint and hint.actor in ('left', 'right'):
                s['actor'] = hint.actor
            elif re.search(r'\b(?:hands?|gives?|passes|slides?) me\b', text) or re.match(rf'^(?:she|he|{other})\b', text):
                s['actor'] = 'right'
            elif re.match(r"^i\b", text):
                s['actor'] = 'left'
        if b['object'] == 'none' and i and shots[i-1]['blocking']['object'] in props.values():
            previous = shots[i-1]
            owner = previous['actor']
            if previous['action'] == 'give':
                owner = 'left' if owner == 'right' else 'right'
            if owner == s['actor'] and previous['action'] != 'set_down' and re.search(
                    r'\b(?:hold|turn|rub|carry|grip|open|take|lift|read|unfold|hide|show|keep|grab|clutch)\w* (?:it|its)\b', text):
                b['object'] = previous['blocking']['object']
                b['state'] = previous['blocking']['state']
        if s['action'] in ('look', 'point', 'reach', 'draw') and re.search(r'\b(?:draws?|sketches|sketch|paints?|writes?) (?:a|the|my|his|her|an)\b', text):
            if b['object'] == 'none':
                b['object'] = next((slot for name, slot in props.items() if re.search(r'\b(?:sketchbook|notebook|paper|canvas)\b', name)), 'none')
            if b['object'] != 'none':
                s['action'] = 'draw'
            else:
                s['action'] = 'reach'
                b['gesture'] = 'sketch'
        if b['object'] != 'none' and GIVING.search(text) and b['cast'] == 'both' and s['action'] not in ('sit', 'rise', 'draw'):
            s['action'] = 'give'
        if re.search(r"\b(?:page|book|photo|box|bag|letter|picture|ticket|card|toy|ball|cup) sits?\b", text) and not re.search(r'\b(?:bench|chair|seat|stool)\b', text):
            b['seated'] = None
            if s['action'] == 'sit':
                s['action'] = 'look'
        if b.get('gesture') != 'sketch' and (hint or i == 0 or s['action'] in ('run', 'walk')) and s['action'] in ('point', 'reach', 'look', 'idle', 'walk', 'run') and not (
                s['action'] in ('walk', 'run') and TRAVEL.search(text)):
            intent = next((move for move, pattern in INTENT if re.search(pattern, text)), '')
            if not intent and TRAVEL.search(text) and i:
                intent = 'run' if re.search(r'\b(?:run|runs|sprint|rush)\b', text) else 'walk'
            if not intent:
                intent = {'surprised': 'recoil', 'scared': 'recoil', 'worried': 'ponder',
                          'angry': 'shake', 'happy': 'nod', 'sad': 'ponder'}.get(s['expression'], 'look')
            s['action'] = intent
        if not b.get('gesture') and s['action'] in ('look', 'idle', 'ponder', 'reach', 'nod', 'shake'):
            if b['object'] != 'none':
                b['gesture'] = ('clutch' if re.search(r'\b(hide|hug|chest|tight|clutch|close to|under my arm)', text)
                                else 'present' if re.search(r'\b(show|offer|hold up|lift|present|raise)', text)
                                else 'inspect')
            elif i and re.search(r'\b(?:laughs?|giggle\w*|cracks? up)\b', text) and s['expression'] not in ('sad', 'worried'):
                b['gesture'] = 'laugh'
            elif re.search(r'\b(?:why|asks?|how|what|confus\w*|no idea|don.t know)\b|\?', text):
                b['gesture'] = 'shrug'
            elif re.search(r'\b(?:says?|tells?|explain\w*|answer\w*|mean[s]?|calls?|talk\w*)\b|["“]', text):
                b['gesture'] = 'explain'
            elif re.search(r'\b(?:overhead|above|label|number|score|counter|mine is|look up)\b', text):
                b['gesture'] = 'glance_up'
        if i == 0:
            if s['action'] in W.MOVING:
                s['action'] = 'look'
            if production.rule.kind == 'trail' and production.rule.left.text == 'NONE' and b['cast'] == 'left':
                b['cast'] = 'both'
                b['featured'] = ''
                b['extra_id'] = stable(place + '/passerby')
            options = ['overhead', 'low'] if production.rule.kind == 'trail' else [s['actor'], 'low', 'overhead']
            if b['cast'] == 'both':
                options.insert(0, 'two')
            if b['object'] != 'none':
                options.insert(0, 'insert')
            fresh = [c for c in options if c not in recent] or options
            s['camera'] = fresh[seed % len(fresh)]
        elif s['action'] == 'give':
            s['camera'] = 'two'
        elif s['action'] in W.MOVING:
            s['camera'] = 'wide' if b['cast'] == 'both' else 'follow'
        elif s['action'] in ('sit', 'rise', 'kneel'):
            s['camera'] = 'two' if b['cast'] == 'both' else 'wide'
        elif b['object'] != 'none' and (s['action'] in ('draw', 'press') or re.search(
                r'\b(?:shows?|unfold\w*|read\w*|stamp\w*|written|printed|closer|turn it over)\b', text)):
            other_prop = any(re.search(rf'\b{re.escape(name.split()[-1])}\b', text) for name, slot in props.items()
                             if name and slot != b['object'])
            s['camera'] = s['actor'] if other_prop else 'insert'
        elif b['cast'] == 'both':
            s['camera'] = 'two' if b.get('featured') is not None else (
                'shoulder' if re.search(r'\b(?:asks?|tells?|says?|whispers?|answers?)\b|["“]', text) else
                ('two', s['actor'], 'wide')[(seed + i) % 3])
        elif s['action'] in ('shake', 'nod', 'recoil', 'ponder', 'shout'):
            s['camera'] = s['actor']
        elif place != names[shots[i-1]['blocking']['location']]:
            s['camera'] = 'wide'
        elif s['camera'] in ('overhead', 'wide', 'low') and not (hint and first and hint.action == s['action']):
            s['camera'] = ('low', 'wide', s['actor'], 'overhead')[stable(text) % 4]
        W.repair_shot(s)

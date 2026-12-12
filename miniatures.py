"""Small, story-specific models shared by offline and local-AI Classic staging.

Coordinates are in object space, Z up. Paper, tickets and badges lie flat on XY.
Return None for an unknown subject so the sculptor can work from the description.
"""
import math
import re

PIGMENT = dict(red='red', green='green', blue='blue', white='white', cream='cream', brown='wood',
               wooden='wood', maple='wood', silver='silver', metal='silver', grey='slate', gray='slate',
               yellow='yellow', brass='brass', bronze='brass', gold='gold', golden='gold', black='ink',
               dark='ink', purple='purple', orange='orange', pink='pink', navy='navy', teal='teal', tan='cream')
COUNTS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9}


def colors(text):
    return list(dict.fromkeys(PIGMENT[w] for w in re.findall('[a-z]+', text.lower()) if w in PIGMENT))


def piece(shape, position, size, color, rotation=None, **extra):
    return dict(shape=shape, position=list(position), size=list(size), color=color,
                rotation=[(a + 180) % 360 - 180 for a in rotation] if rotation else None, **extra)


def box(x, y, z, w, d, h, color, angle=0):
    return piece('box', (x, y, z), (w, d, h), color, (0, 0, angle) if angle else None)


def ball(x, y, z, w, d, h, color):
    return piece('sphere', (x, y, z), (w, d, h), color)


def disc(x, y, z, diameter, h, color):
    return piece('cylinder', (x, y, z), (diameter, diameter, h), color)


def transit_map():
    """Pedestrian route marker with two colored branches and six raised stops."""
    parts = [box(0, 0, .06, .72, .39, .12, 'slate'),
             box(0, 0, .45, .18, .15, .78, 'silver'),
             box(0, 0, 1.15, 1.18, .15, .97, 'navy'),
             box(0, -.09, 1.15, 1.08, .04, .87, 'cream'),
             box(0, -.1, 1.7, 1.33, .45, .12, 'teal')]
    for sign, tone in ((1, 'blue'), (-1, 'orange')):
        parts.extend([box(0, -.125, 1.15+sign*.21, .85, .033, .051, tone),
                      box(sign*.36, -.125, 1.15+sign*.08, .05, .033, .28, tone)])
        parts.extend(ball(x, -.159, 1.15+sign*.21, .102, .05, .102, 'navy') for x in (-.36,0,.36))
    return parts


def symbol(kind, x, y, z, width, color):
    return piece('box', (x, y, z), (width, .025, width), color, (-90, 0, 0), decal=kind)


def face_sheet(name, desc, hue, accent):
    """Place the actual evidence on the front of the clue. A stack and a single item read differently."""
    if 'robot' in desc and 'two' in desc and ('guide' in name or 'card' in name):
        parts = [box(0,0,.02,1,.65,.04,'cream'), box(0,-.179,.062,.156,.185,.032,'brass'),
                 box(0,-.179,.088,.032,.126,.025,'ink')]
        for x,tone in ((-.26,'blue'),(.26,'red')):
            parts.extend([box(x,.095,.066,.28,.219,.035,tone), box(x,.23,.066,.035,.1,.031,'slate'),
                          disc(x,.265,.076,.061,.035,tone), symbol('smiley',x,.095,.092,.202,'white'),
                          box(x,-.22,.067,.226,.054,.033,'navy'), box(x,-.168,.063,.04,.112,.033,'ink'),
                          disc(x,-.115,.083,.079,.04,tone)])
        return parts
    caption = re.search(r'\b([a-z]{2,10}) (?:written|printed) (?:at the top|beside each)', desc)
    if 'card' in name and re.search(r'\b(?:four|4) (?:colored )?stamps\b', desc):
        parts = [box(0,0,.018,.85,.96,.036,'cream')]
        for i,tone in enumerate(('blue','red','green','purple')):
            y = .315-i*.21
            parts.extend([disc(-.294,y,.055,.162,.028,tone),symbol('star',-.122,y,.057,.138,tone),
                          box(.15,y,.06,.38,.164,.029,'navy') | {'text':caption[1].upper() if caption else None}])
        return parts
    if re.search(r'\btickets?\b', name) and not re.search(r'sheet|receipt|list|poster|photo', name):
        stack = 'stack' in desc or 'tickets' in name
        base = 'pink' if 'pink' in desc else hue
        ink = 'ink' if base not in ('ink', 'navy') else 'white'
        parts = [box(.01 * i, .018 * i, .016 + i * .034, .88, .43, .032, base, (2 - i) * -4 if stack else 0)
                 for i in range(3 if stack else 1)]
        z = len(parts) * .034 + .012
        parts += [box(-.31, .01, z, .035, .42, .025, ink),
                  box(.24, .12, z, .29, .04, .025, ink),
                  box(.24, -.12, z, .29, .04, .025, ink)]
        if 'star' in desc:
            parts.append(symbol('star', -.105, .02, z + .01, .29, 'gold' if 'gold' in desc else accent))
        if 'serial' in desc or 'barcode' in desc:
            parts.extend(box(.12 + i * .061, 0, z, .025 if i % 2 else .043, .126, .026, ink) for i in range(5))
        return parts
    if re.search(r'\b(?:token|coin|medal|badge|button)\b', name):
        button = 'button' in name
        parts = [disc(0, 0, .05, .72, .096, hue), disc(0, 0, .106, .62, .026, accent),
                 disc(0, 0, .131, .56, .027, hue)]
        if button:
            parts.extend(disc(x, y, .15, .105, .025, 'ink') for x in (-.105, .105) for y in (-.105, .105))
        elif 'robot' in desc:
            parts.extend([box(0, 0, .155, .40, .29, .028, 'slate'),
                          box(0, .174, .155, .035, .105, .025, 'slate'),
                          disc(0, .22, .16, .064, .03, 'red'),
                          symbol('smiley', 0, 0, .18, .25, 'white')])
        elif 'flower' in desc:
            for i in range(6):
                a = math.tau * i / 6
                parts.append(disc(.14 * math.cos(a), .14 * math.sin(a), .152, .16, .03, accent))
            parts.append(disc(0, 0, .18, .16, .03, 'yellow'))
        elif 'star' in desc:
            parts.append(symbol('star', 0, 0, .156, .43, 'gold' if 'gold' in desc else 'ink'))
        if 'ribbon' in desc:
            parts.extend(box(k * .11, .48, .076, .13, .46, .033, 'ink', -k * 22) for k in (-1, 1))
        return parts
    if re.search(r'\b(?:map|route plan)\b', name):
        parts = [box(0, 0, .025, 1, .68, .05, 'cream')]
        for x in (-.18, .18):
            parts.append(box(x, 0, .059, .025, .67, .025, 'wood'))
        count = next((v for k, v in COUNTS.items() if re.search(rf'\b{k} [\w-]* ?routes?\b', desc)), 2)
        for i in range(min(5, count)):
            y = (i - (count - 1) / 2) * .112
            tint = ('red', 'blue', 'teal', 'orange', 'purple')[i]
            parts.extend([box(-.22, y, .075, .38, .035, .03, tint, 10),
                          box(.14, y, .075, .37, .035, .03, tint, -10),
                          symbol('star', .37, y - .032, .083, .10, 'gold') if 'star' in desc else
                          disc(.36, y - .032, .08, .087, .03, 'red')])
        return parts
    if 'circl' in desc and re.search(r'\b(?:sheet|form|page|list|receipt)\b', name):
        match = re.search(r'\b('+'|'.join(COUNTS)+r'|[1-9]) circled\b',desc)
        count = (COUNTS.get(match[1]) or int(match[1])) if match else 3
        parts = [box(0, 0, .017, .77, .9, .034, 'white'),
                 box(0, .37, .051, .56, .119, .03, 'ink') | {'text':caption[1].upper() if caption else None}]
        cols = 2 if count > 3 else 1
        for i in range(count):
            x, y = (.17 if i % 2 else -.17) if cols == 2 else 0, .204 - (i // cols) * (.61 / math.ceil(count / cols))
            parts += [box(x, y, .05, .163, .038, .028, 'ink'),
                      piece('torus', (x, y, .06), (.336, .336, .03), 'blue', (0, 0, 0))]
        return parts
    if 'music' in desc and 'tile' in name:
        return [box(0, 0, .045, .65, .65, .09, hue), disc(-.07, -.13, .1, .19, .035, 'ink'),
                box(0, .05, .1, .05, .37, .036, 'ink'), box(.07, .19, .1, .17, .06, .036, 'ink', -20)]
    if 'blank' in desc and re.search(r'paper|sheet|page', name):
        return [box(i * .01, 0, .016 + i * .031, .68, .9, .03, hue, -3 * i) for i in range(3)]
    return None


def illustration(name, desc, hue, accent):
    """A relief drawing on a paper backing, oriented for a close view of its face."""
    photo = bool(re.search(r'photo|snapshot|portrait|picture', name))
    comic = 'comic' in name
    if not (photo or comic or re.search(r'\b(?:poster|flyer|sign|drawing|print|sheet|chart|pattern)\b', name)):
        return None
    width, height = (1.02, .63) if comic else (.92, .76) if photo else (.78, .96)
    paper = 'white' if photo or comic else colors(desc)[0] if colors(desc) else 'cream'
    parts = [box(0, 0, .018, width, height, .035, paper)]
    if photo:
        parts += [box(0, .023, .046, width-.08, height-.14, .025, 'teal'),
                  box(0, -.19, .063, width-.085, .16, .025, 'navy')]
    elif comic:
        for x in (-.25, .25):
            parts += [box(x, 0, .047, .46, .53, .025, 'navy')]
    else:
        parts += [box(0, .38, .045, .64, .07, .025, accent), box(0, -.37, .045, .47, .036, .025, accent)]
    def dot(x, y, radius, tone, z=.082):
        parts.append(disc(x, y, z, radius * 2, .028, tone))

    if comic and 'moon' in desc:
        dot(-.26, .04, .155, 'cream')
        parts.append(symbol('smiley', -.26, .05, .108, .19, 'ink'))
        if 'pizza' in desc:
            parts += [box(-.25, -.13, .115, .24, .08, .03, 'orange', 15)]
            for x in (-.30, -.22):
                dot(x, -.13, .023, 'red', .138)
        dot(.24, -.07, .12, 'yellow')
        parts.append(ball(.22, .15, .104, .33, .145, .036, 'white'))
    elif 'planet' in desc:
        dot(0, .02, .202, 'orange')
        parts += [box(0, .02, .122, .59, .05, .028, 'brass', 22)]
        if 'nine' in desc:
            parts.extend(box(i * .069, -.27, .067, .042, .065, .025, 'ink') for i in range(-4, 5))
    elif 'train' in desc:
        parts += [box(0, -.02, .092, .59, .22, .04, 'yellow'), box(-.16, .14, .092, .21, .15, .04, 'red'),
                  box(.175, .151, .089, .082, .166, .034, 'ink')]
        dot(-.19, -.145, .081, 'ink', .117)
        if 'missing' not in desc:
            dot(.19, -.145, .081, 'ink', .117)
    elif 'dog' in desc or 'bear' in desc or 'ears' in desc:
        for x in (-.173, .173):
            dot(x, .17, .106, 'cream' if 'ears' in desc else 'wood')
        dot(0, .02, .204, 'wood' if 'brown' in desc else 'yellow', .106)
        parts.append(symbol('smiley', 0, .012, .134, .285, 'ink'))
        if 'glasses' in desc:
            for x in (-.088, .088):
                parts.append(piece('torus', (x, .072, .143), (.20, .2, .028), 'ink', (0, 0, 0)))
    elif 'sun' in desc:
        dot(0, .015, .157, 'yellow')
        for i in range(8):
            a = math.tau * i / 8
            parts.append(box(.237*math.cos(a), .015+.237*math.sin(a), .095, .10, .04, .03, 'orange', i*45))
        parts.append(symbol('smiley', 0, .015, .122, .194, 'ink'))
    elif photo and re.search(r'girl|boy|child|adult|woman|man|people|smiling|laughing', desc):
        for x in ([-.19, .19] if 'beside' in desc or 'people' in desc else [0]):
            parts += [ball(x, -.122, .086, .31, .26, .036, 'red' if x > 0 else 'blue'),
                      ball(x, .139, .082, .302, .268, .036, 'ink')]
            dot(x, .074, .119, 'cream', .112)
            parts.append(symbol('smiley', x, .071, .134, .153, 'ink'))
        if 'cake' in desc:
            parts += [box(.2, -.174, .135, .29, .146, .036, 'pink'), box(.2, -.041, .133, .044, .12, .027, 'white')]
        elif 'square' in desc:
            parts += [box(.12, -.106, .133, .195, .20, .032, 'blue', 12)]
        elif 'medal' in desc:
            dot(.098, -.138, .06, 'brass', .144)
    else:
        return None  # ask for the specific artwork instead of stamping the same icon on everything
    return parts


def miniature(name, appearance):
    name = name.casefold().replace('_', ' ')
    desc = appearance.casefold()
    palette = colors(name + ' ' + desc)
    hue = palette[0] if palette else 'teal'
    accent = palette[1] if len(palette) > 1 else 'white' if hue not in ('cream', 'white', 'yellow') else 'ink'
    def has(words):
        return re.search(r'\b(?:' + words + r')\b', name)

    face = face_sheet(name, desc, hue, accent) or illustration(name, desc, hue, accent)
    if face:
        return face
    if has('sweatband|wristband') and 'stripe' in desc:
        return [piece('torus',(0,0,z),(.69,.69,.085),tone,(0,0,0))
                for z,tone in zip((.045,.108,.17,.232,.295),(hue,accent,hue,accent,hue))]
    if has('bow clip|hair bow'):
        return [box(0,0,.023,.71,.119,.046,'silver'), box(0,0,.142,.159,.169,.124,hue),
                *[ball(s*.187,0,.102,.283,.304,.159,hue) for s in (-1,1)],
                *[box(s*.152,-.18,.075,.133,.321,.034,hue,s*27) for s in (-1,1)]]
    if has('patch') and 'hand' in desc:
        return [box(0,0,.03,.65,.65,.06,hue),ball(0,-.082,.083,.271,.237,.039,accent),
                box(-.14,-.046,.084,.052,.174,.032,accent,42),
                *[box(x,y,.082,.051,.20,.03,accent) for x,y in ((-.094,.073),(-.03,.106),(.034,.091),(.098,.051))],
                *[box(s*.281,u,.076,.025,.09,.025,accent) for s in (-1,1) for u in (-.20,0,.20)],
                *[box(u,s*.281,.076,.09,.025,.025,accent) for s in (-1,1) for u in (-.20,0,.20)]]
    if has('guitar charm|guitar pin'):
        return [ball(0,-.24,.047,.41,.372,.092,hue),ball(0,-.078,.047,.322,.27,.091,hue),
                box(0,.174,.062,.102,.449,.077,accent),box(0,.393,.061,.154,.157,.087,hue),
                disc(0,-.14,.103,.145,.027,'ink'),box(0,-.259,.111,.206,.046,.031,'wood'),
                *[box(x,.049,.131,.025,.624,.026,'silver') for x in (-.025,.025)],
                piece('torus',(0,.506,.068),(.195,.195,.037),'silver',(0,0,0))]
    if has('photo|poster|snapshot|picture|flyer|comic|sheet|sign|portrait|drawing|display card|cards'):
        return None
    if has('kite'):
        return [box(0, .085, .041, .53, .53, .035, hue, 45),
                box(0, .085, .076, .036, .74, .025, 'wood'), box(0, .085, .076, .71, .035, .025, 'wood'),
                box(.05, -.394, .073, .031, .242, .025, 'ink', 21),
                box(.086, -.47, .079, .163, .063, .03, 'red', -17)]
    if has('fan'):
        return [box(0, 0, .055, .10, .38, .065, 'wood')] + [
            box(.22 * math.sin(i*.31), .22 * math.cos(i*.31), .064 + .012*i,
                .145, .49, .031, hue if i%2 else accent, -i*17.75) for i in range(-4, 5)]
    if has('drumstick'):
        return [piece('cylinder', (0, 0, .058), (.06, .06, .77), 'wood', (0, 90, 0)),
                piece('cylinder', (-.29, 0, .058), (.086, .086, .25), accent, (0, 90, 0)),
                ball(.395, 0, .058, .125, .088, .088, 'wood')]
    if has('stamp'):
        return [disc(0, 0, .055, .53, .11, hue), disc(0, 0, .137, .49, .075, 'wood'),
                disc(0, 0, .27, .16, .26, 'wood'), ball(0, 0, .453, .33, .33, .29, 'wood'),
                disc(0, 0, .592, .118, .028, hue)]
    if has('wheels?|gear'):
        n = 6 if 'six' in desc else 8
        rim = piece('torus', (0, 0, .067), (.78, .78, .085), hue, (0, 0, 0))
        parts = [rim, disc(0, 0, .065, .19, .128, hue), disc(0, 0, .129, .09, .031, 'ink')]
        for i in range(n):
            a = i*math.tau/n
            parts.append(box(.18*math.cos(a), .18*math.sin(a), .06, .253, .041, .062, hue, i*360/n-180))
            if has('gear'):
                parts.append(box(.328*math.cos(a), .328*math.sin(a), .066, .155, .09, .094, hue, i*360/n-180))
        return parts
    if has('egg|nose|yarn ball'):
        if has('egg'):
            return [ball(0, 0, .27, .47, .47, .53, 'cream'), ball(0, 0, .389, .415, .415, .44, 'cream'),
                    ball(.084, -.206, .23, .043, .041, .044, 'wood')]
        if has('nose'):
            return [ball(0, 0, .29, .58, .54, .58, hue),
                    box(0, .237, .275, .034, .037, .255, 'brass'), ball(-.103, -.23, .41, .095, .04, .07, 'cream')]
        return [ball(0, 0, .29, .58, .58, .58, hue),
                *[piece('torus', (0, 0, .29), (.78, .78, .048), hue, (28 + 22*i, 15*i, 36*i)) for i in range(5)],
                box(.316, -.07, .057, .34, .044, .045, hue, -21)]
    if has('frog|bear|puppet|fish|chick|rabbit|bunny|dog|cat'):
        ear = .117 if has('bear|dog|cat') else .317 if has('rabbit|bunny') else 0
        z = .475 if ear else .424
        skin = 'wood' if has('bear') and not palette else hue
        parts = [ball(0, .015, .22, .412, .32, .404, skin), ball(0, 0, z, .475, .353, .338, skin),
                 ball(0, -.15, .208, .238, .055, .234, accent)]
        for k in (-1, 1):
            if ear:
                parts.append(ball(k*.155, 0, z+.125+ear*.25, .128, .115, ear, skin))
            parts += [ball(k*.106, -.152, z+.034, .13, .084, .13, 'yellow' if has('frog') else 'white'),
                      ball(k*.105, -.19, z+.039, .056, .045, .068, 'ink'),
                      ball(k*.157, -.068, .092, .204, .186, .116, skin)]
        parts.append(ball(0, -.182, z-.051, .123, .085, .064, 'orange' if has('chick|puppet') else 'ink'))
        if 'handle' in desc:
            parts.append(box(0, .026, -.076, .052, .059, .415, 'wood'))
        if has('fish'):
            parts = [ball(0, 0, .225, .62, .236, .36, hue), ball(-.13, -.095, .244, .076, .087, .079, 'ink'),
                     ball(.309, 0, .305, .18, .13, .227, hue), ball(.309, 0, .151, .176, .139, .218, hue)]
        return parts
    if has('houses?|cottage'):
        roof = 'blue' if 'blue' in desc else 'red'
        return [box(0, 0, .195, .57, .435, .39, 'wood' if 'wood' in desc else 'cream'),
                *[piece('box', (.159*k, 0, .461), (.42, .528, .065), roof, (0, 32*k, 0)) for k in (-1, 1)],
                box(.118, -.225, .126, .14, .037, .251, 'yellow'),
                piece('cylinder', (-.127, -.225, .23), (.15, .15, .036), 'blue', (90, 0, 0))]
    if has('sailboat|boat'):
        return [box(0, 0, .095, .76, .29, .176, 'red' if 'red' in desc else hue),
                box(0, 0, .174, .79, .31, .053, 'cream'), box(.044, 0, .429, .041, .041, .56, 'wood'),
                piece('cone', (-.095, -.01, .432), (.38, .042, .41), 'cream', (0, 15, 0)),
                box(.123, 0, .68, .164, .032, .107, 'red')]
    if has('cake'):
        return [disc(0, 0, .13, .693, .26, 'cream'), disc(0, 0, .257, .706, .072, 'pink'),
                disc(0, 0, .374, .051, .22, 'white'), ball(0, 0, .535, .072, .072, .13, 'orange'),
                *[ball(.265*math.cos(i), .265*math.sin(i), .302, .11, .11, .093, 'red') for i in range(6)]]
    if has('train'):
        return [box(0, 0, .155, .88, .305, .167, 'yellow'), box(-.21, 0, .341, .29, .3, .229, 'yellow'),
                box(-.21, 0, .471, .313, .34, .061, 'red'), disc(.22, 0, .315, .096, .176, 'ink'),
                *[piece('cylinder', (x, y, .103), (.19, .19, .088), 'ink', (90, 0, 0))
                  for x in (-.267, .26) for y in (-.156, .156)]]
    if has('basket'):
        return [disc(0, 0, .14, .583, .247, 'wood'), disc(0, 0, .269, .61, .068, 'brass'),
                piece('torus', (0, 0, .324), (.715, .715, .068), 'wood'),
                ball(0, -.05, .275, .464, .368, .16, 'green')]
    if has('heart'):
        return [symbol('heart', 0, 0, .065, .58, 'pink' if 'pink' in desc else 'red'),
                ball(-.153, .106, .027, .306, .253, .047, hue), ball(.153, .106, .027, .306, .253, .047, hue)]
    if has('chess knight|knight'):
        return [disc(0, 0, .06, .473, .115, hue), disc(0, 0, .132, .367, .044, hue),
                ball(-.038, 0, .284, .278, .215, .41, hue),
                piece('sphere', (.068, 0, .481), (.426, .222, .225), hue, (0, 20, 0)),
                piece('cone', (-.053, 0, .606), (.081, .11, .156), hue), ball(.068, -.108, .506, .039, .03, .038, 'ink')]
    return None

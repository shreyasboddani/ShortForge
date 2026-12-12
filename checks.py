"""Three local checks before the full render, so an unattended batch fixes its own mistakes.

1. Set check (text model): does every set look like the place its lines describe? Wrong pieces or backdrop are
   replaced from the block kit.
2. Shot check (text model, up to three rounds): does every shot show the right person, action, prop and monster
   for its line? Fixes are applied only where they agree with the words of the line.
3. Stills check (local vision model, up to three rounds): quick preview stills of every shot are compared with
   their lines; a shot with a missing person or monster, a blocked lens or a black frame gets a new camera and
   is checked again.

Every check is best effort: when a model is missing, slow or returns nonsense, the story goes on unchanged.
"""

import json
import re
import typing
from base64 import b64encode
from io import BytesIO
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

import writer as W
from story import ART_MODEL, Episode, PieceKind, Shot, ollama

ACTIONS = typing.get_args(W.Beat.model_fields['action'].annotation)
CAMERAS = ('wide', 'two', 'left', 'right', 'insert', 'overhead', 'low', 'shoulder', 'follow')
BACKDROPS = ('houses', 'city', 'trees', 'hills', 'sea', 'walls', 'yard', 'ruins', 'mountains',
             'desert', 'canyon', 'neon', 'harbor', 'forest_mist', 'mars', 'space', 'moon',
             'suburban', 'schoolyard', 'plaza', 'alley', 'bank_street', 'orbit', 'none')
HANDLING = ('give', 'pick_up', 'set_down', 'carry', 'press')


# ---------------------------------------------------------------------------------------------- 1. sets
class SetFix(BaseModel):
    model_config = ConfigDict(extra='forbid')

    set: int
    problem: Annotated[str, Field(max_length=160)]
    name: Annotated[str, Field(max_length=44)] | None = None
    kind: Literal['interior', 'exterior'] | None = None
    pieces: Annotated[list[PieceKind], Field(min_length=3, max_length=7)] | None = None
    backdrop: Literal[BACKDROPS] | None = None


class SetReview(BaseModel):
    model_config = ConfigDict(extra='forbid')

    fixes: list[SetFix]


SET_CHECK = """You are the art director checking the sets of a short animated film made of blocky toy figures before
it is filmed. Each set lists the lines filmed there, its block-kit pieces and, outdoors, its backdrop.
Flag a set only when it would look wrong or generic for its lines: a scrapyard with houses and a mailbox, an
armory with a sofa, a battle with no damage, a classroom with no desks, a place that looks like every other set.
For a flagged set give the 4 to 7 pieces that make it right (the most important first) and, outdoors, the
backdrop. houses, car and mailbox belong only on a home street. Return an empty list when every set fits."""


def check_sets(model, beats, production, budget, say=print, rounds=2):
    sets = [s.model_dump() for s in production.sets]
    ends = [s['first_line'] for s in sets[1:]] + [len(beats) + 1]
    for round_number in range(rounds):
        listing = [{'set': k + 1, 'name': s['name'], 'kind': s['kind'], 'backdrop': s['backdrop'],
                    'pieces': [p['kind'] for p in s['pieces']],
                    'lines': ' '.join(beats[(s['first_line'] or 1) - 1:(end or 1) - 1])[:400]}
                   for k, (s, end) in enumerate(zip(sets, ends))]
        try:
            data = W.chat(model, [{'role': 'system', 'content': SET_CHECK},
                                  {'role': 'user', 'content': json.dumps({'sets': listing}, ensure_ascii=False)}],
                          budget, SetReview.model_json_schema(), temperature=.2, predict=2500)
            fixes = SetReview.model_validate(data).fixes
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            say(f'Set check skipped · {str(error)[:100]}')
            break
        changed = 0
        for fix in fixes:
            if not 1 <= fix.set <= len(sets):
                continue
            item = sets[fix.set - 1]
            if fix.name and fix.name.strip():
                item['name'] = fix.name.strip()[:44]
            if fix.kind in ('interior', 'exterior'):
                item['kind'] = fix.kind
            if fix.pieces:
                keep = {p['kind']: p for p in item['pieces']}
                item['pieces'] = [keep.get(kind) or {'kind': kind, 'spot': '', 'color': 'wood', 'text': ''}
                                  for kind in dict.fromkeys(fix.pieces)]
            if fix.backdrop and item['kind'] == 'exterior':
                item['backdrop'] = fix.backdrop
        if changed:
            firsts = [s['first_line'] for s in sets]
            sets = W.sanitize_sets(sets)
            for item, first in zip(sets, firsts):
                item['first_line'] = first
        say(f'Set check {round_number + 1}/{rounds}: {changed} set{"s" if changed != 1 else ""} redressed')
        if not changed:
            break
    out_re = re.compile(r'\b(?:on|at|in|along|down|outside|across)\b[^.!?]{0,24}'
                        r'\b(?:crosswalk|sidewalk|street|park|playground|bus stop|front yard|backyard|back yard|'
                        r'porch|bridge|courtyard|plaza|alley|beach|dock|woods|forest)\b|\b(?:outside|outdoors)\b', re.I)
    in_re = re.compile(r'\b(?:bakery|cafe|coffee|shop|store|kitchen|bedroom|living room|classroom|exam room|'
                       r'clinic|hospital|lobby|attic|basement|hallway)\b', re.I)
    for item, end in zip(sets, ends):
        text_here = f"{item['name']} " + ' '.join(beats[(item['first_line'] or 1) - 1:(end or 1) - 1])
        if item['kind'] == 'interior' and out_re.search(text_here) and not in_re.search(text_here):
            item['kind'] = 'exterior'
            item['floor'] = 'grass' if re.search(r'\b(?:park|yard|woods|forest|lawn)\b', text_here, re.I) else 'street'
            item['backdrop'] = W.backdrop_for(text_here, 'city')
            item['pieces'] = [p for p in item['pieces'] if p['kind'] not in W.INDOOR_ONLY]
    firsts = [s['first_line'] for s in sets]
    sets = W.sanitize_sets(sets)
    for item, first in zip(sets, firsts):
        item['first_line'] = first
    return production.model_copy(update={'sets': [W.StorySet.model_validate(s) for s in sets]})


# ---------------------------------------------------------------------------------------------- 2. shots
class ShotFix(BaseModel):
    model_config = ConfigDict(extra='forbid')

    shot: int
    problem: Annotated[str, Field(max_length=160)]
    on_screen: Literal['narrator', 'other', 'both'] | None = None
    action: Literal[ACTIONS] | None = None
    prop_shown: bool | None = None
    monster_shown: bool | None = None


class ShotReview(BaseModel):
    model_config = ConfigDict(extra='forbid')

    fixes: list[ShotFix]


SHOT_CHECK = """You are the script supervisor of a narrated short film. Every shot must show what its line says.
The narrator says "I"; the other person is named. Check each shot's on_screen people, what the focus person is
doing, whether the hero prop is shown and whether the monster is shown.
Flag only clear mistakes: the wrong person or a missing person, a doing that contradicts the line (sitting when
the line runs), the hero prop shown on a line about some other object or missing when the line handles it, the
monster missing on a line where it attacks or shown on a line it is not in. For each mistake give only the
fields that fix it. Return an empty list when every shot fits."""


def describe(i, shot, production, sets, creature):
    b = shot['blocking']
    names = {'left': production.lead, 'right': production.other}
    on = ('a townsperson' if b.get('featured') is not None else
          {'left': names['left'], 'right': names['right'], 'both': f"{names['left']} and {names['right']}",
           'empty': 'nobody'}[b['cast']])
    item = {'shot': i + 1, 'line': shot['text'], 'place': sets.get(b['location'], b['location']), 'on_screen': on,
            'focus': names.get(shot['actor']), 'doing': shot['action'], 'prop_shown': b['object'] != 'none'}
    if creature:
        item['monster_shown'] = b.get('creature', 'none') != 'none'
    return item


def apply_shot_fixes(shots, fixes, production, prop_ready, creature, anime):
    """Apply what the words of the line back up; the model never overrides them."""
    other_parts = [re.escape(production.other)]
    for part in re.findall(r'[A-Za-z]{3,}', production.other):
        if part.casefold() not in ('the', 'old', 'big', 'new', 'little', 'young'):
            other_parts.append(re.escape(part))
    other_re = re.compile(rf"\b(?:{'|'.join(dict.fromkeys(other_parts))}|he|him|his|she|her|hers|we|us|our)\b", re.I)
    applied = 0
    for fix in fixes:
        i = fix.shot - 1
        if not 0 <= i < len(shots) or not shots[i]['text'] or shots[i]['blocking'].get('featured') is not None:
            continue
        shot, b = shots[i], shots[i]['blocking']
        saved = json.loads(json.dumps(shot))
        text = W.plain(shot['text'])
        me = bool(W.NARRATOR.search(text) or W.WE.search(text))
        them = bool(other_re.search(text))
        before = json.dumps(shot, sort_keys=True)
        if fix.on_screen == 'narrator' and not them:
            b['cast'], shot['actor'] = 'left', 'left'
        elif fix.on_screen == 'other' and not me:
            b['cast'], shot['actor'] = 'right', 'right'
        elif fix.on_screen == 'both' or (them and me):
            b['cast'] = 'both'
        elif them and not me and b['cast'] in ('left', 'empty'):
            b['cast'], shot['actor'] = 'right', 'right'
        if fix.action and (anime or fix.action not in W.POWER_ACTIONS):
            words = W.BODY_WORDS.get(fix.action)
            if (not words or re.search(words, text, re.I)) and (fix.action not in HANDLING or b['object'] != 'none'
                                                                or fix.prop_shown):
                shot['action'] = fix.action
        if fix.prop_shown is True and prop_ready and shot['action'] != 'give':
            b['object'] = 'custom_a'
        elif fix.prop_shown is False:
            b['object'] = 'none'
            shot['action'] = W.HANDS_WITHOUT_PROP.get(shot['action'], shot['action'])
        names_it = W.CREATURE.search(text) or (creature and creature.get('name') and creature['name'] in text) or (
            re.search(r'\bit\b', text, re.I) and W.DEFEATED.search(text))
        if fix.monster_shown is False and names_it and b.get('creature', 'none') != 'none':
            fix.monster_shown = None  # a line about the monster keeps it, whatever the model says
        if fix.monster_shown is not None and creature:
            earlier = [s['blocking'].get('creature', 'none') for s in shots[:i]]
            beaten = 'still' in earlier or bool(W.DEFEATED.search(text))
            b['creature'] = ('still' if beaten else 'attack') if fix.monster_shown else 'none'
            if fix.monster_shown and shot['camera'] in ('left', 'right', 'shoulder', 'two', 'insert'):
                shot['camera'] = 'low' if not i or shots[i - 1]['camera'] != 'low' else 'wide'
        if shot['action'] == 'give' and (b['cast'] != 'both' or b['object'] == 'none'):
            shot['action'] = 'reach'
        if b['cast'] == 'empty' and shot['action'] in (W.MOVING | W.HANDLING | W.POSE_ACTIONS | W.POWER_ACTIONS):
            b['cast'] = shot['actor']
        if b.get('seated') and (b['cast'] not in (b['seated'], 'both')
                                or (b['seated'] in (shot['actor'], 'both') and shot['action'] in (W.MOVING | {'kneel'}))):
            b['seated'] = None
        if b['cast'] != 'both' and shot['camera'] in ('shoulder', 'two'):
            shot['camera'] = shot['actor']
        if shot['camera'] == 'insert' and b['object'] == 'none':
            shot['camera'] = shot['actor']
        if shot['camera'] == 'follow' and shot['action'] not in W.MOVING:
            shot['camera'] = 'wide'
        if b['cast'] in ('left', 'right'):
            shot['actor'] = b['cast']
        try:
            Shot.model_validate(shot)
        except ValueError:
            shots[i] = saved
            continue
        applied += json.dumps(shot, sort_keys=True) != before
    W.trust_the_line(shots)
    W.frame_actions(shots)
    W.enforce_coverage(shots)
    return applied


def check_shots(model, shots, production, prop_ready, creature, anime, budget, say=print, rounds=3):
    sets = {s.slot: s.name for s in production.sets}
    for round_number in range(rounds):
        listing = [describe(i, shot, production, sets, creature) for i, shot in enumerate(shots) if shot['text']]
        context = {'narrator': production.lead, 'other_person': production.other,
                   'hero_prop': production.hero_prop.name, 'monster': (creature or {}).get('name'), 'shots': listing}
        try:
            data = W.chat(model, [{'role': 'system', 'content': SHOT_CHECK},
                                  {'role': 'user', 'content': json.dumps(context, ensure_ascii=False)}],
                          budget, ShotReview.model_json_schema(), temperature=.2, predict=3000)
            fixes = ShotReview.model_validate(data).fixes
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            say(f'Shot check skipped · {str(error)[:100]}')
            break
        applied = apply_shot_fixes(shots, fixes, production, prop_ready, creature, anime)
        say(f'Shot check {round_number + 1}/{rounds}: {applied} shot{"s" if applied != 1 else ""} corrected')
        if not applied:
            break
    return shots


# ---------------------------------------------------------------------------------------------- 3. stills
class StillCheck(BaseModel):
    model_config = ConfigDict(extra='forbid')

    shot: int
    ok: bool
    problem: Literal['none', 'wrong_person', 'missing_person', 'missing_prop', 'missing_monster', 'blocked_view',
                     'too_dark', 'empty_frame', 'cut_off', 'other']
    camera: Literal[CAMERAS] | None = None


class StillLook(BaseModel):
    """What the vision model sees in one still. It only reports what is in the picture; code decides what is
    wrong, because a model asked to judge names or several images at once flagged nearly every good frame."""
    model_config = ConfigDict(extra='forbid')

    people: Annotated[int, Field(ge=0, le=9)]
    monster_visible: bool
    small_object_in_hand: bool
    too_dark: bool
    view_blocked: bool
    face_visible: bool = True
    head_cut_off: bool = False
    text_cut_off: bool = False
    glow_bubble: bool = False
    floating_object: bool = False


STILL_CHECK = """You look at one preview still from a short animated film made of blocky toy figures (square heads,
jackets, simple faces) in a 3D set. Report only what you can see:
- people: how many blocky toy people are visible at all (a head, a face or a body counts, even when cropped)
- monster_visible: true if a large creature, beast, giant or blob (much bigger than the people) is visible
- small_object_in_hand: true if someone visibly holds or shows a small object
- too_dark: true only if the frame is so dark that the people or the place cannot be made out
- view_blocked: true only if a large object right in front of the lens covers most of the frame
- face_visible: true if at least one person's face (eyes and mouth) is clearly visible, false if every visible person
  shows only the back or side of the head
- head_cut_off: true if the top or side edge of the frame cuts through a person's head
- text_cut_off: true if floating text or a number above a head is cut by the frame edge or covers a face
- glow_bubble: true if a see-through bubble, egg or shell shape surrounds a person
- floating_object: true if a lamp shade, disc, ball or other object hangs in mid-air with nothing holding it"""


def still_problems(look, shot, creature):
    """Turn what the model saw into problems, compared with what the shot is meant to show."""
    b = shot.blocking
    wanted = {'left': 1, 'right': 1, 'both': 2, 'empty': 0}[b.cast]
    found = []
    if look.too_dark:
        found.append('too_dark')
    if look.view_blocked:
        found.append('blocked_view')
    if wanted and look.people == 0:
        found.append('missing_person' if shot.camera != 'insert' else 'empty_frame')
    elif wanted == 2 and look.people < 2 and shot.camera in ('two', 'wide', 'overhead', 'low'):
        found.append('missing_person')
    if creature and b.creature != 'none' and not look.monster_visible:
        found.append('missing_monster')
    if shot.camera == 'insert' and b.object != 'none' and not look.small_object_in_hand:
        found.append('missing_prop')
    elif b.object != 'none' and shot.camera in ('left', 'right') and wanted and not look.small_object_in_hand:
        found.append('missing_prop')
    if look.people and not look.face_visible and shot.camera not in ("insert", "overhead") and shot.action not in W.MOVING:
        found.append('face_hidden')
    if look.people and (look.head_cut_off or look.text_cut_off):
        found.append('cut_off')
    if look.glow_bubble:
        found.append('glow_artifact')
    if look.floating_object and b.object == 'none':  # a held prop reads as "floating" to the model
        found.append('floating_object')
    return found


def still_path(folder, index):
    part = folder / f'shot-{index + 1:02}'
    found = sorted(part.glob('frame-*.jpg'))
    return found[-1] if found else None


def _creates_triple(shots, index, camera):
    sig = lambda k, cam=None: (shots[k]['blocking']['location'], cam or shots[k]['camera'], shots[k]['blocking']['cast'])
    for start in range(max(0, index - 2), min(len(shots) - 2, index + 1)):
        tri = {sig(k, camera if k == index else None) for k in range(start, start + 3)}
        if len(tri) == 1:
            return True
    return len({camera if k == index else s['camera'] for k, s in enumerate(shots)}) < min(
        3, len({s['camera'] for s in shots}))


def new_camera(shot, check, used, shots=None, index=None):
    b = shot['blocking']
    both = b['cast'] == 'both'
    face = shot['actor'] if shot['actor'] in ('left', 'right') else 'left'
    if b['cast'] in ('left', 'right'):
        face = b['cast']
    wanted = check.camera
    options = {'missing_monster': ('low', 'wide', 'overhead'),
               'missing_person': ('two', 'wide') if both else (face, 'wide'),
               'wrong_person': (face, 'two' if both else 'wide'),
               'missing_prop': ('insert', face) if b['object'] != 'none' else (face,),
               'cut_off': ('wide', face), 'too_dark': ('wide', face, 'low'),
               'blocked_view': ('wide', 'overhead', face), 'empty_frame': (face, 'two' if both else 'wide'),
               'face_hidden': (face, 'two' if both else 'wide'), 'floating_object': (face, 'two' if both else 'wide'),
               'glow_artifact': (face, 'wide')}
    for camera in ((wanted,) if wanted else ()) + options.get(check.problem, ('wide', face)):
        if camera == shot['camera'] or camera in used:
            continue
        if camera in ('two', 'shoulder') and not both:
            continue
        if camera in ('left', 'right') and (shot['action'] in W.BENDING or b['cast'] == 'empty'
                                            or b['cast'] not in (camera, 'both')):
            continue
        if camera == 'insert' and b['object'] == 'none':
            continue
        if camera == 'follow' and shot['action'] not in ('walk', 'run', 'climb'):
            continue
        if shots is not None and index is not None and _creates_triple(shots, index, camera):
            continue
        return camera
    return None


def _unload_vision_model():
    try:
        ollama('/api/chat', {'model': ART_MODEL, 'keep_alive': 0, 'messages': []}, 5)
    except OSError:
        pass


def look_at(path, limits):
    """Ask the local vision model what one still shows (one image per call, so answers cannot swap shots)."""
    from PIL import Image

    with Image.open(path) as image, BytesIO() as encoded:
        image.thumbnail((432, 768))
        image.convert('RGB').save(encoded, format='JPEG', quality=85)
        picture = b64encode(encoded.getvalue()).decode('ascii')
    response = ollama('/api/chat', {
        'model': ART_MODEL, 'format': StillLook.model_json_schema(), 'think': False, 'stream': False,
        'keep_alive': '2m', 'options': {'num_ctx': 4096, 'num_predict': 220, 'temperature': 0},
        'messages': [{'role': 'system', 'content': STILL_CHECK},
                     {'role': 'user', 'content': 'Describe this still.', 'images': [picture]}]},
        min(45, limits.check()))
    return StillLook.model_validate_json(response['message']['content'])


def check_stills(episode, folder, limits, say=print, rounds=2, local_ctx=None):
    """Preview every shot, ask the local vision model what is wrong, fix the camera and look again. Returns the
    (possibly revised) episode and short notes for the review page."""
    from contextlib import nullcontext
    from media import preview_episode

    notes = []
    todo = [i for i, shot in enumerate(episode.shots) if shot.text]
    tried = {}
    for round_number in range(rounds):
        try:
            preview_episode(episode, folder, limits, at=.42, size=(324, 576), samples=6,
                            shots=[i + 1 for i in todo], progress=say)
        except (ValueError, KeyError, OSError, RuntimeError) as error:
            notes.append(f'Stills check could not render previews · {str(error)[:120]}')
            break
        flagged = []
        ctx_factory = local_ctx or nullcontext
        with ctx_factory():
            for pos, i in enumerate(todo, 1):
                path = still_path(folder, i)
                if not path:
                    continue
                say(f'Local vision checking still {pos}/{len(todo)} (round {round_number + 1}/{rounds})')
                try:
                    look = look_at(path, limits)
                except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                    notes.append(f'Stills check stopped · {str(error)[:120]}')
                    _unload_vision_model()
                    return episode, notes
                problems = still_problems(look, episode.shots[i], episode.creature)
                if problems:
                    flagged.append(StillCheck(shot=i + 1, ok=False, problem=problems[0]))
            _unload_vision_model()
        plan = episode.model_dump()
        fixed = []
        for check in flagged:
            i = check.shot - 1
            shot = plan['shots'][i]
            used = tried.setdefault(i, {shot['camera']})
            if i == 0 and shot['action'] in ('idle', 'look', 'ponder'):
                used.add('wide')  # the film never opens on a wide look (coverage_preflight)
            camera = new_camera(shot, check, used, plan['shots'], i)
            if camera:
                old_camera, old_actor = shot['camera'], shot['actor']
                shot['camera'] = camera
                if camera in ('left', 'right') and camera != old_actor:
                    shot['camera'] = 'two' if shot['blocking']['cast'] == 'both' else old_actor
                    if shot['camera'] in used:
                        shot['camera'] = old_camera
                        continue
                    camera = shot['camera']
                try:
                    Episode.model_validate(plan)
                except ValueError:
                    shot['camera'], shot['actor'] = old_camera, old_actor
                    continue
                tried[i].add(camera)
                notes.append(f'Shot {check.shot}: {check.problem.replace("_", " ")}, {old_camera} to {camera}')
                fixed.append(i)
            else:  # nothing left to try: say so on the review page instead of passing it silently
                notes.append(f'Shot {check.shot}: {check.problem.replace("_", " ")} still visible, check it in Review')
        say(f'Stills check {round_number + 1}/{rounds}: {len(flagged)} flagged, {len(fixed)} reframed')
        if not fixed:
            break
        episode = Episode.model_validate(plan)
        todo = fixed
    return episode, notes


# Strict-manifest verification is separate from legacy regex-based corrections.
class ManifestVision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    set_match: Literal['pass', 'fail', 'uncertain']
    cast_match: Literal['pass', 'fail', 'uncertain']
    props_match: Literal['pass', 'fail', 'uncertain']
    labels_match: Literal['pass', 'fail', 'uncertain']
    action_match: Literal['pass', 'fail', 'uncertain']
    view_blocked: bool
    observed: str


def manifest_geometry_status(diagnostics):
    """Deterministic findings cannot be overruled by a sampled vision model."""
    if diagnostics is None:
        return 'uncertain', False
    codes={str(item.get('code','')) for item in diagnostics.get('issues',[])}
    framing=any(code.startswith('framing_') or code=='subject_outside_frame' for code in codes)
    contact=bool(codes & {'hand_contact_error','unreachable_hand_target','foot_ik_unreachable','foot_contact_error'})
    return ('fail' if framing or contact else 'pass'), framing


def check_manifest_stills(manifest, folder, limits, say=print):
    """Inspect each shot, sampling action/label/state events as well as the midpoint.

    A pass is a local model opinion, not proof of physical motion. Missing model
    or uncertain frames count as unverified, never a pass.
    """
    from PIL import Image
    from media import read_json, save_json
    from render_backend import timed_shot

    path = folder / 'sync-report.json'
    report = read_json(path)
    retry = []
    rows = []
    diagnostics=[]
    for i,beat in enumerate(manifest.beats):
        file=folder/f'shot-{i+1:02}'/'strict-diagnostics.json'
        diag=read_json(file) if file.is_file() else None
        diagnostics.append(diag)
        report['shots'][i]['geometry_review']=dict(status=manifest_geometry_status(diag)[0],diagnostics=diag)
    try:
        inventory = ollama('/api/tags', timeout=min(10, limits.check())).get('models', [])
        if ART_MODEL not in {item.get('name') for item in inventory}:
            raise ValueError(f'Install the local vision model {ART_MODEL}')
        if 'vision' not in ollama('/api/show', {'model': ART_MODEL}, min(10, limits.check())).get('capabilities', []):
            raise ValueError(f'{ART_MODEL} does not report vision capability')
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        limits.check()
        for i,row in enumerate(report['shots']):
            status,reframe=manifest_geometry_status(diagnostics[i])
            row['visual_review'] = {'id': row['id'], 'status': 'fail' if status=='fail' else 'uncertain', 'samples': [], 'reason': str(error)[:250]}
            if reframe and manifest.beats[i].retry_camera:retry.append(i)
        failed=sum(row['visual_review']['status']=='fail' for row in report['shots'])
        report.update(visual_accuracy=0.0, passed_shots=0, failed_shots=failed,
                      uncertain_shots=len(report['shots'])-failed, status='vision unavailable; zero verified shots')
        save_json(path, report)
        return report, retry
    cast = {a.id: a for a in manifest.cast}
    scenes = {s.id: s for s in manifest.sets}
    props = {p.id: p for p in manifest.props}
    for i, beat in enumerate(manifest.beats):
        limits.check()
        part = folder / f'shot-{i + 1:02}'
        timed = timed_shot(beat, read_json(part / 'stage.json')['sound'])
        samples = {max(0, timed.end_frame // 2)}
        # Camera travel and a moving action need endpoints, not just one still.
        if beat.camera.end_position is not None or beat.camera.end_look_at is not None:
            samples.update((0,timed.end_frame-1))
        for event in [*beat.actions, *beat.labels, *beat.effects, *beat.prop_moves]:
            start, end = timed.event_frames(event.word_start, event.word_end)
            samples.add(min(timed.end_frame - 1, (start + max(start, end - 1)) // 2))
            if event in beat.actions or event in beat.prop_moves:
                samples.add(end-1)
        for event in [*beat.state_changes, *beat.hand_changes]:
            start, _ = timed.event_frames(event.word_index, event.word_index)
            samples.add(min(timed.end_frame - 1, start))
        results = []
        for frame in sorted(samples):
            say(f'Strict Blender visual review · shot {i + 1}/{len(manifest.beats)} · frame {frame + 1}')
            expected_labels = [l.model_dump(mode='json') for l in beat.labels
                               if timed.event_frames(l.word_start, l.word_end)[0] <= frame
                               < timed.event_frames(l.word_start, l.word_end)[1]]
            expected_actors = [dict(name=cast[a.cast_id].name, id=a.cast_id, shirt=cast[a.cast_id].shirt,
                                    pants=cast[a.cast_id].pants, skin=cast[a.cast_id].skin,
                                    expression=a.expression) for a in beat.actors]
            owners={prop:{'cast_id':a.cast_id,'hand':side} for a in beat.actors for side,prop in (('left',a.left_hand),('right',a.right_hand)) if prop is not None}
            for change in beat.hand_changes:
                if timed.event_frames(change.word_index,change.word_index)[0]<=frame:
                    owners.pop(change.object_id,None)
                    if change.cast_id is not None:owners[change.object_id]={'cast_id':change.cast_id,'hand':change.hand}
            expected_props = []
            for placement in scenes[beat.set_id].objects + beat.objects:
                state = placement.state
                for change in beat.state_changes:
                    if change.object_id == placement.object_id and timed.event_frames(change.word_index, change.word_index)[0] <= frame:
                        state = change.state
                expected_props.append(dict(id=placement.object_id, description=props[placement.object_id].description,
                                           state=state, held_by=owners.get(placement.object_id), colors=[p.color for p in props[placement.object_id].states[state]]))
            expected = dict(line=beat.text, place=scenes[beat.set_id].place, layout=scenes[beat.set_id].layout,
                            actors=expected_actors, props=expected_props, labels=expected_labels,
                            camera=beat.camera.model_dump(mode='json'),
                            active_actions=[{'actor_id':a.actor_id,'target_id':a.target_id,'description':a.description} for a in beat.actions
                                            if timed.event_frames(a.word_start, a.word_end)[0] <= frame
                                            < timed.event_frames(a.word_start, a.word_end)[1]])
            try:
                with Image.open(part / f'frame-{frame + 1:04}.jpg') as img, BytesIO() as encoded:
                    img.thumbnail((432, 768))
                    img.convert('RGB').save(encoded, format='JPEG', quality=90)
                    picture = b64encode(encoded.getvalue()).decode('ascii')
                response = ollama('/api/chat', {
                    'model': ART_MODEL, 'format': ManifestVision.model_json_schema(), 'stream': False, 'think': False,
                    'keep_alive': '2m', 'options': {'num_ctx': 4096, 'num_predict': 300, 'temperature': 0},
                    'messages': [{'role': 'system', 'content': 'Compare one rendered still with its authored shot. '
                        'Check the place, cast identities by colors and count, visible props, exact active labels '
                        '(including no unexpected label), which specific actor/hand holds each required prop, and visible phase of action. Do not assume hidden objects '
                        'or infer motion from a still. Use uncertain when not assessable; report what is actually '
                        'visible. A blocked or badly cropped subject is a failure. For an insert, do not require '
                        'off-camera actors, but do require the named subject.'},
                        {'role': 'user', 'content': json.dumps(expected), 'images': [picture]}]},
                    min(60, limits.check()))
                result = ManifestVision.model_validate_json(response['message']['content']).model_dump()
                fields = [result[k] for k in ('set_match', 'cast_match', 'props_match', 'labels_match', 'action_match')]
                status = 'fail' if 'fail' in fields or result['view_blocked'] else 'uncertain' if 'uncertain' in fields else 'pass'
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                limits.check()
                result = {'observed': str(error)[:250], 'view_blocked': False}
                status = 'uncertain'
            results.append({'frame': frame + 1, 'status': status, **result})
        status = ('fail' if any(s['status'] == 'fail' for s in results)
                  else 'uncertain' if any(s['status'] == 'uncertain' for s in results) else 'pass')
        geometry_status,reframe=manifest_geometry_status(diagnostics[i])
        if geometry_status=='fail':status='fail'
        elif geometry_status=='uncertain' and status=='pass':status='uncertain'
        if status == 'fail' and beat.retry_camera and (reframe or any(s['view_blocked'] or s.get('cast_match') == 'fail' or s.get('props_match') == 'fail' for s in results)):
            retry.append(i)
        rows.append({'id': beat.id, 'status': status, 'samples': results})
        report['shots'][i]['visual_review'] = rows[-1]
        save_json(path, report)
    passed = sum(r['status'] == 'pass' for r in rows)
    failed = sum(r['status'] == 'fail' for r in rows)
    report.update(visual_accuracy=round(passed / len(rows) * 100, 2),
                  passed_shots=passed, failed_shots=failed, uncertain_shots=len(rows) - passed - failed,
                  status='sampled local vision and deterministic geometry review; manual motion review required')
    save_json(path, report)
    return report, retry

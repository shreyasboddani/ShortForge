"""Story-first long-form writer.

The earlier long-form path planned locations and props first, then wrote and rejected one scene at a
time. That boxed the story into the renderer's vocabulary and spent hours in repair loops. This path
writes the way the Footsteps, birthday and upside-down town references were written: one strong
"In this town" premise, the whole story told in one voice, a twist that re-reads the opening, then a
production design built for that story. Code, not retries, enforces what Blender can stage.
"""

from hashlib import blake2s
import json
import math
import os
from pathlib import Path
import re
import zlib

from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated, Literal, get_args

from story import (ART_MODEL, CUSTOM_OBJECTS, HANDLING, MOVING, POSE_ACTIONS, POWER_ACTIONS, ArtDirection, SetPiece, CastLook, Episode,
                   KitColor, KitPiece, LOCAL_DIRECT, MAX_SETS, OLLAMA, SetSlot, Shot, RuleLook, StorySet, StoryValidationError, character_name,
                   coverage_preflight, design_any_prop, design_episode, known_prop, normalize, originality, visual_shot_issues)
from urllib.request import Request

REFERENCE_FOLDERS = ('6', '5', '7')
FALLBACK_EXAMPLES = (
    'Footsteps: everyone in town leaves glowing footprints, and the color says what you are. Blue for people, '
    'green for animals, white for the dead. Red is the one color everyone fears, and the narrator was raised to '
    'run from it. Their parents leave every night at midnight. One night two red trails lead from the front door. '
    'The narrator follows them into the forest, the prints grow bigger, and the parents transform into creatures. '
    'A twig snaps. The last line is their mother behind them: you were not supposed to see this.',
    'Birthday: everyone is born with a number over their head that says how many people they will kill. Most '
    'have zero, firefighters sometimes one, the bus driver two. The narrator has a one and grew up afraid of '
    'it, thinking their mom left because she saw it. Dad locks himself in the attic every birthday. At sixteen '
    'the narrator picks the lock and finds a hospital bracelet and her death certificate dated their birthday. '
    'The one already happened: she died giving birth. Dad was carrying it for them. They end on the porch together.',
    'Upside-down town: a copy of the town hangs in the sky. Everything up there happens here a day later. '
    'Everyone owns a telescope. The narrator sees their future self drive a gold sports car to a mansion. '
    'They try everything to get rich by tomorrow. Next day a millionaire hires them to clean that mansion. '
    'They have to park the car and wear the watch so it stays dry. They were never going to be rich. Then they see '
    'tomorrow\'s self on a yacht. Please do not tell me I have to clean that too.',
)
STORY_RULES = '''Write like Zero Mark, Footsteps, and Upside-Down Town — viral first-person animated stories grounded in
relatable human emotion, sharp suspense, or wicked irony:
- The first sentence is "In this town," plus ONE strange, dead-simple rule you can SEE on people: a number, word
  or symbol floating over everyone's head, glowing footprints everyone leaves, a moving shadow, or a colored glow.
- Right away give 3 quick, vivid examples in **3 DIFFERENT places around town** (1 at a bakery/diner, 1 on a
  school bus or crosswalk, 1 at a firehouse or park) showing ordinary people living with the rule — one crisp line each.
- Keep opening examples short and spread across places: NEVER put all 3 opening examples inside the same room.
- Then the exception: what is different about ME, and the painful, funny, or scary way it shapes my everyday life.
- By beat 5 (the first quarter), name the one other important person (Dad, my sister Ava, my best friend Leo, my
  boss Sam) and show what they mean to me plus one weird little habit/ritual they keep doing.
- Keep the world grounded and human (kitchens, bedrooms, buses, attics, porches, schools, bakeries, hospitals,
  docks, diners, offices). NEVER write sci-fi gadget quests, locked-door code chases, or fantasy dungeon rooms
  (no scriptoriums, tuning dials, micro-sprockets, cooling vats, pressure valves, or secret underground labs).
- Build real emotional or suspense escalation: an object from normal life (a photo on the fridge, a hospital
  bracelet, a receipt, an apron, a bus pass) leads to ONE genuine discovery, NOT five puzzle locks.
- Keep moving briskly through 5 to 8 distinct places; never trap four sentences in a row in one spot.
- The twist uses the opening rule's EXACT plain words in a second literal way nobody saw coming.
- VOICE: sound like a smart, honest 15-year-old telling a friend out loud. Crystal-clear, punchy, modern English.
  Short sentences (mostly 6 to 12 words). Contractions always (I'm, don't, it's, he's). Light, natural spoken
  pacing ("like", "lowkey", "honestly", "no way") only when it fits — never forced slang.
- ONLY ordinary everyday words. ZERO complex vocabulary, academic prose, poetic fluff, or sci-fi jargon (no
  scriptorium, bazaar, calibration, sprocket, resonance, conduit, override, manifold, obsidian, manor, visage,
  unadulterated, crimson, murmur, linger, beneath, upon, whilst).
- Stay in present tense for now; use past tense only for clear flashbacks.
- Keep the cast crisp: me, the other important person, and ordinary townspeople shown with their marks.
- HOOK AND RETENTION: every sentence adds a concrete action, clue, spoken line, or turn — zero vague brooding.
- Never talk about the story ("the twist", "this story"). End on a short visual image or spoken line that hits
  hard, never a preachy moral.'''

HIT_HARD = '''Why the best viral "In this town" stories hit like Zero Mark, Footsteps, and Upside-Down Town:
- ONE CRYSTAL RULE ANYONE REPEATS IN 10 WORDS: no sub-rules, no technical jargon.
- REAL HUMAN STAKES & WOUND: how the rule shapes everyday kid/teen life (avoiding bikes/eating lunch alone because
  of a 1 over your head, hiding a label on your sleeve, $12 in the bank, sitting silently on the drive to school).
- THE ODD HABIT (RITUAL): the other person does one quiet, real-world habit I don't get yet (locking the attic
  on birthdays, checking a cross by the oak tree, covering every shift) — NEVER locked sci-fi vaults or valves.
- REAL-WORLD PROOF ON SCREEN (keepsake + discovery): an everyday object or document a viewer reads in 1 second
  (death certificate dated my birthday, hospital bracelet, $200 cleaning invoice, bedside cross with flowers, old
  polaroid in the bottom of a box) — NEVER canisters, vials, secret chambers, codes, or laboratory devices!
- THE DOUBLE-TAKE FLIP: uses the opening rule's EXACT plain words literally so the whole opening snaps backwards:
  * Tragedy/Sacrifice ("how many you'll kill" -> Mom died giving birth to me; "nobody sits by me" -> I didn't survive the crash, Dad did).
  * Thriller/Twist ("never follow red footprints" -> my parents leave them; "100% loyalty" -> loyalty to the highest bidder).
  * Ironic Trap ("future self in a Lambo" -> cleaning his mansion for $200).
- THE QUOTED LINE + CALLBACK IMAGE: one short gut-punch quote at the reveal ("She held you for one minute" /
  "Buddy, I can't keep doing this" / "I wasn't going to be a millionaire"), followed by a visual callback (often a
  1-sentence past-tense memory cut, then back to the porch/object seen differently). Never state a moral.'''

TWIST_MECHANISM = '''How every great twist here works: the rule is never broken or bent. The truth is a SECOND, literal reading of
the rule's own words that was true the whole time and that everyone, including me, read the wrong way.
- "How many people you'll kill before you die": everyone assumes the 1 means I will hurt someone. Really, my
  mother died giving birth to me. The 1 already happened with my very first breath.
- "Never follow red footprints": I assume red means some monster out there. Really, the red footprints are my
  parents'. They were the thing all along.
- "Everything up there happens down here 24 hours later": I assume my future self is rich. Really, he is
  driving the Lamborghini and wearing the watch because he is cleaning the millionaire's house.
Use NOTHING the rule does not say: no time freezing, no second rule, no curse, no "it was broken", no new powers.
A good truth also explains the ritual and proves the wound wrong. For example, "In this town, your shadow
moves three seconds before you do whenever danger is coming": mine has never moved once, so I think I am broken.
Really, I have never been in danger, because every morning Dad walks my route three seconds ahead of me.'''

# Anime-inspired drama: a separate mode, same pipeline. An ordinary kid in a world with the kind of power system a
# chosen anime has, an original story, and the underdog shape of the owner's magic-book example.
ANIME_REFERENCE_FOLDERS = ('anime-1', 'anime-2', 'anime-3')
FALLBACK_ANIME_EXAMPLE = (
    'Magic book: in this town, at eighteen a magic book picks you, and everyone gets fire, water or time magic. '
    'The narrator\'s book falls out of the sky ripped and blank, and everyone laughs when a fireball fizzles on it. '
    'Small clue: whenever their brother touches the pages, his flames go out. A demon arrives that eats every spell '
    'and even grabs the king. The narrator hits a magic chain with the useless book and the chain vanishes. A black '
    'sword slides out of the book: their power never made magic, it cuts through it. They cut through the demon\'s '
    'spells, free the stolen magic, and the king, who has no heir, puts his crown on their head. For once, nobody '
    'laughed.')
ANIME_HIT = '''What makes the anime example hit, and what every anime drama must copy:
- THE POWER RULE: "In this town, when you turn [age], you get [the kind of power this anime's world has]", shown
  on everyone as a colored glow. Three quick, fun examples of ordinary people using their powers in daily life.
- MY "USELESS" POWER: mine looks broken, weak or embarrassing. Everyone laughs. That is the wound: I believe I
  am the one person who does not matter. Show it in small things (I train alone, I hide my glow).
- THE CLUE: one small weird thing my power does early that nobody, including me, understands (my brother's
  flames go out whenever he touches my book). It has to be on screen.
- THE OTHER PERSON: one person who matters to me (brother, best friend, mentor, rival, the king) and is on
  screen with me.
- THE THREAT: a monster, villain or disaster that beats every normal power, one by one, on screen, and puts the
  other person in danger. It must be the exact kind of thing my power secretly counters.
- THE REVEAL: in the worst moment, my power does the impossible, and the clue suddenly makes sense. The truth is
  a second reading of my own power's description: never weak, it does the opposite of what everyone tested
  ("it didn't make magic, it cut through it"). No new gifts from nowhere: the clue proves it was always there.
- THE CLIMAX: three or four very short action lines ("I swung. The flames vanished.").
- THE LINE AND THE PAYOFF: the other person says one short line in quotes, and the last image flips the wound
  ("For once, nobody laughed." / I carry the ripped book into the throne room).'''
ANIME_VOICE = '''Anime drama voice: the same casual teen narrator, plus big, simple, visual action. Every power must be
something a viewer can SEE as light, fire, water, a glow, a blast or a weapon. Use the anime's kind of world and
power system, but invent everything else: your own hero, your own people, your own names, your own story. Never
use the anime's character names, famous lines or plot, and never name the anime in the story.'''


def anime_source(mode, idea):
    """The anime a drama is inspired by, or None for the standard workflow."""
    if mode != 'anime_drama':
        return None
    match = re.search(r'^\s*anime:\s*(.+)$', str(idea or ''), re.I | re.M)
    return (match[1].strip() if match else '')[:80] or 'a classic shonen anime'


def anime_examples(home=None):
    """The anime-mode example transcripts, kept outside Git with the source media."""
    if home is None:
        from media import HOME as home
    stories = []
    for folder in ANIME_REFERENCE_FOLDERS:
        try:
            data = json.loads((Path(home) / 'references' / folder / 'transcript.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        text = re.sub(r'\s+', ' ', ' '.join((part.get('text') or '').strip()
                                            for part in data.get('segments') or [])).strip()
        if len(text.split()) > 150:
            stories.append(text)
    return stories or [FALLBACK_ANIME_EXAMPLE]


class PropIdea(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: str
    looks_like: str


class Production(BaseModel):
    model_config = ConfigDict(extra='forbid')

    title: str
    logline: str
    lead: str
    other: str
    rule: RuleLook
    cast_look: CastLook
    sets: Annotated[list[StorySet], Field(min_length=4, max_length=MAX_SETS)]
    hero_prop: PropIdea


class Beat(BaseModel):
    model_config = ConfigDict(extra='forbid')

    set: SetSlot
    light: Literal['night', 'memory', 'dawn', 'day']
    cast: Literal['left', 'right', 'both', 'empty']
    actor: Literal['left', 'right']
    action: Literal['idle', 'press', 'draw', 'nod', 'shake', 'ponder', 'celebrate', 'walk', 'run', 'climb', 'carry',
                    'reach', 'wave', 'look', 'give', 'set_down', 'pick_up', 'sit', 'rise', 'kneel',
                    'point', 'shout', 'recoil', 'cast', 'power']
    camera: Literal['wide', 'two', 'left', 'right', 'insert', 'overhead', 'low', 'shoulder', 'follow']
    expression: Literal['neutral', 'worried', 'happy', 'surprised', 'sad', 'angry', 'scared', 'determined', 'smirk']
    hero_prop_visible: bool
    townspeople: Annotated[int, Field(ge=0, le=6)]
    mark: Literal['shown', 'hidden', 'changed']


class Board(BaseModel):
    model_config = ConfigDict(extra='forbid')

    beats: list[Beat]


def chat(model, messages, budget, schema=None, temperature=.8, predict=2200, ctx=16384, think=False):
    """One local Ollama chat call. Returns text, or parsed JSON when a schema is given.

    Always keeps num_ctx fixed at >= 16384 so Ollama never unloads and reloads the model weights when switching
    between think=True and think=False calls. Caps thinking headroom to keep reasoning fast on local GPUs.
    """
    ctx = max(ctx, 16384)
    if think and model == CREATIVE_MODEL:
        think = False
    if think:
        try:  # thinking and the answer share num_predict; keep reasoning tight so it never exhausts the budget before answering
            return _chat(model, messages, budget, schema, temperature, predict + 2800, ctx, True)
        except ValueError:  # it thought past the limit and the answer was cut off
            pass
        except (RuntimeError, OSError) as error:  # some models cannot think; Ollama answers with an error
            if 'think' not in str(error).casefold() and '400' not in str(error):
                raise
    return _chat(model, messages, budget, schema, temperature, predict, ctx, False)


def _chat(model, messages, budget, schema, temperature, predict, ctx, think):
    payload = {'model': model, 'messages': messages, 'stream': True, 'think': bool(think), 'keep_alive': '6m',
               'options': {'num_ctx': ctx, 'num_predict': predict, 'temperature': temperature}}
    if schema:
        payload['format'] = schema
    request = Request(OLLAMA + '/api/chat', json.dumps(payload).encode(), {'Content-Type': 'application/json'})
    pieces = []
    with LOCAL_DIRECT.open(request, timeout=min(180, budget())) as response:
        for line in response:
            budget()
            packet = json.loads(line)
            if packet.get('error'):
                raise RuntimeError(packet['error'])
            pieces.append(packet.get('message', {}).get('content', ''))
            if packet.get('done'):
                break
    text = ''.join(pieces).strip()
    if think and not text:
        raise ValueError('The model used its whole budget thinking')
    if not schema:
        return text
    cleaned = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.I).strip()
    try:
        return json.loads(cleaned)
    except ValueError:
        match = re.search(r'\{.*\}', cleaned, re.S)
        return json.loads(match[0]) if match else json.loads(cleaned)


def reference_examples(home=None):
    """Load the locally transcribed reference stories. They stay outside Git with the source media."""
    if home is None:
        from media import HOME as home
    stories = []
    for folder in REFERENCE_FOLDERS:
        path = Path(home) / 'references' / folder / 'transcript.json'
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        segments = data.get('transcription') or data.get('segments') or []
        text = ' '.join((part.get('text') or '').strip() for part in segments)
        text = re.sub(r'\s+', ' ', text).strip()
        if len(text.split()) > 150:
            stories.append(text)
    return stories or list(FALLBACK_EXAMPLES)


class Pitch(BaseModel):
    model_config = ConfigDict(extra='forbid')

    title: Annotated[str, Field(max_length=60)]
    rule: Annotated[str, Field(max_length=220)]
    mark: Annotated[str, Field(max_length=120)]
    my_exception: Annotated[str, Field(max_length=220)]
    other_person: Annotated[str, Field(max_length=160)]
    secret: Annotated[str, Field(max_length=220)]
    what_they_secretly_gave_up: Annotated[str, Field(max_length=240)] = ''
    proof_i_find: Annotated[str, Field(max_length=200)] = ''
    everyone_assumes: Annotated[str, Field(max_length=220)] = ''
    what_it_really_means: Annotated[str, Field(max_length=260)] = ''
    twist: Annotated[str, Field(max_length=260)]
    ending: Annotated[str, Field(max_length=200)]
    want: Annotated[str, Field(max_length=200)] = ''
    heart: Annotated[str, Field(max_length=200)] = ''
    wound: Annotated[str, Field(max_length=220)] = ''
    ritual: Annotated[str, Field(max_length=200)] = ''
    keepsake: Annotated[str, Field(max_length=160)] = ''
    line: Annotated[str, Field(max_length=200)] = ''
    threat: Annotated[str, Field(max_length=220)] = ''


class Pitches(BaseModel):
    model_config = ConfigDict(extra='forbid')

    pitches: Annotated[list[Pitch], Field(min_length=5, max_length=6)]


class Score(BaseModel):
    model_config = ConfigDict(extra='forbid')

    index: int
    one_simple_rule: Annotated[int, Field(ge=1, le=10)]
    hook: Annotated[int, Field(ge=1, le=10)]
    personal_stakes: Annotated[int, Field(ge=1, le=10)]
    twist_follows_from_rule: Annotated[int, Field(ge=1, le=10)]
    easy_to_follow: Annotated[int, Field(ge=1, le=10)]
    meaning: Annotated[int, Field(ge=1, le=10)] = 5
    gut_punch: Annotated[int, Field(ge=1, le=10)] = 5
    problem: str


class Judging(BaseModel):
    model_config = ConfigDict(extra='forbid')

    scores: list[Score]


class OutlineBeat(BaseModel):
    model_config = ConfigDict(extra='forbid')

    place: Annotated[str, Field(max_length=60)]
    why_here: Annotated[str, Field(max_length=200)] = ''
    happens: Annotated[str, Field(max_length=240)]
    viewer_learns: Annotated[str, Field(max_length=200)]


class Outline(BaseModel):
    model_config = ConfigDict(extra='forbid')

    narrator_age_and_situation: Annotated[str, Field(max_length=160)]
    rule_in_one_sentence: Annotated[str, Field(max_length=220)]
    what_i_want: Annotated[str, Field(max_length=200)] = ''
    heart: Annotated[str, Field(max_length=200)] = ''
    clue: Annotated[str, Field(max_length=120)] = ''
    clue_payoff: Annotated[str, Field(max_length=220)] = ''
    beats: Annotated[list[OutlineBeat], Field(min_length=10, max_length=14)]


class OutlineScore(BaseModel):
    model_config = ConfigDict(extra='forbid')

    index: int
    causal_drive: Annotated[int, Field(ge=1, le=10)]
    clue_payoff: Annotated[int, Field(ge=1, le=10)]
    setting_variety: Annotated[int, Field(ge=1, le=10)]
    impact: Annotated[int, Field(ge=1, le=10)]
    problem: str = ''


class OutlineJudging(BaseModel):
    model_config = ConfigDict(extra='forbid')

    scores: list[OutlineScore]


class ViewerPlace(BaseModel):
    model_config = ConfigDict(extra='forbid')

    place: Annotated[str, Field(max_length=80)]
    why_i_went: Annotated[str, Field(max_length=200)]


class ViewerQuiz(BaseModel):
    """What a first-time viewer took away, answered from the narration alone."""
    model_config = ConfigDict(extra='forbid')

    rule: Annotated[str, Field(max_length=240, description='The strange rule of this town, in a few words.')]
    what_is_different_about_me: Annotated[str, Field(
        max_length=240, description='What is different about the narrator compared with everyone else.')]
    other_person_and_who_they_are_to_me: Annotated[str, Field(
        max_length=200, description='The other important person and who they are to the narrator.')]
    what_i_want: Annotated[str, Field(max_length=200, description='What the narrator wants.')]
    places: Annotated[list[ViewerPlace], Field(
        max_length=8, description='Every place the narrator goes, in order, and why they went there.')]
    the_clue_and_what_it_meant: Annotated[str, Field(
        max_length=240, description='The important object or clue, and what it turned out to mean.')]
    what_i_believed_before_the_truth: Annotated[str, Field(
        max_length=240, description='What the narrator wrongly believed before the truth came out.')] = ''
    what_the_other_person_did_for_me: Annotated[str, Field(
        max_length=240, description='What the other person had been doing for the narrator in secret.')] = ''
    the_twist: Annotated[str, Field(max_length=240, description='The surprising truth at the end.')]
    how_the_twist_connects_to_the_rule: Annotated[str, Field(
        max_length=240, description='How that truth follows from the town rule.')]
    how_the_ending_made_me_feel: Annotated[str, Field(
        max_length=200, description='What you felt at the last line, and why.')]
    confusing_moments: Annotated[list[str], Field(
        max_length=5, description='Lines that lost you, quoted exactly. Empty if none.')]


class Gaps(BaseModel):
    model_config = ConfigDict(extra='forbid')

    fixes: Annotated[list[str], Field(max_length=6)]


def required(schema):
    """Ask the model for every field, including ones the code can live without."""
    for part in [schema, *schema.get('$defs', {}).values()]:
        if part.get('properties'):
            part['required'] = list(part['properties'])
    return schema


class Critique(BaseModel):
    model_config = ConfigDict(extra='forbid')

    problems: Annotated[list[str], Field(max_length=6)]


SHAPE = '''Use the unforgettable Zero Mark / Footsteps shape, in 14 fast beats across relatable places:
1. "In this town," the simple, crystal-clear visual rule. 2-4. Three quick everyday scenes around town showing ordinary people living with it.
5. My painful or unfair exception, and the small ways it hurts my real life. 6. The other important person (named, who they are to me) and the weird habit they keep doing without explaining.
7. One small, grounded visual clue I notice in everyday life that makes no sense yet, and what I decide to find out.
8-10. I investigate, ask questions, wait up at night, or follow where the clue points across real places — never a puzzle lock or gadget chain — finding one more troubling clue each step.
11. I walk in on or uncover the simple physical proof (a certificate, receipt, uniform, ticket, scar, photo) that flips everything.
12-13. The other person is right there and says one plain, devastating/chilling/hilarious line in quotes; the opening rule's OWN WORDS click into their real meaning.
14. Final visual image that flips an early object or routine and lands the emotional gut-punch, chill, or joke.
Everything the twist needs is planted plainly earlier. No new people or magic powers after beat 10.'''


WORLD_SETTINGS = {
    'coast': ('Relatable salt-air harbor town (corner bakery, ferry dock, kitchen, porch, lighthouse stair, bus stop, '
              'fish market) — or another grounded everyday place like a diner, boardwalk, school, or hospital.'),
    'alpine': ('Relatable mountain town (corner cabin, ski lodge, train platform, school bus, kitchen, attic, '
               'bridge, diner) — grounded everyday rooms and streets people picture immediately.'),
    'metro': ('Relatable modern city neighborhood (apartment kitchen, subway platform, corner store, school hallway, '
              'rooftop, clinic lobby, crosswalk) — everyday places, never sci-fi vaults or chambers.'),
    'garden': ('Relatable suburban or garden town (kitchen, back porch, greenhouse, neighborhood park, bakery, '
               'school yard, shed) — grounded human warmth or creeping backyard dread.'),
    'orbital': ('Relatable high-window sky/observatory neighborhood (rooftop telescope, bedroom window, street '
                'overpass, diner, school hall, porch) — keep places human and immediately recognizable.'),
}


def rule_style(text, kind=None):
    """Classify the story's core visual device so no rule type (especially glow/aura) repeats consecutively."""
    if kind == 'trail':
        return 'trail'
    text = str(text or '').casefold()
    if re.search(r'\b(?:foot ?prints?|footsteps?|trails?|tracks?)\b', text):
        return 'trail'
    if re.search(r'\b(?:glow\w*|aura|halo|shine|colou?r around|light around)\b', text):
        return 'glow'
    if re.search(r'\b(?:number|count\w*|timer|clock|score|percent|price|age|years?|days?|minutes?|hours?|seconds?|digits?)\b', text):
        return 'number'
    if re.search(r'\b(?:word|label|letter|tag|badge|sign|name|stamp|symbol|voice|sound)\b', text):
        return 'word'
    if kind == 'aura':
        return 'glow'
    return 'word' if kind == 'label' else 'other'


def cooldown_styles(history, glow_gap=4):
    """Block back-to-back identical rule types and cap glowing/aura stories to at most 1 per (glow_gap + 1) videos."""
    story_first = [item for item in history if getattr(item, 'rule', None)]
    styles = [rule_style(next((s.text for s in item.shots if s.text), ''), getattr(item.rule, 'kind', None))
              for item in story_first]
    blocked = set()
    if styles:
        blocked.add(styles[-1])
        if 'glow' in styles[-glow_gap:]:
            blocked.add('glow')
    return blocked


def recent_usage(history, limit=None):
    items = history if limit is None else history[-limit:]
    recent = [{'title': item.title, 'hook': next((s.text for s in item.shots if s.text), ''),
               'world': getattr(item, 'setting', '')} for item in items]
    places, props = [], []
    for item in history[-12:]:
        for story_set in (getattr(item, 'sets', None) or ())[:5]:
            if story_set.name and story_set.name not in places:
                places.append(story_set.name)
        design = getattr(item, 'design', None)
        for prop_item in (getattr(design, 'props', None) or ()):
            if prop_item.name and prop_item.name not in props:
                props.append(prop_item.name)
    return recent, places[-24:], props[-16:]


def pitch(model, idea, history, budget, examples, judge_model=None, rounds=2, anime=None, world=''):
    """Pitch in two rounds (about ten premises) so the judge has a real choice; enforce strict anti-repeat cooldowns."""
    recent, used_places, used_props = recent_usage(history)
    blocked_styles = set() if anime else cooldown_styles(history)
    pitches = []
    for _ in range(rounds):
        try:
            pitches += (anime_round(model, anime, idea, recent[-20:], budget, examples, [p.title for p in pitches])
                        if anime else pitch_round(model, idea, recent[-20:], budget, examples,
                                                  [p.title for p in pitches], world=world, used_places=used_places,
                                                  used_props=used_props, blocked_styles=sorted(blocked_styles)))
        except (ValueError, KeyError, TypeError, RuntimeError, OSError):
            if not pitches and _ == rounds - 1:
                raise
    taken = {normalize(item['title']) for item in recent}
    used_prop_words = {w for name in used_props for w in content_words(name)}
    seen, unique = set(), []
    for p in pitches:
        if normalize(p.title) not in seen:
            seen.add(normalize(p.title))
            unique.append(p)
    fresh = [p for p in unique if normalize(p.title) not in taken] or unique
    fresh = [p for p in fresh if not repeats(p, recent)] or fresh
    if used_prop_words:
        novel_props = [p for p in fresh if not (content_words(p.keepsake) & used_prop_words)]
        if novel_props:
            fresh = novel_props
    problems = anime_problems if anime else pitch_problems
    fresh = [p for p in fresh if not problems(p)] or fresh
    if blocked_styles:
        style_of = lambda item: rule_style(f'{item.rule} {item.mark}',
                                           rule_kind(f'{item.rule} {item.mark}') or 'aura')
        diverse = [p for p in fresh if style_of(p) not in blocked_styles]
        if diverse:
            fresh = diverse
        elif 'glow' in blocked_styles:
            no_glow = [p for p in fresh if style_of(p) != 'glow']
            if no_glow:
                fresh = no_glow
    return judge(judge_model or model, fresh, budget, anime=anime)


def anime_packet(anime):
    import anime_universe as u
    uid = u.resolve(anime) if anime else None
    return ('\nObey these world rules above generic examples. Reject canon copies.\n' +
            u.universe_packet(u.load_profile(uid)) + '\n') if uid else ''


def anime_round(model, anime, idea, recent, budget, examples, pitched):
    data = chat(model, [
        {'role': 'system', 'content':
         anime_packet(anime) + 'You invent viral short animated stories for TikTok and YouTube Shorts, told in first person by a kid or '
         f'teenager who lives in a world with the kind of powers {anime} has. This is the story to match:\n\n' +
         '\n\n'.join(f'EXAMPLE {i + 1}: {text}' for i, text in enumerate(examples)) +
         '\n\nPitch five completely new premises. Each field is ONE short sentence, not a story.\n'
         '- title: a catchy two-to-four-word title, never "Pitch 1" and never the anime\'s name.\n'
         '- rule: "In this town, when you turn ..., you get ..." ONE simple rule for how people get their powers, '
         f'in the style of {anime}\'s power system.\n'
         '- mark: how powers show on people: a colored glow around every person, in the color of their power.\n'
         '- my_exception: my power, which looks useless, broken or embarrassing, and how everyone reacts.\n'
         '- other_person: one person, named or by relationship, and what they mean to me.\n'
         '- secret: what my power secretly does that nobody has noticed.\n'
         '- proof_i_find: the small weird clue shown early (something my power does that nobody understands).\n'
         '- what_they_secretly_gave_up: what the other person risks or gives up for me (can be empty).\n'
         '- everyone_assumes: why everyone, including me, thinks my power is worthless.\n'
         '- what_it_really_means: the second reading of my power\'s own description that was true all along. Reuse '
         'the words of my_exception.\n'
         '- threat: the monster, villain or disaster that beats every normal power, and why only my power works on it.\n'
         '- twist: the moment my power does the impossible, so a viewer says "oh, THAT\'s why".\n'
         '- ending: the final image or line, flipping the wound.\n'
         '- want: what I want badly, in plain words.\n'
         '- heart: what the story is about underneath, like "the kid everyone laughed at was the only one who could '
         'save them".\n'
         '- wound: the painful thing I believe about myself because of my power.\n'
         '- ritual: what I do again and again because of it (train alone at night, hide my glow).\n'
         '- keepsake: the object tied to my power (the ripped book, a cracked sword, my dad\'s old gloves).\n'
         '- line: the short sentence the other person says out loud at the end.\n\n' + ANIME_HIT + '\n\n' +
         ANIME_VOICE + '\n\nWork power-first: (1) invent a power that looks useless but is the exact counter to '
         'something terrible; (2) plant one small clue of what it really does; (3) build the threat that beats every '
         'normal power; (4) only then write the rest. Keep the cast small: me, one other person, the threat, the town.'},
        {'role': 'user', 'content': json.dumps({
            'inspired_by_anime': anime,
            'creative_direction': re.sub(r'^\s*anime:.*$', '', str(idea or ''), flags=re.I | re.M).strip()
            or 'Surprise me.',
            'already_made_do_not_repeat': recent,
            'already_pitched_this_time_do_something_different': pitched,
        }, ensure_ascii=False)},
    ], budget, required(Pitches.model_json_schema()), temperature=.9, predict=3500)
    return Pitches.model_validate(data).pitches


def anime_problems(p):
    """Anime pitches whose power reveal is not planted or whose threat is missing."""
    problems = []
    if len(content_words(f'{p.my_exception} {p.everyone_assumes} {p.proof_i_find}') &
           content_words(f'{p.what_it_really_means} {p.twist} {p.secret}')) < 2:
        problems.append('the power reveal does not reread my own power or its clue')
    if not re.search(r'glow|aura|halo|light|shine|colou?r', p.mark, re.I):
        problems.append('powers must show as a colored glow around people')
    if len(str(p.threat).split()) < 5:
        problems.append('no threat that beats every normal power')
    if not all(str(getattr(p, k)).strip() for k in ('wound', 'keepsake', 'line', 'proof_i_find')):
        problems.append('missing a wound, keepsake, clue or line')
    if FANCY.search(f'{p.title} {p.rule} {p.mark} {p.secret} {p.twist} {p.proof_i_find} {p.what_they_secretly_gave_up}'):
        problems.append('uses complex sci-fi/fancy slop words instead of grounded everyday English')
    return problems


def pitch_round(model, idea, recent, budget, examples, pitched, world='', used_places=(), used_props=(),
                blocked_styles=()):
    cooldown_note = (f'\nSTRICT VARIETY RULE — DO NOT USE ANY OF THESE RULE TYPES: {", ".join(blocked_styles)}. '
                     'Never reuse a glow/aura rule when "glow" is banned; invent completely fresh rules using '
                     'numbers, timers, words, shadows, prices, physical laws, footprints, objects, or symbols.'
                     if blocked_styles else '')
    data = chat(model, [
        {'role': 'system', 'content':
         'You invent viral short animated stories for TikTok and YouTube Shorts, told in first person by a kid, '
         'teenager, or young worker. Here are the wildly different viral hits to match in variety and punch:\n\n' +
         '\n\n'.join(f'EXAMPLE {i + 1}: {text}' for i, text in enumerate(examples)) +
         '\n\nPitch five RADICALLY DIFFERENT, original premises spanning at least 3 distinct genres/tones '
         '(e.g. a bittersweet emotional gut-punch, an eerie horror/thriller twist, an ironic dark-comedy backfire, '
         'a surreal sci-fi/physics riddle, a high-stakes mystery). NEVER repeat the same template 5 times, NEVER '
         'clone the reference stories, and vary the second person (a boss, rival, sibling, best friend, stranger, '
         'teacher, neighbor, parent, etc.). Each field is ONE short sentence, not a story.\n'
         '- title: a catchy two-to-four-word title for this story, never "Pitch 1".\n'
         '- rule: "In this town, ..." ONE wild, specific, unforgettable rule with ONE clear meaning.\n'
         '- mark: how the rule shows on people on screen (maps to a floating number/word/timer over heads, a glowing '
         'footprint/shadow trail, or a colored glow/aura around people).\n'
         '- my_exception: what is weird, dangerous, funny, or tempting about my mark or situation.\n'
         '- other_person: one other person (any dynamic: best friend, boss, neighbor, rival, sibling, parent, etc.).\n'
         '- secret: what is really going on behind the scenes that I misunderstand at first.\n'
         '- what_they_secretly_gave_up: the concrete price, trap, gamble, double life, or consequence at stake (a '
         'secret debt/sacrifice paid for me, the danger/scheme they hid, or the exhausting catch I accidentally '
         'signed up for). Never vague platitudes like "they cared".\n'
         '- proof_i_find: the physical object, sign, badge, scar, or record I see at the reveal that snaps the truth '
         'into place on screen.\n'
         '- everyone_assumes: the obvious wrong way everyone (and I) reads the rule.\n'
         '- what_it_really_means: a SECOND, crystal-clear LITERAL reading of the rule\'s OWN WORDS that was true the '
         'whole time. Reuse the rule\'s key words.\n'
         '- twist: the reveal as it lands, so the viewer goes "NO WAY / oh, of course".\n'
         '- ending: a razor-sharp final image or punchline (devastating, chilling, or hilarious).\n'
         '- want: my immediate, concrete goal right now.\n'
         '- heart: what makes the story unforgettable underneath (the emotional sting, dread, or comedic irony).\n'
         '- wound: the fear, flaw, regret, or wrong belief driving my actions early on.\n'
         '- ritual: one odd repeating habit or pattern shown early whose real reason the twist exposes.\n'
         '- keepsake: one ordinary object shown early whose meaning flips upside down at the end.\n'
         '- line: the short spoken sentence in quotes at the reveal.\n\n' + TWIST_MECHANISM +
         '\n\n' + HIT_HARD + '\n\n'
         'Stay grounded in relatable human stories a viewer connects with in 2 seconds — ordinary neighborhoods, '
         'kitchens, schools, buses, bakeries, hospitals, jobs, families, friendships, and small secrets. NEVER invent '
         'sci-fi chambers, puzzle boxes, dials/valves/override codes, or gothic manors. Every word in a pitch must be '
         'simple, concrete, emotional, and crystal-clear to a 13-year-old. Keep only 2 talking leads plus background '
         'townspeople, and never reuse venues or props from already_used_places/props.' + cooldown_note},
        {'role': 'user', 'content': json.dumps({
            'creative_direction': idea or 'Surprise me with 5 wildly different, unforgettable original stories.',
            'optional_mood_hint': WORLD_SETTINGS.get(world, ''),
            'avoid_these_overused_rule_styles': list(blocked_styles),
            'already_made_do_not_repeat': recent,
            'already_pitched_this_time_do_something_different': pitched,
            'already_used_places_do_not_reuse': list(used_places),
            'already_used_props_do_not_reuse': list(used_props),
        }, ensure_ascii=False)},
    ], budget, required(Pitches.model_json_schema()), temperature=.95, predict=3500)
    return Pitches.model_validate(data).pitches


BENT = re.compile(r"\b(?:froze|frozen|freez\w*|paus\w*|stops? time|time (?:loop|travel)|already happened|hasn'?t "
                  r"happened yet|another (?:world|dimension)|curse\w*|glitch\w*|broken|malfunction\w*)\b", re.I)


SOFT = re.compile(r"\b(?:just|only|actually|really) (?:means?|meant|shows?|showed)\b|\bnot (?:sadness|anger|"
                  r"bad|danger)\b|\bremember\w*\b", re.I)
COST = re.compile(r"\b(?:gave|give|giving|gives|traded|trade|trading|paid|pay|paying|sold|sell|selling|took|take|"
                  r"taking|skipp\w*|lost|los\w*|spent|spend\w*|sacrific\w*|instead of|so (?:that )?I|for me|"
                  r"hid\w*|trap\w*|stole\w*|faked?|lied|debt\w*|hired|fired|killed?|died|dead|danger|escaped?|"
                  r"blew|bet|prison|arrest\w*|hunt\w*|target\w*|work(?:ed|ing)|shift|owed|scrub\w*|clean\w*)\b",
                  re.I)


def stem(word):
    return re.sub(r'(?:ing|ed|es|er|ly|s|e)$', '', word)[:5]


def content_words(text):
    return {stem(w) for w in re.findall(r'[a-z]{4,}', str(text).casefold()) if w not in STOP and w not in (
        'town', 'everyone', 'every', 'your', 'they', 'what', 'when', 'will', 'have', 'into', 'over', 'person')}


CREATIVE_MODEL = os.getenv('SHORTFORGE_STORY_MODEL', '')


def creative_model(fallback):
    """The model that invents and drafts the story.

    A dense model (every parameter used for every word) writes far better premises and prose than the fast
    mixture-of-experts writer, which stays in charge of judging, planning, quizzing and staging. Falls back to the
    fast writer when the dense model is not installed or SHORTFORGE_STORY_MODEL is empty.
    """
    if not CREATIVE_MODEL or CREATIVE_MODEL == fallback:
        return fallback
    try:
        with LOCAL_DIRECT.open(OLLAMA + '/api/tags', timeout=5) as response:
            names = {m.get('name') for m in json.loads(response.read()).get('models', [])}
    except (OSError, ValueError):
        return fallback
    return CREATIVE_MODEL if CREATIVE_MODEL in names else fallback


def repeats(p, recent):
    """A pitch whose rule is a near-copy of a story already made. The originality check at the end of writing
    would reject it anyway, after a full write; catching it here saves that whole attempt."""
    mine = content_words(p.rule)
    for item in recent:
        theirs = content_words(item.get('hook', ''))
        if theirs and len(mine & theirs) >= max(4, .5 * min(len(mine), len(theirs))):
            return item.get('title') or True
    return False


def pitch_problems(p):
    """Pitches whose truth bends the rule instead of rereading it."""
    problems = []
    truth = f'{p.what_it_really_means} {p.twist}'
    if len(content_words(p.rule) & content_words(truth)) < 2:
        problems.append('the truth does not reuse the rule\'s own words')
    if BENT.search(truth):
        problems.append('the truth bends the rule (freezing, pausing, curses or a broken mark)')
    if not re.search(r'number|digit|word|label|letter|footprint|footstep|trail|glow|aura|light|halo|shadow|'
                     r'timer|clock|tag|badge|ring|stamp|scar|symbol|sign|colou?r', p.mark, re.I):
        problems.append('the mark is not a visible label, trail, shadow or glow on people')
    if not all(str(getattr(p, k)).strip() for k in ('wound', 'ritual', 'keepsake', 'line')):
        problems.append('missing a wound, ritual, keepsake or line')
    if len(str(p.what_they_secretly_gave_up).split()) < 5 or not str(p.proof_i_find).strip():
        problems.append('no hidden cost the other person paid for me, or no proof of it on screen')
    if SOFT.search(f'{p.what_it_really_means} {p.twist} {p.what_they_secretly_gave_up}') and not COST.search(
            f'{p.what_they_secretly_gave_up} {p.twist}'):
        problems.append('a soft truth: it only means something nicer, nobody paid anything')
    if FANCY.search(f'{p.title} {p.rule} {p.mark} {p.secret} {p.twist} {p.proof_i_find} {p.what_they_secretly_gave_up}'):
        problems.append('uses complex sci-fi/fancy slop words instead of grounded everyday English')
    return problems


ANIME_JUDGE = ('You are a tough story editor for an anime-inspired shorts channel that only posts hits. Score each '
               'pitch from 1 to 10. one_simple_rule: can a ten-year-old repeat the power rule after hearing it once? '
               'hook: would you stop scrolling? personal_stakes: is someone I love in danger and is my worth on the '
               'line? twist_follows_from_rule: is the power reveal surprising AND planted by the early clue, with no '
               'new gift from nowhere? easy_to_follow: one power system, no extra rules. meaning: does the ending flip '
               'the wound, so the kid everyone laughed at matters? gut_punch: the hype and the feeling together, '
               'would you rewatch the reveal? Score 9-10 only if it hits as hard as a ripped, blank magic book turning '
               'out to hold the only sword that cuts through magic. A pitch that uses the anime\'s own characters, '
               'names or plot gets 2 for everything. problem: the biggest weakness in a few words.')


def judge(model, pitches, budget, anime=None):
    if anime:
        import anime_cloud as ac
        uid = ac.U.resolve(anime)
        if uid:
            pitches = [p for p in pitches if not ac.forbidden(ac.U.load_profile(uid), ' '.join(map(str,p.model_dump().values())))]
            if not pitches:
                raise ValueError('All pitches used barred names. Write original characters.')
    """A separate, cold read of the pitches. The writer is a poor judge of its own ideas in the same breath."""
    try:
        data = chat(model, [
            {'role': 'system', 'content': ANIME_JUDGE + anime_packet(anime) + ' Score zero for any hard rule violation or barred name.'} if anime else {'role': 'system', 'content':
             'You are a tough story editor for a viral animated shorts channel that only posts unforgettable hits '
             '(heartbreak, horror, sci-fi twists, and ironic comedy equally). Score each pitch from 1 to 10. '
             'one_simple_rule: can a ten-year-old repeat the rule after hearing it once? hook: would you stop '
             'scrolling in 2 seconds? personal_stakes: does the narrator have something huge, scary, or hilarious on '
             'the line? twist_follows_from_rule: is the twist surprising AND explained cleanly by the rule\'s literal '
             'words? easy_to_follow: no contradictions, no extra rules, no vague magic. meaning: does the ending hit '
             'emotionally, deliver a genuine chill, or snap shut with wicked ironic wit? gut_punch: would you rewatch '
             'it immediately or send it to a friend? Score 9-10 for ANY pitch that matches the impact of the best '
             'viral hits — whether emotional heartbreak, chilling horror reveal, or sharp ironic backfire — ONLY if '
             'it does NOT bend the rule (time freezing, curses, second rules) and is NOT a weak "noble liar / it just '
             'meant love" fluff twist. Reveal cleanly through a real-world proof_i_find (a death certificate, cleaning '
             'invoice, roadside cross, hospital bracelet, unlocked photo, or phone contact) — zero sci-fi machines, vials, '
             'canisters, or secret underground labs! A 12-year-old must understand the entire plot and feel the gut-punch, '
             'dread, or joke in one watch. Score 1-3 for ANY sci-fi gadget plot or vague "noble lie / it just meant love" '
             'fluff twist. problem: the biggest weakness in a few words.'
             '\nSOFT (4): "The blue glow never meant sadness, it just meant Mom was remembering me."\n'
             'PUNCH (10): Any twist with real teeth — sacrifice, horror reversal, or ironic trap — proved on screen by '
             'proof_i_find.\n\n' + TWIST_MECHANISM},
            {'role': 'user', 'content': json.dumps(
                [dict(index=i, **p.model_dump()) for i, p in enumerate(pitches)], ensure_ascii=False)},
        ], budget, required(Judging.model_json_schema()), temperature=.2, predict=1800, think=True)
        scores = Judging.model_validate(data).scores
    except (ValueError, KeyError, TypeError, RuntimeError, OSError):
        clean = [p for p in pitches if not (anime_problems if anime else pitch_problems)(p)]
        return (clean or pitches)[0]
    checks = anime_problems if anime else pitch_problems
    total = {s.index: s.one_simple_rule + s.hook + s.personal_stakes + 2 * s.twist_follows_from_rule +
             2 * s.easy_to_follow + 2 * s.meaning + 3 * s.gut_punch - 15 * len(checks(pitches[s.index]))
             for s in scores if 0 <= s.index < len(pitches)}
    if not total:
        clean = [p for p in pitches if not checks(p)]
        return (clean or pitches)[0]
    return pitches[max(total, key=total.get)]


PLAN_RULES = ('Plan the story before anyone writes it. ' + SHAPE + '''
- Use four to six DISTINCT places, in story order, each with a reason to go there; do not camp in the last place
  for half the story—split the ending across two or three places (or return home for the final beat).
- why_here: for every beat in a NEW place, the concrete thing from the previous beat that sends me there, like
  "the receipt in Dad's coat has the clinic's address". For a beat in the same place, write "still here".
- what_i_want: my goal in plain words. heart: what the story is really about; the last beat must land it.
- clue: one specific object or detail planted in the first half. clue_payoff: how that clue explains the twist.
  Mention the clue by name in an early beat and again in a late beat.
- Every beat is caused by the beat before it. Never "then I also went to" and never repeat the formula "I go to X
  because...". Show what makes me move and transition in natural action.
- Keep the rule exactly as stated: never add a second rule. If the pitch has a contradiction, fix it here.
- Use the pitch's wound, ritual, keepsake and line. Show the wound/goal early in beat 4 and the repeating ritual before
  beat 7. Plant one subtle visual clue of the hidden truth early. At the reveal I see proof_i_find with my own eyes
  and understand what_they_secretly_gave_up (the real price, trap, or twist); someone says the reveal line.
  The last beat shows the ritual or keepsake flipped, in a seen place, and lands the heart or punchline.

''' + HIT_HARD)


def outline_problems(plan):
    """Structure holes code can see: wandering, camping too long in one spot, unplanted clue, no heart."""
    problems = []
    places = list(dict.fromkeys(normalize(b.place) for b in plan.beats))
    if len(places) < 4 or len(places) > 6:
        problems.append(f'{len(places)} places is too many to follow. Merge them into four to six distinct places.'
                        if len(places) > 6 else f'{len(places)} places is too few. Use four to six distinct places.')
    run, run_place = 1, ''
    for i, (before, beat) in enumerate(zip(plan.beats, plan.beats[1:]), 2):
        same = normalize(beat.place) == normalize(before.place)
        if same:
            run = run + 1 if normalize(beat.place) == run_place else 2
            run_place = normalize(beat.place)
            if run == 4:
                problems.append(f'Too many beats in a row stay in {beat.place}. Split the scene or move to a new spot.')
        else:
            run, run_place = 1, ''
        if not same and (len(beat.why_here.split()) < 4 or re.search(r'still here', beat.why_here, re.I)):
            problems.append(f'Beat {i} moves to {beat.place} with no concrete reason from beat {i - 1}.')
    words = [w for w in re.findall(r'[a-z]{4,}', plan.clue.casefold()) if w not in ('that', 'with', 'from', 'this')]
    def mentions(beats):
        return any(w in f'{b.happens} {b.viewer_learns}'.casefold() for b in beats for w in words)
    half = len(plan.beats) // 2
    if not words or not mentions(plan.beats[:half]):
        problems.append('Plant the clue by name in the first half.')
    elif not mentions(plan.beats[-max(3, len(plan.beats) * 2 // 5):]):
        problems.append(f'The clue ({plan.clue}) never pays off. Bring it back to explain the twist.')
    if len(plan.heart.split()) < 4:
        problems.append('Say what the story is really about (heart) and make the last beat land it.')
    if len(plan.what_i_want.split()) < 3:
        problems.append('Say plainly what I want and what stands in the way.')
    return problems


ANIME_PLAN = '''
ANIME DRAMA: the clue is proof_i_find, planted by beat 5 and paid off at the reveal. The threat arrives by beat 7
and beats the other powers on screen, one beat each, then puts the other person in danger. The reveal beat shows my
power doing the impossible. Give the climax two or three beats of action. The last beat flips the wound in a place
we have seen. ''' + ANIME_HIT


def sanitize_outline(data):
    """Clamp oversized text fields and beat counts so minor model verbosity does not discard a valid outline."""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    for key, limit in (('narrator_age_and_situation', 160), ('rule_in_one_sentence', 220),
                       ('what_i_want', 200), ('heart', 200), ('clue', 120), ('clue_payoff', 220)):
        if key in out and out[key] is not None:
            out[key] = str(out[key]).strip()[:limit]
    if isinstance(out.get('beats'), list):
        beats = []
        for beat in out['beats'][:14]:
            if isinstance(beat, dict):
                item = dict(beat)
                for key, limit in (('place', 60), ('why_here', 200), ('happens', 240), ('viewer_learns', 200)):
                    if key in item and item[key] is not None:
                        item[key] = str(item[key]).strip()[:limit]
                beats.append(item)
        out['beats'] = beats
    return out


def _repair_outline(model, messages, plan, schema, budget):
    for _ in range(2):
        problems = outline_problems(plan)
        if not problems:
            return plan
        try:
            raw = chat(model, [*messages, {'role': 'assistant', 'content': plan.model_dump_json()},
                               {'role': 'user', 'content': 'Fix these problems in the plan and '
                                'return the whole plan again:\n- ' + '\n- '.join(problems)}],
                       budget, schema, temperature=.4, predict=2800)
            fixed = Outline.model_validate(sanitize_outline(raw))
        except (ValueError, KeyError, TypeError, RuntimeError, OSError):
            break
        if len(outline_problems(fixed)) >= len(problems):
            break
        plan = fixed
    return plan


def judge_outlines(model, plans, premise, budget, anime=None):
    """Weigh competing beat outlines cold with reasoning and pick the strongest causal arc."""
    if len(plans) == 1:
        return plans[0]
    try:
        data = chat(model, [
            {'role': 'system', 'content':
             'You are a sharp story architect weighing competing beat-by-beat outlines for the same premise. '
             'Score each outline 1 to 10 on: causal_drive (every move forced by what just happened, zero filler), '
             'clue_payoff (the clue is planted invisibly early and detonates cleanly at the twist), setting_variety '
             '(4 to 6 vivid, visually distinct places instead of generic stops), and impact (depth, meaning, '
             'emotional gut-punch, chill, or comedic punchline). Pick the outline that will make viewers stay until '
             'the last second.'},
            {'role': 'user', 'content': json.dumps({
                'premise': premise.model_dump(),
                'outlines': [dict(index=i, **p.model_dump()) for i, p in enumerate(plans)],
            }, ensure_ascii=False)},
        ], budget, required(OutlineJudging.model_json_schema()), temperature=.2, predict=1400, think=True)
        scores = OutlineJudging.model_validate(data).scores
    except (ValueError, KeyError, TypeError, RuntimeError, OSError):
        return min(plans, key=lambda p: len(outline_problems(p)))
    total = {
        s.index: 2 * s.causal_drive + 2 * s.clue_payoff + s.setting_variety + 3 * s.impact
        - 12 * len(outline_problems(plans[s.index]))
        for s in scores if 0 <= s.index < len(plans)
    }
    if not total:
        return min(plans, key=lambda p: len(outline_problems(p)))
    return plans[max(total, key=total.get)]


def outline(model, premise, budget, anime=None, world='', used_places=(), candidates=2):
    schema = required(Outline.model_json_schema())
    plans = []
    avoid_places = list(used_places)
    angles = (
        'Build a tight causal route prioritizing vivid visual clues and relentless momentum.',
        'Build a BOLDLY DIFFERENT route: invent distinct venues from round 1 and push a deeper emotional/dramatic '
        'or sharper ironic escalation.',
    )
    for idx in range(max(1, candidates)):
        messages = [{'role': 'system', 'content': PLAN_RULES + (ANIME_PLAN + anime_packet(anime) if anime else '')},
                    {'role': 'user', 'content': json.dumps({
                        **premise.model_dump(),
                        'world_setting': WORLD_SETTINGS.get(world, ''),
                        'places_to_avoid_reusing': avoid_places,
                        'structural_approach': angles[idx % len(angles)],
                    }, ensure_ascii=False)}]
        plan = None
        for attempt in range(2):
            try:
                temp = (.55 if idx == 0 else .80) - .15 * attempt
                raw = chat(model, messages, budget, schema, temperature=temp, predict=2800)
                plan = Outline.model_validate(sanitize_outline(raw))
                break
            except (ValueError, KeyError, TypeError, RuntimeError, OSError):
                if attempt and not plans:
                    raise
        if plan is not None:
            plan = _repair_outline(model, messages, plan, schema, budget)
            plans.append(plan)
            avoid_places = list(dict.fromkeys([*avoid_places, *(b.place for b in plan.beats)]))[-30:]
    return judge_outlines(model, plans, premise, budget, anime=anime)


def word_target(seconds):
    return round(seconds * 3.82)  # narration at 1.20x with tight cuts, safely clearing 0.90*duration floor on pass 1


def write_script(model, premise, plan, seconds, budget, examples, anime=None):
    words = word_target(seconds)
    script = chat(model, [
        {'role': 'system', 'content':
         STORY_RULES + ('\n\n' + ANIME_VOICE + '\n\n' + ANIME_HIT if anime else '') +
         '\n\nHere are stories at the quality and voice you must match:\n\n' +
         '\n\n'.join(f'STORY {i + 1}:\n{text}' for i, text in enumerate(examples))},
        {'role': 'user', 'content':
         f'Write the full story from this outline in {words - 25} to {words + 25} words. Tell it beat by beat in '
         'order. Keep every beat tight and high-retention (one or two punchy sentences per beat, never dwelling '
         'too long in one spot). When I move to a new place, let the viewer know why naturally through what I just '
         'saw or grabbed—vary transitions instead of repeating "I go/run to X because...". When the clue first '
         'appears, describe it clearly and show where I find or get it (never pull a receipt or note "from my '
         'pocket" unless an earlier line showed me grabbing or receiving it). Say what I '
         'want early. Show the wound/flaw in specific actions. Show the repeating ritual before the middle. At the reveal '
         'I see proof_i_find with my own eyes and grasp the real stakes or twist (what_they_secretly_gave_up); then the '
         'line is spoken in quotes. The last two sentences flip the ritual or keepsake, so the viewer FEELS the impact '
         '(heartbreak, dread, or ironic punchline) through action and image. Never write the heart or any life '
         'lesson, as a sentence: the last line is something I see, do or say. Say each thing ONCE: never repeat a '
         'phrase or a description. Show the truth through what we find, do and say; never explain it with "the rule '
         'says". Never reuse objects, places or lines from the example stories or rules (no attic, porch photo, '
         'hoodie or hospital bracelet unless the outline has them). Return only the story text.\n\n' +
         json.dumps({'title': premise.title, 'narrator': plan.narrator_age_and_situation,
                     'rule': plan.rule_in_one_sentence, 'what_i_want': plan.what_i_want,
                     'heart_feel_it_never_say_it': plan.heart,
                     'everyone_assumes': premise.everyone_assumes, 'what_it_really_means': premise.what_it_really_means,
                     'clue': plan.clue, 'clue_payoff': plan.clue_payoff, 'twist': premise.twist,
                     'wound': premise.wound, 'ritual': premise.ritual, 'keepsake': premise.keepsake,
                     'line_at_the_reveal': premise.line,
                     'what_they_secretly_gave_up': premise.what_they_secretly_gave_up,
                     'proof_i_find': premise.proof_i_find, 'threat': premise.threat,
                     'beats': [b.model_dump() for b in plan.beats]},
                    ensure_ascii=False)},
    ], budget, temperature=.8, predict=1300)
    return clean_script(script)


def critique(model, script, plan, budget):
    """Read as a first-time viewer with no outline and list what does not add up."""
    data = chat(model, [
        {'role': 'system', 'content':
         'You are watching this short for the first time. You only hear the narration. List up to six concrete '
         'problems that would confuse you or make you scroll away: a rule that changes or gains extra conditions, '
         'a person or object mentioned before it is explained, a jump to a new place without a reason, something '
         'that contradicts an earlier line, a twist that the rule does not explain, fancy or melodramatic wording '
         '("shameful secret", "fragile lie"), passive brooding with no visible action, or a slow opening. '
         'Quote the words involved. Return an empty list if it is genuinely clear and gripping.'},
        {'role': 'user', 'content': script},
    ], budget, Critique.model_json_schema(), temperature=.2, predict=900)
    return Critique.model_validate(data).problems


STOP = {'that', 'with', 'from', 'this', 'their', 'there', 'which', 'old', 'little', 'small'}
MORAL = re.compile(r"\bI (?:learned|realized that (?:love|family|sometimes))|\bthe (?:lesson|moral)\b|"
                   r"\bsometimes,? the\b|\bthat'?s what (?:love|family) (?:is|means)\b", re.I)
UNCLEAR = re.compile(r'not said|unclear|unknown|not sure|no idea|never (?:said|explained)|^\W*n/?a\W*$|^\W*$', re.I)


ECHO = re.compile(r'not said"? if|confusing_moments|places:|in order, and why|in your own words', re.I)


def logic_check(model, script, premise, budget):
    """Catch a story that contradicts its own rule, which wording checks and the viewer quiz both miss.

    Seen live: white footprints were set up as "no burden", then the ending said white was the heaviest burden of
    all, and a magic key appeared to explain it.
    """
    try:
        found = Gaps.model_validate(chat(model, [
            {'role': 'system', 'content':
             'You check the logic of a short story whose whole point is one town rule. Read it slowly. List every '
             'place where (1) a line contradicts the rule as first stated, (2) the mark means one thing early and '
             'the opposite later, (3) a number or mark moves the wrong way or changes value with no cause (it '
             'says 8, then 9; it should rise but drops), (4) the painful belief does not actually hurt (a mark '
             'everyone would want is no wound), (5) the truth needs a power, object or rule the opening never set '
             'or (6) an example, workaround or clue defies simple physical logic (like tinted glasses hiding a '
             'body glow, or a clue appearing in my pocket with no earlier line showing where I got it), or (7) numbers, '
             'dates, durations, or arithmetic are wrong or contradict each other (like saying "365 days" is "ten '
             'years", or "ten years" turns out to be "ten seconds"), or the plot invents a sci-fi gadget/contraption '
             '(like a battery pack capturing glowing bubbles). For each, quote the line and say how to fix it so '
             'everything holds up physically and follows ordinary math and the rule\'s own words. Return an empty list '
             'if the logic holds.'},
            {'role': 'user', 'content': json.dumps({'rule': premise.rule, 'intended_truth':
                                                    premise.what_it_really_means, 'story': script},
                                                   ensure_ascii=False)},
        ], budget, required(Gaps.model_json_schema()), temperature=.1, predict=900))
    except (ValueError, KeyError, TypeError):
        return []
    return [f'Logic: {fix}' for fix in found.fixes[:3]]


def comprehension(model, script, plan, premise, budget):
    """Quiz a fresh first-time viewer on the narration alone, then turn every gap into a fix.

    This measures whether someone scrolling can follow the story, instead of asking a critic for opinions.
    """
    quiz = ViewerQuiz.model_validate(chat(model, [
        {'role': 'system', 'content':
         'You just watched this short video once. You only know what the narration says. Answer each question in a '
         'few plain words using only the story. If the story never says it or you could not tell, answer exactly '
         '"not said". Do not guess, do not fill gaps. Each field\'s description is its question.'},
        {'role': 'user', 'content': script},
    ], budget, required(ViewerQuiz.model_json_schema()), temperature=.1, predict=1400))
    problems = []
    for field, what, fix in (
            ('rule', 'what the town rule is', 'State the rule plainly in the first sentence.'),
            ('what_is_different_about_me', 'what is different about me', 'Say plainly what is different about me.'),
            ('other_person_and_who_they_are_to_me', 'who the other person is', 'Name them and say who they are to me.'),
            ('what_i_want', 'what I want', 'Say what I want early, in one plain sentence.'),
            ('the_clue_and_what_it_meant', 'what the clue was', 'Show the clue clearly and bring it back at the end.'),
            ('what_i_believed_before_the_truth', 'what I wrongly believed',
             f'Show the wound plainly early on: {premise.wound}'),
            ('what_the_other_person_did_for_me', 'what the other person did for me',
             'At the reveal, make plain what they were quietly doing for me, and have them say it in quotes.'),
            ('how_the_twist_connects_to_the_rule', 'how the twist connects to the rule',
             'Spell out in one plain sentence how the twist follows from the rule.'),
            ('how_the_ending_made_me_feel', 'what the ending meant', f'Land the heart at the end: {plan.heart}')):
        answer = getattr(quiz, field)
        if ECHO.search(answer):
            continue  # the quiz model repeated its instructions; that says nothing about the story
        if UNCLEAR.search(answer):
            problems.append(f'A first-time viewer could not tell {what}. {fix}')
    for place in quiz.places:
        if UNCLEAR.search(place.why_i_went):
            problems.append(f'A first-time viewer did not know why I went to {place.place}. Give the reason in the '
                            'same sentence, caused by what I just found.')
    problems += [f'A first-time viewer got lost here: {moment}' for moment in quiz.confusing_moments[:3]]
    try:
        gaps = Gaps.model_validate(chat(model, [
            {'role': 'system', 'content':
             'Compare what the writer intended with what a first-time viewer understood after one watch. For each '
             'important difference, write one specific instruction to the writer that quotes the line to change. '
             'Ignore small wording differences. Also judge the hit: if the ending would not make a viewer feel the '
             'heart hard, say exactly which line to make plainer, quieter or more specific. Return an empty list only '
             'if the viewer got the rule, my exception, what I want, the twist and how it follows from the rule, and '
             'felt the intended heart.'},
            {'role': 'user', 'content': json.dumps({
                'intended': {'rule': plan.rule_in_one_sentence, 'exception': premise.my_exception,
                             'other_person': premise.other_person, 'what_i_want': plan.what_i_want,
                             'clue_payoff': plan.clue_payoff, 'twist': premise.twist, 'heart': plan.heart,
                'wound': premise.wound, 'ritual': premise.ritual, 'keepsake': premise.keepsake},
                'viewer_understood': quiz.model_dump()}, ensure_ascii=False)},
        ], budget, required(Gaps.model_json_schema()), temperature=.2, predict=900))
        problems += logic_check(model, script, premise, budget)
        problems += gaps.fixes
    except (ValueError, KeyError, TypeError):
        pass
    return list(dict.fromkeys(problems)), quiz


EXPLAINS = re.compile(r"\bthe rule (?:says|said|means|meant)\b|\bisn'?t a metaphor\b|\bliterally means\b", re.I)
# Words no teenager says out loud + sci-fi/puzzle-box slop jargon that destroys grounded clarity.
FANCY = re.compile(r"\b(?:unadulterated|saturated|opaque|profound(?:ly)?|solemn(?:ly)?|gaze[ds]?|gazing|beneath|"
                   r"upon|whilst|amidst|amongst|linger(?:s|ed|ing)?|radiat(?:e|es|ed|ing)|crimson|azure|visage|"
                   r"murmur(?:s|ed)?|palpable|ethereal|luminous|melancholy|desolate|ominous|enigmatic|solace|"
                   r"tapestry|symphony|testament|cascad(?:e|es|ed|ing)|resonat(?:e|es|ed|ing)|gossamer|labyrinth\w*|"
                   r"temporal|uncontained|mimick?(?:s|ed|ing)?|traverse[ds]?|ascend(?:s|ed)?|descend(?:s|ed)?|"
                   r"beckon(?:s|ed)?|whispers of|clutch(?:es|ed)?|bestow\w*|perhaps|indeed|thus|hence|wherein|"
                   r"behold|ere|nigh|o'er|alas|serene|tranquil|somber|sombre|forlorn|weary|vigil|reverie|"
                   r"countenance|eyes? glisten\w*|heart (?:swells|aches)|time stood still|deafening silence|"
                   r"shameful secret|fragile lie|dark secret|great violence|"
                   r"scriptorium|calibration|micro-?sprocket|override code|pressure valve|cooling vats?|conduit|"
                   r"diagnostic terminal|tissue death|resonance chamber|echo bazaar|prism archives?|obsidian city|"
                   r"servants'? pantry|fog-?shrouded|tether|effervescent|unburdened|furtive|magnetized|diluting|"
                   r"persona|canister|suppressed|charcoal-?gray|microchip|laboratory|serum|protocol|specimen|"
                   r"calibration|valve|larynx|cumulative|deletion|battery pack|radio tower|lead-?lined|"
                   r"frequency|decibel|transmitter|amplitude|acoustic|counterweight|soundproof\w*|residue)\b",
                   re.I)


def voice_problems(script):
    """Wording a real teenager would not say out loud: fancy words, sci-fi slop jargon, and long written sentences."""
    problems = []
    fancy = list(dict.fromkeys(m.casefold() for m in FANCY.findall(script)))
    if fancy:
        problems.append('use plain everyday words a 13-year-old says out loud instead of complex/sci-fi words: '
                        + ', '.join(fancy[:6]))
    spoken = re.sub(r'["“][^"”]*["”]', '', script)
    sentences = [s for s in re.split(r'(?<=[.!?])\s+', spoken) if len(s.split()) > 2]
    if sentences and sum(len(s.split()) for s in sentences) / len(sentences) > 13:
        problems.append('the sentences sound written, not spoken: break them into crisp, punchy lines under 12 words, '
                        'like someone talking to a friend')
    return problems
EXAMPLE_GRAMS = None
# The birthday story's wound details, which drafts paraphrase past the five-word check ("I avoid bikes and eat lunch
# alone" in story eight).
SIGNATURE = re.compile(r"\b(?:no|avoid\w*|never ride|without) (?:\w+ )?bikes?\b|\bsleepovers?\b|\b(?:eat|ate|eating) "
                       r"(?:my )?lunch alone\b|\bporch from her photo\b", re.I)


def grams(text, size=5):
    plain = re.findall(r"[a-z']+", text.casefold())
    return {' '.join(plain[i:i + size]) for i in range(len(plain) - size + 1)}


def borrowed(script):
    """A five-word phrase lifted from the example stories or the craft notes in our prompts."""
    global EXAMPLE_GRAMS
    if EXAMPLE_GRAMS is None:
        EXAMPLE_GRAMS = grams(' '.join([HIT_HARD, TWIST_MECHANISM, *reference_examples()])) - grams(
            STORY_RULES + ' a number floating over their heads. a number floating over their head. a word floating '
            'over every head. glowing footprints everywhere they walk. a colored glow around every person.')
    opening = re.split(r'(?<=[.!?])\s+', script.strip(), maxsplit=1)
    plain = re.findall(r"[a-z']+", opening[-1].casefold())  # the rule sentence may echo an example's wording
    for i in range(len(plain) - 4):
        gram = ' '.join(plain[i:i + 5])
        if gram in EXAMPLE_GRAMS and not gram.startswith(('in this town', 'i want to', 'i need to')):
            return gram
    return ''


def story_checks(script, premise):
    """Clarity problems that code can see for certain, added to the critic's list."""
    problems = []
    if leak := LEAK.search(script):
        problems.append(f'remove planning words from the narration, like "{leak[0]}"; just tell what happens')
    words = script.split()
    early = ' '.join(words[:max(40, len(words) * 3 // 10)]).casefold()
    other = re.sub(r'[^a-z ]', ' ', str(premise.other_person).casefold())
    names = [w for w in other.split() if w in ('mom', 'dad', 'mother', 'father', 'grandma', 'grandmother', 'grandpa',
                                                'grandfather', 'sister', 'brother', 'aunt', 'uncle', 'teacher', 'friend', 'neighbor')]
    names += re.findall(r'\b[A-Z][a-z]{2,}\b', str(premise.other_person))
    aliases = {'mom': 'mother', 'mother': 'mom', 'dad': 'father', 'father': 'dad',
               'grandma': 'grandmother', 'grandmother': 'grandma', 'grandpa': 'grandfather', 'grandfather': 'grandpa'}
    names = [n.casefold() for n in names if n.casefold() not in ('in', 'the', 'my', 'whose', 'who')]
    names += [aliases[n] for n in list(names) if n in aliases]
    if names and not any(re.search(rf'\b{re.escape(n)}\b', early) for n in names):
        problems.append(f'a person mentioned before they are explained: introduce {premise.other_person.split(",")[0]} '
                        'by name in the first quarter, with one line about who they are to me')
    if META.search(script):
        problems.append('talking about the story itself: remove any line that says "the twist" or "this story"')
    seen, repeated = set(), []
    plain = re.findall(r"[a-z']+", script.casefold())
    for i in range(len(plain) - 6):
        gram = ' '.join(plain[i:i + 7])
        if gram in seen and not repeated:
            repeated.append(gram)
        seen.add(gram)
    if repeated:
        problems.append(f'say this only once, then refer to it in a few words: "{repeated[0]}"')
    else:
        seen_lines = set()
        for sent in re.split(r'(?<=[.!?])\s+', script.strip()):
            key = sent.strip().casefold()
            if len(key.split()) >= 2 and key in seen_lines:
                problems.append(f'say each line only once instead of repeating: "{sent.strip()}"')
                break
            if key:
                seen_lines.add(key)
    if copied := borrowed(script) or (SIGNATURE.search(script) or [''])[0]:
        problems.append(f'this comes from an example story, not ours; replace it with something from our story: '
                        f'"{copied}"')
    if len(re.findall(r'\bI (?:go|run|walk|head|rush|hurry) to [^.,!?]{2,40}\bbecause\b', script, re.I)) >= 2:
        problems.append('do not repeat the same "I go/run to [place] because..." formula; show what I see or grab and move naturally')
    if explained := EXPLAINS.search(script):
        problems.append(f'do not explain the twist ("{explained[0]}"); show it through what we find and what the '
                        'other person says')
    problems += voice_problems(script)
    late = ' '.join(words[len(words) * 3 // 5:])
    line, keepsake = (getattr(premise, k, '') for k in ('line', 'keepsake'))
    line, keepsake = (v if isinstance(v, str) else '' for v in (line, keepsake))
    if line and not re.search(r'["\u201c][^"\u201d]{6,}["\u201d]', late):
        problems.append(f'at the reveal the other person must say something out loud in quotes, like: "{line}"')
    keep = [w for w in re.findall(r'[a-z]{4,}', keepsake.casefold()) if w not in STOP]
    if keep:
        start, end = ' '.join(words[:len(words) // 2]).casefold(), ' '.join(words[len(words) * 3 // 4:]).casefold()
        if not any(w in start for w in keep):
            problems.append(f'show the {keepsake} early, in the first half, so it can matter at the end')
        elif not any(w in end for w in keep):
            problems.append(f'bring the {keepsake} back in the last lines; its meaning should flip')
    last = (re.split(r'(?<=[.!?])\s+', script.strip()) or [''])[-1]
    people = re.search(r"\b(?:I|I'm|I've|me|my|we|us|our|he|she|his|her|him|they|their|you|your|Dad|Mom|"
                       r"[A-Z][a-z]+)\b", last.replace(last[:1], '', 1) if last[:1].isupper() else last)
    heart = getattr(premise, 'heart', '')
    pasted = isinstance(heart, str) and len(content_words(heart)) >= 3 and \
        len(content_words(heart) & content_words(last)) >= .6 * len(content_words(heart))
    if MORAL.search(' '.join(words[-45:])) or pasted or (len(last.split()) > 5 and not people):
        problems.append(f'the ending states a lesson ("{last[:90]}"); end on something I see, do or say instead')
    return problems


def revise(model, script, plan, problems, seconds, budget):
    words = word_target(seconds)
    revised = chat(model, [
        {'role': 'system', 'content': STORY_RULES},
        {'role': 'user', 'content':
         f'Rewrite this story to fix every problem listed. Write each sentence fresh and say each thing once; do '
         'not paste the suggested lines in beside the old ones. When something is mentioned before it is explained, '
         'introduce it earlier with one plain sentence. When I jump to a new place, say in the same sentence why I '
         'go there. Do not add new places, people or objects, and keep the opening examples. '
         f'The ending must make the viewer feel this without ever saying it: {plan.heart} '
         f'Keep the rule exactly as: {plan.rule_in_one_sentence} '
         f'Keep the twist and the ending. Keep it between {words - 25} and {words + 25} words. Return only the '
         'full story text.\n\nPROBLEMS:\n- ' + '\n- '.join(problems) + f'\n\nSTORY:\n{script}'},
    ], budget, temperature=.5, predict=1300)
    cleaned = clean_script(revised)
    return cleaned if len(cleaned.split()) >= max(50, len(script.split()) // 2) else script


class PruneIndices(BaseModel):
    model_config = ConfigDict(extra='forbid')

    drop_indices: list[int]


def _prune_to_budget(model, best, words, min_words, max_words, budget):
    sentences = [s.strip() for s in re.split(r'(?:(?<=[.!?])|(?<=[.!?]["”’\']))\s+(?=["“A-Z0-9])', best.strip()) if s.strip()]
    if len(sentences) <= 6 or len(best.split()) <= max_words:
        return best
    protected = {0, len(sentences) - 2, len(sentences) - 1}
    protected |= {i for i, s in enumerate(sentences) if '"' in s or '“' in s or 'in this town' in s.casefold()}
    removable = [i for i in range(len(sentences)) if i not in protected]
    need_cut = len(best.split()) - words
    if removable and model:
        try:
            numbered = [{'i': i, 'words': len(s.split()), 'protected': i in protected, 'text': s}
                        for i, s in enumerate(sentences)]
            data = chat(model, [
                {'role': 'system', 'content':
                 'Trim this script cleanly to hit the spoken word budget. Pick ONLY index numbers i (where protected is '
                 'false) that add repetitive mood/description without removing any plot point, clue, place transition, '
                 'or reveal. Never pick protected lines.'},
                {'role': 'user', 'content': json.dumps({
                    'cut_about_words': need_cut, 'sentences': numbered}, ensure_ascii=False)},
            ], budget, required(PruneIndices.model_json_schema()), temperature=.1, predict=400)
            chosen = [i for i in PruneIndices.model_validate(data).drop_indices if i in removable]
        except (ValueError, KeyError, TypeError, RuntimeError, OSError):
            chosen = []
    else:
        chosen = []
    kept = list(range(len(sentences)))
    total_w = sum(len(sentences[i].split()) for i in kept)
    for idx in chosen:
        if total_w <= max_words:
            break
        w = len(sentences[idx].split())
        if total_w - w >= min_words * .9:
            kept.remove(idx)
            total_w -= w
    # Deterministic fallback if LLM selection left too many redundant lines: trim non-protected mood/brooding lines
    if total_w > max_words:
        ranked = sorted([i for i in kept if i in removable],
                        key=lambda i: (1 if re.search(r'\b(?:feel|look|air|wind|eyes|breath|silence)\b', sentences[i], re.I) else 0,
                                       len(sentences[i].split())), reverse=True)
        for idx in ranked:
            if total_w <= max_words:
                break
            w = len(sentences[idx].split())
            if total_w - w >= min_words * .88:
                kept.remove(idx)
                total_w -= w
    return ' '.join(sentences[i] for i in kept)


def fit_length(model, script, seconds, budget):
    words = word_target(seconds)
    min_words = round(words * (.93 if seconds >= 120 else .82))
    max_words = round(words * 1.07)
    best = script
    for attempt in range(4):  # keep trimming until safely inside the TTS duration cap so runtime never overflows
        count = len(best.split())
        if min_words <= count <= max_words:
            break
        direction = (f'It is {count} words, which is TOO LONG. Cut at least {count - words} words strictly by '
                     f'shortening wordy lines and merging sentences, keeping the dialogue and every plot point. '
                     f'Target {words} words (strict maximum {max_words} words),' if count > max_words else
                     f'It is {count} words. Expand it by about {words - count} words with concrete actions and '
                     'reactions, not new plot,')
        resized = clean_script(chat(model, [
            {'role': 'system', 'content': STORY_RULES},
            {'role': 'user', 'content':
             f'{direction} aim for {words} words. Keep the rule, the twist and the last line. '
             f'Return only the story text.\n\n{best}'},
        ], budget, temperature=.3 if count > max_words else .4, predict=1300))
        new_count = len(resized.split())
        if new_count < 50:
            break
        if count > max_words:
            if new_count < count and new_count >= min_words * .78:
                best = resized
            elif attempt >= 2:
                break
        else:
            in_range = min_words <= new_count <= max_words
            if not in_range and abs(new_count - words) >= abs(count - words):
                break
            best = resized
    if len(best.split()) > max_words:
        best = _prune_to_budget(model, best, words, min_words, max_words, budget)
    return best


META = re.compile(r"\b(?:the|a|plot|this) twist\b|\blittle did i know\b|\bthis story\b", re.I)
# Outline wording the model sometimes reads aloud: "Dad is the other important person." "The discovery."
LEAK = re.compile(r"other important person|\bstarts? the mystery\b|\bthe truth that makes\b|mean something new|"
                  r"\bthe opening rule\b|\bbeat \d+\b|\bthe keepsake\b|\bnamed (?:Dad|Mom)\b", re.I)
LABEL_ONLY = re.compile(r"^\W*(?:the )?(?:discovery|reveal|twist|ending|truth|wound|ritual|mystery|climax)\W*$", re.I)


def drop_scaffold(sentence):
    head, colon, rest = sentence.partition(':')
    if colon and rest.strip() and LEAK.search(head):
        sentence = rest.strip()
        sentence = sentence[:1].upper() + sentence[1:]
    return '' if LEAK.search(sentence) or LABEL_ONLY.match(sentence) else sentence


PLAIN_REPLACEMENTS = (
    (r'\bbeneath\b', 'under'), (r'\bwhilst\b', 'while'), (r'\bupon\b', 'on'), (r'\bamongst\b', 'among'),
    (r'\bamidst\b', 'in'), (r'\bcrimson\b', 'red'), (r'\bazure\b', 'blue'), (r'\bperhaps\b', 'maybe'),
    (r'\bindeed\b', 'really'), (r'\bgazed\b', 'stared'), (r'\bgazing\b', 'staring'), (r'\bvisage\b', 'face'),
    (r'\bmurmured\b', 'whispered'), (r'\bmurmur\b', 'whisper'), (r'\blingered\b', 'stayed'), (r'\blinger\b', 'stay'),
)


def clean_script(text):
    text = re.sub(r'^\s*(?:#+.*|\*\*.*?\*\*|title:.*|story:?)\s*$', '', text, flags=re.I | re.M)
    text = re.sub(r'\[[^\]]*\]|\([^)]*(?:camera|shot|scene|music|pause)[^)]*\)', '', text, flags=re.I)
    text = text.replace('**', '').replace('*', '').replace('—', ', ').replace('–', ', ')
    for pat, sub in PLAIN_REPLACEMENTS:
        text = re.sub(pat, sub, text, flags=re.I)
    sentences = [drop_scaffold(x) for x in re.split(r'(?<=[.!?])\s+', text)]
    text = ' '.join(x for x in sentences if x and not META.search(x))
    text = re.sub(r'\s+', ' ', text).strip()
    if not text:
        return ''
    text = re.sub(r'^In this town,?\s+in this (?:[a-z]+\s+){0,2}(?:town|city|village|world),?\s*',
                  'In this town, ', text, flags=re.I)
    if not re.match(r'in this town\b', text, re.I):
        match = re.search(r'in this town\b', text, re.I)
        text = text[match.start():] if match and match.start() < 200 else 'In this town, ' + text[0].lower() + text[1:]
    return text


def split_beats(script, seconds):
    """Cut the narration into spoken beats of about one sentence each, keeping closing quotes together."""
    sentences = [s.strip() for s in re.split(r'(?:(?<=[.!?])|(?<=[.!?]["”’\']))\s+(?=["“A-Z0-9])', script) if s.strip()]
    pieces = []
    for sentence in sentences:
        words = sentence.split()
        while len(words) > 18 or len(' '.join(words)) > 180:
            text = ' '.join(words)
            cut = max((m.end() for m in re.finditer(r'[,;:]\s', text)
                       if 6 <= len(text[:m.end()].split()) <= 16 and m.end() <= 180), default=0)
            if cut:
                head = text[:cut].split()
            else:
                end = min(len(words), 15)
                while end > 1 and len(' '.join(words[:end])) > 180:
                    end -= 1
                head = words[:end]
            pieces.append(' '.join(head))
            words = words[len(head):]
        if words:
            pieces.append(' '.join(words))
    limit = 39
    target = min(limit, max(round(seconds / 3.2), 14))
    beats = list(pieces)
    # Deduplicate identical short lines deterministically so Episode.check_coverage never rejects them.
    changed = True
    while changed:
        changed = False
        seen = {}
        for idx, b in enumerate(beats):
            key = b.casefold()
            if key in seen:
                for pair in ((idx, idx + 1), (idx - 1, idx)):
                    a, c = pair
                    if 0 <= a and c < len(beats):
                        merged = beats[a] + ' ' + beats[c]
                        if len(merged.split()) <= 29 and len(merged) <= 188:
                            beats[a:c + 1] = [merged]
                            changed = True
                            break
                if changed:
                    break
            seen[key] = idx
    while len(beats) > target or any(len(b.split()) < 4 for b in beats[1:]):
        lengths = [len(b.split()) for b in beats]
        max_w = 22 if len(beats) <= limit else 29
        candidates = [i for i in range(len(beats) - 1)
                      if lengths[i] + lengths[i + 1] <= max_w and len(beats[i]) + 1 + len(beats[i + 1]) <= 188]
        best = min(candidates, key=lambda i: lengths[i] + lengths[i + 1], default=None)
        if best is None:
            break
        beats[best:best + 2] = [beats[best] + ' ' + beats[best + 1]]
    while len(beats) > limit:
        lengths = [len(b.split()) for b in beats]
        candidates = [i for i in range(len(beats) - 1)
                      if lengths[i] + lengths[i + 1] <= 29 and len(beats[i]) + 1 + len(beats[i + 1]) <= 188]
        best = min(candidates, key=lambda i: lengths[i] + lengths[i + 1], default=None)
        if best is None:
            break
        beats[best:best + 2] = [beats[best] + ' ' + beats[best + 1]]
    if len(beats) > limit:
        raise StoryValidationError(f'The story needs {len(beats)} shots. Shorten it to fit {limit}.')
    return beats


ANIME_PRODUCE = ('\n- ANIME DRAMA: rule kind is aura. Each person glows in the color of their power. left is my '
                 'useless-looking power (black if it looks empty or dark), right is the other person\'s power, '
                 'crowd is a common power, changed is my real power at the reveal. The hero_prop is the object '
                 'tied to my power (a book, a sword, gloves). Sets are places in this anime-style world: a town '
                 'square, a training ground, a castle hall, a forest, a ruined street.')


def produce(model, script, premise, budget, places=(), anime=None, world='', used_places=(), used_props=()):
    data = chat(model, [
        {'role': 'system', 'content':
         'You are the production designer for a short animated film made of blocky toy-like 3D characters. '
         'Read the story and design it.\n'
         '- lead is the narrator (left). other is the one other person on screen (right). Use a short name or '
         'what they are called in the story, like Dad or Ava.\n'
         '- rule shows the town rule on screen. kind label floats text over heads: text is up to 7 capital letters '
         'or digits, like 0, 1, 3D, LIAR, 99%, SILENT. kind trail leaves glowing footprints in the color. kind aura puts a '
         'colored glow around each person. Valid colors: red, blue, green, gold, yellow, orange, pink, cyan, white, '
         'violet, black — ALWAYS match the EXACT color word named in the story (e.g. if the story says yellow glow, '
         'use yellow, never red!). crowd is what ordinary townspeople show, left is the narrator, right is '
         'the other person, changed is what the twist reveals when someone\'s mark changes.\n'
         '- cast_look gives the two people contrasting silhouettes (curls, cap, swept, long, beanie, ponytail, hood, '
         'bun, bob, mohawk, fedora, spiky) and contrasting jacket colors suited to their personalities.\n'
         '- sets are the six to eight main places in the story, in story order, slots set_1 upward. Always include BOTH '
         'distinct outdoor public places mentioned or implied (town crosswalk, city park, bus stop, main street) AND '
         'specific indoor spaces (our kitchen, bakery counter, clinic desk, bedroom) so outdoor lines NEVER render indoors. '
         'Never reuse place names from already_used_places_do_not_reuse. Pick interior or '
         'exterior, vary floor, wall color, backdrop and mood across sets, and choose 4 to 7 pieces that make each '
         'spot instantly recognizable. Put the most important piece at center or back_center. Every set must look distinct.\n'
         '- hero_prop is the one small object the story turns on, something never reused from already_used_props.' +
         (ANIME_PRODUCE if anime else '')},
        {'role': 'user', 'content': json.dumps({'premise': premise.model_dump(), 'story': script,
                                                'world_setting': WORLD_SETTINGS.get(world, ''),
                                                'the_rule_mark_must_show': premise.mark,
                                                'places_in_story_order': places,
                                                'already_used_places_do_not_reuse': list(used_places),
                                                'already_used_props_do_not_reuse': list(used_props)},
                                               ensure_ascii=False)},
    ], budget, Production.model_json_schema(), temperature=.5, predict=3600)
    return Production.model_validate(sanitize_production(
        data, 'a glow around everyone' if anime else f'{premise.rule} {premise.mark}',
        script=script, premise=premise))


def caps(value, limit, allowed=r"[^A-Z0-9 '!?&.-]"):
    return re.sub(allowed, '', str(value or '').upper())[:limit].strip()


FILLERS = {'interior': ('floor_lamp', 'potted_plant', 'bookshelf'), 'exterior': ('streetlamp', 'signpost', 'rock')}
ROOM_FILLERS = (  # what fills out a room or yard when extra background is needed
    (r'desert|dune|oasis|canyon|mesa|badland|quarry', ('rock', 'signpost', 'lantern')),
    (r'neon|arcade|night market|cyber|ramen|retro|jazz', ('neon_sign', 'streetlamp', 'bar_counter')),
    (r'harbou?r|dock|pier|shipyard|wharf|lighthouse|ferry', ('lantern', 'barrel', 'boat')),
    (r'observatory|planetarium|radio|radar|clock|tower|lab', ('gear_wheel', 'control_panel', 'hourglass')),
    (r'stage|theater|concert|piano|music|studio', ('piano', 'stage_mic', 'mirror')),
    (r'school bus|city bus|\bbus\b|transit car|subway car', ('bus_seat_row', 'bus_driver_cab', 'window', 'handrail')),
    (r'cafeteria|lunchroom|canteen', ('cafeteria_table', 'serving_counter', 'wall_clock', 'door')),
    (r'bakery|patisserie|donut|pastry', ('pastry_case', 'bar_counter', 'table', 'window')),
    (r'lighthouse|stairwell|beacon|watchtower', ('spiral_stairs', 'lantern', 'window', 'barrel')),
    (r'crosswalk|intersection', ('crosswalk_stripe', 'traffic_light', 'streetlamp', 'car')),
    (r'studio|loft|apartment|condo|flat', ('sofa', 'window', 'desk', 'floor_lamp')),
    (r'atrium|memorial|monument|gallery|exhibit|auditorium', ('statue', 'pillar', 'bench', 'lantern')),
    (r'balcony|terrace|overlook|catwalk|bridge|overpass', ('bench', 'fence', 'lantern', 'streetlamp')),
    (r'hallway|corridor|elevator|stairwell|foyer', ('door', 'picture_frame', 'floor_lamp', 'wall_clock')),
    (r'greenhouse|aquarium|reef|coral|gardens?', ('aquarium', 'potted_plant', 'gazebo')),
    (r'armou?ry|arsenal|dojo|temple|shrine|castle|throne|arena|guild|barracks|great hall|training|keep\b|chapel|'
     r'fortress|palace|vault', ('pillar', 'banner', 'lantern')),
    (r'basement|cellar|garage|workshop|storage|bunker|boiler|shed|warehouse|factory', ('boxes', 'crate', 'barrel')),
    (r'school|class|office|archive|records|library|headquarters|station|lab', ('bookshelf', 'filing_cabinet',
                                                                               'wall_clock')),
    (r'kitchen|bakery|diner|caf|restaurant', ('wall_clock', 'potted_plant', 'chair')),
    (r'scrap|junk|salvage|dump|landfill|factory|industrial', ('barrel', 'tire_stack', 'crate')),
    (r'battle|ruin|crater|wreck|monster|attack|destroy|war\b|fight', ('rubble', 'barrel', 'streetlamp')),
    (r'gate|wall|courtyard|academy|fortress|castle', ('banner', 'lantern', 'stone_wall')),
    (r'forest|wood|trail|camp|mountain|cliff|peak', ('rock', 'pine_tree', 'bush')),
    (r'beach|lake|dock|harbou?r|pier|sea|shore', ('rock', 'bench', 'signpost')),
    (r'city|downtown|alley|subway|metro|mall', ('streetlamp', 'vending_machine', 'bench')),
)
PLACE_KIT = (
    (r'school bus|city bus|\bbus\b|transit car|subway car', ('bus_seat_row', 'bus_driver_cab', 'window', 'handrail')),
    (r'cafeteria|lunchroom|canteen', ('cafeteria_table', 'serving_counter', 'wall_clock', 'door')),
    (r'bakery|patisserie|donut|pastry', ('pastry_case', 'bar_counter', 'table', 'window')),
    (r'lighthouse|stairwell|beacon|watchtower', ('spiral_stairs', 'lantern', 'window', 'barrel')),
    (r'crosswalk|intersection', ('crosswalk_stripe', 'traffic_light', 'streetlamp', 'car')),
    (r'studio|loft|apartment|condo|flat', ('sofa', 'window', 'desk', 'floor_lamp')),
    (r'atrium|memorial|monument|gallery|exhibit|auditorium', ('statue', 'pillar', 'bench', 'lantern')),
    (r'balcony|terrace|overlook|catwalk|bridge|overpass', ('bench', 'fence', 'lantern', 'streetlamp')),
    (r'hallway|corridor|elevator|stairwell|foyer', ('door', 'picture_frame', 'floor_lamp', 'wall_clock')),
    (r'scrap|junk|salvage|dump|landfill', ('scrap_pile', 'tire_stack', 'barrel', 'crate')),
    (r'training|dojo|sparring|practice|drill|arena', ('training_dummy', 'weapon_rack', 'banner', 'pillar')),
    (r'armou?ry|arsenal|weapon', ('weapon_rack', 'pillar', 'banner', 'crate')),
    (r'forge|smith|foundry', ('forge', 'anvil', 'barrel', 'weapon_rack')),
    (r'battle|monster|fight|ruin|crater|wreck|destroy|confront|attack|rubble', ('rubble', 'stone_wall', 'barrel', 'crate')),
    (r'shrine|temple|torii|sanctuary', ('torii_gate', 'lantern', 'cherry_tree', 'rock')),
    (r'gate|rampart|fortress|castle|keep\b', ('gate', 'stone_wall', 'banner', 'lantern')),
    (r'archive|records|filing', ('filing_cabinet', 'bookshelf', 'desk', 'floor_lamp')),
    (r'locker|changing room', ('locker', 'bench', 'wall_clock', 'door')),
    (r'class ?room|classroom|lecture|school', ('chalkboard', 'desk', 'chair', 'wall_clock')),
    (r'captain|headquarters|\bhq\b|guild|office', ('desk', 'filing_cabinet', 'bookshelf', 'wall_clock')),
    (r'alley|subway|convenience|arcade|vending', ('vending_machine', 'streetlamp', 'boxes', 'signpost')),
    (r'park|square|plaza', ('bench', 'tree', 'fountain', 'streetlamp')),
    (r'kitchen|dinner|breakfast', ('fridge', 'stove', 'kitchen_counter', 'table')),
    (r'bed ?room|my room|nursery', ('bed', 'floor_lamp', 'rug', 'window')),
    (r'living|lounge|\bden\b|home|house\b',('sofa', 'tv', 'rug', 'floor_lamp')),
    (r'attic|basement|storage|garage|cellar', ('boxes', 'crate', 'ladder_hatch', 'floor_lamp')),
    (r'hospital|clinic|ward|doctor', ('hospital_bed', 'heart_monitor', 'window', 'chair')),
    (r'school|class|library|office|study', ('desk', 'bookshelf', 'wall_clock', 'chair')),
    (r'caf[eé]|coffee|diner|restaurant|shop|store|market', ('front_desk', 'table', 'chair', 'window')),
    (r'hotel|lobby|bank|station|museum', ('front_desk', 'statue', 'bench', 'wall_clock')),
    (r'street|road|town|block|neighbo|sidewalk|corner', ('house', 'streetlamp', 'car', 'mailbox')),
    (r'forest|wood|trail|camp', ('pine_tree', 'tree', 'rock', 'campfire')),
    (r'beach|lake|dock|harbor|pier|sea|shore', ('boat', 'rock', 'signpost', 'bench')),
    (r'front yard|backyard|back yard|garden|porch|lawn', ('fence', 'tree', 'bush', 'mailbox')),
    (r'mansion|pool|villa', ('pool', 'statue', 'potted_plant', 'car')),
    (r'roof|rooftop|tower|hill|observ', ('telescope', 'bench', 'potted_plant', 'signpost')),
)
SPOT_ORDER = ('center', 'back_left', 'back_right', 'mid_left', 'mid_right', 'back_center', 'front_left',
              'front_right', 'far_left', 'far_right')


OUTDOOR_ONLY = {'tree', 'pine_tree', 'bush', 'rock', 'campfire', 'fence', 'house', 'car', 'bus', 'streetlamp',
                'mailbox', 'fountain', 'boat', 'tent', 'pool', 'shop', 'scrap_pile', 'tire_stack', 'gate', 'stone_wall',
                'torii_gate', 'cherry_tree', 'rubble'}
INDOOR_ONLY = {'bed', 'sofa', 'tv', 'fridge', 'stove', 'kitchen_counter', 'bookshelf', 'hospital_bed', 'heart_monitor',
               'rug', 'floor_lamp', 'wall_clock', 'picture_frame', 'window', 'desk', 'filing_cabinet', 'chalkboard',
               'locker'}
NAMED_ONLY = {
    'hospital_bed': r'hospital|clinic|ward|doctor|sick|infirmary|nurse',
    'heart_monitor': r'hospital|clinic|ward|doctor|sick|infirmary|nurse|lab',
    'front_desk': r'caf|coffee|diner|restaurant|bakery|shop|store|market|hotel|lobby|bank|station|museum|office|'
                  r'library|archive|reception|school|hall|counter|clinic|hospital',
    'bed': r'bed|room|apartment|home|house|attic|dorm|hotel|hospital|cabin|tent|flat',
    'stove': r'kitchen|diner|restaurant|caf|bakery|apartment|home|house|cabin|flat',
    'fridge': r'kitchen|diner|restaurant|caf|bakery|apartment|home|house|cabin|flat|garage',
    'kitchen_counter': r'kitchen|diner|restaurant|caf|bakery|apartment|home|house|cabin|flat|bar',
    'boat': r'beach|lake|dock|harbou?r|pier|sea|shore|river|port|coast|bay',
    'birthday_cake': r'birthday|party|bakery|caf|kitchen|celebrat',
    'signpost': r'street|road|stop|square|park|trail|camp|beach|dock|pier|station|school|market|mall|field|yard|'
                r'garden|corner|gate|town|plaza|courtyard|path|lot|bridge',
    'house': r'street|road|house|home|porch|front yard|backyard|back yard|garden|neighbo|lawn|driveway|suburb|block|bus stop|village|lane',
    'mailbox': r'street|road|house|home|porch|front yard|backyard|back yard|neighbo|lawn|driveway|suburb|block|bus stop|village|lane',
    'car': r'street|road|parking|garage|driveway|lot|highway|bus stop|neighbo|suburb|city|downtown',
    'bus': r'street|road|bus|stop|station|city|downtown',
    'weapon_rack': r'armou?ry|arsenal|training|dojo|barracks|arena|forge|smith|guard|castle|knight|weapon|sword|'
                   r'hall|fortress|academy|guild',
    'training_dummy': r'training|dojo|arena|gym|practice|yard|barracks|sparring|ground|academy|court',
    'torii_gate': r'shrine|temple|torii|sacred|sanctuary',
    'anvil': r'forge|smith|foundry|workshop|armou?ry',
    'forge': r'forge|smith|foundry|workshop|armou?ry',
    'chalkboard': r'class|school|lecture|lab|teacher|academy',
    'scrap_pile': r'scrap|junk|salvage|dump|landfill|wreck|yard',
    'tire_stack': r'scrap|junk|salvage|dump|garage|yard|lot|workshop',
    'rubble': r'battle|ruin|fight|crater|wreck|monster|destroy|attack|broken|collapse|war\b',
    'locker': r'locker|school|gym|changing|station|academy|barracks',
}


def belongs(kind, place_kind, name, signature=()):
    if kind in signature:
        return True
    if place_kind == 'interior' and kind in OUTDOOR_ONLY - {'shop'} and not re.search(r'tower|greenhouse|garden', name):
        return False
    if place_kind == 'exterior' and kind in INDOOR_ONLY:
        return False
    pattern = NAMED_ONLY.get(kind)
    return not pattern or bool(re.search(pattern, name))


def fits(kit, kind):
    """A signature kit belongs inside or outside: no sofa on a porch, no desk in a courtyard."""
    if kind == 'exterior':
        return not any(piece in INDOOR_ONLY for piece in kit)
    if kind == 'interior':
        return not any(piece in OUTDOOR_ONLY - {'shop'} for piece in kit)
    return True


HOME_ONLY = {'rug', 'picture_frame', 'sofa', 'tv', 'floor_lamp'}


def fillers(name, kind):
    """Pieces that round out a place of this kind when the designer gave too few."""
    found = next((kit for pattern, kit in ROOM_FILLERS if re.search(pattern, name) and fits(kit, kind)), None)
    return found or FILLERS.get(kind, FILLERS['interior'])


GENERIC_SET_PIECES = {'crate', 'boxes', 'pillar', 'signpost', 'rock', 'chair', 'table', 'floor_lamp',
                      'streetlamp', 'bench'}


def dress_sets(sets):
    """Make every invented place instantly recognizable and different from the others.

    A small model tends to reuse the same signpost, boxes and chair everywhere. Signature pieces come from the
    place's name, and an overused generic clutter piece repeated across most sets is dropped while bespoke pieces
    stay untouched.
    """
    counts = {}
    for story_set in sets:
        for kind in {piece['kind'] for piece in story_set['pieces']}:
            counts[kind] = counts.get(kind, 0) + 1
    max_generic = max(2, (len(sets) * 2) // 3)
    for story_set in sets:
        name = story_set['name'].casefold()
        signature = next((kit for pattern, kit in PLACE_KIT if re.search(pattern, name) and fits(kit, story_set.get('kind'))),
                         ())
        if signature and story_set.get('kind') not in ('interior', 'exterior'):
            story_set['kind'] = 'exterior' if signature[0] in ('house', 'bench', 'pine_tree', 'boat', 'fence',
                                                              'pool', 'telescope') else 'interior'
        pieces = [piece for piece in story_set['pieces']
                  if piece['kind'] in signature or piece['kind'] not in GENERIC_SET_PIECES
                  or counts.get(piece['kind'], 0) <= max_generic]
        pieces = [piece for piece in pieces if belongs(piece['kind'], story_set.get('kind'), name, signature)]
        seen = {}
        for piece in pieces:
            seen[piece['kind']] = seen.get(piece['kind'], 0) + 1
        pieces = [piece for i, piece in enumerate(pieces)
                  if sum(other['kind'] == piece['kind'] for other in pieces[:i]) < 2]
        if not re.search(r'home|house|bed ?room|living|apartment|flat|cabin|attic|nursery|\bden\b', name):
            pieces = [piece for piece in pieces if piece['kind'] not in HOME_ONLY or piece['kind'] in signature]
        have = {piece['kind'] for piece in pieces}
        for kind in signature:
            if kind not in have:
                pieces.append({'kind': kind, 'spot': '', 'color': 'wood', 'text': ''})
                have.add(kind)
        if signature:  # the place's own pieces stand in the middle of the picture, the rest around them
            first = {}
            for piece in pieces:
                if piece['kind'] in signature:
                    first.setdefault(piece['kind'], piece)
            main = [first[kind] for kind in signature if kind in first]
            rest = [piece for piece in pieces if all(piece is not m for m in main)]
            for piece, spot in zip(main, ('center', 'back_center', 'back_left', 'back_right')):
                for other in rest:
                    if other['spot'] == spot:
                        other['spot'] = ''
                piece['spot'] = spot
            pieces = main + rest
        for kind in fillers(name, story_set.get('kind')):
            if len(pieces) >= 4:
                break
            if kind not in have:
                pieces.append({'kind': kind, 'spot': '', 'color': 'wood', 'text': ''})
        taken = set()
        for piece in pieces:
            if piece['spot'] in taken or piece['spot'] not in SPOT_ORDER:
                piece['spot'] = next((spot for spot in SPOT_ORDER if spot not in taken), 'far_right')
            taken.add(piece['spot'])
        story_set['pieces'] = pieces[:12]
    return sets
SILHOUETTES = ('curls', 'cap', 'swept', 'long', 'beanie', 'ponytail', 'hood', 'bun', 'bob',
               'mohawk', 'fedora', 'spiky')
JACKETS = ('red', 'slate', 'green', 'cream', 'brass', 'paint', 'wood', 'navy', 'purple',
           'orange', 'teal', 'coral', 'charcoal', 'gold')


def rule_kind(text):
    """Pick the on-screen device that matches the rule, so floating glowing numbers always stay 'label' (never dropped as aura)."""
    text = str(text or '').casefold()
    if re.search(r'foot ?print|footstep|\bsteps?\b|track|trail|path you walk|where (?:you|they|people) walk', text):
        return 'trail'
    if re.search(r'\b(?:number|count|counter|score|timer|clock|label|tag)s?\b|percent|%|'
                 r'(?:over|above) (?:their|your|everyone|everybody|heads?)\b|floats?\s+(?:over|above)', text):
        return 'label'
    if re.search(r'glow|aura|halo|shine|bright|colou?r around|light around|shadow|outline', text):
        return 'aura'
    if re.search(r'\bdays?\b|years?|word|name|sound|noise|static|volume|'
                 r'price|level|\bage\b|minutes|hours|lie|lying|truth', text):
        return 'label'
    return None


BACKDROPS = (
    ('mars', r'mars|red planet|martian|crater dome|mars colony|rover'),
    ('orbit', r'orbit|space station|airlock|zero[- ]g'),
    ('moon', r'moon\b|lunar|moonbase'),
    ('space', r'outer space|galaxy|nebula|cosmos|starship|spaceship'),
    ('desert', r'desert|dune|oasis|sandstone|cactus|caravan|mesa|mirage'),
    ('canyon', r'canyon|gorge|mesa|badland|quarry|red rock|chasm'),
    ('neon', r'neon|arcade|cyber|night market|nightmarket|billboard|club|ramen|retro'),
    ('harbor', r'harbou?r|dock|pier|shipyard|wharf|cannery|lighthouse|ferry'),
    ('forest_mist', r'ancient woods|redwood|bamboo|deep forest|mist|swamp|marsh|grove'),
    ('yard', r'scrap|junk|salvage|dump|landfill|factory|industrial|construction'),
    ('ruins', r'battle|ruin|crater|wreck|monster|destroy|attack|war\b|aftermath|rubble'),
    ('walls', r'armou?ry|castle|fortress|gate|training|arena|dojo|barracks|keep\b|courtyard|academy|guild|temple|'
              r'shrine|palace'),
    ('mountains', r'mountain|peak|cliff|summit|pass\b|ridge|volcano|glacier|observatory'),
    ('sea', r'beach|sea|ocean|shore|coast|island|coral|tide'),
    ('trees', r'forest|wood|park|trail|camp|lake|river|garden|orchard'),
    ('hills', r'farm|field|hill|meadow|valley|ranch|windmill'),
    ('bank_street', r'\bbank\b|vault|courthouse|financial|treasury'),
    ('alley', r'alley|backstreet|dumpster|loading dock'),
    ('plaza', r'plaza|town square|courtyard'),
    ('schoolyard', r'schoolyard|recess|playground|bleachers|campus'),
    ('city', r'city|downtown|metro|skyscraper|office|tower|alley|subway|mall|market|plaza|square|station|school|depot'),
    ('suburban', r'suburb|cul[- ]de[- ]sac|driveway'),
    ('houses', r'street|road|house|home|porch|front yard|backyard|back yard|neighbo|lawn|driveway|suburb|block|bus stop|village|lane'),
)


def backdrop_for(name, current=''):
    """Give an outdoor set a skyline that matches what the place actually is."""
    text = str(name or '').casefold()
    for kind, pattern in BACKDROPS:
        if re.search(pattern, text):
            return kind
    if current and current != 'none':
        return current
    return 'city'


JUNK_PIECE_RE = re.compile(r'(?:_blur|_detail|_view|_angle|_surface|_shadow|_light|_corner|_profile|'
                            r'^prop$|^focal$|impact_lines|^background$|wrist|hand_holding)', re.I)


def sanitize_piece_kind(value):
    slug = re.sub(r'[^a-z0-9_]+', '_', str(value or '').strip().casefold()).strip('_')[:32]
    if len(slug) < 2 or JUNK_PIECE_RE.search(slug):
        return ''
    return slug


def sanitize_sets(sets):
    """Number the sets, repair small slips, preserve bespoke piece names, dress each set and give fitting backdrops."""
    valid_colors = set(get_args(KitColor))
    interior_floors = {'wood', 'tile', 'carpet', 'stone', 'concrete'}
    exterior_floors = {'street', 'grass', 'dirt', 'sand', 'snow', 'stone', 'concrete', 'wood'}
    valid_moods = {'warm', 'cool', 'neon', 'pastel', 'gloomy'}
    valid_backdrops = {'houses', 'city', 'trees', 'hills', 'sea', 'walls', 'yard', 'ruins', 'mountains',
                       'desert', 'canyon', 'neon', 'harbor', 'forest_mist', 'mars', 'space', 'moon',
                       'suburban', 'schoolyard', 'plaza', 'alley', 'bank_street', 'orbit', 'none'}
    sets = [dict(item) for item in sets if isinstance(item, dict)]
    for i, story_set in enumerate(sets):
        story_set['slot'] = f'set_{i + 1}'
        story_set['name'] = (str(story_set.get('name') or '').strip() or f'Place {i + 1}')[:44]
        kind = story_set.get('kind') if story_set.get('kind') in FILLERS else 'interior'
        story_set['kind'] = kind
        is_botanical = kind == 'interior' and bool(re.search(r'greenhouse|garden|arboretum|conservatory', story_set['name'], re.I))
        allowed_floors = (interior_floors | {'grass', 'dirt'}) if is_botanical else (
            interior_floors if kind == 'interior' else exterior_floors)
        if story_set.get('floor') not in allowed_floors:
            story_set['floor'] = 'wood' if kind == 'interior' else 'street'
        if story_set.get('walls') not in valid_colors:
            story_set['walls'] = 'cream'
        if story_set.get('mood') not in valid_moods:
            story_set['mood'] = 'warm'
        if story_set.get('backdrop') not in valid_backdrops:
            story_set['backdrop'] = 'none' if kind == 'interior' else 'city'
        pieces = []
        for raw_piece in (story_set.get('pieces') or []):
            if not isinstance(raw_piece, dict):
                continue
            cleaned_kind = sanitize_piece_kind(raw_piece.get('kind'))
            if not cleaned_kind:
                continue
            piece = dict(raw_piece, kind=cleaned_kind)
            raw_txt = caps(piece.get('text'), 12)
            piece['text'] = '' if raw_txt in ('PROP', 'FOCAL', 'CONCRETE B', 'TOLL BOOTH', 'WALL TILE') else raw_txt
            if piece.get('color') not in valid_colors:
                piece['color'] = 'wood'
            if piece.get('spot') not in SPOT_ORDER:
                piece['spot'] = ''
            pieces.append(piece)
        while len(pieces) < 3:
            pieces.append({'kind': FILLERS[kind][len(pieces)], 'spot': ('back_left', 'back_right', 'mid_left')[len(pieces)],
                           'color': 'wood', 'text': ''})
        story_set['pieces'] = pieces[:12]
    for story_set in sets:
        name = str(story_set.get('name', '')).casefold()
        if story_set.get('kind') == 'interior' and re.search(r'lighthouse|beacon|stairwell|cafeteria|bus\b|bakery', name):
            story_set['pieces'] = [p for p in story_set['pieces'] if p['kind'] not in ('sofa', 'tv', 'bed', 'rug')]
        if story_set.get('kind') == 'interior' and re.search(r'school bus|city bus|\bbus\b|transit car|subway car', name):
            story_set['floor'] = 'concrete'
        if story_set.get('kind') == 'interior' and re.search(r'armou?ry|arsenal|dojo|temple|shrine|castle|throne|'
                                                             r'arena|barracks|training|fortress|palace|vault|lighthouse', name):
            story_set['floor'] = 'stone' if story_set.get('floor') in ('carpet', 'tile', 'wood') else story_set['floor']
        if story_set.get('kind') == 'interior' and re.search(r'basement|cellar|bunker|attic|crawl', name):
            story_set['mood'] = 'gloomy'
            if story_set.get('floor') in ('carpet', 'tile'):
                story_set['floor'] = 'concrete' if 'attic' not in name else 'wood'
        if story_set.get('kind') == 'exterior':
            story_set['backdrop'] = backdrop_for(name, story_set.get('backdrop'))
    sets = dress_sets(sets[:MAX_SETS])
    repeat = 0
    for before, story_set in zip(sets, sets[1:]):  # same place or look again: rearrange spots and swap up to two non-center pieces
        before_kinds = {p['kind'] for p in before['pieces']}
        here_kinds = {p['kind'] for p in story_set['pieces']}
        same_backdrop = (before.get('kind') == story_set.get('kind')
                         and before.get('floor') == story_set.get('floor')
                         and before.get('backdrop') == story_set.get('backdrop'))
        same = before_kinds == here_kinds or (same_backdrop and len(before_kinds & here_kinds) >= 2)
        base = lambda item: str(item.get('name', '')).split('#')[0].strip().casefold()
        if base(before) and base(before) == base(story_set):
            # the story is still in the same place: keep its layout so viewers recognise where they are
            story_set['pieces'] = [dict(piece) for piece in before['pieces']]
            repeat = 0
            continue
        repeat = repeat + 1 if same else 0
        if repeat:
            spots = [piece['spot'] for piece in story_set['pieces']]
            shift = repeat % len(spots) or 1
            for piece, spot in zip(story_set['pieces'], spots[shift:] + spots[:shift]):
                piece['spot'] = spot
            pool = [k for k in (*fillers(story_set['name'].casefold(), story_set['kind']), *FILLERS[story_set['kind']])
                    if k not in here_kinds and k not in before_kinds]
            swaps = 0
            for piece in reversed(story_set['pieces']):
                if swaps >= 2 or not pool:
                    break
                if piece['kind'] in GENERIC_SET_PIECES and not piece.get('text') and \
                        piece.get('spot') not in ('center', 'back_center'):
                    piece['kind'] = pool.pop(0)
                    swaps += 1
            while swaps < 1 and pool and len(story_set['pieces']) < 8:
                taken = {p['spot'] for p in story_set['pieces']}
                spot = next((s for s in SPOT_ORDER if s not in taken), None)
                if not spot:
                    break
                story_set['pieces'].append({'kind': pool.pop(0), 'spot': spot, 'color': 'wood', 'text': ''})
                swaps += 1
    return sets


COLOR_ALIASES = {
    'red': 'red', 'crimson': 'red', 'scarlet': 'red', 'ruby': 'red',
    'blue': 'blue', 'cobalt': 'blue', 'sapphire': 'blue',
    'green': 'green', 'emerald': 'green', 'lime': 'green', 'mint': 'green',
    'gold': 'gold', 'golden': 'gold', 'amber': 'gold', 'bronze': 'gold',
    'yellow': 'yellow',
    'orange': 'orange', 'tangerine': 'orange',
    'pink': 'pink', 'rose': 'pink', 'magenta': 'pink',
    'cyan': 'cyan', 'aqua': 'cyan', 'teal': 'cyan', 'turquoise': 'cyan', 'sky': 'cyan',
    'white': 'white', 'silver': 'white', 'grey': 'white', 'gray': 'white', 'pale': 'white',
    'violet': 'violet', 'purple': 'violet', 'lavender': 'violet', 'lilac': 'violet', 'indigo': 'violet',
    'black': 'black', 'dark': 'black', 'void': 'black', 'shadow': 'black', 'empty': 'black',
}
COLOR_WORD_RE = re.compile(r'\b(' + '|'.join(sorted(COLOR_ALIASES, key=len, reverse=True)) + r')\b', re.I)
GLOW_WORD_RE = re.compile(r'\b(?:glow\w*|aura|halo|light\w*|flicker\w*|shine\w*|footprints?|footsteps?|'
                          r'trails?|steps?|prints?|mark|color)\b', re.I)


def _norm_rule_color(value, default='white'):
    key = str(value or '').strip().casefold()
    return COLOR_ALIASES.get(key, default)


def sync_rule_colors(rule, script='', premise=None, lead='', other=''):
    """Align on-screen aura/trail/mark colors with the exact color words spoken in the story."""
    if not script and not premise:
        return
    if rule.get('kind') == 'label' and not GLOW_WORD_RE.search(f'{script} {getattr(premise, "mark", "")}'):
        return
    other_words = [re.escape(w) for w in re.findall(r'[A-Za-z]{2,}', str(other or ''))
                   if w.casefold() not in ('the', 'my', 'his', 'her', 'our', 'and', 'friend', 'best')]
    other_pat = '|'.join([*other_words, 'dad', 'mom', 'mother', 'father', 'brother', 'sister',
                          'grandma', 'grandpa', 'he', 'him', 'his', 'she', 'her'])
    other_re = re.compile(rf'\b(?:{other_pat})\b', re.I)
    self_re = re.compile(r"\b(?:I|I'm|I've|me|my|mine)\b", re.I)
    crowd_re = re.compile(r'\b(?:everyone|town|most people|ordinary people|crowd|all of them)\b', re.I)
    flip_re = re.compile(r'\b(?:turn(?:s|ed)?|chang\w*|shift\w*|fade\w*|steadi\w*|steadies|becom\w*|actually|really)\b', re.I)
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', str(script or '')) if s.strip()]
    right_colors, left_colors, crowd_colors = [], [], []
    last_owner = None
    for idx, sent in enumerate(sentences):
        low = sent.casefold()
        found = [COLOR_ALIASES[m.casefold()] for m in COLOR_WORD_RE.findall(low) if m.casefold() in COLOR_ALIASES]
        if not found or not GLOW_WORD_RE.search(low):
            if other_re.search(sent):
                last_owner = 'right'
            elif crowd_re.search(sent):
                last_owner = 'crowd'
            elif self_re.search(sent):
                last_owner = 'left'
            continue
        has_other = bool(other_re.search(sent))
        has_crowd = bool(crowd_re.search(sent))
        has_self = bool(self_re.search(sent))
        for col in found:
            # Phrases like "his yellow glow steadies against my blue" assign the first color to him and second to me
            pos = low.find(col) if col in low else 0
            near_other = bool(other_re.search(sent[max(0, pos - 24):pos + 24]))
            near_self = bool(re.search(r"\bmy\b|\bI\b", sent[max(0, pos - 20):pos + 10], re.I))
            if near_other and not near_self:
                right_colors.append((idx, col, bool(flip_re.search(sent))))
                last_owner = 'right'
            elif near_self and not near_other:
                left_colors.append((idx, col, bool(flip_re.search(sent))))
                last_owner = 'left'
            elif has_other and not has_crowd:
                right_colors.append((idx, col, bool(flip_re.search(sent))))
                last_owner = 'right'
            elif has_crowd and not has_self:
                crowd_colors.append(col)
                last_owner = 'crowd'
            elif has_self and last_owner == 'right' and re.search(r'\b(?:that|the) ' + re.escape(col), low):
                right_colors.append((idx, col, bool(flip_re.search(sent))))
            elif has_self:
                left_colors.append((idx, col, bool(flip_re.search(sent))))
                last_owner = 'left'
            elif last_owner == 'right':
                right_colors.append((idx, col, bool(flip_re.search(sent))))
    if left_colors:
        rule['left']['color'] = left_colors[0][1]
    if right_colors:
        rule['right']['color'] = right_colors[0][1]
    if crowd_colors:
        rule['crowd']['color'] = crowd_colors[0]
    late_cut = max(1, len(sentences) * 3 // 5)
    changed_color = next((c for idx, c, flipped in reversed(right_colors)
                          if idx >= late_cut and flipped and c != rule['right']['color']), None)
    if not changed_color:
        changed_color = next((c for idx, c, flipped in reversed(left_colors)
                              if idx >= late_cut and flipped and c != rule['left']['color']), None)
    if changed_color and isinstance(rule.get('changed'), dict):
        rule['changed']['color'] = changed_color
    for key in ('left', 'right', 'crowd', 'changed'):
        if isinstance(rule.get(key), dict):
            word = str(rule[key].get('text') or '').strip().casefold()
            norm_word = _norm_rule_color(word, '')
            if norm_word:
                rule[key]['color'] = norm_word


GENERIC_ROLE_WORDS = {'broker', 'boss', 'partner', 'stranger', 'neighbor', 'neighbour', 'coworker', 'clerk',
                      'doctor', 'teacher', 'coach', 'friend', 'supervisor', 'guard', 'handler', 'other', 'butler'}


def clean_character_name(value, default='Sam', hint='', avoid=''):
    """Extract a clean name matching `character_name()` (strips parenthetical traits, roles, possessives and ALLCAPS)."""
    candidates = []
    for raw in (value, hint):
        text = str(raw or '').strip()
        if not text:
            continue
        text = re.sub(r'\s*\([^)]*\)?', '', text)
        text = re.split(r'\s*[,—–:-]\s*', text)[0].strip()
        text = re.sub(r'^(?:my|the|a|an)\s+', '', text, flags=re.I).strip()
        if default == 'Me' and ("'s" in text or "’s" in text or re.search(r'\bfriend\b', text, re.I)):
            return 'Me'
        if len(text) > 2 and text.isupper():
            text = text.title()
        elif text.islower():
            text = text[:1].upper() + text[1:]
        if text and character_name(text) and text.casefold() != avoid.casefold():
            candidates.append(text)
        for part in text.split()[:2]:
            word = part.strip(" .,!?\"'")
            if len(word) > 2 and word.isupper():
                word = word.title()
            elif word.islower():
                word = word[:1].upper() + word[1:]
            if word and character_name(word) and word.casefold() != avoid.casefold():
                candidates.append(word)
    if candidates and candidates[0].casefold() in GENERIC_ROLE_WORDS and hint:
        for word in re.findall(r'\b([A-Z][a-z]{2,18})\b', str(hint)):
            if word.casefold() not in GENERIC_ROLE_WORDS and word.casefold() != avoid.casefold() and character_name(word):
                return word
    return candidates[0] if candidates else default


def sanitize_production(data, rule_text='', script='', premise=None):
    """Repair small format slips and lock on-screen rule colors to the colors spoken in the story."""
    if not isinstance(data, dict):
        data = {}
    data['lead'] = clean_character_name(data.get('lead'), 'Me', avoid='narrator')
    other_hint = getattr(premise, 'other_person', '') if premise else ''
    data['other'] = clean_character_name(data.get('other'), 'Sam', hint=other_hint, avoid=data['lead'])
    data['title'] = (str(data.get('title') or '').strip() or 'Untitled')[:44]
    title_words = {w.casefold() for w in re.findall(r'[A-Za-z]+', data['title'])}
    if data['lead'].casefold() in title_words and data['lead'].casefold() not in ('dad', 'mom'):
        data['lead'] = 'Me'
    data['logline'] = (str(data.get('logline') or '').strip()
                       or rule_text or 'In this town, every mark tells a hidden truth.')[:200]
    rule = data.get('rule') or {}
    valid_rule_colors = {'red', 'blue', 'green', 'gold', 'yellow', 'orange', 'pink', 'cyan', 'white', 'violet', 'black'}
    for key in ('left', 'right', 'crowd', 'changed'):
        if isinstance(rule.get(key), dict):
            rule[key]['text'] = caps(rule[key].get('text'), 7, r'[^A-Z0-9?!+%:.-]')
            norm = _norm_rule_color(rule[key].get('color'), '')
            rule[key]['color'] = norm if norm in valid_rule_colors else 'white'
    for key in ('left', 'right', 'crowd'):
        if not isinstance(rule.get(key), dict):
            rule[key] = {'text': '?', 'color': 'white'}
    if kind := rule_kind(rule_text):
        rule['kind'] = kind
    elif rule.get('kind') not in ('label', 'trail', 'aura'):
        rule['kind'] = 'aura'
    if rule.get('kind') == 'label':
        fallback = next((rule[k]['text'] for k in ('crowd', 'right', 'left')
                         if isinstance(rule.get(k), dict) and rule[k]['text']), '?')
        for key in ('left', 'right', 'crowd'):
            if isinstance(rule.get(key), dict) and not rule[key]['text']:
                rule[key]['text'] = fallback
    sync_rule_colors(rule, script, premise, data.get('lead', ''), data.get('other', ''))
    if rule.get('kind') == 'label' and re.search(r'\b(?:number|count|second|minute|hour|day|year|percent|%)\b|\d', rule_text, re.I):
        rt = rule['right'].get('text', '')
        ct = rule['crowd'].get('text', '')
        lt = rule['left'].get('text', '')
        low_script = str(script or '').casefold()
        if script and re.search(r"\bmy (?:own )?(?:number|count|mark|score|label)(?: (?:is|was|stays|stayed|reads|read|shows|showed|says|said))? (?:still |a |at )?(?:zero|bare|blank|empty)\b|\bi(?: have|'ve| had| got) (?:a )?(?:zero|blank)\b|\bmy zero\b|\bi started at zero\b", low_script):
            rule['left']['text'] = '0'
        elif lt and not re.search(r'\d|[%?+-]', lt) and lt.casefold() not in low_script:
            rule['left']['text'] = '0'
        if rt and not re.search(r'\d|[%?+-]', rt) and rt.casefold() not in low_script:
            rule['right']['text'] = ct if re.search(r'\d', ct) else '0'
    data['rule'] = rule
    sets = list(data.get('sets') or [])
    ext_specs = (
        (r'\bcrosswalk\b|\bsignal\b|\bintersection\b', 'Town Crosswalk', 'street', 'city', ('streetlamp', 'car', 'signpost')),
        (r'\bpark\b|\bplayground\b|\bbench\b', 'City Park', 'grass', 'trees', ('bench', 'tree', 'fountain', 'streetlamp')),
        (r'\bbus stop\b|\bsidewalk\b|\bstreet\b', 'Main Street', 'street', 'city', ('streetlamp', 'bus', 'mailbox', 'tree')),
    )
    existing_ext = sum(1 for s in sets if isinstance(s, dict) and s.get('kind') == 'exterior')
    existing_names = ' '.join(str(s.get('name') or '') for s in sets if isinstance(s, dict)).casefold()
    for pat, ename, efloor, eback, epieces in ext_specs:
        if existing_ext >= 2:
            break
        if script and re.search(pat, script, re.I) and ename.casefold() not in existing_names and len(sets) < MAX_SETS:
            sets.insert(min(1, len(sets)), {
                'name': ename, 'kind': 'exterior', 'floor': efloor, 'walls': 'cream', 'backdrop': eback, 'mood': 'warm',
                'pieces': [{'kind': k, 'spot': SPOT_ORDER[idx % len(SPOT_ORDER)], 'color': 'wood', 'text': ''}
                           for idx, k in enumerate(epieces)],
            })
            existing_ext += 1
            existing_names += f' {ename.casefold()}'
    while len(sets) < 4:
        idx = len(sets) + 1
        kind = 'exterior' if idx % 2 else 'interior'
        sets.append({'name': f'Town Spot {idx}', 'kind': kind, 'floor': 'street' if kind == 'exterior' else 'wood',
                     'walls': 'cream', 'backdrop': 'city' if kind == 'exterior' else 'none', 'mood': 'warm',
                     'pieces': []})
    data['sets'] = sanitize_sets(sets)
    look = data.get('cast_look') or {}
    left, right = dict(look.get('left') or {}), dict(look.get('right') or {})
    if left.get('silhouette') not in SILHOUETTES:
        left['silhouette'] = SILHOUETTES[0]
    if left.get('jacket') not in JACKETS:
        left['jacket'] = JACKETS[0]
    if right.get('silhouette') not in SILHOUETTES or right.get('silhouette') == left.get('silhouette'):
        right['silhouette'] = next(x for x in SILHOUETTES if x != left['silhouette'])
    if right.get('jacket') not in JACKETS or right.get('jacket') == left.get('jacket'):
        right['jacket'] = next(x for x in JACKETS if x != left['jacket'])
    data['cast_look'] = {'left': left, 'right': right}
    prop = dict(data.get('hero_prop') or {})
    prop['name'] = (str(prop.get('name') or '').strip() or 'keepsake')[:30]
    prop['looks_like'] = str(prop.get('looks_like') or f'a small {prop["name"]}').strip()
    data['hero_prop'] = prop
    return data


def storyboard(model, beats, production, budget, anime=None):
    schema = Board.model_json_schema()
    schema['properties']['beats'].update(minItems=len(beats), maxItems=len(beats))
    if not anime:
        actions = schema['$defs']['Beat']['properties']['action']
        actions['enum'] = [a for a in actions['enum'] if a not in POWER_ACTIONS]
    starts = [s.first_line for s in production.sets[1:]] + [len(beats) + 1]
    slots = {s.slot: f'{s.name} ({s.kind}: ' + ', '.join(p.kind for p in s.pieces) + ')' +
             (f' lines {s.first_line}-{end - 1}' if s.first_line else '')
             for s, end in zip(production.sets, starts if all(x for x in starts) else [0] * len(production.sets))}
    data = chat(model, [
        {'role': 'system', 'content':
         'You storyboard a narrated animated short. Return exactly one beat per numbered line, in order. '
         'left is the narrator, right is the other person.\n'
         '- set: where this line happens. When a set lists its lines, use it for exactly those lines.\n'
         '- light: night, day, dawn, or memory for a flashback line.\n'
         '- camera: low with townspeople to establish the town rule; wide or overhead to show a new place; '
         'insert for a close-up of the hero prop; left or right for a face reacting; two or shoulder for two '
         'people talking; follow while someone walks or runs. Change camera on almost every line.\n'
         '- action shows what the line describes: walk, run or climb when traveling; pick_up, carry, set_down, '
         'give or press for handling the hero prop; point when showing or accusing, shout when yelling, recoil '
         'when shocked or scared, shake for no, nod for yes, ponder when thinking, celebrate when happy; reach, '
         'wave, sit, rise, kneel, look, idle otherwise. Use look and idle rarely.\n'
         '- hero_prop_visible when the line is about the hero prop.\n'
         '- townspeople 3 to 5 when the line talks about the town or everyone; else 0.\n'
         '- mark changed only on the line where the twist reveals a different mark; hidden if a mark would spoil '
         'the twist; else shown.' + (
             '\n- ANIME DRAMA: cast when someone uses or throws a power or swings a weapon, power when a power '
             'awakens, glows or bursts out. Show the threat with night light and people reacting: recoil, shout, '
             'run.' if anime else '')},
        {'role': 'user', 'content': json.dumps({
            'sets': slots, 'hero_prop': production.hero_prop.name, 'narrator': production.lead,
            'other_person': production.other,
            'lines': {str(i + 1): text for i, text in enumerate(beats)}}, ensure_ascii=False)},
    ], budget, schema, temperature=.35, predict=4500)
    board = Board.model_validate(data).beats
    if board and len(board) != len(beats):
        board = (board + [board[-1]] * len(beats))[:len(beats)]
    return board


class SetIdea(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: Annotated[str, Field(max_length=44)]
    kind: Literal['interior', 'exterior']
    floor: Literal['wood', 'tile', 'carpet', 'grass', 'street', 'sand', 'snow', 'stone', 'dirt', 'concrete']
    walls: Literal['white', 'cream', 'gray', 'black', 'red', 'orange', 'yellow', 'green', 'teal', 'blue', 'navy',
                   'purple', 'pink', 'brown', 'wood', 'gold']
    backdrop: Literal['houses', 'city', 'trees', 'hills', 'sea', 'walls', 'yard', 'ruins', 'mountains',
                      'desert', 'canyon', 'neon', 'harbor', 'forest_mist', 'mars', 'space', 'moon',
                      'suburban', 'schoolyard', 'plaza', 'alley', 'bank_street', 'orbit', 'none']
    mood: Literal['warm', 'cool', 'neon', 'pastel', 'gloomy']
    pieces: Annotated[list[SetPiece], Field(min_length=3, max_length=8)]


class SetBreakdown(BaseModel):
    model_config = ConfigDict(extra='forbid')

    sets: list[SetIdea]


MIN_SETS = 30
def sets_wanted(beats):
    """A fast-paced movie cut: 30 to 40 distinct set angles/spots for full episodes (31+ beats), and 15 to 20
    on shorter scripts."""
    if len(beats) > 30:
        return max(1, min(MAX_SETS, len(beats), max(MIN_SETS, len(beats) - 2)))
    return max(1, min(MAX_SETS, len(beats), max(15, math.ceil(len(beats) / 1.5))))


PLACE_RULES = """You are the script supervisor of a short animated film. For every numbered line, say where the
camera is while we hear it.
- place: one of main_places.
- A line that names a place happens there: "At the bakery", "down the basement stairs", "in the garden".
- A line about feelings, the past or a person happens where that moment would really be filmed: with the person
  it is about, or where the narrator was in the line before. Never somewhere nobody would be.
- The opening lines about the town and its rule happen at the most striking public place of THIS story's
  world (an academy courtyard, a harbor market, a rooftop garden), never a generic street or bus stop unless
  the story is set there. Later lines about the town in general happen at public spots in town.
- When the story moves, the place changes on that exact line, not a line early or late.
- spot: the exact part of the place, like "the porch steps", "the kitchen window", "Dad's workbench"."""


class LinePlace(BaseModel):
    model_config = ConfigDict(extra='forbid')

    place: str
    spot: Annotated[str, Field(max_length=48)]


class PlaceMap(BaseModel):
    model_config = ConfigDict(extra='forbid')

    lines: list[LinePlace]


GENERIC_PLACE = {'room', 'place', 'area', 'spot', 'view', 'corner', 'front', 'back', 'side', 'close', 'detail',
                 'interior', 'exterior', 'inside', 'outside', 'their', 'your', 'this', 'that', 'with', 'house', 'home',
                 'from', 'have', 'they', 'them', 'what', 'when', 'were', 'then', 'than', 'just', 'like', 'into', 'over',
                 'the', 'and', 'for', 'our', 'his', 'her', 'she', 'you', 'are', 'not', 'but', 'was', 'had', 'out', 'off'}


def place_words(name):
    return {w.rstrip('s') if len(w) > 3 else w for w in re.findall(r'[a-z]{3,}', name.casefold().replace("'s", ''))} - GENERIC_PLACE


def map_places(model, beats, production, budget):
    """Where the camera is on every line, as an index into the main places plus the exact spot.

    A line that names exactly one main place ("down the basement stairs") always goes there, whatever the model
    said; a line the model skipped stays where the story was.
    """
    names = [s.name for s in production.sets]
    schema = PlaceMap.model_json_schema()
    schema['$defs']['LinePlace']['properties']['place']['enum'] = names
    schema['properties']['lines'].update(minItems=len(beats), maxItems=len(beats))
    labels = []
    try:
        data = chat(model, [
            {'role': 'system', 'content': PLACE_RULES},
            {'role': 'user', 'content': json.dumps({
                'main_places': names, 'narrator': production.lead, 'other_person': production.other,
                'lines': {str(i + 1): text for i, text in enumerate(beats)}}, ensure_ascii=False)},
        ], budget, schema, temperature=.2, predict=4000)
        labels = [(names.index(item.place), item.spot.strip()) for item in PlaceMap.model_validate(data).lines
                  if item.place in names]
    except (ValueError, KeyError, TypeError, RuntimeError, OSError):
        labels = []
    words = [place_words(name) for name in names]
    ext_idx = [j for j, s in enumerate(production.sets) if s.kind == 'exterior']
    ext_line_re = re.compile(r'\b(?:on|at|in|along|down|outside|across)\b[^.!?]{0,24}'
                             r'\b(?:crosswalk|sidewalk|street|park|playground|bus stop|front yard|backyard|'
                             r'back yard|porch|bridge|courtyard|plaza|alley|beach|dock|woods|forest)\b|'
                             r'\b(?:outside|outdoors)\b', re.I)
    in_line_re = re.compile(r'\b(?:bakery|cafe|coffee|shop|store|kitchen|bedroom|living room|classroom|exam room|'
                            r'clinic|hospital|lobby|attic|basement|hallway)\b', re.I)
    mapped = []
    for i, text in enumerate(beats):
        place, spot = labels[i] if i < len(labels) else (mapped[-1][0] if mapped else 0, '')
        said = {w.rstrip('s') if len(w) > 3 else w for w in re.findall(r'[a-z]{3,}', plain(text).casefold())} - GENERIC_PLACE
        named = [j for j, keys in enumerate(words) if keys & said]
        if len(named) == 1:
            place = named[0]
        elif ext_idx and ext_line_re.search(plain(text)) and not in_line_re.search(plain(text)):
            ext_named = [j for j in ext_idx if words[j] & said]
            place = ext_named[0] if ext_named else (place if place in ext_idx else ext_idx[i % len(ext_idx)])
        mapped.append((place, spot))
    # Vary only un-anchored opening beats cleanly instead of leaving all four inside one room
    if len(names) >= 4 and len(mapped) >= 8:
        used_open = []
        for i in range(min(4, len(mapped))):
            p, sp = mapped[i]
            said_i = {w.rstrip('s') if len(w) > 3 else w for w in re.findall(r'[a-z]{3,}', plain(beats[i]).casefold())} - GENERIC_PLACE
            anchored = len([j for j, keys in enumerate(words) if keys & said_i]) == 1 or bool(ext_line_re.search(plain(beats[i])))
            if p in used_open and not anchored:
                alt = next((idx for idx in range(len(names)) if idx not in used_open), p)
                mapped[i] = (alt, sp or names[alt])
            used_open.append(mapped[i][0])
    return mapped


def scene_groups(mapped, wanted, most=MAX_SETS):
    """Cut the lines into sets on scene boundaries: a new set whenever the place changes, and a long stay in one
    place split into parts of at most two lines. Too few sets: split two-line parts (different spots first).
    Too many: merge neighbours in the same place."""
    groups = []
    for line, (place, spot) in enumerate(mapped, 1):
        if groups and groups[-1][0] == place and len(groups[-1][1]) < 2:
            groups[-1][1].append(line)
            groups[-1][2].append(spot)
        else:
            groups.append((place, [line], [spot]))
    while len(groups) < wanted:
        pairs = [k for k, g in enumerate(groups) if len(g[1]) == 2]
        if not pairs:
            break
        k = next((k for k in pairs if groups[k][2][0].casefold() != groups[k][2][1].casefold()), pairs[0])
        place, lines, spots = groups[k]
        groups[k:k + 1] = [(place, [lines[0]], [spots[0]]), (place, [lines[1]], [spots[1]])]
    while len(groups) > most:
        same = [k for k in range(len(groups) - 1) if groups[k][0] == groups[k + 1][0]]
        k = min(same or range(len(groups) - 1), key=lambda k: len(groups[k][1]) + len(groups[k + 1][1]))
        groups[k:k + 2] = [(groups[k][0], groups[k][1] + groups[k + 1][1], groups[k][2] + groups[k + 1][2])]
    return groups


SET_RULES = """You are the location designer for a short animated film made of blocky toy-like 3D characters.
Design the {wanted} sets of the film's scene list, so almost every cut gives a fresh set, corner, or backdrop.
- Return exactly one set per entry in scenes, in the same order. Each set is where those lines happen: a distinct
  corner, room, doorway, or outdoor stretch inside or near its place.
- Sets in the same place are genuinely different spots (the kitchen table, the fridge corner, the hallway stairs,
  the back porch door) — keep that place's floor so continuity holds while changing pieces, lighting, and view.
- name says exactly where we are, like "Dad's workbench" or "Bus stop on 4th".
- pieces: 3 to 5 crisp story-specific objects (standard names OR bespoke snake_case like grand_piano, diner_booth,
  locker_bank, hospital_counter, bus_shelter), the focal object at center or back_center.
- Use pieces that ARE the place. house, car and mailbox only on a home street; shop only for a storefront.
- backdrop (outdoors): houses behind a home street; walls behind a yard or school courtyard; city, trees, hills,
  sea or mountains otherwise.
- Every single set in this batch MUST differ visibly from the set before it."""


def break_into_sets(model, beats, production, budget, anime=None, say=None):
    """The film's scene list: 30 to 40 story sets on full shorts (15+ on shorter tests) cut on scene boundaries.

    Chunks large breakdowns (>= 19 sets) cleanly so the local model never truncates JSON, and rotates spots and
    line-mentioned objects deterministically on any fallback entries.
    """
    count = len(beats)
    mapped = map_places(model, beats, production, budget)
    groups = scene_groups(mapped, sets_wanted(beats))
    mains = production.sets
    totals = {}
    for place, _, _ in groups:
        totals[place] = totals.get(place, 0) + 1
    seen = {}
    scenes = []
    for k, (place, lines, spots) in enumerate(groups):
        seen[place] = seen.get(place, 0) + 1
        scenes.append({'set': k + 1, 'place': mains[place].name, 'spot': ' / '.join(dict.fromkeys(x for x in spots if x)),
                       'part': f'{seen[place]} of {totals[place]} in this place',
                       'lines': ' '.join(beats[line - 1] for line in lines)})
    ideas = []
    chunk_size = 18 if len(scenes) > 22 else len(scenes)
    for start in range(0, len(scenes), chunk_size):
        chunk = scenes[start:start + chunk_size]
        schema = SetBreakdown.model_json_schema()
        schema['properties']['sets'].update(minItems=len(chunk), maxItems=len(chunk))
        chunk_ideas = []
        for attempt in range(2):
            try:
                data = chat(model, [
                    {'role': 'system', 'content': SET_RULES.format(wanted=len(chunk)) + (
                        '\n- ANIME DRAMA: include the training ground, the place of the threat and the battle spot.'
                        if anime else '')},
                    {'role': 'user', 'content': json.dumps({
                        'main_places': [{'name': s.name, 'kind': s.kind, 'floor': s.floor, 'walls': s.walls,
                                         'mood': s.mood} for s in mains],
                        'hero_prop': production.hero_prop.name, 'narrator': production.lead,
                        'other_person': production.other, 'scenes': chunk,
                        'already_designed_spots': [item.get('name', '') for item in ideas[-10:] if item]},
                        ensure_ascii=False)},
                ], budget, schema, temperature=.45, predict=6000)
                found = [item.model_dump() for item in SetBreakdown.model_validate(data).sets]
            except (ValueError, KeyError, TypeError, RuntimeError, OSError):
                found = []
            if len(found) > len(chunk_ideas):
                chunk_ideas = found
            if len(chunk_ideas) >= len(chunk):
                break
        if len(chunk_ideas) >= len(chunk):
            ideas.extend(chunk_ideas[:len(chunk)])
        else:
            ideas.extend(chunk_ideas + [None] * (len(chunk) - len(chunk_ideas)))
    sets = []
    for k, (place, lines, spots) in enumerate(groups):
        main = mains[place].model_dump(exclude={'slot', 'first_line'})
        picked = ideas[k] if k < len(ideas) else None
        if picked is not None:
            idea = picked
        else:
            line_text = ' '.join(beats[line - 1] for line in lines)
            spot_hint = next((x for x in spots if x), 'another angle')[:18]
            base_pieces = [dict(p) for p in main.get('pieces', ())]
            shift = k % max(1, len(base_pieces))
            rotated = base_pieces[shift:] + base_pieces[:shift]
            have_k = {p['kind'] for p in rotated}
            for pat, kind_p, where in LINE_PIECES:
                if kind_p not in have_k and re.search(pat, line_text, re.I) and where in (None, main['kind']) and \
                        belongs(kind_p, main['kind'], main['name'].casefold(), (kind_p,)):
                    if rotated:
                        rotated[-1] = {'kind': kind_p, 'spot': '', 'color': 'wood', 'text': ''}
                    else:
                        rotated.append({'kind': kind_p, 'spot': '', 'color': 'wood', 'text': ''})
                    have_k.add(kind_p)
                    break
            idea = dict(main, name=f"{main['name'][:24]}, {spot_hint}", pieces=rotated)
        if idea['kind'] == main['kind']:  # one place keeps its main floor & backdrop continuity
            idea.update(floor=main['floor'], walls=main['walls'], backdrop=main['backdrop'])
        sets.append(dict(idea, first_line=lines[0]))
    sets = sanitize_sets(sets)
    if say:
        say(f'Designed {len(sets)} sets for {count} lines across {len(set(p for p, _, _ in groups))} places')
    return production.model_copy(update={'sets': [StorySet.model_validate(item) for item in sets]})


CAMERAS_BY_NEED = ('left', 'right', 'two', 'overhead', 'low', 'wide', 'insert', 'shoulder')


def director_pass(beats, board, production, prop_ready, anime=None):
    """Turn the storyboard into valid shots. Fixes every staging contradiction in code instead of retrying."""
    used_sets = {s.slot: s for s in production.sets}
    order = [s.slot for s in production.sets]
    plan = list(board)
    anchored = bool(production.sets) and all(s.first_line for s in production.sets)
    if anchored:  # the scene list decides where each line happens
        starts = sorted((s.first_line, s.slot) for s in production.sets)
        for i, b in enumerate(plan):
            plan[i] = b.model_copy(update={'set': [slot for line, slot in starts if line <= i + 1][-1]})
    # Keep the storyboard's set changes but guarantee four places in story order.
    elif len({b.set for b in plan if b.set in used_sets}) < 4:
        chunk = max(1, len(plan) // min(len(order), 5))
        for i, b in enumerate(plan):
            plan[i] = b.model_copy(update={'set': order[min(i // chunk, len(order) - 1)]})
    sets_in_order = [b.set for b in plan]
    if not anchored and sum(x != y for x, y in zip(sets_in_order, sets_in_order[1:])) < 4 and len(plan) > 8:
        home = sets_in_order[0] if sets_in_order[0] != sets_in_order[-1] else order[1]
        for i in range(len(plan) - 2, len(plan)):
            plan[i] = plan[i].model_copy(update={'set': home})
    shots = []
    previous = None
    for i, (text, b) in enumerate(zip(beats, plan)):
        location = b.set if b.set in used_sets else order[min(i * len(order) // len(beats), len(order) - 1)]
        cast, actor, action, camera = b.cast, b.actor, b.action, b.camera
        obj = 'custom_a' if prop_ready and (b.hero_prop_visible or camera == 'insert' or action in (
            'give', 'pick_up', 'set_down', 'carry', 'press', 'draw')) else 'none'
        if i == 0:  # every film opens differently: a low hero angle, a high establishing view or a close-up
            camera = ('low', 'overhead', 'left')[zlib.crc32(text.encode('utf-8')) % 3]
            action, cast, actor = 'look', 'left', 'left'
        if action in ('give', 'pick_up', 'set_down', 'carry', 'press', 'draw') and obj == 'none':
            action = 'reach'
        if action == 'give':
            cast = 'both'
        if cast == 'empty' and (action not in ('idle', 'look') or camera not in ('wide', 'overhead', 'insert')):
            cast = actor
        if cast not in (actor, 'both') and cast != 'empty':
            actor = 'left' if cast == 'left' else 'right'
        if camera == 'insert' and obj == 'none':
            camera = 'overhead' if previous != 'overhead' else 'left'
        if camera in ('shoulder', 'two') and cast != 'both':
            camera = actor if previous != actor else 'wide'
        if camera == 'follow' and action not in MOVING:
            camera = 'wide'
        if camera == previous:
            camera = next(c for c in CAMERAS_BY_NEED if c != previous and (c != 'insert' or obj != 'none')
                          and (c not in ('shoulder', 'two') or cast == 'both'))
        if cast == 'empty':
            action = 'idle'
        light = b.light
        story_set = used_sets[location]
        shots.append({
            'camera': camera, 'speaker': 'narrator', 'actor': actor, 'action': action,
            'expression': b.expression, 'prop': 'none', 'sign': 'NONE', 'text': text,
            'blocking': {
                'location': location, 'light': light, 'cast': cast, 'object': obj,
                'state': 'rest', 'sound': ('room' if story_set.kind == 'interior' else
                                           'footsteps' if action in MOVING else 'hush' if light == 'night' else 'wind'),
                'hold': .03 if i < len(beats) - 1 else .5, 'seated': None,
                'transition': 'memory' if light == 'memory' and (not shots or shots[-1]['blocking']['light'] != 'memory') else 'cut',
                'crowd': b.townspeople if camera in ('wide', 'overhead', 'low', 'follow', 'two', 'shoulder') else 0,
                'rule': b.mark,
            },
        })
        previous = camera
    shots[0]['blocking']['crowd'] = max(4, shots[0]['blocking']['crowd'])
    match_lines(shots, production, prop_ready)
    show_rule(shots, production)
    trust_the_line(shots)
    vary_actions(shots)
    act_out(shots, anime)
    fix_seating(shots)
    film_grammar(shots, production)
    frame_actions(shots)
    last = shots[-1]
    shots.append({'camera': 'wide' if last['camera'] != 'wide' else 'overhead', 'speaker': 'none',
                  'actor': last['actor'], 'action': 'idle', 'expression': 'neutral', 'prop': 'none',
                  'sign': 'NONE', 'text': '', 'blocking': dict(last['blocking'], hold=1.3, crowd=0,
                                                                transition='cut',
                                                                cast=last['blocking']['cast'] if last['blocking']['cast'] != 'empty' else 'left')})
    if shots[-1]['camera'] == 'wide' and shots[-1]['action'] == 'idle' and shots[-2]['camera'] == 'wide':
        shots[-1]['camera'] = 'overhead'
    return shots


NUMBER_WORDS = {
    'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6',
    'seven': '7', 'eight': '8', 'nine': '9', 'ten': '10', 'eleven': '11', 'twelve': '12',
    'thirteen': '13', 'fourteen': '14', 'fifteen': '15', 'sixteen': '16', 'seventeen': '17',
    'eighteen': '18', 'nineteen': '19', 'twenty': '20', 'thirty': '30', 'forty': '40',
    'fifty': '50', 'sixty': '60', 'seventy': '70', 'eighty': '80', 'ninety': '90',
    'ninety-nine': '99', 'hundred': '100',
}
TOWNSPERSON = re.compile(r"\b(?:Mr|Mrs|Ms|Miss)\.? [A-Z][a-z]+|\b(?:neighbou?r|baker|teacher|bus driver|driver|"
                         r"firefighter|cop|officer|mayor|doctor|nurse|mailman|postman|postwoman|mail carrier|grocer|"
                         r"coach|cashier|blacksmith|smith|shopkeeper|farmer|fisherman|guard|soldier|librarian|janitor|"
                         r"chef|cook|waiter|waitress|clerk|pilot|plumber|mechanic|vendor|merchant|principal|"
                         r"elder|stranger|beggar|passenger|customer|patient|client|child|student|worker|scientist|"
                         r"artist|musician|patron|barista|businessman|businesswoman|commuter|passerby|pedestrian|"
                         r"jogger|rider|cyclist|biker|skater|teen|teenager|"
                         r"kid|girl|boy|man|woman|lady|guy|old \w+)\b|"
                         # a capitalised name's possessive ("Mia's"), never a contraction ("There's") or family word
                         r"\b(?!(?:there|that|here|what|where|who|everyone|everything|nobody|somebody|someone|"
                         r"grandpa|grandma|dad|mom|mum|today|tonight)'s)(?-i:[A-Z][a-z]{2,})(?='s\b)", re.I)
NEIGHBOURS = r"(?:neighbou?r|friend|teacher|coach|boss|partner|landlord|bus driver|barber|baker|dad|mom|mother|father|sister|brother|grandma|grandpa)"
NARRATOR = re.compile(rf"\b(?:I|[Mm]e|[Mm]ine)\b|\b[Mm]y\b(?! {NEIGHBOURS}'?s?\b)")


def plain(text):
    """Straight quotes, so name's and name’s read the same."""
    return text.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')


DAY = re.compile(r"\b(?:morning|noon|midday|afternoon|sunny|sunlight|sunshine|daylight|breakfast|lunch\w*|recess|school day)\b", re.I)
NIGHT = re.compile(r"\b(?:night|midnight|dark|moon\w*|stars?|asleep|bedtime|2 ?a\.?m|3 ?a\.?m)\b", re.I)
LINE_PIECES = (
    (r'\bstairs?\b|\bsteps\b', 'stairs', 'interior'), (r'\bwindow', 'window', 'interior'),
    (r'workbench|\bdesk\b', 'desk', 'interior'), (r'\bdoor\b|doorway', 'door', None),
    (r'\bbed\b', 'bed', 'interior'), (r'couch|sofa', 'sofa', 'interior'), (r'\btv\b|television', 'tv', 'interior'),
    (r'fridge', 'fridge', 'interior'), (r'\bstove|oven', 'stove', 'interior'), (r'bookshel|books\b', 'bookshelf', 'interior'),
    (r'fence', 'fence', 'exterior'), (r'weeds|flower|garden|bush', 'bush', 'exterior'), (r'\btree', 'tree', 'exterior'),
    (r'bench', 'bench', None), (r'mailbox', 'mailbox', 'exterior'), (r'streetlight|lamppost|street lamp', 'streetlamp',
                                                                       'exterior'),
    (r'\bbus\b', 'bus', 'exterior'), (r'\bcar\b', 'car', 'exterior'), (r'fountain', 'fountain', 'exterior'),
    (r'campfire|\bfire\b', 'campfire', 'exterior'), (r'clock', 'wall_clock', 'interior'),
    (r'boxes|\bbox(?:es)?\b', 'boxes', None), (r'ladder|hatch', 'ladder_hatch', 'interior'),
    (r'photo|picture|frame', 'picture_frame', 'interior'), (r'\blamp\b', 'floor_lamp', 'interior'),
    (r'\bteller\b|\bbank counter\b', 'bank_counter', 'interior'), (r'\bvault\b', 'vault_door', 'interior'),
    (r'\bwhiteboard\b|\bchalkboard\b', 'whiteboard', 'interior'),
    (r'\bbicycle\b|\bbike\b', 'bicycle', 'exterior'), (r'\bdumpster\b', 'dumpster', 'exterior'),
    (r'\brover\b', 'mars_rover', 'exterior'), (r'\brocket\b|\bspaceship\b', 'rocket', 'exterior'),
    (r'\bcat\b|\bkitten\b', 'cat', None), (r'\bdog\b|\bpuppy\b', 'dog', None),
    (r'\bpencil\b', 'pencil', None), (r'\blunchbox\b', 'lunchbox', None), (r'\blunch bag\b', 'lunch_bag', None),
)


# a bystander introduced with a determiner ("a kid", "the cashier", "another customer"), never "I was a kid"
STRANGER = re.compile(r"(?<!\bwas )(?<!\bam )(?<!\bwere )(?<!\bbe )(?<!\bbeing )(?<!\blike )(?<!\bas )(?<!\bstill )\b(?:a|an|the|another|one|some|this|that|every|each)\s+(?:[a-z]+\s+)?(?:neighbou?r|baker|teacher|"
                      r"driver|firefighter|officer|mayor|doctor|nurse|mail carrier|grocer|coach|cashier|shopkeeper|farmer|"
                      r"guard|librarian|janitor|chef|cook|waiter|waitress|clerk|vendor|merchant|principal|elder|stranger|"
                      r"passenger|customer|client|child|student|worker|artist|musician|barista|commuter|passerby|"
                      r"pedestrian|jogger|rider|cyclist|skater|teen|teenager|kid|girl|boy|man|woman|lady|guy)\b", re.I)
OTHER_PRONOUN = re.compile(r"\b(?:he|him|his|she|her|hers)\b", re.I)
WE = re.compile(r"\b(?:we|us|our)\b", re.I)
HANDS_WITHOUT_PROP = {'give': 'reach', 'pick_up': 'reach', 'set_down': 'reach', 'carry': 'look', 'press': 'reach', 'draw': 'reach'}
PROP_ADJECTIVES = {'broken', 'small', 'tiny', 'little', 'shiny', 'old', 'rusted', 'rusty', 'iron', 'silver', 'gold',
                   'golden', 'brass', 'copper', 'wooden', 'glass', 'red', 'blue', 'green', 'black', 'white', 'cracked',
                   'worn', 'dusty', 'faded', 'secret', 'magic', 'glowing', 'ancient', 'heavy', 'dad', 'mom'}


def prop_nouns(name):
    """The words that mean the hero prop in a line: its noun(s), not its adjectives, so "earbud case" is found
    in "my earbuds" and "rusted iron ring" in "my ring"."""
    words = re.findall(r"[a-z]{3,}", re.sub(r"'s\b", '', name.casefold().replace('_', ' ')).split(' of ')[0])
    nouns = [w for w in words if w not in PROP_ADJECTIVES]
    return nouns or words[-1:]


def cast_from_line(shots, i, mentions, b):
    """Who is on screen comes from the words. Once the narrator's story has started, a line with I/me/my and no
    he/she/name is the narrator alone (unless they hand something over, or the line just before or after in the
    same place is about the other person, so a talk stays a two-shot). A line with nobody in it ("It turns into a
    statue") keeps the people of the line before. "We" is both of them."""
    shot = shots[i]
    text = plain(shot['text'])
    here = b['location']
    if WE.search(text) and 'right' in {shots[j]['actor'] for j in range(max(0, i - 2), i)} | (
            {'right'} if mentions[i] else set()):
        b['cast'] = 'both'
        return
    if mentions[i]:
        return
    if NARRATOR.search(text):
        shot['actor'] = 'left'
        nearby = any(mentions[j] for j in (i - 1, i + 1)
                     if 0 <= j < len(shots) and shots[j]['blocking']['location'] == here)
        if b['cast'] != 'left' and not (b['cast'] == 'both' and (nearby or shot['action'] == 'give')):
            b['cast'] = 'left'
        return
    if i and shots[i - 1]['blocking'].get('featured') is None and shots[i - 1]['blocking']['cast'] != 'empty':
        before = shots[i - 1]
        shot['actor'] = before['actor']
        b['cast'] = before['blocking']['cast']


CREATURE = re.compile(r"\b(?:monsters?|beasts?|creatures?|demons?|dragons?|golems?|titans?|ghouls?|wraiths?|"
                      r"phantoms?|ogres?|kaiju|serpents?|abominations?|behemoths?|leviathans?|colossus)\b", re.I)
DEFEATED = re.compile(r"\b(?:statue|frozen|freez\w*|petrif\w*|stone|defeat\w*|dies|died|dead|destroy\w*|"
                      r"vanish\w*|dissolv\w*|seal\w*|shatter\w*|crumbl\w*|collaps\w*|lifeless|still|solid|"
                      r"anchor\w*|stops? moving|gone)\b", re.I)
CREATURE_SHAPES = (('blob', r'liquid|mercury|slime|ooze|shadow|mist|smoke|blob|pool|puddle|goo|tar|sludge|swarm'),
                   ('beast', r'beast|wolf|dragon|serpent|hound|bear|lion|claw|fang|tiger|snake|lizard'),
                   ('giant', r'giant|golem|titan|ogre|colossus|knight|armou?r|stone|iron|robot'))
CREATURE_COLORS = (('silver', r'mercury|silver|steel|metal|chrome|iron'), ('black', r'shadow|dark|black|void|ink'),
                   ('red', r'fire|flame|lava|ember|blood|crimson|red'), ('blue', r'ice|frost|water|sea|tide|blue'),
                   ('green', r'poison|toxic|acid|slime|rot|swamp|green'), ('gold', r'gold|sun'),
                   ('white', r'ghost|bone|pale|white'))


FIGURATIVE_CREATURE = re.compile(
    r"\b(?:like|as|were|was|are|be|called?|becom\w*|seem\w*|belong\w* to|"
    r"(?:make|makes|made) [^.,!?]+|don'?t see|didn'?t see|never see|no|not|without|kill\w*|hunt\w*) "
    r"(?:a |the |any )?(?:monsters?|beasts?|creatures?|demons?|dragons?)\b",
    re.I,
)


def show_threat(shots, production):
    """Put the story's monster on screen. Lines that name it (a creature word or its own name, "the Mercury
    Shadow"), or say "it" right after one, show it looming behind the cast; once a line beats it ("turns into a
    statue"), it stays beaten. Those lines are framed wide or low so it is in the picture, and an idle cast
    recoils. Returns the creature's look, or None when the story has no monster (fewer than two mentions)."""
    people = {production.lead.casefold(), production.other.casefold()}
    texts = [plain(s['text']) for s in shots]
    hits = [i for i, text in enumerate(texts) if CREATURE.search(FIGURATIVE_CREATURE.sub('', text))]
    name = None
    for i in hits:
        for j in range(max(0, i - 2), min(len(texts), i + 3)):
            found = re.search(r"\bthe ((?:[A-Z][a-z]+ ){0,2}[A-Z][a-z]+)\b(?!'s? (?:office|house|room))", texts[j])
            if found and found[1].casefold() not in people and not re.match(r'(?:In|On|At|The)\b', found[1]):
                name = found[1]
                break
        if name:
            break
    named = [i for i, text in enumerate(texts) if name and name in text]
    lines = sorted(set(hits) | set(named))
    if len(lines) < 2:
        return None
    for i in list(lines):  # "it" keeps the monster on screen line after line, up to the line that beats it
        while i + 1 < len(texts) and i + 1 not in lines and re.search(r'\bit\b', texts[i + 1], re.I) and (
                DEFEATED.search(texts[i + 1]) or not NARRATOR.search(texts[i + 1].split(',')[0])):
            i += 1
            lines.append(i)
            if DEFEATED.search(texts[i]):
                break
    lines = sorted(set(lines))
    words = ' '.join(texts[i] for i in lines) + ' ' + (name or '')
    shape = next((kind for kind, pattern in CREATURE_SHAPES if re.search(pattern, words, re.I)), 'giant')
    color = next((kind for kind, pattern in CREATURE_COLORS if re.search(pattern, words, re.I)), 'purple')
    beaten = False
    for i in lines:
        shot, b = shots[i], shots[i]['blocking']
        beaten = beaten or bool(DEFEATED.search(texts[i]))
        b['creature'] = 'still' if beaten else 'attack'
        b['cast'] = b['cast'] if b['cast'] != 'empty' else shot['actor']
        if shot['camera'] in ('left', 'right', 'shoulder', 'two', 'insert'):
            shot['camera'] = 'low' if i == 0 or shots[i - 1]['camera'] != 'low' else 'wide'
            b['object'] = 'none' if shot['camera'] != 'insert' else b['object']
        if not beaten and shot['action'] in ('idle', 'look', 'ponder', 'nod', 'celebrate', 'sit'):
            shot['action'], shot['expression'] = 'recoil', 'worried'
    return {'name': (name or 'the monster')[:44], 'shape': shape, 'color': color}


def other_leads(text, other, story_started):
    """True when the other person drives the line: "Every Sunday, Dad pulls weeds", "He looks up" once the
    narrator's own story has begun, or a quote tagged with them ("...," he says), never "...," I tell him."""
    if text.lstrip().startswith('"'):
        tag = text.split('"')[2] if text.count('"') >= 2 else ''
        return bool(re.match(rf'\s*,?\s*(?:{other}|he|she)\b', tag, re.I)) and not re.match(r'\s*,?\s*I\b', tag)
    pronoun = '|He|She' if story_started else ''
    return bool(re.match(rf'\s*(?:[A-Z][^,.!?"]{{0,28}},\s*)?(?:{other}|[Mm]y (?:dad|mom|father|mother){pronoun})\b',
                         text))


BENDING = ('pick_up', 'set_down', 'kneel', 'reach')


WIDE_SHOTS = ('wide', 'overhead', 'low')


def film_grammar(shots, production):
    """Cut like a film: the first shot in a new place shows the place (a ground-level shot outside, a wide or
    high angle inside), the next shot in that place cuts in to a face, and a quoted line between two people is
    shot over the shoulder. Sets of one place share floor and walls, so a new place is a new look."""
    looks = {s.slot: (s.kind, s.floor, s.walls) for s in production.sets}
    kinds = {s.slot: s.kind for s in production.sets}
    previous = None
    for i, shot in enumerate(shots):
        b = shot['blocking']
        here = looks.get(b['location'], b['location'])
        if i and shot['camera'] not in ('insert', 'follow'):
            before = shots[i - 1]['camera']
            if here != previous and shot['camera'] not in WIDE_SHOTS:
                shot['camera'] = ('low' if kinds.get(b['location']) == 'exterior' and before != 'low' else
                                  'wide' if before != 'wide' else 'overhead')
            elif here == previous and shot['camera'] in WIDE_SHOTS and before in WIDE_SHOTS:
                shot['camera'] = 'shoulder' if b['cast'] == 'both' else shot['actor']
            if here == previous and b['cast'] == 'both' and '"' in plain(shot['text']):
                shot['camera'] = 'shoulder'
        previous = here


def frame_actions(shots):
    """Last word on framing once the actions are final: a head-and-shoulders close-up cannot hold a figure bending
    to the floor or reaching low, so those become a wide shot."""
    for shot in shots:
        if shot['camera'] in ('left', 'right') and shot['action'] in BENDING:
            shot['camera'] = 'wide'


def match_lines(shots, production, prop_ready):
    """Make every shot show what its line is about, in code, because a small storyboard model drifts.

    - A townsperson the opening describes ("Leo's 4 bobs as he drops his sketchbook") gets their own shot with
      their own mark, instead of the lead or Dad standing in for them.
    - A line about the other person puts them on screen (including pronouns he/him/his/she/her and "we");
      a line that starts with them makes them the actor.
    - The hero prop is in frame whenever the line names it, with an insert the first time it matters.
    - Things the narration names (porch steps, a kitchen window, a workbench) are added to that set.
    - A place where the narration says night is lit as night for the whole visit.
    """
    other_parts = [re.escape(production.other)]
    for part in re.findall(r'[A-Za-z]{3,}', production.other):
        if part.casefold() not in ('the', 'old', 'big', 'new', 'little', 'young'):
            other_parts.append(re.escape(part))
    other = '|'.join(dict.fromkeys(other_parts))
    other_re = re.compile(rf'\b(?:{other}|my (?:dad|mom|father|mother|sister|brother|grandma|grandpa))\b', re.I)
    prop_words = prop_nouns(production.hero_prop.name)
    prop_re = re.compile(r'\b(?:' + '|'.join(re.escape(w[:-1] if w.endswith('s') else w) for w in prop_words) +
                         r')s?\b', re.I) if prop_words else None
    rule = production.rule
    exception = next((i for i, s in enumerate(shots) if NARRATOR.search(plain(s['text']))), len(shots))
    is_word_rule = rule.kind == 'label' and not re.search(r'\d', rule.crowd.text or '')
    rule_cue_re = re.compile(r'\b(?:number|mark|tag|word|label|count|counter|score|badge|glow|aura|footprints?|prints?|trail|jumps?|ticks?|rises?|drops?|flashes?|reads?|says?)\b', re.I)
    num_pat = '|'.join(sorted(NUMBER_WORDS, key=len, reverse=True))
    bound_num_re = re.compile(
        rf'\b(?:number|mark|tag|count|counter|score|badge|reads?|says?|shows?|stamped|marked|hits?|jumps?(?:\s+to)?|drops?(?:\s+to)?|turns?(?:\s+into)?|at|of|is|was)\s+(?:a\s+|red\s+|gold\s+|green\s+|blue\s+|yellow\s+|black\s+|white\s+)?(\d{{1,3}}|{num_pat})\b',
        re.I,
    )
    noun_after_re = r'(?!\s+(?:of|person|people|kid|kids|boy|boys|girl|girls|man|men|woman|women|lady|guy|student|students|friend|friends|copy|copies|photo|photos|picture|pictures|paper|papers|minute|minutes|hour|hours|day|days|week|weeks|month|months|year|years|step|steps|row|rows|seat|seats|ticket|tickets|tray|trays|table|tables|bag|bags|request|requests|try|tries|time|times|other|more)\b)'
    for i, shot in enumerate(shots[1:], 1):
        text, b = plain(shot['text']), shot['blocking']
        if other_re.search(text) or not TOWNSPERSON.search(text):
            continue
        # "a student notices my seven": the stranger stands beside me instead of the line showing only me
        beside_me = bool(i >= exception and NARRATOR.search(text) and STRANGER.search(text)
                         and not (WE.search(text) or OTHER_PRONOUN.search(text)))
        if i >= exception and not beside_me and (NARRATOR.search(text) or WE.search(text) or OTHER_PRONOUN.search(text)):
            continue
        if i >= exception and not beside_me and not (rule_cue_re.search(text) or STRANGER.search(text)):
            continue
        quoted = re.search(r'["\']([A-Za-z0-9!?%+.-]{1,10})["\']', text)
        explicit_word = re.search(
            r'\b(?:word|label|mark|tag|badge|reads?|says?|shows?|stamped|marked)\s+(?:as\s+|with\s+)?["\']?([A-Za-z0-9!?%+.-]{1,10})["\']?',
            text, re.I)
        bound = bound_num_re.search(text)
        bound_val = (NUMBER_WORDS.get(bound[1].casefold(), bound[1]) if bound else '')
        number = re.search(rf'(?<!-)\b\d{{1,3}}\b(?!-){noun_after_re}', text)
        word_num = (None if is_word_rule and re.fullmatch(r'[A-Z]{2,}[A-Z0-9]*', rule.crowd.text or '') else
                    re.search(rf'(?<!-)\b({num_pat})\b(?!-(?:hour|minute|second|day|week|month|year)\b){noun_after_re}', text, re.I))
        num_mark = bound_val or (number[0] if number else (NUMBER_WORDS.get(word_num[1].casefold(), '') if word_num else ''))
        text_mark = quoted[1] if quoted else (explicit_word[1] if explicit_word else '')
        mark = ((text_mark or num_mark) if is_word_rule else (num_mark or text_mark)) if rule.kind == 'label' else ''
        color_hit = COLOR_WORD_RE.search(text) if rule.kind in ('aura', 'trail') and GLOW_WORD_RE.search(text) else None
        color_mark = COLOR_ALIASES.get(color_hit[1].casefold(), '').upper() if color_hit else ''
        b['featured'] = (mark or color_mark or (rule.crowd.text if rule.kind == 'label' else ''))[:7].upper()
        if beside_me:  # the stranger takes the second spot (see blender/rules.featured_side)
            # a number in this line is usually mine ("notices my seven"), so the stranger wears the town's mark
            b['featured'] = (color_mark or (rule.crowd.text if rule.kind == 'label' else ''))[:7].upper()
            b['cast'] = 'both'
            shot['actor'] = 'right' if STRANGER.match(text) or re.match(r'^\W*(?:at|in|on|by)\b[^,]{0,40},\s*(?:a|an|the|another|one)\b', text, re.I) else 'left'
            shot['camera'] = 'two' if shot['camera'] in ('shoulder', 'insert', 'follow', 'left', 'right', 'overhead') else shot['camera']
            b['crowd'] = 0
            b['object'] = 'none'
            if shot['action'] in ('give', 'pick_up', 'set_down', 'carry', 'press', 'draw'):
                shot['action'] = 'look'
            continue
        b['cast'], shot['actor'] = 'left', 'left'
        shot['camera'] = 'left' if shot['camera'] in ('shoulder', 'two', 'insert', 'follow') else shot['camera']
        in_set = next((s for s in production.sets if s.slot == b['location']), None)
        is_ext = in_set and in_set.kind == 'exterior'
        b['crowd'] = max(b['crowd'], 3 if is_ext else 2) if (shot['camera'] in ('wide', 'low', 'overhead') or is_ext) else 0
        b['object'] = 'none'
        if shot['action'] in ('give', 'pick_up', 'set_down', 'carry', 'press', 'draw'):
            shot['action'] = 'look'
    inserts = 0
    other_item_re = re.compile(rf'\b(?:note|letter|photo|picture|card|gift|box|message|handwriting)\s+(?:from|of|by)\s+(?:{other})\b', re.I)
    mentions = []
    for i, s in enumerate(shots):
        txt = plain(s['text'])
        has_other = bool(other_re.search(txt) or i >= exception and (OTHER_PRONOUN.search(txt) or WE.search(txt)))
        # "Inside is a note from Leo" in my room shows me finding it, unless Leo is also speaking/acting in the line
        if has_other and other_item_re.search(txt) and not (OTHER_PRONOUN.search(txt) or '"' in txt or WE.search(txt)):
            has_other = False
        mentions.append(has_other)
    for i, shot in enumerate(shots):
        text, b = plain(shot['text']), shot['blocking']
        if b.get('featured') is not None:
            continue
        if i >= exception and b['cast'] != 'empty':
            cast_from_line(shots, i, mentions, b)
        if mentions[i]:
            has_self = bool(NARRATOR.search(text) or WE.search(text))
            if has_self:
                b['cast'] = 'both'
            elif b['cast'] in ('left', 'empty'):
                b['cast'] = 'right'
                shot['actor'] = 'right'
        if other_leads(text, other, i >= exception):
            shot['actor'] = 'right'
            b['cast'] = 'both' if b['cast'] == 'both' or NARRATOR.search(text) or WE.search(text) else 'right'
        elif i >= exception and re.search(rf"\b(?:his|her|{other}'s) (?:mark|number|glow|light|aura|footprints?|"
                                          rf"trail|label|count)\b", text, re.I):
            shot['actor'], shot['action'], shot['expression'] = 'right', 'recoil', 'worried'
            b['cast'] = 'both' if b['cast'] == 'both' or NARRATOR.search(text) or WE.search(text) else 'right'
            if shot['camera'] == 'left':
                shot['camera'] = 'right'
        names_prop = bool(prop_ready and prop_re and (prop_re.search(text) or i and re.search(r'\bit\b', text, re.I)
                                                      and prop_re.search(plain(shots[i - 1]['text']))))
        if not names_prop and b['object'] == 'custom_a':  # never the hero prop on a line about a ledger or a chain
            b['object'] = 'none'
            shot['action'] = HANDS_WITHOUT_PROP.get(shot['action'], shot['action'])
        if names_prop:
            b['object'] = 'custom_a'
            if inserts < 3 and (i == 0 or shots[i - 1]['camera'] != 'insert') and shot['action'] != 'give' and \
                    re.search(r'\b(?:see|find|found|pick|hold|held|grab|open|look|show|notice|spot|there|'
                              r'wear|wore|worn|clutch|grip|check|pull|tap|touch|drop|hand|pass|slide|slid|lift|tuck)\w*',
                              text, re.I):
                shot['camera'] = 'insert'
                inserts += 1
        # An insert is a close-up of the prop: only when the line names it, and never mid hand-off.
        if shot['camera'] == 'insert' and (not names_prop or b['object'] == 'none' or shot['action'] == 'give'):
            shot['camera'] = 'two' if shot['action'] == 'give' and b['cast'] == 'both' else shot['actor']
        if shot['camera'] in ('shoulder', 'two') and b['cast'] != 'both':
            shot['camera'] = shot['actor']
        # A reaching arm sits between the lens and the prop; an insert shows the prop held still in the hands.
        if shot['camera'] == 'insert' and shot['action'] in ('pick_up', 'set_down', 'carry', 'reach'):
            shot['action'] = 'look'
    sets = {s.slot: s for s in production.sets}
    for slot, story_set in sets.items():
        lines = ' '.join(s['text'] for s in shots if s['blocking']['location'] == slot)
        have = {p.kind for p in story_set.pieces}
        spots = [spot for spot in ('back_left', 'back_right', 'mid_left', 'mid_right', 'back_center', 'far_left',
                                   'far_right') if spot not in {p.spot for p in story_set.pieces}]
        for pattern, kind, where in LINE_PIECES:
            if len(story_set.pieces) >= 12 or not spots:
                break
            if kind not in have and re.search(pattern, lines, re.I) and where in (None, story_set.kind) and \
                    belongs(kind, story_set.kind, story_set.name.casefold(), (kind,)):
                story_set.pieces.append(SetPiece(kind=kind, spot=spots.pop(0), color='wood', text=''))
                have.add(kind)
        light = 'night' if NIGHT.search(lines) else 'day' if DAY.search(lines) else 'dawn'
        for s in shots:
            if s['blocking']['location'] == slot and s['blocking']['light'] != 'memory':
                s['blocking']['light'] = light


def _word_nums_for(text):
    words = {'0': 'zero', '1': 'one', '2': 'two', '3': 'three', '4': 'four', '5': 'five',
             '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine', '10': 'ten', '11': 'eleven',
             '12': 'twelve', '13': 'thirteen', '14': 'fourteen', '15': 'fifteen', '16': 'sixteen',
             '17': 'seventeen', '18': 'eighteen', '19': 'nineteen', '20': 'twenty', '99': 'ninety-nine'}
    key = str(text or '').strip()
    return words.get(key, '')


def show_rule(shots, production):
    """The town rule stays visible on everyone, like the references. Only the twist/climax section changes the mark,
    matched to the exact line & character whose mark transforms so marks never swap actors."""
    twist_from = int(len(shots) * .65)
    rule = production.rule
    can_change = bool(rule and rule.changed)
    for i, shot in enumerate(shots):
        state = shot['blocking'].get('rule', 'shown')
        if state == 'hidden' or state == 'changed' and (i < twist_from or not can_change):
            shot['blocking']['rule'] = 'shown'
    if not can_change:
        return
    if all(not s.get('text') for s in shots):
        return  # synthetic unit mocks with pre-set flags and no spoken lines
    differs_left = (rule.changed.color != rule.left.color or rule.changed.text != rule.left.text)
    differs_right = (rule.changed.color != rule.right.color or rule.changed.text != rule.right.text)
    if not (differs_left or differs_right):
        return
    mark_txt = (rule.changed.text or '').strip().upper()
    mark_word = _word_nums_for(mark_txt)
    mark_col = (rule.changed.color or '').casefold()
    change_verb = re.compile(r'\b(?:becomes?|turns?(?: into)?|drops? to|jumps? to|ticks? (?:up|down)|flashes?|fades?|resets?|rises? to|falls? to|hits?)\b', re.I)

    def _matches_change(s):
        low = (s.get('text') or '').casefold()
        if not low:
            return False
        if mark_txt and re.search(rf'\b{re.escape(mark_txt.casefold())}\b', low):
            return True
        if mark_word and re.search(rf'\b{re.escape(mark_word)}\b', low):
            return True
        if change_verb.search(low) and (mark_col in low or re.search(r'\b(?:zero|one|two|three|four|five|number|count|counter|mark|tag)\b|\d+', low)):
            return True
        return False

    late = [idx for idx in range(twist_from, len(shots)) if shots[idx].get('text')]
    t_idx = next((idx for idx in late if change_verb.search(shots[idx].get('text', '')) and _matches_change(shots[idx])), None)
    if t_idx is None:
        t_idx = next((idx for idx in late if _matches_change(shots[idx])), None)
    if t_idx is None:
        if any(s['blocking'].get('rule') == 'changed' for s in shots[twist_from:]):
            t_idx = next(idx for idx in range(twist_from, len(shots)) if shots[idx]['blocking'].get('rule') == 'changed')
        else:
            t_idx = next((idx for idx in reversed(late[:-1] or late)
                          if (mark_col and mark_col in shots[idx]['text'].casefold())
                          or '"' in plain(shots[idx]['text'])), None)
    if t_idx is None:
        return
    # Determine whether changed mark belongs to Me (left) or other (right) using verb-subject proximity first
    low_t = (shots[t_idx].get('text') or '').casefold()
    left_subj = bool(re.search(r'\bmy\b[^.!?]{0,30}\b(?:becomes?|turns?|drops?|jumps?|ticks?|rises?|falls?|flashes?|fades?|resets?|hits?)\b', low_t))
    right_subj = bool(re.search(r'\b(?:his|her|dad\'?s?|mom\'?s?|brother\'?s?|sister\'?s?)\b[^.!?]{0,30}\b(?:becomes?|turns?|drops?|jumps?|ticks?|rises?|falls?|flashes?|fades?|resets?|hits?)\b', low_t))
    left_cue = left_subj or bool(re.search(r'\b(?:my|i|mine)\b', low_t))
    right_cue = right_subj or bool(re.search(r'\b(?:his|her|dad|mom|brother|sister|leo|sam)\b', low_t))
    side_target = (
        'left' if (left_subj and not right_subj) or (differs_left and not differs_right) or (left_cue and not right_cue)
        else 'right' if (right_subj and not left_subj) or (differs_right and not differs_left) or (right_cue and not left_cue)
        else 'left'
    )
    if hasattr(rule, 'changed_side'):
        try:
            rule.changed_side = side_target
        except Exception:
            pass
    for idx in range(twist_from, len(shots)):
        shots[idx]['blocking']['rule'] = 'changed' if idx >= t_idx else 'shown'
    target = shots[t_idx]
    if target['blocking']['cast'] not in (side_target, 'both'):
        target['blocking']['cast'] = 'both'
    if target['actor'] != side_target and target['blocking']['cast'] in (side_target, 'both'):
        target['actor'] = side_target


HANDLING_LIMITS = {'pick_up': 1, 'set_down': 1, 'give': 1, 'carry': 2, 'press': 1, 'draw': 2}


def limit_handling(shots):
    """Stop the prop shuffle: each handling action at most once or twice, never twice in a row."""
    counts = {}
    previous = None
    for s in shots:
        action = s['action']
        if action in HANDLING_LIMITS:
            counts[action] = counts.get(action, 0) + 1
            if counts[action] > HANDLING_LIMITS[action] or previous in HANDLING_LIMITS:
                s['action'] = 'look' if s['camera'] != 'insert' else 'reach'
                if s['camera'] == 'insert' and s['blocking']['object'] == 'none':
                    s['camera'] = 'left'
        previous = s['action']


def vary_actions(shots):
    """Coverage needs at least five different visible actions and few transit shots."""
    limit_handling(shots)
    reactions = ['nod', 'ponder', 'shake', 'reach', 'celebrate', 'wave']
    moving = [i for i, s in enumerate(shots) if s['action'] in MOVING]
    for i in moving[int(len(shots) * .3):]:
        shots[i]['action'] = 'look'
        if shots[i]['camera'] == 'follow':
            shots[i]['camera'] = 'wide'
    physical = MOVING | HANDLING | POSE_ACTIONS | {'press', 'draw'}
    for s in shots[2:]:
        if sum(x['action'] in physical for x in shots) >= 3:
            break
        if s['action'] in ('look', 'idle', 'nod', 'ponder') and s['blocking']['cast'] in (s['actor'], 'both'):
            s['action'] = 'reach'
    k = 0
    while len({s['action'] for s in shots}) < 5 and k < len(reactions) * 3:
        for s in shots[1:]:
            if s['action'] in ('look', 'idle') and s['blocking']['cast'] in (s['actor'], 'both'):
                s['action'] = reactions[k % len(reactions)]
                break
        k += 1


GESTURES = (
    ('run', r'\b(?:ran|run|runs|running|rushed?|rush(?:es|ing)?|race[sd]?|racing|sprint\w*|fled|flee\w*|chas\w+|dash\w*)\b'),
    ('climb', r'\b(?:climb\w*|ladder|up the stairs)\b'),
    ('walk', r'\b(?:walk\w*|went|go to|goes to|head(?:ed|ing|s)?|follow\w*|cross\w*|wander\w*|sneak\w*|snuck|'
             r'enter\w*|step(?:ped)? (?:in|out|into)|come home|came home|left (?:the|my|our))\b'),
    ('shout', r'\b(?:shout\w*|yell\w*|scream\w*|cr(?:y|ied|ies) out|call(?:ed)? out|beg\w*|demand\w*)\b|!'),
    ('recoil', r'\b(?:gasp\w*|froze|freez\w*|jump(?:ed)? back|stumbl\w*|horrif\w*|terrif\w*|shock\w*|scared|'
               r'afraid|panic\w*|flinch\w*|back(?:ed)? away|can.t breathe|stomach drops)\b'),
    ('point', r'\b(?:point\w*|show(?:s|ed)? (?:me|him|her|them)|look at (?:that|this|him|her)|there it is|accus\w*)\b'),
    ('shake', r'(?:^|["“ ])no[,.!]|\b(?:refus\w*|den(?:y|ied|ies)|shak\w+ (?:my|his|her) head|can.t be|impossible)'),
    ('nod', r'\b(?:nod\w*|agree\w*|yes\b|okay\b|promise\w*)'),
    ('celebrate', r'\b(?:cheer\w*|celebrat\w*|laugh\w*|happy birthday|won\b|win\b|hug\w*|smil\w*|finally)\b'),
    ('sit', r'\b(?:sit|sits|sat|sitting) (?:down|on|in|at|by|alone|beside|next)\b'),
    ('kneel', r'\b(?:kneel\w*|knelt|crouch\w*|bend(?:s)? down|bent down|weed\w*|pull\w* (?:up )?(?:the )?weeds|'
              r'dig\w*|planting|plants? (?:a|the|seeds)|scrub\w*)\b'),
    ('ponder', r'\b(?:wonder\w*|think\w*|thought|realiz\w*|figur\w*|why\b|what if|confus\w*|remember\w*)\b'),
    ('draw', r'\b(?:draws?|drew|drawing|sketch\w*|doodl\w*|writ(?:e|es|ing)|wrote|scribbl\w*|paint\w*|trac(?:e|es|ed))\b'),
    ('reach', r'\b(?:touch\w*|reach\w*|grab\w*|knock\w*|press\w*)\b'),
)
EXPRESSIONS = {'shout': 'surprised', 'recoil': 'worried', 'celebrate': 'happy', 'shake': 'worried',
               'ponder': 'worried', 'point': 'determined', 'draw': 'happy'}


POWER_GESTURES = (
    ('cast', r'\b(?:thr[eo]w\w*|blast\w*|fired?|fireball\w*|swung|swing\w*|slash\w*|struck|strike\w*|cast\w*|'
             r'spell\w*|attack\w*|punch\w*|cut(?:s|ting)? through)\b'),
    ('power', r'\b(?:glow\w*|burst\w*|awaken\w*|power(?:ed|s)? up|surg\w*|flew open|light(?:s|ed)? up|'
              r'blaz\w*|ignit\w*)\b'),
)


def act_out(shots, anime=None):
    """Make each character do what its line says. A small model leaves most shots on look or idle."""
    moving_cap = max(2, int(len(shots) * .3))
    for i, s in enumerate(shots):
        if i == 0 or s['camera'] == 'insert' or s['blocking']['cast'] not in (s['actor'], 'both'):
            continue
        if s['action'] not in ('look', 'idle', 'nod', 'ponder', 'reach'):
            continue
        for action, pattern in (*POWER_GESTURES, *GESTURES) if anime else GESTURES:
            if not re.search(pattern, s['text'], re.I):
                continue
            if action in MOVING and sum(x['action'] in MOVING for x in shots) >= moving_cap:
                continue
            if action == shots[i - 1]['action'] and action not in MOVING:
                continue
            if action in ('sit', 'kneel') and s['blocking'].get('seated'):
                continue
            s['action'] = action
            if action in MOVING and s['camera'] in ('left', 'right', 'shoulder'):
                s['camera'] = 'follow'
            if s['expression'] == 'neutral' and action in EXPRESSIONS:
                s['expression'] = EXPRESSIONS[action]
            break
    still = [s for s in shots[1:] if s['action'] in ('look', 'idle') and s['camera'] != 'insert'
             and s['blocking']['cast'] in (s['actor'], 'both')]
    for k, s in enumerate(still):
        s['action'] = ('ponder', 'point', 'nod', 'reach', 'shake', 'wave')[k % 6]


BODY_WORDS = {
    'sit': r'\b(?:sit|sits|sat|sitting|seated)\b',
    'rise': r'\b(?:stand|stands|stood|get up|gets up|got up|rise|rises|rose)\b',
    'board': r'\b(?:board\w*|get on|gets on|got on|climb(?:s|ed)? (?:on|in)to)\b',
    'pick_up': r'\b(?:(?:pick(?:s|ed)?|scoop(?:s|ed)?|lift(?:s|ed)?)(?:\s+[^.,!?]{1,32})?\s+up|grab(?:s|bed)?|snatch\w*|pull(?:s|ed)? out)\b',
    'set_down': r'\b(?:(?:set(?:s)?|put(?:s|ting)?|lay(?:s|ing)?|laid|place(?:s|d)?)(?:\s+[^.,!?]{1,32})?\s+down|drop(?:s|ped)?)\b',
}


def repair_shot(shot):
    """Enforce Shot.check_stage invariants deterministically so post-storyboard passes never fail validation."""
    b = shot['blocking']
    if b['cast'] in ('left', 'right'):
        shot['actor'] = b['cast']
    if shot['speaker'] in ('left', 'right') and b['cast'] not in (shot['speaker'], 'both'):
        shot['speaker'] = 'narrator'
    if b['cast'] == 'empty' and shot['action'] in (MOVING | HANDLING | POSE_ACTIONS | POWER_ACTIONS):
        b['cast'] = shot['actor']
    if shot['action'] in (MOVING | HANDLING | POSE_ACTIONS | POWER_ACTIONS) and b['cast'] not in (shot['actor'], 'both'):
        b['cast'] = shot['actor']
    if shot['action'] == 'give' and (b['cast'] != 'both' or b['object'] == 'none'):
        shot['action'] = 'reach'
    if shot['action'] in ('set_down', 'pick_up') and b['object'] == 'none':
        shot['action'] = 'reach'
    if shot['camera'] == 'follow' and shot['action'] not in MOVING:
        shot['camera'] = 'wide'
    if shot['camera'] in ('shoulder', 'two') and b['cast'] != 'both':
        shot['camera'] = shot['actor']
    if shot['camera'] == 'insert' and b['object'] == 'none':
        shot['camera'] = shot['actor']
    if b.get('seated') and (b['cast'] not in (b['seated'], 'both')
                            or (b['seated'] in (shot['actor'], 'both') and shot['action'] in (MOVING | {'kneel'}))):
        b['seated'] = None
    if shot['speaker'] == 'none' and b['hold'] < .5:
        b['hold'] = .5


def trust_the_line(shots):
    """A storyboard model often puts a sit, walk, climb or prop pickup/drop onto the wrong line. A body
    or handling action stays only when its own line says it; otherwise it falls back to look for act_out."""
    patterns = dict(GESTURES) | BODY_WORDS
    for shot in shots[1:]:
        pattern = patterns.get(shot['action']) if shot['action'] in MOVING | POSE_ACTIONS | {'pick_up', 'set_down'} else None
        if pattern and not re.search(pattern, plain(shot['text']), re.I):
            shot['action'] = 'look'
            if shot['camera'] == 'follow':
                shot['camera'] = 'wide'


def fix_seating(shots):
    seat = re.compile(r'\b(sit|sits|sat|sitting|seated)\b', re.I)
    for s in shots:
        if seat.search(s['text']) and s['action'] not in MOVING | {'sit', 'rise', 'kneel'} and \
                s['blocking']['cast'] in (s['actor'], 'both'):
            s['blocking']['seated'] = s['actor']


def default_board(beats, production):
    """Fallback storyboard when the local model returns malformed JSON or wrong beat count."""
    sets = production.sets
    starts = sorted((s.first_line or 1, s.slot) for s in sets) if all(s.first_line for s in sets) else []
    cameras = ('low', 'wide', 'left', 'two', 'overhead', 'right')
    board = []
    for i in range(len(beats)):
        slot = [s for line, s in starts if line <= i + 1][-1] if starts else sets[min(
            i * len(sets) // max(1, len(beats)), len(sets) - 1)].slot
        board.append(Beat(set=slot, light='dawn', cast='both', actor='left', action='look',
                          camera=cameras[i % len(cameras)], expression='neutral',
                          hero_prop_visible=False, townspeople=4 if i < 2 else 0, mark='shown'))
    return board


def enforce_coverage(shots, preserve_actor=False):
    """Satisfy the long-form coverage checks: framings, angle changes, evidence and face shots."""
    limit_handling(shots)
    for s in shots:
        repair_shot(s)
    cams = [s['camera'] for s in shots]
    goal_kinds = min(7, max(5, len(shots) // 4))
    needs = []
    if not {'insert', 'overhead'} & set(cams):
        needs.append('overhead')
    if not {'left', 'right', 'shoulder'} & set(cams):
        needs.append('left')
    for extra in ('overhead', 'left', 'right', 'low', 'wide', 'two', 'shoulder'):
        if len(set(cams) | set(needs)) >= goal_kinds:
            break
        if extra not in cams and extra not in needs:
            needs.append(extra)
    max_same = max(3, math.ceil(len(shots) * .25))
    for want in needs:
        for s in shots[2:-1]:
            if s['camera'] in ('wide', 'look') or cams.count(s['camera']) > max_same:
                if s['blocking'].get('creature', 'none') != 'none' and want not in ('wide', 'low', 'overhead'):
                    continue
                if want in ('two', 'shoulder') and s['blocking']['cast'] != 'both':
                    continue
                if preserve_actor and want in ('left', 'right') and want != s['actor']:
                    continue
                if want in ('left', 'right') and (s['blocking']['cast'] == 'empty' or s['action'] in BENDING
                                                  or s['blocking']['cast'] not in (want, 'both')):
                    continue
                cams[shots.index(s)] = s['camera'] = want
                if want in ('left', 'right'):
                    s['actor'] = want
                break
    for i in range(1, len(shots)):
        s = shots[i]
        sig = lambda x: (x['blocking']['location'], x['camera'], x['blocking']['cast'])
        same_prev = s['camera'] == shots[i - 1]['camera']
        overused = cams.count(s['camera']) > max_same and s['camera'] not in ('insert', 'follow')
        triple = i >= 2 and sig(shots[i - 2]) == sig(shots[i - 1]) == sig(s)
        if same_prev or triple or overused:
            pool = ('low', 'wide', 'overhead') if s['blocking'].get('creature', 'none') != 'none' else (
                ('shoulder', 'two', 'right', 'left', 'low', 'overhead', 'wide') if s['blocking']['cast'] == 'both'
                else CAMERAS_BY_NEED)
            for c in pool:
                if c == s['camera'] or c == shots[i - 1]['camera'] or (
                        i + 1 < len(shots) and c == shots[i + 1]['camera']):
                    continue
                if c == 'insert' and s['blocking']['object'] == 'none':
                    continue
                if c in ('shoulder', 'two') and s['blocking']['cast'] != 'both':
                    continue
                if preserve_actor and c in ('left', 'right') and c != s['actor']:
                    continue
                if c in ('left', 'right') and (s['blocking']['cast'] == 'empty' or s['action'] in BENDING
                                               or s['blocking']['cast'] not in (c, 'both')):
                    continue
                cams[i] = s['camera'] = c
                if c in ('left', 'right'):
                    s['actor'] = c
                break
    for s in shots:
        repair_shot(s)


def stage_story(model, mode, script, premise, production, seconds, history, budget, world, say, anime=None):
    """Prop, storyboard and director pass: everything after the words and the production design."""
    lead = clean_character_name(production.lead, 'Me')
    other = clean_character_name(production.other, 'Sam', hint=getattr(premise, 'other_person', ''), avoid=lead)
    say(f'Building the {production.hero_prop.name}')
    design = None
    if known_prop(production.hero_prop.name):  # a stopwatch or a ledger reads better from a tested recipe
        design = design_any_prop(production.hero_prop.name[:44], production.hero_prop.looks_like)
    try:
        design = design or design_episode(ART_MODEL, world, script, None, production.hero_prop.model_dump(), history,
                                          budget, hero_prop=production.hero_prop.name[:44],
                                          scene_locations=[s.slot for s in production.sets[:5]])
    except (OSError, RuntimeError):
        design = None
    design = design or design_any_prop(production.hero_prop.name[:44], production.hero_prop.looks_like)
    if design:
        design = ArtDirection(props=design.props[:4], sets=design.sets[:40])
    beats = split_beats(script, seconds)
    say(f'Breaking {len(beats)} lines into a scene list of {sets_wanted(beats)}+ sets')
    production = break_into_sets(model, beats, production, budget, anime, say)
    try:  # check 1: every set looks like the place its lines describe
        from checks import check_sets

        production = check_sets(model, beats, production, budget, say)
    except (ValueError, KeyError, TypeError) as error:
        say(f'Set check skipped · {str(error)[:100]}')
    say(f'Storyboarding {len(beats)} shots across {len(production.sets)} sets')
    board = None
    for attempt in range(2):
        try:
            board = storyboard(model, beats, production, budget, anime=anime)
            if len(board) == len(beats):
                break
        except (ValueError, KeyError, TypeError, RuntimeError, OSError):
            board = None
    if not board or len(board) != len(beats):
        say('Storyboard fallback used; continuing with deterministic direction')
        board = default_board(beats, production)
    shots = director_pass(beats, board, production, bool(design), anime)
    creature = show_threat(shots, production)
    if creature:
        say(f"Putting {creature['name']} on screen in {sum(s['blocking'].get('creature', 'none') != 'none' for s in shots)} shots")
    enforce_coverage(shots)
    try:  # check 2: every shot shows the right person, action, prop and monster, up to three rounds
        from checks import check_shots

        check_shots(model, shots, production, bool(design), creature, anime, budget, say)
    except (ValueError, KeyError, TypeError) as error:
        say(f'Shot check skipped · {str(error)[:100]}')
    enforce_coverage(shots)
    used_locs = {s['blocking']['location'] for s in shots}
    if design and any(d.location not in used_locs for d in design.sets):
        design = ArtDirection(props=design.props[:1], sets=[d for d in design.sets if d.location in used_locs])
    data = {'version': 2, 'title': production.title[:44] or premise.title[:44], 'logline': production.logline[:200]
            if len(production.logline) >= 12 else premise.rule[:200], 'mode': mode, 'setting': world, 'seed': 0,
            'left': lead[:44], 'right': other[:44], 'shots': shots,
            'design': design.model_dump() if design else None, 'cast_look': production.cast_look.model_dump(),
            'rule': production.rule.model_dump(), 'sets': [s.model_dump() for s in production.sets],
            'creature': creature}
    episode = Episode.model_validate(data)
    for issue in visual_shot_issues(episode.shots, episode.design):
        number = int(re.search(r'Shot (\d+)', issue)[1]) - 1
        shot = data['shots'][number]
        if shot['camera'] == 'insert':
            shot['camera'] = 'left' if data['shots'][number - 1]['camera'] != 'left' else 'right'
            shot['actor'] = shot['camera'] if shot['blocking']['cast'] in (shot['camera'], 'both') else shot['actor']
        if 'seated' in issue and shot['blocking']['cast'] in (shot['actor'], 'both'):
            shot['action'] = 'look' if shot['action'] in MOVING | {'kneel'} else shot['action']
            if shot['camera'] == 'follow' and shot['action'] not in MOVING:
                shot['camera'] = 'wide'
            shot['blocking']['seated'] = shot['actor']
    enforce_coverage(data['shots'])
    episode = Episode.model_validate(data)
    try:
        coverage_preflight(episode, seconds)
    except ValueError as problem:
        say(f'Coverage note (not blocking): {problem}')
    return episode


def restage(model, report, mode, seconds, history, budget, world, notify=None):
    """Re-stage a saved story with the current staging code: same words, new sets, prop, storyboard and shots."""
    say = notify or (lambda message: None)
    premise = Pitch.model_validate(report['premise'])
    production = Production.model_validate(sanitize_production(dict(report['production']),
                                                               f'{premise.rule} {premise.mark}',
                                                               script=report['script'], premise=premise))
    return stage_story(model, mode, report['script'], premise, production, seconds, history, budget, world, say,
                       anime_source(mode, report.get('inspired_by') and f"Anime: {report['inspired_by']}"))


def generate_story_first(model, mode, idea, seconds, history, budget, world, notify):
    say = notify or (lambda message: None)
    anime = anime_source(mode, idea)
    examples = anime_examples() if anime else reference_examples()
    creative = creative_model(model)
    _, used_places, used_props = recent_usage(history)
    say(f'Pitching about ten {anime + "-inspired power stories" if anime else chr(34) + "In this town" + chr(34) + " premises"}'
        f' with {creative} and picking the strongest')
    premise = pitch(creative, idea, history, budget, examples, judge_model=model, anime=anime, world=world)
    say(f'Outlining & weighing 2 story plans for {premise.title}')
    plan = outline(model, premise, budget, anime=anime, world=world, used_places=used_places)
    say('Writing the full story from the outline')
    script = write_script(creative, premise, plan, seconds, budget, examples, anime=anime)
    notes = []
    quiz = None
    best = None
    for round_number in range(3):
        say(f'Testing it on a first-time viewer (pass {round_number + 1})')
        try:
            problems, quiz = comprehension(model, script, plan, premise, budget)
        except (ValueError, KeyError, TypeError):
            try:
                problems = critique(model, script, plan, budget)
            except (ValueError, KeyError, TypeError):
                problems = []
        problems = [*story_checks(script, premise), *problems][:8]
        if best is None or len(problems) < best[0]:
            best = (len(problems), script, quiz)
        if not problems or round_number == 2:
            break
        notes.append(problems)
        say(f'Fixing {len(problems)} things a viewer could not follow · {problems[0][:120]}')
        script = revise(creative, script, plan, problems, seconds, budget)
    _, script, quiz = best
    script = fit_length(creative, script, seconds, budget)
    say('Designing the cast, the visible rule and story-specific sets')
    places = list(dict.fromkeys(b.place for b in plan.beats))
    production = None
    for attempt in range(2):
        try:
            production = produce(model, script, premise, budget, places, anime=anime,
                                 world=world, used_places=used_places, used_props=used_props)
            break
        except (ValueError, KeyError, TypeError, RuntimeError, OSError):
            if attempt:
                fallback_sets = [{'name': place, 'kind': 'exterior' if i % 2 == 0 else 'interior', 'pieces': []}
                                 for i, place in enumerate(places[:MAX_SETS])]
                production = Production.model_validate(sanitize_production({
                    'title': premise.title, 'logline': premise.rule, 'lead': 'Me',
                    'other': premise.other_person.split(',')[0][:30], 'sets': fallback_sets,
                    'hero_prop': {'name': premise.keepsake or 'keepsake', 'looks_like': premise.keepsake or 'small token'},
                }, 'a glow around everyone' if anime else f'{premise.rule} {premise.mark}',
                    script=script, premise=premise))
    episode = stage_story(model, mode, script, premise, production, seconds, history, budget, world, say,
                          anime)
    report = originality(episode, history)
    if report['rejected']:
        raise StoryValidationError(f'Too close to {report["closest"]}. Pitch a different premise.')
    report.update(viewer_quiz=quiz.model_dump() if quiz else None)
    report.update(writer_path='anime-drama' if anime else 'story-first', inspired_by=anime,
                  premise=premise.model_dump(), script=script,
                  outline=plan.model_dump(), viewer_notes=notes,
                  production=production.model_dump(mode='json'))
    digest = blake2s(f'{episode.title}\n{episode.logline}'.encode(), digest_size=4).digest()
    return episode.model_copy(update={'seed': int.from_bytes(digest, 'big') & 0x7fffffff}), report

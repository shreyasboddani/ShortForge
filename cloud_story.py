"""Cloud + Local Generation: ChatGPT prompt protocol, JSON parser, and local 3D staging compiler.

Lets the user generate deeply written, grounded "In this town" stories via cloud models
(through the separate Chrome controller `cloud_browser.py` OR manual `.json` upload/paste),
then stages each story into 30+ unique 3D sets, shots, captions, and props for local GPU rendering.
"""

from hashlib import blake2s
import json
from pathlib import Path
import re
import time

from pydantic import BaseModel, ConfigDict, Field

from media import HOME, save_json
from story import DEFAULT_SECONDS, LOCAL_DIRECT, MAX_SECONDS, MIN_SECONDS, Episode, coverage_preflight
from studio import database, enqueue, job_folder, originality, set_job
import writer as W


CLOUD_BATCH_DIR = HOME / 'cloud_batches'


class CloudPlace(BaseModel):
    model_config = ConfigDict(extra='ignore')

    name: str
    kind: str = 'interior'
    floor: str = 'wood'
    walls: str = 'cream'
    backdrop: str = 'city'
    mood: str = 'warm'


class CloudStory(BaseModel):
    model_config = ConfigDict(extra='ignore')

    title: str
    logline: str = ''
    rule: str
    mark: str = ''
    mark_kind: str = 'label'
    left_mark: str = '0'
    left_color: str = 'black'
    right_mark: str = '1'
    right_color: str = 'gold'
    crowd_mark: str = '5'
    crowd_color: str = 'blue'
    changed_mark: str = ''
    changed_color: str = ''
    other_person: str = 'Sam'
    hero_prop: str = 'brass key'
    hero_prop_looks_like: str = ''
    winding: str = ''
    ritual: str = ''
    places: list[CloudPlace | str] = Field(default_factory=list)
    script: str


class CloudPackage(BaseModel):
    model_config = ConfigDict(extra='ignore')

    stories: list[CloudStory]


CHAT_SETUP_PROMPT = r"""You are the head story writer & director for ShortForge Studio (@PlotMisprint style) — a vertical 9:16 animated 3D short-film channel known for high-retention viral "In this town" stories (like Zero Mark, Footsteps, Upside-Down Town, and The Blue Signal).

Every story you write feeds directly into an automated local Blender 3D animation pipeline, TTS voiceover at 1.20x speed (~3.82 words/sec), 1–2 word synced bottom captions, and emotional music. Read ALL sections below carefully — this entire system depends on how you structure scenes, props, places, and twist logic.

======================================================================
1. CHANNEL GOAL & REFERENCE CRAFT BLUEPRINTS
======================================================================
Viewers swipe within 2 seconds unless Beat 1 hooks them immediately and every 2.5–3.5 seconds delivers a clear visual shift, clue, or emotional stake. Study and match the structural standard of these proven blueprints:
- BLUEPRINT A ("Zero Mark" — Label & Sacrifice): Opens with one stark visible status counter -> 3 quick everyday town examples -> protagonist's supposedly broken `0` or `99` mark that isolates them daily -> one close family member + early keepsake -> physical audit/receipt proof at the climax -> literal re-reading of Sentence 1 revealing silent sacrifice.
- BLUEPRINT B ("Footsteps" — Visible Trail Mystery): Opens with trails/footprints/auras reacting to truth, fear, or guilt -> proves the rule in public streets -> protagonist's weird trail stays frozen or points backward -> leads character across 6–8 real places following a clue -> climax trail exposes why the other person lied or endured pain alone.
- BLUEPRINT C ("Upside-Down Town" / "The Blue Signal" — Silent Contrast): Two characters appear on opposite sides of the town rule due to an early misunderstanding -> contrasting clues across locations reverse who was protecting whom -> visible final payoff image settles it without speeches.

======================================================================
2. MANDATORY STORY STRUCTURE (BEAT BY BEAT)
======================================================================
1) HOOK & LITERAL RULE (First ~12 seconds / 42–50 words):
   - Sentence 1 MUST start literally with `"In this town, ..."` and define ONE clear, visual rule people can actually see in 3D:
     * `"label"`: floating glowing numbers or short uppercase tags (`<= 7` chars) above heads, OR
     * `"aura"`: colored glowing outlines/auras around characters, OR
     * `"trail"`: glowing colored footprints left behind as people walk.
   - Immediately follow with 2–3 specific public town reactions in SEPARATE named public settings (e.g., Town Crosswalk, Corner Bakery, School Bus) showing regular town people living under that exact rule.
   - Then reveal MY personal exception (`left_mark`), what everyone unfairly assumes about it (`wound`), and the daily lonely habit (`ritual`) it forces on me.

2) ONE CLOSE PERSON + ONE PALM-SIZED KEEPSAKE (First 25% of script):
   - Introduce ONE named close person (`other_person`, e.g., `"Leo, my older brother"`, `"Maya, my little sister"`, `"Grandpa Arthur"`) within the first quarter of the story and make their bond/tension clear right away.
   - Plant ONE specific handheld keepsake (`hero_prop`, e.g., `"pocket notebook"`, `"silver locker key"`, `"diner receipt"`, `"bent brass lighter"`, `"faded polaroid"`) in physical action early so viewers recognize it when it returns at the climax.

3) CAUSAL 6–8 LOCATION PROGRESSION (No Random Teleporting!):
   - Every transition to a new place MUST be triggered by what just happened in the current scene ("After school we walk to...", "His wet bag points toward...", "Wait — I run up the stairs after him..."). Never teleport randomly or stall 6 sentences in one static room!
   - Write concrete body & object actions (`walk`, `run`, `climb`, `board`, `sit`, `stand`, `kneel`, `point`, `shout`, `flinch`, `nod`, `shake`, `reach`, `wave`, `pick up`, `set down`, `hand`, `open`, `close`, `press`, `stare`). Characters MUST move and interact physically — never just stand brooding while the camera pans.

4) DOUBLE-TAKE LITERAL TWIST + GUT-PUNCH CLOSING (NO MORALS!):
   - First, I uncover physical, visible proof with my own eyes (piles of slips, scratched dates, hidden receipts, unlocked compartment).
   - Second, `other_person` speaks out loud inside quotation marks (`"..."`) explaining the twist.
   - The twist MUST come from re-reading Sentence 1's EXACT literal wording — never invent a hidden second rule, sci-fi gadget, curse, or magical loophole!
   - End on a concrete flip of the opening ritual or the physical keepsake (what I see, hold, or do right now).
   - FORBIDDEN ENDINGS: Never write moralizing wrap-ups (`"I learned that..."`, `"true love is..."`, `"that day I realized..."`). Cut cleanly on an unforgettable concrete action or image.

======================================================================
3. SHORTFORGE 3D BLENDER ENGINE RULES (CRITICAL FOR VISUAL ACCURACY!)
======================================================================
Because ShortForge stages EVERY story into 30+ 3D Blender sets & camera cuts based on your text, follow these engine rules strictly:
- STRICT 2-SPEAKING-RIG CAST: Only 2 named speaking characters appear (`Me` on left, `other_person` on right). Never add 3rd or 4th named speaking characters (like `"Mrs. Chen and Tommy laughed together"`). Any strangers in public scenes MUST use plain generic nouns (`businessman`, `baker`, `barista`, `teacher`, `bus driver`, `doctor`, `nurse`, `officer`, `cashier`, `firefighter`, `kid`, `boy`, `girl`, `stranger`, `jogger`, `commuter`, `customer`, `student`).
- BUILT-IN ARCHITECTURAL 3D SETS (Name these cleanly in `"places"` AND in their scenes to trigger custom 3D models!):
  * Bespoke Interiors: `School Bus` (real yellow bus interior with aisle seat rows & driver cab), `School Cafeteria` (long lunch tables & serving counter), `Corner Bakery` / `Bakery` (glass pastry case & counter), `Lighthouse Stairwell` (curved stone wall + spiral stairs), `Our Kitchen`, `My Bedroom`, `Living Room`, `Hospital Room` / `Clinic`, `Classroom`, `Library`, `School Gym`, `Arcade`, `Diner`, `Coffee Shop`, `Workshop`, `Attic`, `Basement`, `Train Car`.
  * Bespoke Exteriors: `Town Crosswalk` (zebra crosswalk stripes + glowing traffic light), `City Park` / `Park Bench`, `Harbor Dock` / `Pier`, `Front Porch`, `Main Street` / `Sidewalk`, `Forest Trail`, `Train Platform`, `Rooftop`, `Sports Field`.
- ANTI-COLLISION PLACE-KEYWORD RULE (DO NOT BREAK THIS!):
  * Our 3D stage mapper routes each sentence to a 3D set using the place words in that sentence!
  * NEVER put any place word inside `hero_prop`! (BAD: `"yellow bus pass"` — saying `"bus"` in the Kitchen pulls the School Bus 3D set into the Kitchen! GOOD: `"pocket notebook"`, `"yellow punch card"`, `"silver locker key"`? Wait — avoid `"locker"` if you have a School Hallway; `"silver whistle"`, `"tin compass"`, `"folded ticket"` are safe!).
  * NEVER casually mention *another* location inside the wrong scene (e.g., don't write `"unlike the bakery"` while standing inside the Lighthouse, or `"harbor rain"` when standing inside the Lighthouse — write `"coastal rain"` instead). Keep each sentence anchored visually to the single location happening right now.
  * Keep indoor details indoors and outdoor details outdoors.

======================================================================
4. BATCH VARIETY, VOICE, MATH & ZERO AI-SLOP BAN
======================================================================
- BATCH ROTATION (When asked for 5, 10, or 20+ stories):
  * Rotate `mark_kind`: use mostly `"label"` and `"trail"`, and AT MOST 1 `"aura"` story per 5 stories.
  * Rotate emotional tones: (1) quiet family sacrifice, (2) eerie small-town suspense, (3) betrayal/loyalty, (4) sharp bittersweet irony, (5) school/commuter pressure.
  * NEVER repeat the same `hero_prop`, rule gimmick, or exact venue sequence across stories in the same batch or earlier in this chat.
- SPOKEN TEEN VOICE: Write natural modern American 15-year-old spoken English (`I'm`, `don't`, `won't`, `didn't`), mostly 6–13 word punchy sentences (hard max 18 words per sentence).
- ARITHMETIC CONSISTENCY: Double-check every count, clock time, day count, and dollar/score figure so math adds up cleanly.
- STRICTLY BANNED WORDS & TROPES: `beneath`, `whilst`, `upon`, `amidst`, `murmur`, `crimson`, `azure`, `obsidian`, `visage`, `linger`, `solace`, `reckoning`, `redemption`, `tapestry`, `unspoken truth`, `fragile lie`, `shameful secret`, `quietly vowed`, `labyrinth`, `scriptorium`, `conduit`, `larynx`, `cumulative`, `deletion`, `calibration`, `valve`, `canister`, `microchip`, `battery pack`, `radio tower`, `resonance chamber`, `"the twist"`, `"in this story"`. Zero sci-fi/fantasy buzzwords.
- WORD BUDGET: Target **415 to 465 spoken words** per story (~112–132s at 1.20x speed). Hard bounds: NEVER `< 380` words, NEVER `> 480` words.

======================================================================
5. ANIME DRAMA MODE (ONLY WHEN EXPLICITLY REQUESTED)
======================================================================
If a batch prompt specifically asks for `anime_drama` mode: set `"mark_kind": "aura"`, give `Me` a dim `white`/`black` seemingly useless power (`MEND`, `MUTE`, `STILL`) facing a flashy town threat (`VOLT`, `BLADE`, `S-RANK`), escalate with energy clashes, and win because that underestimated quirk directly cancels the threat's core mechanic.

======================================================================
6. STRICT JSON OUTPUT SCHEMA + GOLD-STANDARD FULL EXAMPLE
======================================================================
Respond ONLY with a single valid JSON block (or downloadable `.json` file) with ZERO commentary outside the JSON.
- Valid `mark_kind`: `"label"` | `"aura"` | `"trail"`
- Valid colors (`left_color`, `right_color`, `crowd_color`, `changed_color`): ONLY `"red"`, `"blue"`, `"green"`, `"gold"`, `"yellow"`, `"orange"`, `"pink"`, `"cyan"`, `"white"`, `"violet"`, `"black"`
- Marks (`left_mark`, `right_mark`, `crowd_mark`, `changed_mark`): short uppercase strings `<= 7` chars (`"0"`, `"99"`, `"STILL"`, `"COLD"`, `"LOCKED"`). Use `changed_mark` / `changed_color` ONLY when `left_mark` visibly flips during the climax/ending!
- `"places"`: 6–8 distinct location names in story order as plain strings OR objects `{"name": "...", "kind": "interior|exterior", "floor": "wood|tile|carpet|grass|street|sand|snow|stone|dirt|concrete", "walls": "cream|slate|red|brass|green|paint|glass|wood|gold|ink", "backdrop": "houses|city|trees|hills|sea|walls|yard|ruins|mountains|desert|canyon|neon|harbor|forest_mist|none", "mood": "warm|cool|neon|pastel|gloomy"}`.

Study this full ~440-word example for rhythm, causal flow, non-colliding places/props, proof, spoken twist, and clean ending:
{
  "stories": [
    {
      "title": "The Ninety-Nine Debt",
      "logline": "My brother's clean green zero turns out to mean nobody ever had to cover for him — because he paid all ninety-nine of my mistakes first.",
      "rule": "In this town, a glowing number floats over your head and ticks up whenever someone pays for your mess.",
      "mark": "floating debt counter above head",
      "mark_kind": "label",
      "left_mark": "99",
      "left_color": "black",
      "right_mark": "0",
      "right_color": "green",
      "crowd_mark": "2",
      "crowd_color": "gold",
      "changed_mark": "1",
      "changed_color": "cyan",
      "other_person": "Leo, my older brother",
      "hero_prop": "pocket notebook",
      "hero_prop_looks_like": "a beat-up small tan spiral notebook with bent corners",
      "winding": "avoiding eye contact and keeping both hands on the notebook on every bus ride",
      "ritual": "sitting alone in the back bus row clutching my pocket notebook",
      "places": [
        "Town Crosswalk",
        "Corner Bakery",
        "School Bus",
        "School Cafeteria",
        "Harbor Dock",
        "Lighthouse Stairwell",
        {"name": "Our Kitchen", "kind": "interior", "floor": "wood", "walls": "cream", "backdrop": "none", "mood": "warm"}
      ],
      "script": "In this town, a glowing number floats over your head and ticks up whenever someone pays for your mess. At the crosswalk, a businessman drops his coffee, and his wife steps in while his tag jumps to four. Inside the corner bakery, a kid knocks over muffins, and the baker sighs as the kid's mark hits two. On the morning school bus, students wave low ones and twos down the yellow aisle while boarding. My floating tag stays stuck at black ninety-nine, so nobody walks near my seat. Kids whisper that ninety-nine proves I wreck everything and leave strangers holding the bill. I stay quiet by the frosted window, clutching my torn pocket notebook like a shield. Only my older brother Leo sits across the aisle with a calm green zero shining above him. Later in the school cafeteria, a tall player bumps my lunch tray off the steel table. Cold milk splatters across the tile, yet my ninety-nine never even twitches by a single tick. Leo kneels beside me, sets his own sandwich down, and wipes the puddle clean with his jacket. After school, we walk along the harbor dock while grey rain taps the timber planks. Boats creak near the pier while I stare hard at my black reflection in a puddle. \"How are you still zero after wrecking dad's bumper last fall?\" I snap. Leo doesn't blink; he drops his wet bag on a bench and jogs toward the old lighthouse. A torn pink slip sticks out of his open zipper like a bright warning flag. I pull it out and freeze — ninety-nine stacked repair bills and fine slips. Every single slip has my messy name scratched out at the top and Leo's signature at the bottom. I sprint up the lighthouse spiral stairs, two stone steps at a time, lungs burning. On the stone landing, Leo leans against the rail staring out into coastal rain. As I hold up the bundled pink slips, his green zero flickers out. For one split second, red light flashes ninety-nine above him, and I freeze. \"Someone paid your debts early before the town count ever touched you,\" he says quietly. \"Wait — so your zero meant nobody ever covered for you once?\" I whisper back. \"I worked double cargo shifts so your count would clear cleanly,\" Leo says. Back inside our warm kitchen that night, rain taps the glass window. Across the table, Leo's red mark fades into a soft gold zero. I toss the pink slips in the drawer and hand him my pocket notebook. I finally sit beside him, and for the first time, my black counter drops to one."
    }
  ]
}"""


def build_batch_prompt(count=5, seconds=120, theme='', mode='block_story'):
    words = W.word_target(seconds)
    lo, hi = max(240, round(words * 0.90)), round(words * 1.03)
    notes = [
        f'Generate {count} completely original, high-retention "In this town" 3D story script{"s" if count != 1 else ""} following EVERY craft, voice, 3D-set, and anti-slop rule from our setup prompt.',
        f'Target {lo}-{hi} spoken words per story (~{seconds}s runtime at 1.20x speed). Never go over {hi + 15} words.',
        'Rotate mark_kind (max 1 "aura" per 5 stories), genres, keepsake props (NO place words inside keepsake names!), and 6-8 distinct built-in locations per story with zero prop/venue repeats from earlier stories in this chat.',
    ]
    if mode == 'anime_drama':
        notes.append('Mode: anime underdog power story (mark_kind="aura", glowing aura colors, weak-looking ability that cancels a town threat).')
    if theme and theme.strip():
        notes.append(f'Theme / direction from creator: {theme.strip()}')
    notes.append('Return ONLY valid JSON following our exact {"stories": [...]} schema (or provide it as a downloadable .json file).')
    return '\n'.join(notes)


def extract_json_text(raw):
    """Pull valid JSON text from a raw file string, ChatGPT markdown fence, or mixed assistant reply."""
    text = str(raw or '').strip()
    if not text:
        raise ValueError('Cloud response is empty')
    # Prefer fenced json blocks if present
    fences = re.findall(r'```(?:json)?\s*([\s\S]*?)```', text, re.I)
    for block in reversed(fences):
        cand = block.strip()
        if cand.startswith(('{', '[')):
            try:
                json.loads(cand)
                return cand
            except ValueError:
                pass
    if text.startswith(('{', '[')):
        try:
            json.loads(text)
            return text
        except ValueError:
            pass
    # Scan outermost braces/brackets as fallback
    for open_ch, close_ch in (('{', '}'), ('[', ']')):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if 0 <= start < end:
            sub = text[start:end + 1]
            try:
                json.loads(sub)
                return sub
            except ValueError:
                pass
    raise ValueError('Could not find valid JSON story data in the ChatGPT output')


def parse_cloud_payload(raw_or_path):
    """Parse a JSON file path or raw string into a validated list of CloudStory items."""
    if isinstance(raw_or_path, Path) or (isinstance(raw_or_path, str) and len(raw_or_path) < 260 and Path(raw_or_path).is_file()):
        raw_text = Path(raw_or_path).read_text(encoding='utf-8-sig')
    else:
        raw_text = str(raw_or_path)
    data = json.loads(extract_json_text(raw_text))
    if isinstance(data, list):
        data = {'stories': data}
    elif isinstance(data, dict) and 'stories' not in data and 'script' in data:
        data = {'stories': [data]}
    pkg = CloudPackage.model_validate(data)
    if not pkg.stories:
        raise ValueError('The cloud JSON contained 0 stories')
    return pkg.stories


def _deterministic_places_from_story(story):
    """Build clean interior/exterior SetIdea dicts from a CloudStory's named places + script cues."""
    names = []
    for p in story.places:
        nm = p.name.strip() if isinstance(p, CloudPlace) else str(p).strip()
        if nm and nm.casefold() not in {x.casefold() for x in names}:
            names.append(nm[:44])
    defaults = ['Town Crosswalk', 'School Bus', 'Corner Bakery', 'Our Kitchen', 'Front Porch']
    for d in defaults:
        if len(names) >= 6:
            break
        if d.casefold() not in {x.casefold() for x in names}:
            names.append(d)
    out = []
    ext_kw = re.compile(r'\b(?:crosswalk|street|park|porch|yard|bridge|dock|pier|harbor|outside|bus stop|sidewalk|courtyard|plaza|alley)\b', re.I)
    for idx, nm in enumerate(names[:8]):
        spec = next((p for p in story.places if isinstance(p, CloudPlace) and p.name.strip().casefold() == nm.casefold()), None)
        kind = spec.kind if spec and spec.kind in ('interior', 'exterior') else ('exterior' if ext_kw.search(nm) else 'interior')
        floor = spec.floor if spec else ('street' if kind == 'exterior' else 'wood')
        walls = spec.walls if spec else 'cream'
        backdrop = spec.backdrop if spec else (W.backdrop_for(nm, 'city') if kind == 'exterior' else 'none')
        mood = spec.mood if spec else ('cool' if 'night' in nm.casefold() else 'warm')
        out.append({'name': nm, 'kind': kind, 'floor': floor, 'walls': walls, 'backdrop': backdrop, 'mood': mood, 'pieces': []})
    return out


def _deterministic_place_map(beats, mains, prop_name=''):
    names = [s.name for s in mains]
    words = [W.place_words(n) for n in names]
    ext_idx = [j for j, s in enumerate(mains) if s.kind == 'exterior']
    ext_re = re.compile(r'\b(?:crosswalk|sidewalk|street|park|porch|dock|pier|outside|bridge)\b', re.I)
    prop_clean = re.compile(rf'\b{re.escape(prop_name)}\b', re.I) if prop_name and len(prop_name.strip()) >= 4 else None
    mapped = []
    for i, text in enumerate(beats):
        clean_line = prop_clean.sub('prop', W.plain(text)) if prop_clean else W.plain(text)
        said = {w.rstrip('s') if len(w) > 3 else w for w in re.findall(r'[a-z]{3,}', clean_line.casefold())} - W.GENERIC_PLACE
        hits = [j for j, keys in enumerate(words) if keys & said]
        if hits:
            place = max(hits, key=lambda j: len(words[j] & said))
        elif ext_idx and ext_re.search(clean_line):
            place = ext_idx[0]
        elif mapped:
            place = mapped[-1][0]
        else:
            place = min(i * len(mains) // max(1, len(beats)), len(mains) - 1)
        mapped.append((place, names[place]))
    return mapped


class _OfflineStagingModel:
    """Allows deterministic 30+ set staging when cloud stories are compiled without calling a slow local LLM."""
    pass


def compile_cloud_story(cloud_story, mode='block_story', seconds=DEFAULT_SECONDS, history=(), world='coast',
                        notify=None, use_local_art=False):
    """Compile a CloudStory (written by ChatGPT) into a verified Episode ready for local RX 9070 XT rendering."""
    say = notify or (lambda msg: None)
    script = W.clean_script(cloud_story.script)
    if len(script.split()) < 80:
        raise ValueError(f'Story "{cloud_story.title}" is too short ({len(script.split())} words)')
    premise = W.Pitch(
        title=cloud_story.title[:44],
        rule=cloud_story.rule[:220],
        mark=cloud_story.mark[:120] or cloud_story.rule[:120],
        my_exception=f'my mark is {cloud_story.left_mark}',
        other_person=cloud_story.other_person[:80] or 'Sam',
        secret='',
        what_they_secretly_gave_up='',
        proof_i_find='',
        everyone_assumes='',
        what_it_really_means='',
        twist='',
        ending='',
        wound='',
        ritual=cloud_story.ritual or '',
        keepsake=cloud_story.hero_prop[:60] or 'keepsake',
        line='',
    )
    raw_prod = {
        'title': cloud_story.title[:44],
        'logline': (cloud_story.logline or cloud_story.rule)[:200],
        'lead': 'Me',
        'other': cloud_story.other_person,
        'rule': {
            'kind': cloud_story.mark_kind if cloud_story.mark_kind in ('label', 'trail', 'aura') else 'label',
            'left': {'text': cloud_story.left_mark or '0', 'color': cloud_story.left_color or 'black'},
            'right': {'text': cloud_story.right_mark or '1', 'color': cloud_story.right_color or 'gold'},
            'crowd': {'text': cloud_story.crowd_mark or '5', 'color': cloud_story.crowd_color or 'blue'},
            'changed': {'text': cloud_story.changed_mark, 'color': cloud_story.changed_color}
            if (cloud_story.changed_mark or cloud_story.changed_color) else None,
        },
        'sets': _deterministic_places_from_story(cloud_story),
        'hero_prop': {
            'name': cloud_story.hero_prop[:30] or 'keepsake',
            'looks_like': cloud_story.hero_prop_looks_like or f'a small {cloud_story.hero_prop}',
        },
    }
    prod_dict = W.sanitize_production(raw_prod, f'{cloud_story.rule} {cloud_story.mark}', script=script, premise=premise)
    production = W.Production.model_validate(prod_dict)
    beats = W.split_beats(script, seconds)
    say(f'Staging cloud story "{production.title}" ({len(beats)} beats across {len(production.sets)} main places)')
    if use_local_art and os_has_local_model():
        from story import DEFAULT_MODEL
        episode = W.stage_story(DEFAULT_MODEL, mode, script, premise, production, seconds, history,
                                lambda: 180, world, say, W.anime_source(mode, cloud_story.rule))
    else:
        mapped = _deterministic_place_map(beats, production.sets, production.hero_prop.name)
        groups = W.scene_groups(mapped, W.sets_wanted(beats))
        mains = production.sets
        sets_list = []
        for k, (place, lines, spots) in enumerate(groups):
            main = mains[place].model_dump(exclude={'slot', 'first_line'})
            line_text = ' '.join(beats[line - 1] for line in lines)
            base_pieces = [dict(p) for p in main.get('pieces', ())]
            shift = k % max(1, len(base_pieces))
            rotated = base_pieces[shift:] + base_pieces[:shift]
            have_k = {p['kind'] for p in rotated}
            for pat, kind_p, where in W.LINE_PIECES:
                if kind_p not in have_k and re.search(pat, line_text, re.I) and where in (None, main['kind']) and \
                        W.belongs(kind_p, main['kind'], main['name'].casefold(), (kind_p,)):
                    if rotated:
                        rotated[-1] = {'kind': kind_p, 'spot': '', 'color': 'wood', 'text': ''}
                    else:
                        rotated.append({'kind': kind_p, 'spot': '', 'color': 'wood', 'text': ''})
                    break
            idea = dict(main, name=f"{main['name'][:26]} #{k + 1}", pieces=rotated, slot=f'set_{k + 1}', first_line=lines[0])
            sets_list.append(idea)
        production = production.model_copy(update={
            'sets': [W.StorySet.model_validate(s) for s in W.sanitize_sets(sets_list)]
        })
        for idx, s in enumerate(production.sets):
            s.first_line = groups[idx][1][0]
        board = W.default_board(beats, production)
        design = None
        if W.known_prop(production.hero_prop.name):
            design = W.design_any_prop(production.hero_prop.name[:44], production.hero_prop.looks_like)
        design = design or W.design_any_prop(production.hero_prop.name[:44], production.hero_prop.looks_like)
        if design:
            design = W.ArtDirection(props=design.props[:1], sets=design.sets[:4])
        shots = W.director_pass(beats, board, production, bool(design), None)
        creature = W.show_threat(shots, production)
        W.enforce_coverage(shots)
        ep_dict = {
            'version': 2, 'title': production.title[:44], 'logline': production.logline[:200],
            'mode': mode, 'setting': world, 'seed': 0, 'left': 'Me', 'right': production.other[:44],
            'shots': shots, 'design': design.model_dump() if design else None,
            'cast_look': production.cast_look.model_dump(), 'rule': production.rule.model_dump(),
            'sets': [s.model_dump() for s in production.sets], 'creature': creature,
        }
        episode = Episode.model_validate(ep_dict)
    digest = blake2s(f'{episode.title}\n{episode.logline}'.encode(), digest_size=4).digest()
    episode = episode.model_copy(update={'seed': int.from_bytes(digest, 'big') & 0x7fffffff})
    report = originality(episode, history)
    report.update(writer='chatgpt-cloud', writer_path='cloud-hybrid', premise=premise.model_dump(),
                  script=script, target_seconds=seconds, production=production.model_dump(mode='json'))
    return episode, report


def os_has_local_model():
    """Quick non-blocking probe whether local Ollama is already reachable for fast still/set assistance."""
    from urllib.request import Request, urlopen
    try:
        with urlopen(Request('http://127.0.0.1:11434/api/tags'), timeout=1.2):
            return True
    except OSError:
        return False


def save_cloud_package(raw_text, label='batch'):
    CLOUD_BATCH_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r'[^a-z0-9_-]+', '-', label.casefold()).strip('-') or 'batch'
    path = CLOUD_BATCH_DIR / f'{slug}-{int(time.time())}.json'
    path.write_text(extract_json_text(raw_text), encoding='utf-8')
    return path


def enqueue_cloud_batch(raw_or_path, mode='block_story', preset='balanced', seconds=DEFAULT_SECONDS,
                        encoder='amf', notify=None):
    """Compile every CloudStory and save ready `episode.json` manifests into a Queue batch for local GPU rendering."""
    stories = parse_cloud_payload(raw_or_path)
    batch = enqueue(len(stories), mode, preset, 'chatgpt-cloud', '', '', seconds, encoder)
    from studio import history as studio_history, jobs
    rows = jobs(batch)
    past = studio_history()
    for row, story_obj in zip(rows, stories):
        jid = row['id']
        try:
            set_job(jid, 'writing', f'Staging cloud story: {story_obj.title}')
            episode, report = compile_cloud_story(story_obj, mode=mode, seconds=seconds, history=past, notify=notify)
            folder = job_folder(jid)
            folder.mkdir(parents=True, exist_ok=True)
            save_json(folder / 'originality.json', report)
            save_json(folder / 'episode.json', episode.model_dump())
            set_job(jid, 'ready', 'Cloud story staged · ready for local RX 9070 XT render', title=episode.title)
            past.insert(0, episode)
        except Exception as error:
            set_job(jid, 'failed', f'Cloud story import error · {str(error)[:120]}', error=str(error)[:900])
    return batch, len(stories)

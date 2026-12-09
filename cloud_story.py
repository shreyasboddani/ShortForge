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


CHAT_SETUP_PROMPT = """You are the head story writer for ShortForge Studio, an animated 3D vertical short-film channel known for viral "In this town" animated stories (like Zero Mark, Footsteps, and Upside-Down Town).

When I ask you for N stories, follow EVERY craft rule below strictly:

1. HOOK & ONE LITERAL RULE (First 12 seconds):
   - Sentence 1 MUST start with "In this town, ..." and state ONE visual, literal town rule you can actually see on people:
     * floating numbers or short uppercase words over heads (`mark_kind: "label"`), OR
     * colored glows/auras around people (`mark_kind: "aura"`), OR
     * glowing footprints where people walk (`mark_kind: "trail"`).
   - Follow immediately with 2–3 quick, relatable town examples in public places (crosswalk, corner bakery, school bus, school cafeteria, sidewalk) showing ordinary people reacting to the rule.
   - Then reveal MY personal exception (`left_mark`) — why everyone assumes it means something broken/bad (`wound`) and how it hurts my normal life (`ritual`, like sitting alone or counting every second).

2. ONE CLOSE PERSON + ONE KEEPSAKE PROP (First Half):
   - Name ONE close person (`other_person`, e.g., dad, mom, older brother Leo, sister Maya, grandpa) within the first 25% of the script and make clear who they are to me.
   - Show ONE specific small handheld object (`hero_prop`, e.g., torn yellow bus pass, silver key, crumpled diner receipt, cracked watch, folded photo) in the first half so the viewer remembers it before it returns at the reveal.

3. CAUSAL SCENE-TO-SCENE MOVEMENT (30+ 3D Camera Cuts):
   - Every location jump must be caused by what I just saw, heard, or grabbed (NEVER random teleporting or "then I also went to...").
   - Move through 6–8 visually distinct, concrete everyday places in story order (e.g., Town Crosswalk, School Bus, Corner Bakery, School Cafeteria, Kitchen, Bedroom, Harbor Dock, Lighthouse Stairwell, Front Porch).
   - Write concrete visible action verbs (`walk`, `run`, `sit`, `grab`, `slide`, `open`, `point`, `recoil`, `shout`, `drop`, `hand`, `step`, `kneel`) — characters must ACT and move across locations, never stand still brooding for 6 sentences in one room.

4. SPOKEN TEEN VOICE + ZERO SLOP JARGON:
   - Write natural spoken American English like a real teenager telling a gripping story out loud (short 5–13 word sentences, contractions).
   - BANNED WORDS & CONCEPTS: beneath, whilst, upon, amidst, murmur, crimson, azure, visage, linger, solace, labyrinth, scriptorium, conduit, larynx, cumulative, deletion, calibration, valve, canister, microchip, battery pack, radio tower, resonance chamber, "shameful secret", "fragile lie". Never use sci-fi contraptions or pseudo-math. Check all numbers/days/hours so math holds cleanly.

5. DOUBLE-TAKE TWIST & GUT-PUNCH ENDING:
   - At the reveal, I find physical proof with my own eyes (`proof`) AND the other person speaks out loud in quotation marks (`"..."`) explaining what the mark really meant and what they quietly sacrificed or endured for me.
   - The twist MUST re-read the EXACT opening rule literally — no second rule, no sudden magic miracle.
   - Bring back the keepsake or flip the opening ritual in the final two sentences.
   - NEVER end on a preachy moral or lesson sentence ("I learned that...", "that's what family is"). End on something concrete I see, do, or say out loud.

6. WORD BUDGET (Strict Timing):
   - Target 410 to 465 spoken words per story (~112 to 132 seconds at 1.20x narration). Never exceed 480 words. Never drop below 375 words.

7. OUTPUT FORMAT:
   - Respond ONLY with a single valid JSON block (or downloadable `.json` file) with zero extra commentary before or after, using this exact structure:
{
  "stories": [
    {
      "title": "Short 2-4 Word Title",
      "logline": "One clear sentence summary.",
      "rule": "In this town, ...",
      "mark": "what viewers see on people",
      "mark_kind": "label | aura | trail",
      "left_mark": "short uppercase text <= 7 chars (e.g. 0, STILL, COLD)",
      "left_color": "red|blue|green|gold|yellow|orange|pink|cyan|white|violet|black",
      "right_mark": "short uppercase text <= 7 chars",
      "right_color": "valid color",
      "crowd_mark": "short uppercase text <= 7 chars",
      "crowd_color": "valid color",
      "changed_mark": "optional twist text <= 7 chars when mark flips late",
      "changed_color": "optional twist color when mark flips late",
      "other_person": "Leo, my older brother",
      "hero_prop": "yellow bus pass",
      "hero_prop_looks_like": "a worn yellow transit card with a red punch hole",
      "places": ["Crosswalk", "Corner Bakery", "School Bus", "School Cafeteria", "Our Kitchen", "Harbor Dock", "Lighthouse Stairwell"],
      "script": "In this town, ..."
    }
  ]
}"""


def build_batch_prompt(count=5, seconds=120, theme='', mode='block_story'):
    words = W.word_target(seconds)
    lo, hi = max(240, round(words * 0.90)), round(words * 1.03)
    notes = [
        f'Generate {count} completely original, high-retention "In this town" 3D story script{"s" if count != 1 else ""}.',
        f'Target {lo}-{hi} spoken words per story (~{seconds}s runtime at 1.20x speed). Never go over {hi + 15} words.',
        'Every story must have distinct settings (bus interior, cafeteria, bakery, crosswalk, bedroom, harbor, etc.), crisp spoken teen wording, NO complex jargon, early keepsake plant, quoted reveal dialogue, and an ending action — zero ending morals.',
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

"""Local anime profile contracts. Importing the registry never loads individual profiles."""
import hashlib
import json
import re
from datetime import date
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Color = Literal['red','blue','green','gold','yellow','orange','pink','cyan','white','violet','black']
Id = Field(pattern=r'^[a-z0-9_]{2,40}$')

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Source(Strict):
    title: str                     # e.g. "Black Clover manga vol. 1", "official site", "fan wiki: Grimoire"
    kind: Literal['primary','official','wiki','reference','owner']
    url: str = ''                  # never invented; empty if unknown
    note: str = ''

class Term(Strict):
    id: str = Id
    term: str                      # exact spelling as used in the show
    meaning: str                   # paraphrase, never copied wiki text
    usage: str                     # how a narrator would say it in a 15-year-old's voice
    canon_proper_noun: bool = False  # True for named institutions/places/titles (allowed sparingly, see guardrails)

class Category(Strict):          # an ability family: attribute, breathing style, quirk type, stand type, position...
    id: str = Id
    name: str
    description: str
    everyday_use: str              # what a baker or a kid does with it on an ordinary day (fuels the hook proofs)
    combat_use: str
    visual: str                    # what it LOOKS like (shape, motion, particles)
    color: Color                   # renderer glow color
    counters: list[str] = []       # category ids it beats or is beaten by (for threat logic)

class Tier(Strict):
    id: str = Id
    label: str                     # e.g. "Junior Magic Knight", "Mizunoto", "Pro Hero rank 10"
    meaning: str
    order: int                     # 0 = lowest

class Rule(Strict):
    id: str = Id
    text: str                      # one sentence, testable
    kind: Literal['hard','soft']   # hard = never break; soft = genre convention, may bend with a reason

class PowerSystem(Strict):
    name: str                      # "Grimoire magic (mana)"
    system_kind: Literal['supernatural','technique','technology','social','none']
    source: str                    # where power comes from
    acquisition: str               # how/when people get it (ritual, age, contract, training, birth)
    awakening_age: int | None = None
    visible_signature: str         # how the audience sees that someone HAS power
    categories: list[Category] = Field(min_length=3)
    tiers: list[Tier] = Field(min_length=3)
    costs_limits: list[str] = Field(min_length=4)
    combat_logic: list[str] = Field(min_length=4)
    naming_pattern: str            # e.g. "<Attribute> Magic: <Spell Name>"
    rules: list[Rule] = Field(min_length=8)
    terminology: list[Term] = Field(min_length=12)

class Wardrobe(Strict):
    id: str = Id
    who: str                       # faction/role wearing it
    description: str               # silhouette, layers, colors, insignia
    renderer_outfit: Literal['varsity','satchel','overalls','hoodie','striped','scarf']  # closest today
    target_outfit: Literal['','robe_cape','noble_coat','haori','kimono','gakuran','hero_suit','combat_suit','armor_light','gi','tunic','waistcoat'] = ''  # anime-only Blender costume

class Gear(Strict):
    id: str = Id
    name: str                      # generic noun usable as hero_prop ("grimoire", "katana")
    looks_like: str                # for hero_prop_looks_like
    sculpt_hint: str               # primitive breakdown hint for authored geometry (5-24 pieces)

class CharacterDesign(Strict):
    silhouettes: list[str] = Field(min_length=3)
    wardrobe: list[Wardrobe] = Field(min_length=4)
    hair_face: list[str] = Field(min_length=3)
    gear: list[Gear] = Field(min_length=3)
    species_traits: list[str] = []
    faction_marks: list[str] = []
    oc_rules: list[str] = Field(min_length=4)   # how an OC must look to belong and NOT look like a canon character

class Environment(Strict):
    id: str = Id
    name: str                      # generic, usable as a CloudPlace name
    kind: Literal['interior','exterior']
    floor: str; walls: str; backdrop: str; mood: str     # validated against CLOUD_ALLOWED
    visual_brief: str
    architecture: str
    lighting: str
    key_objects: list[str] = Field(min_length=2)
    landmark_hint: str = ''        # what a hand-sculpted landmark would be

class World(Strict):
    regions: list[str] = Field(min_length=3)
    institutions: list[str] = Field(min_length=3)
    factions: list[str] = Field(min_length=3)
    hierarchy: list[str] = Field(min_length=3)
    everyday_life: list[str] = Field(min_length=6)   # ordinary uses of power -> the 3 quick hook proofs
    environments: list[Environment] = Field(min_length=6)

class VisualDNA(Strict):
    linework: str; shading: str; lighting: str; atmosphere: str
    palette: list[str] = Field(min_length=4)          # descriptive ("royal gold", "mud brown")
    composition: list[str] = Field(min_length=3)
    vfx_language: list[str] = Field(min_length=3)
    signature_shapes: list[str] = Field(min_length=3)

Swatch = Literal['blue','brass','brick','charcoal','coral','cream','gold','green','ink','navy','orange','paint','purple',
                 'red','sand','slate','teal','white','wood','yellow']  # rig material names

class HeroModel(Strict):          # anime-only Blender look for an original lead; never a canon character's design
    hair: Literal['spiky','wild','swept','ponytail','twin_tails','topknot','bob','long','bun','curls','mohawk']
    hair_color: Literal['black','brown','chestnut','blonde','ash','white','red','orange','pink','blue','teal','green',
                        'purple']
    eyes: Literal['brown','blue','green','gold','red','violet','gray']
    coat: Swatch
    trim: Swatch
    accessory: Literal['none','headband','long_scarf','witch_hat','kasa','goggles','side_mask','katana_hip','blade_back',
                       'horns','circlet','headset','grimoire_hip','sports_cap','hair_flower','necktie','armband']

class RenderMap(Strict):          # VisualDNA translated into what the renderer can actually do
    mark_kind: Literal['aura','label','trail'] = 'aura'
    mark_meaning: str              # what the glow/label/trail represents in this world
    hero_power_colors: list[Color] # colors an OC hero may use (excludes colors owned by canon signatures)
    crowd_color: Color
    threat_color: Color
    moods: list[str] = Field(min_length=2)
    backdrops: list[str] = Field(min_length=3)
    floors: list[str] = Field(min_length=2)
    walls: list[str] = Field(min_length=2)
    cast_style: Literal['orb','slash','beam','ring'] = 'orb'    # Phase 5; 'orb' = today's power_fx
    power_style: Literal['sparks','ring','flare'] = 'sparks'
    camera_bias: list[str] = []    # from CLOUD_ALLOWED camera
    hero_model: HeroModel | None = None  # world flavour for the lead's block rig
    architecture: Literal['medieval_fantasy','feudal_japan','modern_japan','japanese_school','scifi_city',
                          'victorian_industrial','imperial_china','wild_frontier'] | None = None  # set style (anime only)

class Threat(Strict):
    id: str = Id
    kind: str                      # "devil-possessed host", "lower-rank demon"
    signature: str                 # what it does on screen
    beats_normal_powers_by: str    # WHY ordinary categories fail against it
    counter_hint: str              # what kind of overlooked power could answer it without breaking rules

class StoryShape(Strict):
    id: Literal['underdog_reveal','rival_to_ally','mentor_debt','exam_trial','monster_hunt',
                'tournament_upset','protector_secret','forbidden_power']
    fit: str                       # why it fits this world
    world_hook: str                # e.g. "In this kingdom, at fifteen a grimoire chooses you."

class Tone(Strict):
    vibe: str; stakes: str; humor: str; pacing: str
    themes: list[str] = Field(min_length=3)

class Guardrails(Strict):
    never_break: list[str] = Field(min_length=6)
    canon_characters: list[str] = Field(min_length=12)       # exact names + common short forms; machine-checked
    signature_moves: list[str] = Field(min_length=6)         # canon technique/item names; machine-checked
    signature_combos: list[str] = Field(min_length=2)        # combos an OC must not have (prose, judge-checked)
    famous_lines: list[str] = []                             # short fragments; machine-checked
    canon_noun_budget: int = 2                               # max canon proper nouns per story script
    spoiler_policy: str
    content_limits: list[str] = Field(min_length=2)          # channel-safe limits (gore, etc.)

class UniverseProfile(Strict):
    id: str = Id
    title: str
    aliases: list[str] = []
    subgenres: list[Literal['shonen','seinen','dark_fantasy','isekai','supernatural','scifi_mecha',
                            'martial_arts','sports','psychological','magical_girl','creature','slice_fantasy']]
    status: Literal['draft','reviewed','verified']
    confidence: Literal['low','medium','high']
    last_verified: str             # ISO date
    version: int = 1
    sources: list[Source] = []
    power_system: PowerSystem
    visual_dna: VisualDNA
    render_map: RenderMap
    character_design: CharacterDesign
    world: World
    tone: Tone
    story_shapes: list[StoryShape] = Field(min_length=3)
    threats: list[Threat] = Field(min_length=4)
    guardrails: Guardrails


    @model_validator(mode='after')
    def consistent(self):
        from cloud_story import CLOUD_ALLOWED
        ps, look, rm = self.power_system, self.character_design, self.render_map
        date.fromisoformat(self.last_verified)
        if not self.title.strip() or not self.subgenres or self.version < 1 or self.guardrails.canon_noun_budget < 0:
            raise ValueError('A title, positive version and nonnegative noun budget are required')
        for rows in (ps.categories, ps.tiers, ps.rules, ps.terminology, look.wardrobe,
                     look.gear, self.world.environments, self.story_shapes, self.threats):
            if len({r.id for r in rows}) != len(rows):
                raise ValueError(f'Duplicate {type(rows[0]).__name__} id')
        if len({r.order for r in ps.tiers}) != len(ps.tiers):
            raise ValueError('Duplicate tier order')
        if not {k for c in ps.categories for k in c.counters} <= {c.id for c in ps.categories}:
            raise ValueError('Unknown category counter')
        if len(set(rm.hero_power_colors)) < 3 or rm.threat_color in rm.hero_power_colors:
            raise ValueError('Choose three or more distinct hero colors excluding threat_color')
        for key, values in [('mood',rm.moods), ('backdrop',rm.backdrops), ('floor',rm.floors),
                            ('walls',rm.walls), ('camera',rm.camera_bias)]:
            values = list(values)
            if key != 'camera':
                values.extend(getattr(env, key) for env in self.world.environments)
            if invalid := set(values) - CLOUD_ALLOWED[key]:
                raise ValueError(f'Invalid {key}: {sorted(invalid)}')
        for entry in [*(x.text for x in ps.rules), *(x.description for x in ps.categories),
                      *(x.meaning for x in ps.terminology)]:
            if not 1 <= len(entry.strip()) <= 320:
                raise ValueError('Rules, category descriptions and term definitions must be 1–320 characters')
        if not any(r.kind == 'hard' for r in ps.rules):
            raise ValueError('Provide testable hard rules')
        if self.status != 'draft':
            sources = {s.title.strip().casefold() for s in self.sources
                       if s.kind in ('primary','official','wiki') and s.title.strip()}
            if len(sources) < 2 or depth_score(self) < 70:
                raise ValueError('Reviewed profiles need two distinct sources and depth >=70')
        return self


ROOT = Path(__file__).resolve().parent/'anime'
DIRECTORY = ROOT/'universes'
INDEX = ROOT/'index.json'


def depth_score(p):
    ps, w, g = p.power_system, p.world, p.guardrails
    levels = [(ps.terminology,16,14), (ps.rules,10,15), (ps.categories,6,12),
              (w.environments,7,12), (p.threats,5,10), (p.character_design.wardrobe,4,9),
              (g.canon_characters,16,6), (g.signature_moves,6,4), (w.everyday_life,7,8)]
    return round(sum(min(1,len({getattr(v,'id',str(v)) for v in values})/n)*wt
                     for values,n,wt in levels)+10*(len({s.title for s in p.sources})>=3))


def read_profile(path):
    data = path.read_bytes().replace(b'\r\n',b'\n')
    if len(data)>24*1024:
        raise ValueError(f'{path.name} exceeds 24 KiB')
    profile = UniverseProfile.model_validate_json(data)
    if profile.id != path.stem:
        raise ValueError(f'Filename does not match {profile.id}')
    return profile


def profile_sha(p):
    return hashlib.sha256((DIRECTORY/(p.id+'.json')).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def index_rows():
    return json.loads(INDEX.read_text('utf8'))


def resolve(name):
    name = name.strip().casefold()
    if not INDEX.is_file():
        return None
    return next((r['id'] for r in index_rows()
                 if name in {s.casefold() for s in (r['id'], r['title'], *r['aliases'])}), None)


@lru_cache(maxsize=8)
def load_profile(uid):
    if not re.fullmatch('[a-z0-9_]{2,40}',uid):
        raise ValueError('Invalid universe id')
    return read_profile(DIRECTORY/(uid+'.json'))


def index_for(profiles):
    return [dict(id=p.id, title=p.title, aliases=p.aliases, subgenres=p.subgenres,
                 system_kind=p.power_system.system_kind, system_name=p.power_system.name,
                 status=p.status, depth_score=depth_score(p), file_sha=profile_sha(p))
            for p in sorted(profiles,key=lambda p:p.title.casefold())]


def sentences(p):
    ps = p.power_system
    terms = [p.title, *p.aliases, *(r.name for r in ps.categories), *(r.name for r in p.world.environments),
             *(r.term for r in ps.terminology), *(r.kind for r in p.threats)]
    pattern = re.compile(r'\b(?:'+'|'.join(re.escape(t) for t in sorted(terms,key=len,reverse=True) if t)+r')\b',re.I)
    result = set()
    for row in (*ps.rules, *ps.categories, *p.world.environments, *p.threats):
        for k,v in row.model_dump().items():
            if k not in ('text','description','everyday_use','combat_use','visual','visual_brief','architecture',
                         'lighting','landmark_hint','signature','beats_normal_powers_by','counter_hint'):
                continue
            for sentence in re.split('[.!?;]', v):
                words = re.findall(r'\w+',pattern.sub('subject',sentence).casefold())
                if len(words)>=3:
                    result.add(' '.join(words))
    return result


def duplicates(profiles):
    sets = {p.id:sentences(p) for p in profiles}
    for a,b in combinations(sets,2):
        share = len(sets[a]&sets[b])/max(1,min(len(sets[a]),len(sets[b])))
        if share>=.35:
            yield a,b,round(share*100,2)


def phrases(p):
    """Five-word phrases from the descriptive text. Sources and guardrails may legitimately repeat."""
    def strings(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in ('sources','guardrails','id','title','aliases'):
                    yield from strings(v)
        elif isinstance(x, list):
            for v in x:
                yield from strings(v)
        elif isinstance(x, str):
            yield x
    grams = set()
    for s in strings(p.model_dump()):
        words = re.findall(r"[a-z']+", s.casefold())
        grams |= {' '.join(words[k:k+5]) for k in range(len(words)-4)}
    return grams


def templated(profiles, limit=6):
    """Pairs written from one fill-in template: researched profiles share at most one phrase."""
    sets = {p.id:phrases(p) for p in profiles}
    for a,b in combinations(sets,2):
        if len(shared := sets[a]&sets[b]) >= limit:
            yield a,b,len(shared)


def estimate(text):
    return (len(text)+3)//4


def universe_packet(p, level=1):
    ps, w, look, dna, rm, g = p.power_system,p.world,p.character_design,p.visual_dna,p.render_map,p.guardrails
    title = f'{p.title} | {ps.name} | {", ".join(p.subgenres)}'
    if level==0:
        return title
    if level==2:
        return p.model_dump_json(indent=2)
    if level!=1:
        raise ValueError('Packet level must be 0, 1 or 2')

    def join(rows):
        return ' / '.join(rows)

    def build(limit):
        def brief(s):
            if len(s)<=limit:
                return s
            return s[:limit].rsplit(' ',1)[0].rstrip('.,')+'…'
        return '\n'.join([
            f'{title} [{p.id} v{p.version}] {p.status}. Never say title or aliases: {join(p.aliases)}',
            'Hook: '+p.story_shapes[0].world_hook, 'Acquire: '+ps.acquisition, 'Name: '+ps.naming_pattern,
            'Origin: '+join(w.regions), 'Shapes: '+','.join(x.id for x in p.story_shapes),
            'Types id=name|color|visible|ordinary:',
            *(f'{c.id}={c.name}|{c.color}|{brief(c.visual)}|{brief(c.everyday_use)}' for c in ps.categories[:8]),
            'Rank: '+join(f'{t.id}={t.label}' for t in sorted(ps.tiers,key=lambda t:t.order)),
            'Costs: '+join(map(brief,ps.costs_limits)), 'Logic: '+join(map(brief,ps.combat_logic)),
            *(f'{r.id}: {r.text}' for r in ps.rules if r.kind=='hard'),
            'Terms (*proper): '+join(t.id+'='+('*' if t.canon_proper_noun else '')+t.term for t in ps.terminology[:20]),
            'Sets id=kind,floor,walls,backdrop,mood|props:',
            *(f'{s.id}={s.kind},{s.floor},{s.walls},{s.backdrop},{s.mood}|{",".join(s.key_objects[:2])}' for s in w.environments),
            'Dress: '+join(f'{d.id}={d.renderer_outfit} {brief(d.who)}' for d in look.wardrobe),
            'Gear: '+join(f'{x.name} {brief(x.looks_like)}' for x in look.gear),
            'Faces: '+join(map(brief,look.hair_face)),
            'Art: '+join(map(brief,[dna.linework,dna.shading,dna.lighting,dna.atmosphere,*dna.signature_shapes[:2]])),
            'Tone: '+join(map(brief,[p.tone.vibe,p.tone.stakes,p.tone.humor,p.tone.pacing])),
            *(f'{t.id}={t.kind}|{brief(t.signature)}|{brief(t.counter_hint)}' for t in p.threats),
            'Never: '+join(g.never_break), f'Proper noun limit {g.canon_noun_budget}. Barred: '+
            join(g.canon_characters+g.signature_moves+g.famous_lines),
            'No combinations: '+join(g.signature_combos),
            'Render: '+rm.model_dump_json()
        ])
    for size in (120,88,64,46,32,22,14):
        text=build(size)
        if estimate(text)<=1800:
            return text
    raise ValueError(f'{p.id}: shorten profile prose to fit L1, required fields cannot be dropped')


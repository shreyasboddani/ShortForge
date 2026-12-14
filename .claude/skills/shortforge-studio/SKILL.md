---
name: shortforge-studio
description: Use when working on ShortForge Studio — the offline story-to-MP4 pipeline (Ollama writer, Blender render, Qt desktop app). Covers the reference quality bar, how the story-first writer and Blender staging fit together, what was broken before and why, how to test and validate a real render, and what is still open. Read before changing writer.py, story.py, studio.py, desktop.py or anything in blender/.
---

# ShortForge Studio

ShortForge turns a premise (or nothing) into a narrated vertical story video, fully on this PC:
local Ollama models write the story and plan the shots, Blender renders block-style characters in
procedurally built sets, Kokoro speaks the narration, FFmpeg cuts it with captions and music, and the
PySide6 desktop app (`desktop.py`) drives the queue, review and publishing. Nothing goes to a cloud model.

Also read `AGENTS.md`, `docs/HANDOFF.md` and `docs/BUILD_STATUS.md`. Their rules still apply: keep
reference media, model weights, renders and runtime state outside Git (everything lives in
`%LOCALAPPDATA%\ShortForge`); run `python -m unittest discover -s tests` after every change; validate real
video output with `shortforge.py`; never publish without the owner's explicit approval.

Use the runtime interpreter, not the system Python:
`"%LOCALAPPDATA%\ShortForge\runtime\Scripts\python.exe"`.

## Shared memory: the ShortForge Intelligence vault

The owner keeps a local Obsidian vault at `%USERPROFILE%\Documents\ShortForge Intelligence` with every doc
(split by section), module, script, commit, schema field, batch and decision. It is not in Git; never upload or
commit it. Start with `00 - Command Center/CURRENT STATE.md`, then build one topic packet instead of reading many
files: `python "%USERPROFILE%\Documents\ShortForge Intelligence\24 - Automation and Scripts\sfctx.py" packet <topic> --level 1 --compact`
(topics include rendering, story, prompts, audio, qa, publishing, production, schema, setup). Module notes list every
definition with its line range, so read only those lines. After meaningful work, write a handoff in
`19 - Agent Handoffs`, update CURRENT STATE, and rerun `sf_generate.py` then `sf_deep.py` (runtime Python) and
`sfctx.py check`. If the vault is missing, the repo docs are the source of truth.

## The quality bar

The owner's references are "In this town…" first-person stories (footsteps, birthday, upside-down town;
local copies and transcripts live in `%LOCALAPPDATA%\ShortForge\references\<n>\`, outside Git). Every
generated story must have, in this order:

1. "In this town," plus a rule you can SEE on people: a label over heads, a glowing trail, or a colored aura.
2. Three or four quick, concrete, sometimes funny examples of the town living with the rule.
3. The narrator's exception and why it matters to them personally.
4. The one other person, named early (first quarter), with what they mean to the narrator.
5. A goal or mystery, plus a clue planted early that pays off later.
6. Four or five places, each with a stated reason to go there.
7. A twist that makes the opening rule mean something new — surprising but fair.
8. A short, punchy last line. Plain spoken words, present tense, no meta lines ("the twist", "this story").

The owner's favourite is the birthday / number-over-every-head story: it is the bar for how hard a story must
hit. Every pitch and plan must carry its seven parts (`HIT_HARD` in writer.py):
- **Wound:** the rule makes the narrator believe something painful, shown in small concrete ways ("no bikes, no
  sleepovers").
- **Ritual:** the other person does something strange again and again (the attic every birthday).
- **Keepsake:** an ordinary object shown early whose meaning flips at the end (the fridge photo, the orange hoodie).
- **Want:** what the narrator goes looking for because of the wound.
- **Truth:** follows the rule as stated, proves the wound wrong, and reveals what the other person secretly
  carried for them.
- **Hidden cost:** the truth must show a real, concrete price the other person paid in secret
  (`what_they_secretly_gave_up`: their years, sleep, safety, own mark, dream) and a `proof_i_find` the viewer sees at
  the reveal. "The glow just meant remembering" is a soft truth: nobody paid anything, so it lands as "aw", not as
  a punch. `pitch_problems` drops pitches with no cost or a `SOFT` truth with no `COST` words, and the judge caps
  their gut_punch at 4.
- **Line:** one plain quoted sentence at the reveal ("She held you for one minute").
- **Changed ritual:** a quiet last image, never a moral. `story_checks` rejects a last sentence that pastes the heart or has no person in it.
Horror and comedy use the same parts with a fear or a joke in place of the wound.

**The twist mechanism (`TWIST_MECHANISM`).** In all three references the truth is a second, literal reading of
the rule's own words that was true the whole time: the "one" was the mother dying at birth; the red footprints
were the parents; the rich future self was cleaning the mansion. The truth never bends the rule (no freezing,
pausing, curses, broken marks or new powers). Pitches carry `everyone_assumes` and `what_it_really_means`;
`pitch_problems` drops pitches whose truth shares fewer than two key words with the rule or matches `BENT`.
The first live story after the gut-punch change ("The Shifting Shadow") failed exactly this way: its twist
invented a frozen moment, and its last line pasted the heart as a moral. That is why both checks exist.

**Voice (owner's request).** The narration must sound like a teenager today talking to a friend: casual,
modern everyday English, short spoken sentences, contractions, and a light natural touch of Gen Z phrasing
("like", "literally", "lowkey", "I'm not even kidding"), never forced. No fancy, poetic or old-fashioned words.
`voice_problems` flags words from `FANCY` and an average sentence over 14 words. All three references pass it;
every early draft failed it ("unadulterated", "opaque", "temporal", "mimicking").

On screen, the rule device must match the rule (static noise → label, glow/shadow → aura, footsteps → trail),
every place must look like what it is named, and characters must physically act out their line.

## Pipeline (story-first writer, default for videos of 90 s and longer)

`story.generate()` → `writer.generate_story_first()`. Set `SHORTFORGE_WRITER=legacy` (or Setup → Writing
method in the app) to use the old scene-by-scene writer instead.

| Step | Function (writer.py) | Notes |
|---|---|---|
| Pitch two rounds (~10 premises), judge, pick best | `pitch`, `pitch_round`, `judge` | pitches carry want/heart/wound/ritual/keepsake/line plus the hidden cost and its proof; judge weights twist, easy, meaning ×2 and gut_punch ×3 |
| Causal outline 10–14 beats | `outline`, `outline_problems` | ≤5 places, `why_here` for every move, clue planted in the first half and paid off late, heart stated; one code-checked retry |
| Write full script | `write_script` | target words = `round(seconds * 3.72)` (measured `1.20x` Kokoro pace) |
| First-viewer quiz → revise, ≤3 rounds, keep the best | `comprehension`, `story_checks`, `revise` | a fresh read of the narration answers the `ViewerQuiz` ("not said" when unclear); each gap and each difference from the plan becomes a fix. `story_checks` adds code-certain problems: other person late, meta lines, no quoted line at the reveal, keepsake not planted/returned, an ending moral. The quiz is saved as `viewer_quiz` in the report. |
| Fit length | `fit_length` | 0.82–1.15 of target |
| Production design | `produce` → `sanitize_production` | cast look, rule device (`rule_kind` overrides by keywords), 4–6 invented sets |
| Set dressing | `dress_sets`, `belongs` | signature pieces per place name, drops misplaced pieces (no hospital bed in a forest, no car in an attic), max 2 of a kind |
| Hero prop | `design_episode(ART_MODEL…)` | Gemma 26B designs the one prop |
| Split narration into beats | `split_beats` | ~seconds/3.2 beats (up to 38; `Episode.shots` max 40), never drops words (raises instead) |
| Storyboard | `storyboard` | one Beat per line |
| Director pass (code, no retries) | `director_pass` → `show_rule` → `vary_actions` → `act_out` → `fix_seating` | guarantees 4 sets, opening crowd shot, camera changes, final hold; `show_rule` keeps the rule visible (models hide it "to avoid spoilers") and allows `changed` only in the last 35% |
| Gestures from narration verbs | `act_out` + `GESTURES` | ran→run, yelled→shout, gasped/froze→recoil, pointed→point, "no."→shake… |
| Coverage | `enforce_coverage` | framings, angle changes, insert/overhead |

Handling actions are capped (`HANDLING_LIMITS`: one pick_up, one set_down…) so nobody picks up and puts
down the same thing over and over.

Blender side (`blender/`): `journey.py` renders each shot; `kit.py` builds the invented sets from the
manifest's `sets` (`BUILDERS` has ~45 pieces; `SPOTS` keeps them in frame); `rules.py` draws the rule
(labels facing the camera, footprint trails, see-through aura shells with a ground halo — black renders as a dark void for the exception — and walking townsfolk); `act()` in `journey.py` animates
actions, including `nod`, `shake`, `celebrate`, `ponder`, `point`, `shout`, `recoil`.

`studio.run_batch` queues, writes, renders, runs the local-vision frame review and marks jobs for review.
A draft whose story keeps failing gets up to two extra repair rounds per run (`REQUEUE_ROUNDS = 2`), then
fails instead of looping forever.

## Live story log (December 6, 2026)

| Story | What went wrong | Fix |
|---|---|---|
| The Shifting Shadow | twist invented a frozen moment; moral as last line | `TWIST_MECHANISM`, `pitch_problems`, moral check |
| The Silence Meter | outline labels read aloud ("The discovery."); quiz echoed its instructions as the rule | `LEAK`/`drop_scaffold`, quiz field descriptions + `ECHO` |
| The Gray Sky Rule | muddled twist, 518 words, hair colour as the mark | **reasoning was off** → `chat(think=True)` for pitch, judge, outline and the first draft; mark must be a renderable device; `fit_length` retries |
| Empty Word | first coherent rereading twist; prose repeated a phrase 3x, copied "we sit on the porch" from the example, lectured "the rule says" | 7-gram repeat check, `borrowed()` 5-gram check against the references and prompt examples, `EXPLAINS` |

| The Weight of Words | best voice yet; twist flipped what white meant and added a magic key; first attempt wasted on a near-copy of Empty Word | `repeats()` drops near-copy pitches before writing; `logic_check` (Qwen, thinking) quotes contradictions |
| The Blue Memory | coherent, casual, 361 words, written in 19 min; logic check fixed three contradictions; twist is soft rather than a gut punch | hidden cost + proof required in every pitch, soft truths judged down, ten pitches instead of five |

**Model split.** `CREATIVE_MODEL` (default `hf.co/unsloth/gemma-4-31B-it-GGUF:Q3_K_S`, 13 GB, env
`SHORTFORGE_STORY_MODEL`) pitches, drafts, revises and fits length, never with thinking. The fast writer
(Qwen 3.6) judges, outlines, quizzes, logic-checks and stages, with thinking where marked. Measured on the RX 9070 XT:
the full 20 GB `gemma4:31b` spills off the 16 GB card (9.4 tok/s); the Q3 build fits (21.5 tok/s). Shared GPU memory
does not help: it is system RAM over PCIe. ShortForge's Ollama starts with flash attention and a q8_0 KV cache.

`think=True` adds 16k tokens and a 32k context, and falls back to a normal call if the answer is cut off.
Pitch and judge with reasoning take about 7 minutes on the RX 9070 XT.

## Anime drama mode (separate from the main flow)

The owner wants anime-inspired power stories on the side, without touching the standard workflow. The model
example is a magic-book story in the Black Clover style (source and transcript under
`%LOCALAPPDATA%/ShortForge/references/anime-1`, outside Git): at 18 a magic book picks you; mine is ripped and
blank and everyone laughs; small clue (my brother's flames go out on its pages); a demon eats every spell and
grabs the king; my book holds a black sword that cuts through magic; the king crowns me. "For once, nobody laughed."

- Content format `anime_drama` (`story.MODES`, `Episode.mode`). The app's **Anime Drama** page (under Create in
  the sidebar, stacked last so the other page indices never move) takes the anime name, count, length (90 s+)
  and an optional spin, and enqueues `idea = "Anime: <name>\n<spin>"`. It uses the writer model, render
  quality and encoder from Create.
- `writer.anime_source(mode, idea)` switches the same story-first pipeline into anime mode: `anime_round`
  pitches (power-first, `ANIME_HIT`, `ANIME_VOICE`), `anime_problems` (power reveal must reread my own power and
  its clue, glow mark, a threat that beats every normal power), `ANIME_JUDGE`, `ANIME_PLAN`, `ANIME_PRODUCE`
  (rule kind forced to aura). Examples come from `anime_examples()` (falls back to `FALLBACK_ANIME_EXAMPLE`).
- Original hero, names and plot only: the anime supplies the kind of world and power system, never its
  characters, lines or story. The judge zeroes pitches that copy them.
- Actions `cast` (wind up, thrust, a glowing blast leaves the hands with a burst and light) and `power` (arms
  open, lift, rising sparks, expanding ground ring, surging light) exist only in anime mode: the standard
  storyboard schema strips them and `act_out` only maps power verbs (`POWER_GESTURES`) when anime is set.
  Effects live in `blender/rules.py` `power_fx`; poses in `journey.act`. Townsfolk glow in varied power colors
  (`varied=job['mode'] == 'anime_drama'`); the narrator's empty power is black and its effects show violet.
- `studio.run_batch` skips the world direction and story arc for anime jobs.

### Anime Universe Studio (contract `anime-1`, December 2026)

The Anime page now also drives a ChatGPT writer from researched universe profiles. Classic prompts are hash-locked by `tests/test_main_path_locked.py`, so never edit them for anime work.

- **Profiles.** `anime/universes/<id>.json` holds 100 profiles typed by `anime_universe.UniverseProfile`, with `anime/index.json` as the directory. Every profile is depth ≥70, and none is duplicated or templated.
  - `tools/anime_profiles.py` provides `check`, `score`, `dupes`, `templated`, `packet <id> --level 1` and `index`. `check` fails on templated prose.
  - Status `draft` keeps a universe off auto-upload. `anime/RESEARCH_TODO.md` lists the source checks that are still open.
- **Profile writer.** `tools/anime_profiles.py writer` prints the ChatGPT setup (schema, enums, depth and prose floors). `writer <id>` prints a new-or-revise request. `writer <id> --fetch` sends it to the owner's "ShortForge Profile Writer" chat through `cloud_browser.fetch_stories_from_chatgpt(profile_request=...)` and saves `anime/<id>.draft.json`. Gate the draft with `check` before installing.
- **Denylist gotcha.** `guardrails.canon_characters`, `signature_moves` and `famous_lines` are matched case-insensitively at word boundaries against the script and metadata. Never list a bare common word such as "Coco" or "Caiman". Qualify it ("Coco the apprentice") or it bans ordinary narration.
- **Writer contract.** `anime_cloud.ANIME_SETUP_PROMPT` is sent once per chat, and `ANIME_UPDATE_PROMPT` switches an old chat over. `build_anime_batch_prompt(profile, builder, history)` builds each batch. `parse()` then `validate_anime_package()` check:
  - sentence 1 is the rule and sentence 2 is "My name is X,";
  - the clue comes in the first 40% and the reveal in the last 40%;
  - four spoken terms, four lore rules and two named normal categories appear before the reveal;
  - the hero colour, 4–8 places with landmarks, all geometry, and no canon names, aliases or moves.
  `anime/gold.json` is the worked example.
- **Render.** `snapshot()` puts `anime` on the Episode, including `target_outfit` from the hero's wardrobe and `cast_style`/`power_style` from `render_map`.
  - `blender/journey.py` `ANIME_OUTFITS`/`anime_outfit` dress the hero in robe_cape, noble_coat, haori, kimono, gakuran, hero_suit, combat_suit, armor_light or gi.
  - `render_map.hero_model` (`HeroModel`) gives every universe its own lead look: one of 11 hair shapes (including the anime-only wild, twin_tails and topknot), a hair and eye colour, coat and trim swatches, and one of 16 accessories in `journey.anime_accessory`. Examples are a kasa, a witch hat, horns, a hip katana, a grimoire and a pushed-up mask. `main()` applies it to the left actor only. Each design must avoid the canon lead's look, and a test keeps all 100 distinct.
  - Anime figures go through `blender/anime_avatar.avatarize` after `rig()`: capsule head, eyes scaled in the mesh (never the object scale, which blinks overwrite), and hair from `cap()`: one shell over the skull split into pointed locks (never loose clumps that leave a hole on the crown or a bald back), with `strand()` only for tails and spikes. Lashes ride the eye scale; crowds are avatars too; `fit_items` seats head items on the hair. Keep bodies as crisp blocks; the owner rejected cel shading and rounded "puffer" bodies. Direction: `AnimeBeat` fields -> `anime_direction.plan` -> `episode.anime['shot_direction']` -> `blender/anime_motion.direct` (camera, VFX, motion blur), `media.anime_cut` (transitions, impact frames) and `sound.anime_sfx`. All three time hits to the same cue: frame 6 on shot 1, else 38% of the shot.
  - `render_map.architecture` (8 world styles) makes sets read as the show's world. Exteriors with built-up backdrops, or set names like square, village or street, build that world's street (`blender/anime_sets.py`). Open land keeps its nature and gets a far landmark. Interiors get the world's room: stone and beams, shoji and tatami, a classroom, panels and light strips, and so on. The other speaker wears the universe's first faction uniform, dyed from `journey.UNIFORMS`. Townsfolk, and a hero with no costume, wear `journey.CIVILIAN`. `kit.build` imports `anime_sets` lazily, so Classic never loads it. Classic scene digests must stay identical.
  - `blender/rules.py` `styled_fx` draws slash, beam and ring casts and ring and flare power-ups. Orb and sparks stay the default.
  - Classic jobs carry no `anime` key, so none of this runs for them. Scene-graph digests of six Classic jobs are identical before and after the change.
  - `tests/test_anime_render_styles.py` locks the costume list to the schema.
  - **Anime finish (December 14, all anime only, Classic digests identical).** Read before touching anime looks:
    - Hair: `cap()` has a smooth crown and parts its locks only toward the ends. Spiky and wild hair is 8-10 chunky spikes rooted inside the mass. Curls are puffs that keep the face (-y) clear. A headband is a tilted sports band sunk into the hair (`fit_items`). Check any hair change on every style before a full render.
    - Head tags: `anime_motion.declutter` runs after the final camera. It hides any tag within 3% of the frame of a stronger one (the cast beats the crowd, nearer beats farther) and logs `DECLUTTER`.
    - Captions: `sound.captions(..., anime=True)` shows one ALL-CAPS Arial Black word at a time, yellow with a dark violet outline, at 58% of the height. `media.render` passes `anime=bool(episode.anime)`. The Classic two-word captions are untouched.
    - Framing: anime `left`/`right` shots that don't hold a prop are chest-up (`camera_view`, `cam['anime']`). `anime_motion.rim_lights` adds a two-tone back rim per actor.
    - Arena fans are mini avatars: a block head, a hair slab and eyes.
    - Proof harness: `scripts/anime_proof.py` mixes the configured soundtrack with `media.master_audio`, so proofs sound like real cuts.
- **Verify offline.** Parse the package, `inherit`, `compile_cloud_story(..., mode='anime_drama', use_local_art=False, anime=snapshot(...))`, save the Episode JSON outside Git, then run `shortforge.py render <episode.json>` and `shortforge.py verify-cut <folder>`. Don't use `enqueue_anime` for tests, because it appends to the owner's anime history.

## Model roles

- Story writer: `qwen3.6:35b-a3b` (strongest, default) — picked on Create in the app.
- Props, art direction, frame checks: `gemma4:26b-a4b-it-qat` (`story.ART_MODEL`). Also a good writer:
  in a side-by-side, Gemma's story had the cleaner reference shape (early named mother, clue, fair twist).
- Backup for short videos: `qwen3.5:9b` (`studio.BACKUP_WRITER`).

## Desktop app (desktop.py)

Pages: **Create** (count, length, writer model, idea, live "Now running" card with progress and pause,
system chips, director chat), **Anime Drama** (anime name, count, length, spin; see above), **Queue** (batches grouped with their videos, filters, details and activity
log, start/resume/pause, remove from queue), **Videos** (search, status filter, player, Story / Shots /
Checks / Frames tabs, approve/reject/revise), **Publish**, **Setup** (system check, installed models with
sizes, set writer, remove/download models, writing method, music, accounts).

To look at the GUI without a display, render it offscreen:
`QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR=C:/Windows/Fonts` and `window.grab().save(...)` per page.

## Test one Blender frame fast

Copy a real shot job (`%LOCALAPPDATA%/ShortForge/jobs/<job>/shot-NN/blender.json`), set `width=540, height=960,
samples=16, start=end=<frame>` and a scratch `output`, then run
`blender -b -t 4 --python-exit-code 1 -P blender/journey.py -- <that json>` (about a minute). Use this before
changing anything in `blender/` instead of waiting on a full render.

## Preview and restage (the render loop)

- `shortforge.py preview <job> [--shots 3,12] [--at .45] [--samples 16]` renders one still per shot in a single
  Blender session (`blender/preview.py`) and writes `preview/preview.jpg`: four columns, each still captioned with
  its camera, action, set and narration. 28 shots take about 30 s. Use it after every Blender or staging change.
- `shortforge.py restage <job>` re-stages the saved story words with the current staging code (prop, storyboard,
  director pass); it needs Ollama for the storyboard and keeps `episode.before-restage.json`.
- Compare the sheet with the reference contact sheets before a full render. Read every caption against its still:
  does the frame show what the line says?

## Scene list: 15 to 20 sets per film

- The outline and `produce` keep four to six main story places so the story stays easy to follow. Then
  `writer.break_into_sets` (called in `stage_story`, so `restage` applies it to old stories too) builds a film's
  scene list in three steps:
  1. `map_places`: the model says where the camera is on every line (one of the main places plus the exact spot).
     A line that names exactly one main place ("down the basement stairs") always goes there.
  2. `scene_groups`: a new set wherever the place changes, long stays split into parts of at most two lines,
     then split or merged to land on 15-20 sets.
  3. The model designs one set per part; sets of one place keep its floor and walls (one place, one look).
- Do not cut the lines into even chunks: that put "down the basement stairs" in the kitchen and Dad at the
  school gate. Do not let the model pick line ranges either: it gave one set per line and ran out before the end.
- Every `StorySet` carries `first_line`; `director_pass` places each line in the last set starting at or before
  it. Consecutive sets with the same pieces get them moved (`sanitize_sets`) for a fresh angle.
- Room looks follow the name (`kit.room_style`): home wallpaper and wainscoting, tiled kitchen/bakery/diner,
  plain painted school/shop/office with a notice board, raw concrete-and-joists basement/garage/workshop with a
  bare bulb and a high window, plank attic under rafters. Basements and attics are `gloomy` and get a dim window.
- Signature kits must fit inside or outside (`fits`), and signposts only appear where a sign makes sense.
- Actions come from their own line (`trust_the_line`): a sit, walk or climb the storyboard put on the wrong line
  becomes look, and `act_out` reads the action from the words (weeding is a kneel, "sit on" is a sit). A line
  about "his/her mark" after the opening shows the other person reacting, not the narrator.
- Slots are `set_1` to `set_20` (`story.MAX_SETS`, `SetSlot`).

## Shot matching and framing rules (what the preview loop fixed)

- `writer.match_lines` runs in the director pass. Narration uses curly quotes, so match on `plain(text)`.
  Town-opening lines about someone else ("Leo’s 4 bobs", "My neighbor’s kid…") get a featured townsperson with
  their own mark; the narrator's story starts at the first `NARRATOR` line (I/me/mine, or "my" that is not
  "my neighbor/friend/teacher…"). A line led by the other person ("Every Sunday, Dad…", or He/She after the
  opening) makes them the actor (`other_leads`); a quote belongs to whoever its tag names, so '"...," he says'
  shows the other person and '"...," I tell him' shows the lead.
- `frame_actions` runs after `act_out`, and `enforce_coverage` respects it: a bending or reaching action is never
  a head-and-shoulders close-up.
- Inserts only on lines that name the hero prop (or "it" right after one), never on `give`, and an insert holds
  the prop still in the hands (pick_up/set_down/carry become `look`) so no arm crosses the lens. Close-ups on a
  bending action become wide.
- Props whose name matches `PROP_RECIPES` (watch, ledger, key, letter, box, bottle, phone, ring) use the tested
  recipe (`known_prop`); the art model only designs unknown objects. Held props are hand-sized (.26 m).
- Close-ups are head-and-shoulders with the mark above (`camera_view`, 2 m at 50 mm), dropping to include a held
  prop; inserts sit about 1 m off the prop at 78 mm. A lone character stands three-quarters on, never head-on.
- Interiors (`kit.shell`/`dress_room`): a 6.8 m room with wallpaper stripes, wainscoting, trim, a back-wall
  window, a warm sconce and a rug unless the writer placed them. Pale wall colors map to `WALL_TONES`.
- The aura is a rim-only glow (`rules.veil`: layer-weight facing into emission), so faces stay visible.
- Only the hero prop's noun finds it (`prop_nouns`: "rusted iron ring" is `ring`, never "rusted sculptures").
  A line that does not name it shows no prop, even when the storyboard ticked `hero_prop_visible`, and its hand
  action (give, pick_up, set_down, carry, press) becomes reach or look, so a ledger, a key or a trowel line never
  shows the stopwatch. Rings and bracelets are a band of beads, so they never read as a compass.
- Who is on screen comes from the words (`cast_from_line`): after the story starts, an I/me/my line with no
  he/she/name is the narrator alone (a two-shot stays only for a give or when the line before or after in the same
  place is about the other person); a line with nobody in it keeps the people of the line before; "we/us/our" is
  both. Occupations (postman, blacksmith, guard and so on) are townspeople, and a featured townsperson never wears
  the narrator's or the other person's jacket or hair.
- Hand-offs (`animate_handoff`) step in 9 cm each and meet in front of both chests, so arms never go through the
  other body.

## Film look and pacing (faster, like the references)

- Light per set from its lines (`match_lines`): `night` (blue night, street lamps, haze, wet ground, motes),
  `day` only when lines say morning/noon/lunch/sunlight, otherwise `dawn`, which renders as a low golden hour.
- Camera grammar (`film_grammar`): a new place opens wide, low (exteriors) or overhead; a repeat wide in the same
  place cuts in; a quoted line with both people present is over the shoulder. Depth of field is always on.
- Every line of 48+ frames cuts to a second angle halfway (`journey.second_angle`): wide/two to a face, a face to
  over the shoulder (or a low angle alone), over the shoulder to the listener, a walk/run track to a moving face
  reaction, an insert to the face holding the prop. Sit, rise and board keep one angle. Close angles open with a
  quick lens punch-in.
- Over the shoulder (`camera_view` 'shoulder') stays on the audience side and slides sideways until the near head
  is about 18 degrees off the lens line, so it is a soft edge, never a head in the middle of the frame.
- Narration: Kokoro at `sound.SPEECH_SPEED` 1.20 (young male narrator blend `am_fenrir`/`am_michael`/`am_liam`),
  0.03 s lead, 0.05 s tail, 0.03 s hold between lines (0.5 s on the last spoken). `writer.word_target` is 3.72
  words per second so the story clears the `0.90 * duration` gate; `media.py` estimates frames with the same rate.
- Captions: up to 3 words / 17 characters per group, 8.6% of the width, heavy outline, centred at 74% height,
  each group pops in (118% to 100% in 90 ms) with the spoken word highlighted.

## Story sets, monsters and the three local checks

- Sets come from the story, never a reused street. `produce` and `SET_RULES` ask for places the film would scout
  (a scrapyard, an armory, a shrine gate). `writer.PLACE_KIT` maps place words to signature pieces from the 19
  story builders in `kit.STORY_BUILDERS` (scrap_pile, barrel, tire_stack, weapon_rack, training_dummy, anvil, forge,
  gate, stone_wall, pillar, banner, lantern, torii_gate, cherry_tree, filing_cabinet, chalkboard, locker,
  vending_machine, rubble). `ROOM_FILLERS` fills the room to match. `NAMED_ONLY` pieces (house, mailbox, car, bus,
  weapon rack, forge...) only appear where the name asks for them, and `HOME_ONLY` pieces (rug, sofa, tv) only in
  homes. A piece used in more than a third of the sets is dropped from the rest.
- Outdoor horizons: `backdrop_for` picks houses only for home streets; walls (ramparts, towers) for academies and
  castles; yard (fence, crane, junk) for scrapyards and factories; ruins after an attack; mountains, city, trees,
  hills or sea otherwise. Armories, dojos, temples and halls get the stone `hall` room style.
- Openings vary: the first shot is a low hero angle, a high establishing view or a close angle, picked from the
  line's text, and the opening place is the story's most striking public place.
- Monsters: `show_threat` finds creature words (monster, beast, golem, dragon...) and the creature's own name
  ("the Mercury Shadow"). With two or more such lines, those lines and the "it" lines right after them get
  `blocking.creature` = attack (still once a line beats it: statue, frozen, shatters). Close cameras become low or
  wide and an idle cast recoils. `Episode.creature` (`CreatureLook`: blob, giant or beast, eight colours) is built
  by `blender/creature.py` behind the cast with a rim light and glowing eyes; the camera pulls back and tilts to
  its head. A beaten creature turns to rust or ice.
- Three local checks run on every new story (all best effort: a failure keeps the unchecked version):
  1. `checks.check_sets` (2 rounds, writer model): reads every set against its lines and fixes pieces, backdrop
     and names that do not match.
  2. `checks.check_shots` (3 rounds, writer model): reads each line against who is on screen, the action, the
     prop and the monster. Code guards refuse fixes that would give an "I" line to the other person or a hand
     action without a prop.
  3. `checks.check_stills` (3 rounds, vision model `ART_MODEL`): `studio.run_batch` renders a quick still of
     every shot before the full render. The vision model sees one still per call (about 1.2 s) and only reports
     what is there (`StillLook`: people count, monster, held object, too dark, blocked); `still_problems` compares
     that with the shot in code. Asking it to judge names on six images at once flagged nearly every good frame.
     Flagged shots get a new camera and are previewed again. Recorded as `production.stills_check`. The shot check
     can never drop the monster from a line that names it or beats it.
- Render time: about 1.6 s a frame at 20 samples on the RX 9070 XT, so a 2-minute video takes about 70 minutes to
  render plus about 26 to write and 5 to 10 for the checks. The `fast` preset (12 samples) cuts render time by
  about 40%.

## Verify a change

1. `python -m unittest discover -s tests` (writer behaviour is in `tests/test_writer.py`).
2. Write one story without rendering: call `writer.generate_story_first(model, 'block_story', '', 150,
   history, budget, world, print)` from a scratch script and read `report['script']`, `premise`,
   `viewer_notes`, `production.sets/rule` and the shot actions. Judge it against the quality bar above.
3. Render it: `shortforge.py render <episode.json>` (or enqueue the manifest and save the writer report as
   the job's `originality.json`, then `run_batch`). Then `shortforge.py show <job>`, open `contact.jpg`
   and watch `episode.mp4`. Check the rule device, the sets and that the actions match the lines.

## What was wrong before (December 2026) and what fixed it

- Stories were fragmented and context-free: the old writer picked fixed worlds/props first and wrote scene
  by scene, and its prompt banned the reference hooks (glowing footprints, floating numbers). → story-first
  writer, reference transcripts as examples, critique/revise loop, code checks.
- Endless retries: LLM-validator rejection loops and an unbounded "repair after the other slots" requeue.
  → deterministic director pass and a one-round requeue cap.
- Animation didn't show the story: most shots were `look`/`idle`, and `nod/shake/celebrate` were never
  animated in Blender. → `act_out` verb mapping and real gestures in `journey.act()`.
- Generic reused sets → invented per-story sets via `kit.py`, with dressing and misplaced-piece filters.
- The rule never showed on the main cast: storyboards marked it `hidden` on ~80% of shots, and the aura was a thin ring
  at the feet (a black aura emitted nothing). → `show_rule` and a rim-glow aura shell and halo in `rules.aura`.
- No visible rule → `rules.py` devices, chosen by `rule_kind`.
- Stories followed the shape but did not land: the middle wandered between places with no reason, twists
  contradicted the rule, and nothing tested whether a viewer understood. → causal outline, viewer quiz, and the
  `HIT_HARD` parts modelled on the birthday story.

## Open items

- Check Setup > Writing method before a batch: "Legacy" (registry `HKCU\Software\ShortForge\Studio\writerEngine` = legacy) sends every 90 s+ story through `generate_feature`, which skips story sets, monsters
  and `checks.py`, and failed 14 of 20 slots in batch 3b31227d7469. It should read Story-first.
- Place jumps without a reason: the outline is now code-checked (`why_here`), and the viewer quiz flags any place
  without a stated reason. Check `viewer_quiz.places` in new reports to confirm it holds.
- `act_out` only knows the verbs listed in `GESTURES`; extend it rather than adding LLM retries.
- Consider a stronger local writer if quality plateaus; compare on the same premise with the test above.

## Native Blender strict route and Studio preview

Godot was rejected for visual quality and removed. Strict cloud schema v2 compiles to Episode v3; `render_backend.py` and `blender/strict.py` reuse the established detailed Blender rig and explicit native kit. Preserve legacy jobs. Use `scripts/validate_renderers.ps1` and `docs/LOCAL_RENDER_AGENT.md`; fix demonstrated failures only. Studio preview is isolated in `roblox_preview.py` and `roblox/`; see `docs/ROBLOX_STUDIO_PREVIEW.md`. No publishing, no unattended Studio assumption, no Godot installation.

Latest validation: c6ab6cc had 140 tests pass locally; subsequent strict Blender framing/lighting/dressing changes still require local full-HD stills and short motion/voice/vision gates. Inspect face, hand, prop and label projections; do not disable framing gate. Studio has exact-frame inspection and callback timing, not verified video export. See docs/LOCAL_RENDER_AGENT.md.

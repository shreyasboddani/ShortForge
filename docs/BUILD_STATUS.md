# ShortForge build status

The legacy counter renderer produced three 1080 × 1920 H.264/AAC shorts and one local-AI preview. The editorial review rejected the staging as repetitive. These are engineering baselines. New production focuses on narrated stories with motivated movement, location changes, clues and an on-screen payoff.

The first revised film, *The Morning I Hid*, is in Review Studio. It runs 90 seconds and uses 17 shots across the kitchen, village, pier, cliff and tower. The final cut passed FFmpeg QA at 1080 × 1920 and 30 fps with H.264 and stereo AAC. Chrome played the revised MP4. Sixteen shots have locally aligned captions and the pivotal tin-opening shot is intentionally wordless. One mismatch between narration and action was corrected with 16 of 17 shots reused from cache.

New drafts use the cinematic location manifest. The app now offers a story-plan review before Blender runs and a separate archive for the stage tests. The supplied Fallen Down file is in the local mix with dialogue ducking. The QA report fingerprints the file and retains the unverified publication-clearance status.

Gemma 4 12B, Qwen 3.5 9B and Inkling 2 Mini were tested locally against two cinematic prompt/schema pairs. Gemma remains the default based on speed and usable output. An earlier Gemma plan placed unrelated objects in inserts describing a pencil. The visual preflight held it at story review. Model results are in [the benchmark notes](MODEL_BENCHMARKS.md).

The Windows machine has a Ryzen 7 9800X3D, RX 9070 XT, 16,191 MB dedicated GPU memory, 16,180 MB shared allocation and 31.6 GiB usable system RAM. Blender 5.2.2, FFmpeg 9.1, Ollama 0.40.19 Vulkan, Kokoro and local Whisper alignment are installed. AMF encoding passed. Three legacy drafts passed FFmpeg QA and Chrome played the first.

All six references were visually sampled and locally transcribed. See [reference analysis](REFERENCE_ANALYSIS.md). Obsidian is installed. A configured Vaulty project area was unavailable, so the project uses these linked Markdown notes.

The native Windows launcher is installed in the Start menu. The app handles five-video batch creation, review, local model downloads and publishing setup. Live adapters cover YouTube uploads with SRT, optional scheduling and covers, and direct Instagram Reel uploads with captions. The mock transport tests verify requests and duplicate prevention. Account verification and a real upload are pending. [Publishing setup](PUBLISHING.md)

The production asset kit covers five story worlds. A standard five-video batch assigns one each to the coast, alpine village, metro, orchard and orbital station. Each world offers distinct locations, wardrobe and objects. The local director checks previous plots and whether the final action has an on-screen payoff. A five-world batch rendered and passed technical QA in 31:30 at Full HD Fast. The finishing pass added skies, filled interiors, scene details, material textures and a Plot Misprint watermark. Its latest look was verified with sample frames and a Full HD motion clip. Further editorial and art work, secondary formats, performance benchmarks at 10 and 20 videos, and platform analytics remain open.

The authored long-form calibration, *Hold It for Me*, runs 110 seconds at 1080 × 1920 and 30 fps. It has first-person present narration, 24 shots in four sets, nine framings, named episode-specific props, a visible closing bench action, aligned captions, the supplied music and the Plot Misprint watermark. The final MP4 passed technical QA and native Qt playback. The revised five-video default targets 115 seconds per episode. Full-quality production throughput at that length is unmeasured.

The installed native app now distinguishes Google authorization failures from YouTube channel checks. YouTube Data API v3 is enabled in the ShortForge Cloud project and the Plot Misprint channel is connected. Meta Developer account confirmation and a live Instagram authorization remain pending. No live posting test has run.

Long automatic drafts write a short outline with the location and purpose of each scene, create the hero prop and set details, then stage and validate each scene separately. Failures can retry the affected scene while preserving the rest of the script. The longer model is available as a fallback in the native queue.

The scene-by-scene path completed its first automatic MP4 test using Gemma 4 26B. *The Last Bloom*, job `f204b35a0c7d`, is a 96.9-second preview with 20 shots in four locations. FFmpeg QA and native playback both passed. The review record flags shot-to-narration mismatches in that draft. The next run uses tightened story and visual guidelines. Existing batch `a1c95120c7b4` was restarted from the original five jobs and settings.

The newer batch `9c8fefc19509` stopped in voiceover validation before Blender. The manifest writer now reserves specific beats for the narrator and uses a narrow local rewrite for weak first-person lines. The previous failure resumed and produced the orbital storyboard *The Weight of the Void*. Full batch recovery is tracked separately from the approved upload.

*Hold It for Me* was remixed with Kevin MacLeod’s *Darkest Child* under CC BY 4.0. The composer credit travels with both captions. The new YouTube version was verified public and processed, with captions and no region restriction at the time of verification. Meta verified the renewed authorization for @plotmisprint. Its resumable upload endpoint returned a separate processing failure. Posting remains approval-gated for each new edit.

The installed music default is now the original piano track *Porch Light*. The 110-second *Hold It for Me* remix with this cue passed Full HD technical QA and is ready for local review. The five-job recovery produced a validated *The Echo Key* manifest with Qwen 3.6 35B while the rest of the batch continued.

The recovery batch completed with five validated Full HD drafts, each over 105 seconds. A subsequent reference-led proof, *The Blue Signal*, required storyboard corrections before rendering. The 111.8-second directed preview passed technical validation with the isolated music from the footsteps reference. New outlines check for short readable prop names and shortlists of previous plots, and each scene retries direct blocking contradictions before art reaches Blender. The current full-length Instagram transfer and caption reached Meta's `FINISHED` status after the account grant was renewed.

Long-form generation runs a local first-viewer check on the outline, scene-level storyboard validation, then a local story and staging edit. A confirmed gap in the clue, motivation or payoff sends the draft back to the writer before Blender. The completed render gets a local Ollama vision check on the opening, clue and final image, plus before and after a key interaction when available. One suggested framing change can rerender the affected shot and run the check again. Notes are shown in Review. The alpine weather station and garden seed market expand the available location routes. Tests and production traces are recorded in the handoff.

The desktop Create action now targets 120 seconds. Automatic scripts open with “In this town,” show the exception, and introduce the other lead in the first three spoken beats. The 120-second voice check requires at least 108 seconds of scripted footage before rendering.

The generated long-form cut gets a separate local viewer pass before rendering. It sees the story in playback order and cites exact dialogue when it finds missing context. The editor uses those checks to revise before Blender.

The queue automatically retries the same slot with the previous error as feedback. An undersized read-through returns to writing. A render failure retries from the saved stages and can switch from AMF to CPU encoding.

## December 6, 2026: story-first writer, story sets, rule visuals and the new studio

Videos of 90 seconds or longer now use the story-first writer in `writer.py`. It pitches five or six premises, picks one with a local judge, outlines the beats, writes the whole narration in one pass, and runs up to two first-viewer critique and revision rounds plus checks done in code. It then fits the length and designs the cast, the visible rule and four to six invented sets. A deterministic director pass stages every line, so the writer no longer retries endlessly. Set `SHORTFORGE_WRITER=legacy`, or choose the legacy writing method in Setup, to use the earlier scene-by-scene writer.

Blender builds each story's own sets from `blender/kit.py`. The writer adds the pieces each place needs and removes pieces that don't belong, such as a hospital bed in a forest or a car in an attic. `blender/rules.py` draws the town rule: labels facing the camera, glowing footprint trails, or a see-through aura shell with a ground halo. A black aura is a dark void, used for the exception. Townspeople share the rule. The rule stays visible on every shot, and only the twist section may change a mark. Before this, the storyboard model hid the rule on most shots.

Characters act out their lines. Verbs in the narration map to `run`, `walk`, `climb`, `shout`, `recoil`, `point`, `shake`, `nod`, `celebrate`, `sit`, `kneel` and `ponder`. Blender's `act()` now animates `nod`, `shake`, `celebrate` and the new `point`, `shout` and `recoil`. Before, those shots rendered as a character standing idle. Handling actions are capped, so no one picks up and sets down the same object repeatedly.

The queue gives a draft one extra repair round per run, then marks it failed. Before, a story that failed validation was requeued with no limit.

In a same-day comparison, Qwen 3.6 35B and Gemma 4 26B both produced reference-shaped stories: rule, examples, exception, clue, investigation and twist. Gemma's *The Shadow Debt* had the cleaner setup: the mother is named early and the twist re-reads the rule. Qwen's story introduced the mother late and spoke a meta line. The new code checks now catch both. *The Shadow Debt* is rendering as batch `e3eb73b0ee19`, job `ad6746f2e4d4`, at Full HD Balanced.

The desktop studio was redesigned. Create shows the writer model, length, count and idea up front, with a live Now Running card, system chips and director chat. Queue groups batches with their videos and has filters, details, an activity log, resume, pause and remove. Videos has search, status filters, a player, and Story, Shots, Checks and Frames tabs. Setup has a system check, installed models with sizes, writer and art roles, model removal and download, the writing method, music and accounts. Tests: 67 passing.

### Story depth (December 6, 2026, later)

- The writer now plans causally: four or five places, each move caused by what was just found (`why_here`), a clue planted early and paid off late, a stated want and heart. `outline_problems` checks this and asks for one fix.
- `comprehension` replaces the opinion critic: a fresh read answers a first-viewer quiz from the narration alone, and every "not said" or difference from the plan becomes a rewrite instruction (up to three rounds; the best draft wins).
- `HIT_HARD` encodes why the birthday/number story lands (wound, ritual, keepsake, want, truth, spoken line, changed ritual). Pitches must carry these parts and the judge scores `gut_punch` ×3. `story_checks` requires a quoted line at the reveal and a returning keepsake, and rejects an ending moral.
- 69 unit tests pass.

### Desktop live status (December 6, 2026)

- The app now sees production workers started outside it (command line or another window) through `studio.running_worker()`, which probes `worker.lock` and reads `worker.json`. Such batches show as Running with a live stage and a working Pause, not Interrupted, and Create/Resume wait for them.
- Twists must reread the rule's own words (`TWIST_MECHANISM`, `pitch_problems`); endings may not state the heart as a moral. 72 tests pass.

### Story writer models (December 6, 2026, evening)

- Gemma 4 31B (Q3_K_S, 13 GB, fully on the GPU) now invents and writes stories; Qwen 3.6 judges, plans, quizzes,
  logic-checks and stages. A full story takes about 19 minutes (was 36 with the 20 GB build).
- New checks: casual teen voice (`voice_problems`), repeated phrases, phrases borrowed from the references,
  lecturing ("the rule says"), near-copy pitches (`repeats`), and a reasoning logic check against the rule.
- Punch: every pitch must name what the other person secretly gave up for the narrator and the proof seen at
  the reveal; soft "it just meant something nicer" truths are dropped or judged down; the writer pitches
  two rounds (about ten premises) before judging. 76 tests pass.

### Anime drama mode (December 6, 2026, night)

- New **Anime Drama** page in the desktop app, separate from Create: type an anime (for example Black Clover),
  pick count and length, add an optional spin. It writes an original underdog power story in that kind of world
  (content format `anime_drama`) with the same story-first checks, and renders it in the same block style.
- Anime-only render additions: `cast` (a glowing blast from the hands) and `power` (power-up with rising light),
  and townspeople glowing in different power colors. The standard flow cannot use them.
- 78 tests pass. Not yet verified on a real anime render.


### Render quality pass (December 6, 2026, late)

- New loop: `shortforge.py preview <job>` (one captioned still per shot in ~30 s) and `shortforge.py restage <job>`
  (re-stage saved words with current staging code). Used on The Zero Mark (7e37267abe86) until each still
  matched its line.
- Shots now act out their lines: townspeople from the opening get their own close-up with their own mark (curly
  apostrophes handled), the other person leads lines about them, inserts only on lines that name the prop and
  show it held still, sets gain the places the narration names, and night lines light the set as night.
- Framing: head-and-shoulders close-ups with the mark above, three-quarter poses, real prop inserts, no camera
  inside the set or a character.
- Look: cosy interiors (wallpaper, wainscoting, window, sconce, rug, warm wall tones), mood lighting with key,
  rim and window light, AgX Punchy, glare; exteriors with a matching backdrop (houses, trees, sea, city).
- Props with a known name use tested recipes; the aura is a rim glow, not an egg over the face.
- 79 tests pass.

### Scene list (December 6, 2026, late)

- Every story is now cut like a film: 15 to 20 story sets (one or two lines each) instead of four to six. The
  story keeps four to six main places; a new scene-list step turns them into specific spots (bus stop, bakery
  counter, kitchen window, basement stairs, garden path) anchored to the lines, in story order, ending included.
- The Zero Mark restaged with 18 sets; full render in progress. 80 tests pass.

### Scene mapping and room looks (December 6, 2026, late)

- Sets are cut on scene boundaries: every line is placed in a main place first, a new set starts exactly where
  the story moves, and sets of one place share its look. Fixes from the posted Zero Mark: the basement stairs
  line was in the kitchen, Dad stood at the school gate, "his mark" showed the narrator, a sit and a walk landed
  on the wrong lines, and every interior had the same wallpaper.
- Rooms look like what they are (home, tiled kitchen, plain school/shop, raw basement, plank attic). 81 tests pass.

### Film look and pacing (December 6, 2026, late)

- Golden-hour and blue-night lighting with street lamps, haze, wet ground and floating motes; depth of field on
  every shot; camera grammar that opens each place wide or low and cuts in on repeats.
- Faster and more energetic: narration at 1.12x with almost no gaps between lines, a second camera angle halfway
  through every longer line, punch-ins on close angles, and bigger 3-word pop-in captions. Stories are written at
  3.3 words per second so they still fill their length. Checked on Zero Mark preview stills (no restage); first
  full check is the next new story. 81 tests pass.

### Props, people and hand-offs (December 6, 2026, late)

- From the JJK run and The Zero Mark: the hero prop showed on lines about a ledger, a key, a chain or a trowel, and
  a ring was built like a compass; "I" lines were given to the other person; townspeople could wear the narrator's
  jacket; hand-offs pushed the two bodies together so arms bent through chests. All fixed in code and checked on
  stills (no restage of The Zero Mark). 82 tests pass.

### Story sets, monsters and local checks (December 6, 2026, night)

- Sets now come from each story: 19 new set pieces (scrap piles, weapon racks, forges, torii gates, lockers and
  more), stone hall rooms for armories and dojos, and new horizons (castle walls, scrapyard fences and crane, ruins,
  mountains). Houses only appear behind home streets. Openings vary between a low, high and close first shot.
- Monsters named in the story appear on screen (blob, giant or beast, in the story's colour) on the lines about
  them, and turn to rust or ice once beaten.
- Three local AI checks run on every new story before the full render: a set check, a shot check and a vision check
  of preview stills. Live run on the JJK words: set check 32 s, shot check 13 s, still check about 30 s for 25
  shots. JJK (job 6e118a470e57) was posted, so it was used only for test stills, not re-rendered. 87 tests pass.

### Overnight batch and writer setting (December 7, 2026)

- Batch 3b31227d7469: 6 of 20 videos finished; 14 failed in writing because the app's Writing method was set to
  the legacy scene-by-scene writer. Switched back to story-first. See the handoff's "Current state".
- Instagram uploads: the connection no longer expires, and long Reels are sent in chunks with automatic retries
  (The Zero Mark posted). 88 tests pass.

### Batch reliability, story-first verification, and TikTok connector (December 7, 2026, night)

- Story-first end-to-end verification passed on batch `3cf0af69499d`, job `179f30055235` (*The Red Trail*, 120 s,
  balanced): 18 sets, `check_sets`, `check_shots`, `check_stills`, 28-shot Blender render (25.9 min), Technical QA
  (`117.2 s`, `1080×1920`, 30 fps, `whisper: 27`), and `review_video` all passed on attempt 1.
- Fixed story-first, `checks.py`, legacy, and `studio.run_batch` reliability gaps (`fit_length` vs 108 s duration floor,
  `split_beats` 188-char/dedup limits, `check_stills` consecutive-signature validation, requeued attempt cap, and
  per-slot exception isolation).
- Pacing, visual variety, and threat-filter pass: `SPEECH_SPEED = 1.18`, `3.65` words/s target (`0.94` `fit_length`
  floor at `>= 120` s), `split_beats` up to `38` beats (`<= 22` words on merges), `second_angle` cuts down to
  `48` frames (`1.6` s), full `act_out` gesture coverage, consecutive set piece rotation + filler variation in
  `sanitize_sets`, `FIGURATIVE_CREATURE` filtering in `show_threat`, tighter interior framing + extended ceiling/side
  walls in `blender/kit.py`/`journey.py`, `writer.repair_shot` (`follow`/staging invariants), and recoverable
  `studio.run_batch` retries (attempt 2 keeps primary writer; `ValueError`/`RuntimeError`/`OSError` requeue cleanly).
  Verified end-to-end on live batch `f1215ec4b4cb` (`efe87e1ad0f6`, *The Honest Lie*, `120 s`, `balanced`): passed on
  attempt 1 (`36` shots across `20` sets, `115.2 s`, `whisper: 35`, `0` QA errors/warnings, `contact.jpg` verified).
- Cinematography, fluid acting, voice, expansive sets, and 20-video overnight resilience: enforced `limit_handling` +
  `trust_the_line` on `pick_up`/`set_down` inside `enforce_coverage`, switched `narrator` to a blended young male
  Kokoro voice (`am_fenrir`/`am_michael`/`am_liam`) at `1.20x` (`3.72` w/s target), added second-row expansive
  backdrops (`backdrop`), 3-point bounce fill + daytime depth haze (`story_lighting`), anticipation/overshoot poses +
  4-way 3/4 walk trajectories + orbital camera arcs (`blender/journey.py`), strengthened `JUDGE_RULES` /
  `logic_check`, forced per-episode fresh starting locations, sets, world settings, and keepsakes via `recent_usage` /
  `WORLD_SETTINGS`, and raised `studio.REQUEUE_ROUNDS` to `2` (covering transient render failures too). `99` unit tests pass.
- Added TikTok Desktop OAuth (PKCE) + Content Posting API v2 `FILE_UPLOAD` connector in `publishing.py`, `desktop.py`,
  and `shortforge.py` (connected to Plot Misprint sandbox app; 13 approved videos uploaded to TikTok as private).
- **Open creativity & unlimited procedural 3D props (December 8, 2026):** relaxed closed prop/world/plot lists across
  `story.py` (`PieceKind` open `snake_case` slugs + 5 new `StorySet` backdrops + `design.sets` preserved in `stage_story`),
  `checks.py`, `studio.py` (`STORY_SPARKS` replaces canned arcs on `>= 90 s` story-first batches), `writer.py` (cross-genre
  pitching/judging/rules across heartbreak, horror, sci-fi mystery, and comedy irony; competing 2-route `outline` weighed
  by `judge_outlines`; `sanitize_piece_kind` & contextual `ROOM_FILLERS`), `blender/kit.py` (29 new builders, deterministic
  `custom_piece()` procedural 3D generator, 5 new backdrops; fixed `label()` call args), and
  `blender/journey.py`/`blender/rules.py` (`12` silhouettes × `14` jacket colors = `168` character looks; `RuleColor`/`GLOW`
  expanded to 11 colors + `sync_rule_colors` locking spoken glow/trail colors and opening `featured` aura colors to
  the script, eliminating yellow-as-red mismatches; per-ground Z layering, backdrop-confined `motes()`, hat-safe
  `look.character`, `word_target` `3.82` w/s + `split_beats` limit `39`, JSON fence cleanup in `_chat`, and strict rule-type
  cooldowns via `rule_style`/`cooldown_styles` blocking back-to-back repeats and capping glow/aura rules to max 1 per 5
  videos). `101` unit tests pass; headless Blender verified.
- **Overnight `f746ae354f34` overhaul — grounded Zero-Mark stories, 30+ sets, cinematics, cast visibility & QC (December 8, 2026):**
  - Raised `story.MAX_SETS` to `40` (`MIN_SETS = 30` in `writer.py`, chunked `break_into_sets` JSON generation), banned
    outdoor floors in interiors, protected bespoke `PieceKind` objects in `dress_sets`/`sanitize_sets`, enforced
    `>= 4` places and `<= 3` consecutive beats in `outline_problems`, spread opening town examples in `map_places`,
    overhauled prompts/filters (`FANCY`, `STORY_RULES`, `SHAPE`, `WORLD_SETTINGS`, `clean_script` plain synonyms) to
    eliminate sci-fi puzzle slop, normalized `lead`/`other` (`clean_character_name`), fixed pronoun/`we`/quoted-label
    casting (`match_lines`, `checks.apply_shot_fixes`), capped single-camera dominance (`enforce_coverage`,
    `coverage_preflight`), kept `head_mark` labels uncropped in close-ups (`blender/rules.py`/`journey.py`), added
    4-formation `stage_mark`, active listener acting, multi-mode `camera_view` choreography and `28`-frame `second_angle`
    cuts (`blender/journey.py`), locked `num_ctx=16384` + `qwen3.6:35b-a3b` GPU affinity to eliminate Ollama model reloads
    and `<think>` timeouts, and added frame-by-frame viral reference parity upgrades (animated tears/sweat drops,
    engraved clue prop labels, desaturated `'memory'` flashback grading, outdoor background `townsfolk`, ankle-POV
    moving trail shots, `AUTO_CLAMPED` Bezier curve smoothing, `<= 2`-word crisp captions, and anti-gadget twist rules).
    Verified across `102` unit tests and live `37`-set / `40`-shot *The Whisper Tax* build (`check_stills` `0` flagged).
- **Cloud + Local Hybrid Pipeline, 3D Architectural Overhaul, & RX 9070 XT GPU Optimization (December 8, 2026, night):**
  - Added `cloud_story.py` (ChatGPT `"ShortForge Content Generator"` prompt protocol, strict Pydantic `CloudStory`/`CloudPackage` JSON parser, fast deterministic `compile_cloud_story` staging into `30+` unique sets without invoking local LLMs by default), `cloud_browser.py` (pure-stdlib Chrome DevTools CDP controller targeting Chrome `Work` / `Profile 3` via `Local State` lookup with manual human-check/login pause handling), **Cloud + Local** UI tab in `desktop.py`, and `shortforge.py cloud` CLI command.
  - Visual & staging overhaul from auditing `c195c58363fb`, `31dd8a7210f8`, and `c32510bbf371`: fixed the `2m` `Sweat drop` sphere scale overwrite in `blender/journey.py`; added architectural `bus` cabin + `bus_seat_row`/`bus_driver_cab`, `cafeteria_table`/`serving_counter`, `pastry_case`, `lighthouse` stairwell + `spiral_stairs`, and `crosswalk_stripe`/`traffic_light` builders in `blender/kit.py` & `writer.py`; removed glowing `1.92m` lollipop columns and interior `pillar` fillers; added `0.72m` bounding-box lens clearance in `clear_view()`; widened two-shot cast spacing & OTS `shoulder` offsets; fixed 3-letter venue matching (`bus`, `gym`, `lab`), ASS caption overlap (`sound.py`), quote-split orphans (`split_beats()`), `fit_length()` `_prune_to_budget()`, `'s` lead naming, and numeric label sync.
  - Optimized RX 9070 XT rendering (`blender/look.py`, `media.py`, `shortforge.py`): `shadow_pool_size = '1024'` (`0` shadow pool errors), `--gpu-backend vulkan`, quarter-res EEVEE raytracing (`'4'`, `4` steps), daytime 4D volume haze bypass, `2`-worker parallel Blender+FFmpeg shot execution (`render_workers()`), and hardware `h264_amf` CLI default. `104/104` tests + headless Qt UI + Blender Vulkan/AMF & visual preview sheets verified.

## Renderer change: native Blender + Studio experiment (December 9, 2026)

Owner rejected the Godot visual preview. Godot engine sources, setup controls and validation runner were removed from main; historical commits remain recoverable. Do not reinstall or debug Godot. Shared strict manifest v2, measured timing, motion planner, asset registry, acoustic mouth cues and verification remain. Existing legacy Blender and posted jobs are untouched. New strict Episode v3 now uses `render_backend.py` and `blender/strict.py`, built on the original detailed journey rig and explicit native kit IDs. Studio preview uses native R15 avatars via the opt-in localhost bridge, separately from the production queue; native animation asset playtest is a separate probe. Studio capture, native reach, face speech and keyhole rendering are not yet validated/supported. No runtime verification has been completed remotely. Read [LOCAL_RENDER_AGENT.md](LOCAL_RENDER_AGENT.md) for a low-token validation pass, and [ROBLOX_STUDIO_PREVIEW.md](ROBLOX_STUDIO_PREVIEW.md) for the comparison.


## Follow-up to the December 9 local validation

Base `c6ab6cca3d74b763afb483bee02118a1d1fcbe50` incorporates the four local fixes and the reported 140 passing tests. The new changes address the observed clipped face: actual head/eye, acting-hand, prop and label projections are checked over the full frame grid. An explicitly opted-in `framing=fit` computes one constant FOV bounded by `max_fit_fov`; it never changes camera position or invents camera motion. `required_ids` adds exact subject IDs. Geometry failures cannot be overridden by a vision pass. Camera fit and diagnostics are recorded in the sync report. New strict set lighting fields and subtle surface finishes preserve original detailed assets; the porch fixture adds exact native sconce, mat and flower-planter geometry. The Studio preview adds reversible suppression of default template objects, an exact-frame inspection mode and callback timing counters. Editor capture resolution and actual delivered video FPS are still not established. The original local fixes are preserved. The new changes have not run on Windows yet; do not claim a fresh pass.


## Anime Universe Studio, contract anime-1 (December 13, 2026)

- Anime is a separate line. Its profiles, writer packets, validators and render context are gated on `job.anime`.
- Classic prompts, schema and shot plans are SHA-256 locked by `tests/test_main_path_locked.py`. Classic Blender scene digests were compared before and after every render change.
- **Profiles.** 100 hand-written profiles, 0 templated. `tools/anime_profiles.py` provides `check`, `index`, `templated` and `writer`.
- **Writer and validation.** The writer is `anime_cloud.py`, with `ANIME_SETUP_PROMPT`, `ANIME_UPDATE_PROMPT` and `build_anime_batch_prompt`. `validate_anime_package` checks:
  - the rule sentence and "My name is";
  - clue at or before 40% and reveal at or after 60%;
  - at least 4 universe terms, and canon nouns within budget;
  - threat beats seen before the reveal;
  - the power colour and authored geometry;
  - 444–472 words for 120 s.
- **Rendering.**
  - 8 anime outfits and 4 power styles.
  - A per-universe hero model with 3 new hair shapes and 16 accessories.
  - Power colours follow each universe's palette.
  - Per-universe architecture (8 world styles) for rooms and streets, with world uniforms and civilian clothes for everyone on screen.
  - R15 anime avatars with clumped ribbon hair. Per-beat storyboard direction from the writer: camera moves, VFX, transitions, impact frames and synthesized SFX, all anime only. Per-story hero and other looks stay inside the world's uniform colours.
- **Verification.** 206 unit tests pass. Two offline 120 s anime films were rendered and passed `verify-cut`. The benchmark is in `anime/AUDIT.md`.
- **Limits.** The renderer is stylised 3D, not 2D anime linework. Profiles are drafts until verified. The first live ChatGPT batch still needs the owner.

## 2026-12-14 Anime Universe Studio · 5294064

Cloud Auto defaults to five 120-second stories. Restart Studio, copy the full writer update once, then use a new request each time. Manual controls are collapsed. Import resolves the returned universe ID. Live browser transfer and publishing were not tested.

e8949dd added antagonist staging. 60010d5 applies anime_direction.perform during cloud compilation, resolving actions, actor, camera and featured power users from line cues. Use anime_cloud.py and tests/test_anime_performance.py for the writer contract and regressions. Recompile source JSON to refresh older plans. Existing videos stay unchanged.

218 tests passed including Classic compatibility checks. Laundry Boy local Blender preview passed verify-cut at 124.9 seconds, 432×768, 30 fps. The 39 shots use 14 action labels and 8 camera labels. Sampled frames show the noble and vortex, separate orange and blue casts in shots 20–21 and Kit offering in 25. Shot 20 previously showed the lead's green magic. Sparks still read weakly as flame and steam. A cast cue cannot simulate water turning to steam. Repeated two-shots remain. Prioritize persistent supporting actors, cloth contact and state changes across cuts in blender/journey.py and blender/rules.py. Verify each outcome in motion before release. Technical QA does not certify story fidelity.

## 2026-12-14 Anime engine revision · d56edbc..518e8d7

Five local commits after be9cad5 change only anime renders. Classic scene digests are identical, and 248 tests pass.
- **World events on cue** (d56edbc): an anime-only finish at about twice the render time. It adds double samples, ray-traced reflections, AO, soft shadows, bloom and a vignette.
- **Render revision** (3d43f06, 5e3f1e3):
  - Clean in-shot cuts.
  - A readable ball with a glow and afterimages, and camera checks for it.
  - Foreground crowd left out of the lens.
  - Court furniture moved to the side wall.
  - An arena hall of its own.
  - Focus on the speaker.
- **Owner feedback and a genre reference video** (518e8d7):
  - Rebuilt hair: chunky spikes, a smooth crown, full twin tails, curls, a sports headband.
  - Head-tag declutter, so no more "TEAM TEAM" stacks.
  - One-word ALL-CAPS yellow captions.
  - Chest-up dialogue close-ups and a two-tone rim light.
  - Arena fans as mini avatars.
  - Proofs now carry the mixed soundtrack.
- **Proof:** *Nine Steps Behind the Line*, a new story, rendered in full. 35/35 shots, 1080×1920, 126.4 s, about 70 min.
- **Schema:** the anime-1 contract is unchanged, so no GPT prompt update is needed.
- **Open:**
  - Block heads for the cast.
  - Dark coloured-light sets.
  - Magic-circle, lightning and white-flash effects.
  - Shot 28's dig is framed from behind.
  - Shot 17's opening frame sits off-centre.

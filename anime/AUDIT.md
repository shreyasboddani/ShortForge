# Anime Universe Studio baseline · 94ca20b

## Phase 0 · 2026-12-13

189 tests passed including two new baseline tests. See tests/test_main_path_locked.py for eleven SHA-256 locks. Legacy selection is explicit because manifest_prompt.py:7 also supports a strict backend. The deterministic Yellow Bus Pass import locks the full episode and shot list with local art disabled. No GPU render in this phase.

### Findings by source line at baseline

- story.py:19,24,162,349 includes anime_drama and checks cast/power actors. Episode forbids unknown fields at 344. CharacterLook at 317 limits outfits to six. Owner authorized narrow anime-only persistence and render handoff changes.
- desktop.py:396–426 actually stacks Create, Queue, Videos, Publish, Setup, Anime (5), then Cloud (6). The sidebar order differs. Keep logical destinations 0–4 and Cloud 6. Move Anime last in the UI phase and test the actual stack then. The initial test records the real order.
- desktop.py:769–844,1254 gives Anime a text name, up to five, minimum 90 seconds, spin and plans only. Local enqueue inherits Create settings. Main prompt at 964 and imports at 1091,1196 have no anime contract.
- writer.py:105–159 reads three reference slots but only anime-1 exists here. Anime round 529, premise check 572, judge 723/738, plan 827/916, voice 948, aura production 1443/1472 and gestures 2975/2991 use one underdog format. tests/test_writer.py:393,443 exercise it.
- checks.py:158,184,231,245 carries anime through shot fixes. studio.py:531 skips ordinary direction. Retry at studio.py:553 reconstructs a plain CloudStory, losing extra data. media.py:364,671 constructs render jobs.
- blender/rules.py:238,369–374 supplies orb, burst, sparks, ground ring and varied crowd colours. The current character rig has no anime linework.
- cloud_browser.py:37,258,295,398–410 already accepts --chat and --mode. Lines 322 and 385 still generate and validate main prompts. Separate request and response routing is necessary. No login changes.
- cloud_story.py:101–136 ignores extra fields. A contract guard belongs before validation at 636, shared by desktop and shortforge.py:295. Strict dispatch is independent.
- cloud_story.py:139,259–267,430–496 provides the Classic director and writer text, selected prompts and a short anime override. CLOUD_ALLOWED at 1053 also includes kind, cast and prop_state. It excludes cast/power actions. Fixtures lock the actual vocabulary and every CloudStory/CloudPackage field and default.
- cloud_story.py:630–669 enforces structure, nonempty stories and batch geometry checks (678). Geometry validation starts at 31. Compile at 1171 checks 80 words minimum after cleaning at 1178, aligns beats (902), maps places and outfits (1015–1048,1200), stages geometry and directs performances (1311–1368). cloud_direction.py supplies cues and camera variation.
- Import order differs from the proposed description. cloud_story.py:1393–1456 stages resumable sources under a worker lock, optionally enables auto-YouTube, then compiles. Visual preflight runs at 1468 before ready. Coverage at 1467 is conditional on restored art. studio.py:502–653 handles later production and retries. A ready manifest alone proves neither rendering nor publication.

### Craft rules and risks

- Prompt guidance includes the exact opening, name line, teen voice, bans, 6–13 words, 18 maximum, causal 4–8 places, wound, proof, re-read and final image. Classic parse does not enforce that narrative arc or the 445–475 target. writer.py:940 targets round(seconds × 3.82). cloud_story.py:1119 even has an older advisory range.
- Shot validation limits speech to 29 words (story.py:157). Two lead roles, marks and blocking must fit the rig. Visual checks (1491) differ from coverage checks (1552) for opening incident, first-person ratio, set changes, shot count and camera variation. Preserve downstream audio duration and technical gates.
- Local anime-1 source probes at 131.33 seconds. The transcript segments contain 416 whitespace tokens, not a verified spoken word count. The supplied 127-second beat map is editorial guidance. Do not duplicate the book reveal, hero, designs or score.
- Owner chose Classic pacing and the label Anime Universe Studio. Allow contextually useful institution references under the profile budget (default two). No count establishes rights clearance. Keep names, signature combinations, dialogue and plot original. Human title, thumbnail, music and visual review remain necessary.
- Real media, queue data, research working files and personal notes stay outside the repository. No posts or live writer session during validation.

## Phase 6 · offline end-to-end benchmark · 2026-12-13

Both packages came from local files: `anime/gold.json` and a hand-written Demon Slayer test package kept outside Git. They ran through `compile_cloud_story(mode='anime_drama', seconds=120, use_local_art=False)`, then `shortforge.py render`, then `verify-cut`. There was no live writer session and no upload. Render: Blender 5.2 Vulkan on an RX 9070 XT, balanced preset, AMF encode.

| Film | Universe · world | Commit | Shots | Render | QA | Frames checked | Look verdict |
|---|---|---|---|---|---|---|---|
| The Laundry Boy (job 21eb1b5738f9) | Black Clover · none yet | fcd933b | 39 | ~27 min | passed | 15-frame sheet | **Rejected by the owner.** Classic rooms, pink shop rows and a varsity jacket did not read as the anime. |
| The Laundry Boy (job 230066806239) | Black Clover · medieval_fantasy | 0ee4bd3 | 39 | 26.2 min (40 s/shot) | passed: 125.8 s, 1080×1920, 30 fps, H.264/AAC, peak −1.4 dBFS, mean −18.0 dBFS, no black or freeze | 21-frame sheet, every 6 s | Timber town under a castle, stone hall with crest banners and candle wheel, Kit in a navy knight robe. The tower floor was bare, so flagstones were added afterwards. |
| The Laundry Boy (job ee268ad79b36) | Black Clover · medieval_fantasy | 187e3ba | 39 | 27.7 min (43 s/shot, motion blur +6%) | passed: 125.8 s, 1080×1920, 30 fps, H.264/AAC, peak −1.4 dBFS, mean −18.2 dBFS, no black or freeze | 20-frame sheet, raw shot frames, impact and whip frames, per-shot SFX residual | Clumped anime hair and big eyes on R15 blocks. The hook opens on a white flash, crash zoom and speed lines. Impact frames invert for 2 frames, whips blur into the cut, and SFX sit under the voice (shot 1 boom peaks −0.1 dBFS before the master). |
| Little Fish (job ab986b9a8cd8) | Demon Slayer · feudal_japan | 0ee4bd3 | 36 | paused by the owner at shot 6 | not run | look-dev stills only | Machiya street, shoji and tatami rooms, haori. The full cut is pending the owner's resume. |

Remaining limits:
- Bodies are still short-legged blocks. Longer legs would break sitting poses.
- Kit pieces chosen from place names, such as the fence and fountain, still use Classic colours.
- Wide interior shots leave the actors small.
- The hair shell's crown shows a faint whorl where the locks meet.
- A 2D renderer is planned in the owner's vault.


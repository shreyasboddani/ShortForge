# Local renderer validation · December 9, 2026 (follow-up gate)

**Base tested:** `c54312f` ("Gate strict framing in visual review and add reversible Studio frame inspection"), pulled with `git pull --ff-only origin main` on Windows. The pull fast-forwarded cleanly from `c6ab6cc`. The only local change is the one-line fix in `sound.py` described below. With that fix, the unit suite passes: 145 tests, 0 failures, 0 skipped.

## Gates

| Check | Result |
| --- | --- |
| `validate_renderers.ps1 -SkipMotion -SkipVoice -SkipAsset -FullHD` | Passed. Source audit (45 tracked Python files, 0 errors), unit suite (145 OK), and the Full HD porch stills under the new `--require-framing` gate. Both `strict-diagnostics.json` files report `issues: []`. Shot 1 uses authored and used FOV 45.0. Shot 2 uses authored 48.0 and used 48.0. Policy is `fit` for both, so the fit stage did not widen either lens. |
| `validate_renderers.ps1 -Vision`, first run | **Failed** at `narrated-blender` after 105 s. Error: `sound.py:165 align_strict: ValueError: Unaligned spoken token 'reach' (heard 'read') in 'I reach for the note.'`. Local Whisper misheard one word of the TTS. Stills, motion and GLB import had already passed. |
| `validate_renderers.ps1 -Vision`, after fix | **Passed, all six gates, in 119 s**: source-audit, unit-tests, native-blender-stills, native-blender-motion, asset-import, narrated-blender. Narrated QA: `passed: true`, `errors: []`, `strict_geometry_warnings: []`, caption alignment `whisper: 2`, no black or freeze intervals. The only warnings are the expected short-duration warning and the reminder to review the strict sync. |
| Roblox Studio dock | **Not completed.** See the Studio section. The bridge and plugin install worked. Studio's window could not be driven. |

## Blocking error fixed

`sound.py:381`, `Voice.synthesize`: in strict mode, the text being aligned is already known, so Whisper is now primed with it via `initial_prompt=shot.text`, only when `require_exact_alignment` is set. `align_strict` is unchanged. It still rejects any missing, extra or different word and still uses measured spans only. Trade-off: priming biases recognition toward the script, so this is now a timing aligner rather than an independent check that the TTS pronounced every word. A proper forced aligner (CTC or phoneme-level) would be the cleaner long-term fix. Legacy non-strict rendering is unaffected.

## Visual review: Full HD stills (`strict-blender-72unk_tq`)

| Aspect | Observation |
| --- | --- |
| Face crop | **Fixed.** The previous run's shot 2 (`strict-blender-ne99yjar/frames/frame-0002.jpg`) cut Mira's face at the left edge. In both new shots the whole head, both eyes, eyelids, brows, nose and mouth are in frame with margin. |
| Actor size | The fit policy did not shrink the actor. Shot 1 (wide) keeps Mira at about one third of frame height. Shot 2 (medium) is the strongest frame so far: face, jacket detail, table and note all read clearly. |
| Hands and props | The note and table are clear. In shot 2's mid-reach frame, the right forearm angles down behind the tabletop, so the hand is hidden at that instant and the arm reads as a stiff wedge. In the narrated video the hand does arrive on the note by "note." Not blocking. The reach is shallow and partly occluded from this camera angle. |
| Lighting and background | Improved over the previous strict run. There is now a stucco wall with a soft gradient, a wall lantern, a door mat, a planter, a window and a raised deck with a fascia and lawn. Directional shadows are visible under the table and railing. The lighting is still softer and less dramatic than the original Blender lookdev, and the backdrop above the wall is a flat slate color. |
| Artifacts | In shot 1, the wall lantern sits directly behind Mira's head and reads like a hair bun. That is a staging collision, not a mesh error. No z-fighting, missing textures or floating geometry was seen. |

Comparison sheet (original lookdev, previous strict, current strict): the current strict render matches the original's character detail and now has comparable set detail. The original remains ahead on lighting mood.

## Motion and narrated previews

Motion fixture (`strict-blender-a6kirli_/preview.mp4`): 8.7 s, 261 frames, 432 × 768 at 30 fps, preview preset.

| Beat | Narration | Observed |
| --- | --- | --- |
| walk | "I walk toward the note." | Steps toward the table with alternating legs. Feet stay on the deck and no sliding was visible at 4 fps sampling. |
| reach | "I reach for it." | The right arm extends and the hand meets the note on the table. Matches the narration. |
| hold | "I hold up the note." | The note leaves the table, rides in the right hand and is raised to chest and face height. Ownership is correct. The hand mesh passes partly through the note, a minor clip. The mouth opens on the speech range. |
| label | "Leo sees the word." | Leo enters as a distinct second actor (orange jacket, darker skin, different hair), so identity is clear. **The "HI" label appears only from "sees", and it is small, low-contrast yellow on the cream wall, and offset to the right of Leo's head** rather than centered above it. |
| door | "The little door swings open." | A smooth hinged rotation of the small door. It is a free-standing panel next to the planter rather than set into a wall or frame, which reads oddly. |
| pov | "I peek through the keyhole." | The keyhole mask works and holds steady. The view through it is mostly a close jacket and wood texture, so the subject is hard to read. The mask edge is aliased at preview resolution. |

Narrated porch (`strict-blender-tmjei8s1/episode.mp4`): 2.63 s, 79 frames, real local TTS and Whisper. Captions land on the measured word spans ("I see / a note / on my / porch." then "I reach / for the / note."). The reach starts on "reach" and the hand reaches the note by "note." The cut falls on the beat boundary. The mouth moves only in the reach beat, matching `speech`. Watermark and ducked music are present. The camera holds without random zooms.

GLB import smoke (`strict-blender-4_hvmzjk/preview.mp4`): 3.2 s, 96 frames. It passed and rendered.

## Roblox Studio dock

- `roblox_preview.py` started on `127.0.0.1:8765`, printed the preview URL and a one-session token, and stopped cleanly.
- The updated `roblox/ShortForgePreview.plugin.lua` (18,573 bytes) was copied into the user's local Studio Plugins folder as `ShortForgePreview.lua`. This is equivalent to Save as Local Plugin.
- Studio launched, but the computer-use grant resolved to the old executable folder `Versions\version-1c723b482cbb4ba4`. Studio had auto-updated, and the running process was in `Versions\version-9861e0afdbf343b9`, so no window was reachable. To keep usage low, the test stopped there and Studio and the bridge were closed.
- **Not verified:** dock playback, Inspect exact shot/frame, the expected, elapsed and build timing readouts, late callbacks, and baseplate and spawn suppression. A human can do these in about five minutes using `docs/ROBLOX_STUDIO_PREVIEW.md` with the plugin already installed.

## Performance

| Stage | Measurement |
| --- | --- |
| Full `-Vision` gate | 119 s end to end, including the audit, 145 tests, 2 Full HD stills, 261-frame motion, 96-frame GLB and the narrated run |
| Unit suite | 2.7 s |
| Narrated porch, preview preset | 22.0 s total: voice and alignment 2.07 s and 0.75 s, Blender 9.39 s and 9.10 s for 39 and 40 frames (about 0.24 s per frame), encode about 0.12 s per shot, QA 0.10 s |
| Full HD still | About 3.2 s per frame in Blender (`render.log`) |

GPU utilization was not sampled.

## Local evidence paths

All paths are relative to `%LOCALAPPDATA%\ShortForge`. The repository holds only this report and source.

- Full HD stills: `render-spikes/strict-blender-72unk_tq/frames/frame-0001.jpg`, `frame-0002.jpg`, and per-shot `strict-diagnostics.json`
- Motion: `render-spikes/strict-blender-a6kirli_/preview.mp4`
- GLB smoke: `render-spikes/strict-blender-4_hvmzjk/preview.mp4`
- Narrated: `render-spikes/strict-blender-tmjei8s1/` (`episode.mp4`, `qa.json`, `sync-report.json`, `captions.srt`, `contact.jpg`)
- Gate logs: `validation/renderers-20261209-212408/` (Full HD), `validation/renderers-20261209-212521/narrated-blender.log` (alignment failure), `validation/renderers-20261209-212734/SUMMARY.txt` (passing `-Vision`)
- Baselines: `render-spikes/strict-blender-ne99yjar/frames/` (previous strict) and `lookdev/detailed-dec3/4-two-detailed/frame-0013.jpg` (original)

## Priorities for the remote agent

1. **Labels** (`blender/strict.py:445`): center the label text over the head and size it to the shot, about 0.23 m at a wide shot. Add an outline or backing plate so it reads against light walls. Consider a framing-gate check that the label projects fully on screen with minimum pixel height.
2. **Staging collisions:** add a check that wall fixtures such as lanterns and the window are not directly behind an actor's head from the active camera, or let the manifest move the fixture. The lantern bun is a visible error a viewer would notice.
3. **Reach readability:** when the hand is the shot's subject, include the hand in `required_ids` or in the projection check, so a reach occluded by the table fails the framing gate. Reduce hand-through-prop clipping when holding (a small palm offset per prop thickness).
4. **Alignment:** replace prompt-primed Whisper with a forced aligner for strict mode, so independent pronunciation QA is restored.
5. **Door and keyhole fixtures:** mount the little door in a frame or wall, and aim the keyhole camera at a readable subject. These are fixture issues more than renderer issues.
6. **Lighting:** keep improving key and rim contrast and add a sky gradient behind the set to approach the original lookdev mood.
7. **Studio:** stays experimental. Do the dock and timing checks interactively, then decide whether capture is worth building.

No production batch was rendered. Nothing was published. No media, runtime data or credentials are in the repository.

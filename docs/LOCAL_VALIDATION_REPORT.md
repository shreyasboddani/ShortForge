# Local renderer validation · December 9, 2026

**Base tested:** `66a5cbdabd8cec67c86a8098cedd2bbb463ca605` on Windows. A clean archived snapshot ran 140 tests with 137 passed, 3 failed and 0 skipped. The local tree with the four fixes below passed all 140 tests. The base was pulled with `git pull --ff-only origin main`. The previous local changes were backed up before pulling. The edit to the retired validation script remains in the local stash and patch because upstream removed that file.

## Gates

| Check | Result |
| --- | --- |
| Python source audit | 43 tracked Python files parsed. Zero errors. |
| Unit suite | 140 passed, 0 failed, 0 skipped after fixes. |
| Requested Full HD validation | `scripts/validate_renderers.ps1 -SkipMotion -SkipVoice -SkipAsset -FullHD` passed. Both porch JPGs are 1080 × 1920. |
| Same-scene Blender comparison | Four Full HD representative stills from the shared R15 porch fixture. All six strict shot diagnostic files reported empty issue lists. Those lists did not detect the visible face crop. |
| Strict cloud import | `shortforge.py cloud --file tests/fixtures/manifest-v2-roblox-look.json --count 1` staged one Ready job, *R15 Porch Comparison*, in an isolated data home. |
| Original Blender output | `shortforge.py show 1d23eb8e076f` reported technical QA passed, 111.8 seconds, 1080 × 1920 at 30 fps for *The Blue Signal*. |
| Studio MCP and bridge | Official local Studio MCP enumerated the disposable unsaved place. The bridge returned HTTP 403 without its session token and HTTP 200 with it, serving four beats at a declared 30 fps. |
| Native avatar and approved template | Native R15 creation worked. The existing scene and frame functions cloned a purpose-built local planter from `ServerStorage.ShortForgeApprovedAssets`. No marketplace asset was needed or licensed by this test. |
| Native AnimationTrack | `NativeAnimationProbe.server.lua` played Roblox's documented default R15 walk, asset ID `507777826`, in a local playtest. Length 0.666672 s. Two samples 0.19 s apart measured about 38.4° of left hip rotation. The clip looped and the playtest was stopped. [Roblox default walk reference](https://create.roblox.com/docs/animation/graph-editor) |
| Capture | MCP returned viewport JPEGs at 1213 × 1080. Passing the fixture camera position and look target captured the subject. Omitting them returned sky and floor in the editor samples. The installed `screen_capture` schema exposed camera coordinates and a capture ID. No video, portrait resolution, or frame-rate controls were exposed by this version. [Official Studio MCP documentation](https://create.roblox.com/docs/studio/mcp) |

Blender 5.2 from `%ProgramFiles%\Blender Foundation\Blender 5.2\blender.exe`, ShortForge Python 3.13.5 from `%LOCALAPPDATA%\ShortForge\runtime\Scripts\python.exe`, and Roblox Studio file version `0.750.0.7502041` were used. Studio and its bundled MCP were in `%LOCALAPPDATA%\Roblox\Versions\version-1c723b482cbb4ba4\`. No new dependencies were needed. The second Full HD gate's summary file spanned about 14 seconds including the audit and unit suite. The two Blender still outputs occupied about 1.34 MiB and the four shared-fixture outputs about 2.61 MiB including diagnostics. GPU utilization and sustained render throughput were not measured.

## Visual comparison

| Renderer | Observed result |
| --- | --- |
| Original Blender | The existing detailed metro and two-shot samples show richer directional lighting, textured clothing and surfaces, stronger silhouettes, and more deliberate framing. The hands and prop read clearly in the two-shot. Different sets and lighting make this a visual benchmark, not a controlled geometry comparison. |
| Strict Blender | The porch and shared-fixture stills show the detailed Blender face, eyelids, hair, jacket fasteners, segmented limbs and shoes. Board seams, railing and door geometry read clearly. The plain backdrop and even light look flatter than the original samples. The second porch shot clips the actor's face at left without a diagnostic. Sampled poses are sufficient to judge silhouette and composition. Smooth motion, planted feet, lip synchronization and narration-to-action accuracy were not judged from stills. |
| Roblox Studio | Native R15 has a familiar silhouette and visibly bends the elbow and knee. The same porch has flatter material and a simpler face and outfit, with a visible spawn decal and floor grid. The authored reach sample shows an offset between the raised hand and note. The native walk test proved actual joint motion, not grounded travel through the scene. The fixture uses the default avatar description. Custom clothing, face and hair loading remain unverified. |

Studio's official MCP ran the shipped Luau scene and pose functions in a disposable place. The test passed the validated bundle directly to those functions. The bridge was verified independently. Installing the dock plugin, granting its localhost permission and playing the whole sequence through the dock were not verified. The current viewport screenshots show an interactive preview is viable. They do not establish clean 1080 × 1920 video at constant 30 fps. Editor overlays and default template objects would need to be removed, and real-time playback needs a dropped-frame and clock-drift check.

## Blocking errors and fixes

1. `tests/test_cloud.py:364` reported 17 undefined variables inside `blender/strict.py`, including `strict.py:34 (color): c`, `strict.py:201 (camera_mask): x1`, and `strict.py:272 (main): code`. Blender's actual runs parsed and rendered. The audit now uses Python's `symtable` for lexical scopes and checks unresolved global references in nested scopes, including comprehensions. The audit still catches the original missing-global failure class.
2. `motion_plan.py:98`, `gait()` produced foot height `0.10000000000000002` instead of `0.1` on the landing frame. Preserved the local change that assigns the exact landing target. This also avoids a tiny discontinuity at stance onset.
3. `writer.py:27`, `FALLBACK_EXAMPLES` failed `test_voice_is_casual_and_spoken` when private reference transcripts were absent. Preserved the local copy edit that splits long sentences in the built-in recap. The quality threshold is unchanged.
4. `roblox/ShortForgePreview.plugin.lua:121`, `makeActor()` recognized zero joints on this Studio build because the avatar uses `AnimationConstraint`. In Edit mode, setting `Transform` left the visible part stationary. Updating the parent attachment's `CFrame` changed the visible pose. The editor preview now supports that path alongside `Motor6D.C0`. The repeated probe recognized all 14 configured joints.

## Local evidence paths

Paths below are relative to `%LOCALAPPDATA%\ShortForge`. The repository contains the validation report and source only.

- Original frame examples under `lookdev/detailed-dec3/1-left-detailed/frame-0013.jpg` and `lookdev/detailed-dec3/4-two-detailed/frame-0013.jpg`. Original full cut at `jobs/1d23eb8e076f/episode.mp4`.
- Strict porch at `render-spikes/strict-blender-ne99yjar/frames/frame-0001.jpg` and `frame-0002.jpg`. Shared fixture at `render-spikes/strict-blender-7uvie3t9/frames/`.
- Studio captures at `validation/roblox-native/studio-shot1-start.jpg`, `studio-shot1-middle.jpg`, `studio-shot2-middle.jpg`, and `studio-native-walk.jpg`.
- Gate summary at `validation/renderers-20261209-203402/SUMMARY.txt`. Initial failure at `validation/renderers-20261209-203340/unit-tests.log`. The clean base suite was independently reproduced at `validation/strict-blender-pristine/tests.txt`.

## Priorities for the remote agent

1. Keep Blender as the production renderer. Fix strict close-camera composition in `blender/strict.py:257` and the projection check near line 359. Test against both eye positions and the intended prop, including at camera travel endpoints. Add richer authored set dressing through `native_kit.py` and `blender/kit.py` while retaining strict asset IDs.
2. After a corrected still passes visual review, run a short Blender motion, asset and voiced fixture before a full episode. Assess walk stance, ground contact, handoffs and narration. The requested motion, voice, separate GLB and vision gates were deliberately skipped. No strict MP4 or production batch was rendered for this comparison.
3. Keep Studio experimental. Verify dock playback, suppress template artifacts, test authorized appearance assets, then prototype a local playtest viewport with a verified 9:16 timeline before any capture integration. The specific work is in `roblox/ShortForgePreview.plugin.lua:195` (`renderFrame` and editor gait), `roblox_preview.py` (unsupported speech, reach IK and keyhole), and `roblox/NativeAnimationProbe.server.lua` (local native clip). Reuse the same shared fixture and compare frame timestamps to the authored timeline.

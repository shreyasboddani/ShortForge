# Render engine decision: Godot 4 (experimental)

## Decision and evidence

Use Godot 4 for strict cloud manifests. Keep Blender for the existing local writer and legacy cloud jobs. Do not promote Godot to production default before Windows smoke and motion tests.

| Criterion | Roblox Studio | Godot 4 |
|---|---|---|
| Unattended determinism | CLI and plugins can automate editing; no verified offline frame exporter; real-time capture needs an active session and window | Movie Maker writes individual frames at a fixed FPS |
| Audio synchronization | Capture can drop frames; alignment and drift would require additional correction | Frame numbering and measured word timings support exact frame-grid cuts, with quantization up to one frame |
| Avatar look | Native Roblox rigs and assets | Original block-avatar primitives, joints, hair and clothing; visual parity is unverified |
| RX 9070 XT speed | Not benchmarked | Not benchmarked; current GL Compatibility renderer chosen for a first portable spike, not a measured performance winner |
| Unseen geometry | Creator Store and procedural Studio objects; access/licensing restrictions apply | Explicit primitive assemblies; no network asset dependency |

Roblox Studio's official [CLI](https://create.roblox.com/docs/studio/cli) and [plugin API](https://create.roblox.com/docs/studio/plugins) can launch scripts and build content. [HttpService](https://create.roblox.com/docs/cloud-services/http-service) permits plugin localhost communication subject to consent. [InsertService](https://create.roblox.com/docs/reference/engine/classes/InsertService) and [AssetService](https://create.roblox.com/docs/reference/engine/classes/AssetService) have asset permission constraints. The [Roblox terms](https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use) restrict external use of Roblox-owned content and impose rights requirements on other creators' content. Creator Store availability alone is not permission to export assets or commercialize them elsewhere. Screen recording terms may allow recorded content in specific circumstances; no blanket license conclusion is made here. No automated login, screen capture, unofficial run-in-roblox dependency or asset downloads were attempted. Roblox Studio's local CLI viability and capture quality are untested; the documented Godot Movie Maker feature wins the first two criteria without that dependency.

[Godot Movie Maker](https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html) documents `--write-movie`, `--fixed-fps`, zero-padded eight-digit PNG frame names and deterministic frame pacing. [Godot CLI](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html) documents `--quit-after`. These are documentation-backed capabilities, not an RX 9070 XT benchmark.

## Windows local smoke (PowerShell)

From the repository root, with the existing ShortForge environment installed:

```powershell
git status
git pull --ff-only origin main
$Godot = 'C:\Tools\Godot\Godot_v4.x-stable_win64_console.exe' # Replace with your real path
& $Godot --version
$env:SHORTFORGE_GODOT = $Godot
$Data = if ($env:SHORTFORGE_HOME) { $env:SHORTFORGE_HOME } else { Join-Path $env:LOCALAPPDATA 'ShortForge' }
$Py = Join-Path $Data 'runtime\Scripts\python.exe'
& $Py -m unittest discover -s tests
& $Py render_spike.py tests/fixtures/manifest-v2-porch.json --timing tests/fixtures/manifest-v2-porch-timing.json --godot $Godot
& $Py render_spike.py tests/fixtures/manifest-v2-porch.json --voice --godot $Godot
```

The first smoke uses **synthetic test timing, no voice** and writes a 96-frame local MP4; the second uses actual voice and measured Whisper word alignment, captions, FFmpeg and technical QA. The fixture is deliberately much shorter than a production episode, so the voice smoke bypasses the production duration guard without relaxing technical QA. Strict alignment rejects unaligned words, including some numeric and compound-word transcriptions. Outputs/logs are printed under the local ShortForge data directory; no jobs or publishing are touched.

For a full generated strict story, copy the new Setup/Batch prompt, generate a JSON package with a 120-second script, then import it in Cloud + Local. Or:

```powershell
$env:SHORTFORGE_CLOUD_SCHEMA = '2'
& $Py shortforge.py cloud --file 'C:\path\to\strict-batch.json' --seconds 120 --preset balanced --encoder amf --render
```

Use the legacy option for previous JSON. Do not approve a new draft until the following checks pass: correct porch/objects/cast, hand movement toward the note, correct label absence, stable camera, no missing frames, correct 1080x1920 and 30 FPS, readable captions, frame/word timing, no unintended clipping, and manual motion review. For the real story inspect each failed or uncertain shot in `sync-report.json`; a model score of 95% is a goal, not guaranteed accuracy.

## Known gaps before promotion

No real renderer, unit suite or GPU benchmark was executed by the connector. The Godot rig is original and simple, not an exact Roblox R15 clone. Primitive authoring, explicit joint interpolation and timed hand attachment are implemented; advanced inverse kinematics, foot locking, collision/occlusion solving, automatic asset discovery, lip sync and motion verification are not. Description alone does not synthesize a mesh. The current implementation holds prop state and labels only as explicitly authored per beat. No random fallback cameras/sets/props are permitted. One explicitly authored retry camera is allowed after a local vision blocked-view result. Still matching is not a motion-quality guarantee. Run one fixture, then one complete episode, then a small batch before unattended use. Keep the previous renderer as fallback for legacy manifests; translating strict Godot staging into Blender has not been implemented.

## Updated local validation

Run `powershell -ExecutionPolicy Bypass -File .\scripts\validate_godot.ps1` from the repo root, optionally with `-GodotPath`, `-SkipVoice`, `-SkipMotion`, or `-Vision`. The script finds the downloaded console executable where possible and stops at the first failing gate. The new rig implements explicit joint poses, gait, two-bone hand reach, timed prop transforms and approximate collision/framing diagnostics. These are not certified IK/contact, foot locking or mesh-level collision solving; inspect actual rendered motion. See [local agent handoff](LOCAL_RENDER_AGENT.md).

## New validation coverage

The Windows smoke script includes an additional original GLB import test. Add `-RhubarbPath "C:\path\rhubarb.exe"` to require and verify acoustic lip sync during the voice gate. No extra dependency is needed for the normal approximate lip mode. The motion planner and foot IK use explicit level terrain and conservative obstacle bounds. These improvements do not establish mesh-level collision-free animation, accurate GPU speed, or perfect mouth timing until locally rendered.

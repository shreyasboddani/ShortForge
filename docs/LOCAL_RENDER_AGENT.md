# Local agent: validate native Blender and Roblox Studio, conserve tokens

Owner rejected Godot visuals. Godot is removed from main; do not spend time on it. New strict Blender renderer reuses the original detailed rig and environment kit. Studio is a separate R15 visual feasibility test, not an overnight renderer yet. Source changes committed remotely; no full tests or renders run there.

## First: Blender quality gate

At repo root, check `git status --short`. Preserve user edits; if clean pull `git pull --ff-only origin main`. Read AGENTS.md. Reuse installed Blender, Python, FFmpeg, Ollama, Whisper, Kokoro. Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_renderers.ps1 -SkipMotion -SkipVoice -SkipAsset -FullHD
```

This first runs source audit and isolated unit suite, then two full-HD native Blender stills. It prints a log folder under ShortForge data. Read SUMMARY.txt and only the failing log tail. Inspect the real JPGs **before rendering anything longer**. Confirm the detailed legacy Blender models are back, proportions/lighting/face are good, porch is visually coherent, no unrequested geometry. If the visual quality is worse than original, stop and record screenshots/description, exact failure and paths; do not rewrite the engine.

If the stills are good, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_renderers.ps1 -Vision
```

This adds motion, registered GLB import, actual TTS/Whisper/captions/QA and vision checks, at preview resolution for speed. Optional Rhubarb remains supported: if already installed, set SHORTFORGE_RHUBARB and SHORTFORGE_LIP_SYNC=rhubarb. Inspect rendered motion and strict-diagnostics.json; use balanced or premium only for a successful single comparison. Old strict manifests remain schema-compatible; re-copy current setup prompt before generating new stories. Test one actual strict episode only after quality gates pass.

## Second: native Roblox Studio

Read [ROBLOX_STUDIO_PREVIEW.md](ROBLOX_STUDIO_PREVIEW.md). Install official Studio if needed. Configure official Studio MCP if available; do not consume agent usage directing individual frames. Use the local preview bridge and its exact shared fixture, then run the optional native AnimationTrack playtest probe on an approved R15 rig. Do not implement an entire capture engine locally. Verify whether the real Studio look is genuinely better and whether a clean portrait capture is viable. Roblox preview is isolated, no production queue or publishing.

## Fix exact blockers only

- Syntax / test errors: exact file and traceback; run focused test then suite.
- Strict Blender rig/render errors: blender/strict.py, original journey.py/scene.py/look.py/kit.py. Keep legacy behavior.
- Timing: render_backend.py, shot_manifest.py, motion_plan.py, lip_sync.py, sound.py.
- Studio bridge: roblox_preview.py, roblox/ShortForgePreview.plugin.lua; native playback probe in roblox/NativeAnimationProbe.server.lua.
- Do not weaken validation or silently substitute assets/actions. Do not change publishing.py, credentials, production database, posted jobs or existing videos. Do not download unofficial tools, publish, or run a large batch.

Write docs/LOCAL_VALIDATION_REPORT.md with commit, unit results, log tails, exact observed defects, original versus strict Blender versus Studio visual comparison, render paths, speed, native animation probe, capture viability, remaining blockers. Distinguish verified facts from assumptions. Commit source fixes and a sanitized report only; never commit media, tokens, local paths containing personal data, credentials or runtime data. Push to main only if owner expressly approves. Keep report concise enough for remote agent to implement next steps.

## Follow-up gate (latest)

Read the previous local report only if needed. Pull the latest main. Run the same full-HD stills command; the script now stops if required framing is out of bounds and prints the still folder. Inspect **both** actual JPGs and the per-shot strict-diagnostics.json camera FOV and issues. If a face/hand/note is still cropped, report actual screenshot and camera IDs; do not disable the gate. If the stills look good, run the short motion/voice/GLB/vision gates (not a production batch). Include exact geometry warnings and visual findings; a green Python suite alone is not visual evidence. Report whether fixed FOV widened too much or made actors too small. Preserve the four earlier local fixes. Studio: use a new disposable place, install the updated dock plugin and verify full playback, then Inspect exact shot/frame and compare against MCP screenshot. The preview temporarily hides only default Baseplate/SpawnLocation and restores them on Stop; disable grid/gizmos in Studio UI if they remain. Record reported expected/playback/build durations and late callbacks, not an inferred capture FPS. Native animation probe already passed; repeat only if changing native animation behavior. Test authorized avatar appearance assets only with the user's permission. No capture/publishing changes.

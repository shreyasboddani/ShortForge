# Local agent: finish ShortForge Godot validation with minimal tokens

**State:** changes are committed to main; no Windows Godot render or complete unit suite has been run remotely. Do not claim a pass until the commands actually succeed. No published jobs, credentials, platform uploads, local database or existing renders should be modified. Keep Blender available. No new dependency downloads except official sources.

## One command before reading source

Open PowerShell at the ShortForge repository root. If the tree is clean, pull fast-forward only:

```powershell
git status --short
git pull --ff-only origin main
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_godot.ps1
```

If local edits exist, preserve them; do not reset, stash, or overwrite them without the owner. If Godot is not detected, pass the full path to the extracted Godot 4 console executable using `-GodotPath`. The script checks Downloads/Desktop and a few known tool directories; it does not scan the whole PC. It uses the existing ShortForge runtime Python. For a geometry-only smoke add `-SkipVoice`; for vision add `-Vision`. Do not run a 120-second batch before smoke tests.

The script creates `%LOCALAPPDATA%\ShortForge\validation\godot-<timestamp>\SUMMARY.txt` and per-gate logs (or under SHORTFORGE_HOME), stops at the first failure, and prints the location. Read only SUMMARY and the tail of the failed gate. The unit suite gets an isolated data home; geometry and voice smoke write independent local render-spike folders. They never enqueue or publish. Do not dump environment variables, Windows Credential Manager or old job files.

## Fix only concrete failures

| Gate | First files to inspect |
|---|---|
| python-source-audit | Exact source path and line in log |
| unit-tests | Named failing test and its implementation; preserve old behavior |
| godot-parse | godot/director.gd, then godot/project.godot |
| porch-geometry / motion-geometry | render_spike.py, Godot log/diagnostics; check output frame naming and resolution |
| real-voice | sound.py align_strict / Voice.synthesize, godot_backend.py, media.py |
| vision | checks.py check_manifest_stills, installed local Gemma vision capability |

1. Start with the exact traceback or Godot parse error. Do not read all docs/files again unless necessary. Use small patches.
2. Run the affected test alone, then full suite. Fix root causes; do not skip tests or weaken strict validation, measured alignment, frame checks or technical QA.
3. Geometry preview outputs are printed by the scripts under render-spikes. Verify 1080x1920, 30 fps, contiguous frame sequence, correct scene, no clipping or unwanted labels. The second fixture exercises explicit walking, reaching, holding, multiple actors, labels, door rotation and keyhole POV. Its timing file is synthetic and does not test speech synchronization.
4. Real-voice smoke must produce an MP4 with actual narration, captions, AAC audio, technical QA and sync report. If Whisper rejects a line, inspect the real token mismatch; do not replace with estimates. Try the installed local Kokoro preset (`$env:SHORTFORGE_VOICE='local_kokoro'`) to separate network voice issues. Keep offline fallback.
5. Run one actual strict episode through the Cloud + Local workflow after the smoke tests and manual review pass. Start with one story, not a batch. Verify local review, no automatic publication, and all per-shot failures/unverified statuses in sync-report.json. Reopen ShortForge Studio and check Setup selection and saved Godot path.
6. Benchmark wall time and peak working disk for the one episode. Only then consider larger unattended batches. GPU speed and locked-screen behavior are not yet measured.
7. Save a short local summary with commit, tests, actual render paths, observed defects and benchmark. Commit only source/docs/test fixes, with clear messages. Do not push unless explicitly instructed by the owner.

## Architecture map (avoid re-reading large legacy prompts)

- shot_manifest.py: strict cloud schema v2; explicit IDs, geometry, cast, cameras, pose/action/prop/label timings. No free-text geometry guessing.
- manifest_prompt.py: generates current schema prompt. Existing legacy prompts must stay for old Blender inputs.
- cloud_story.py: parse/compile strict JSON; strict path makes internal Episode version 3. story.py validates it. Legacy Shot objects in v3 carry narration only.
- godot_backend.py: measured timeline, per-shot Godot invocation, PNG count and diagnostics, JPEG conversion for existing compositor.
- godot/director.gd: original block avatar joints, appearance, explicit action interpolation, gait, reach solver, labels/effects/prop transitions, POV camera, geometric diagnostics.
- sound.py: TTS and strict measured alignment; media.py: independent audio cache, frame cache, captions, FFmpeg, QA.
- checks.py: sampled local vision review, pass/fail/uncertain, authored alternate camera retry via studio.py.
- desktop.py: Setup renderer preference and executable, actual manifest-based review table.
- publishing.py: intentionally untouched. Approval remains mandatory.

## Ready criteria

All tests green; both geometry smoke videos manually inspected; one real voice smoke with no QA errors; one 120-second episode reviewed for exact visuals and audio; measured GPU/CPU wall time; no silent fallbacks, no unintended labels, no missed word events, no unexplained actor swaps. 95% sampled still-match is a target, not proof of motion accuracy. Premium avatar likeness, full collision/foot locking, lip sync and asset synthesis are not complete. Fix demonstrated issues first, not speculative rewrites. If an automated step fails, report the exact failing gate and log rather than spending tokens on unrelated files.

## Latest advanced-render validation (read before editing)

New modules: `motion_plan.py` routes around declared solid geometry and conservative actor footprints; it compiles world-space foot targets. `lip_sync.py` provides approximate mouth shapes, plus optional cached Rhubarb audio-derived cues. `asset_library.py` handles approved static GLB models and metadata discovery. `tests/test_advanced_motion.py` is the focused regression suite. Do not rebuild them from scratch.

1. Run the validation script as written above. The new `asset-geometry` gate is fully offline and uses an isolated generated original GLB; no need to download a model. On failure, inspect `scripts/smoke_asset.py`, `asset_library.py` and `godot/director.gd`'s asset_piece.
2. For the highest-quality lip sync, download the Windows release from the **official** Rhubarb project (https://github.com/DanielSWolf/rhubarb-lip-sync/releases), extract the complete folder beside Godot, and run:

```powershell
$Rhubarb = 'C:\Tools\Rhubarb\rhubarb.exe' # replace with actual path
& $Rhubarb --version
$env:SHORTFORGE_RHUBARB = $Rhubarb
$env:SHORTFORGE_LIP_SYNC = 'rhubarb'
[Environment]::SetEnvironmentVariable('SHORTFORGE_RHUBARB', $Rhubarb, 'User')
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_godot.ps1 -RhubarbPath $Rhubarb -Vision
```

Do not redownload other dependencies unnecessarily. If Rhubarb is unavailable, clearly report that the voice test used approximate visemes; do not claim phoneme-quality timing. Rhubarb needs its bundled resources. Use official downloads only. The smoke tests use synthetic timing for geometry, and real measured audio for the voice gate.

3. The motion fixture must show a walk with planted stance feet and smooth swings, a reach making contact, held note and correct speaker mouth animation, door motion, and keyhole POV. Inspect `godot-diagnostics.json` for foot/hand contact errors and unreachable targets. Repair verified defects and repeat the smallest failed test. For collision behavior run `python -m unittest discover -s tests -p test_advanced_motion.py`; no whole-repo reread needed. Level terrain and explicit obstacles only. Add a detour fixture if further route improvements are required.
4. For actual assets, use the existing Python runtime:
```powershell
& $Py asset_library.py search "school chair"
& $Py asset_library.py search "chair" --online
& $Py asset_library.py register school_chair "C:\path\chair.glb" --provider kenney --source "https://kenney.nl/assets" --tags chair classroom --confirm-cc0
```
The last command is illustrative: replace the GLB and source URL with the actual verified CC0 file and its specific official asset page. Never auto-approve unknown downloads; use primitives where an asset is not yet approved. Copy the updated Godot Setup/Batch prompt so the story generator sees the approved IDs and motion/speech schema.

Ready means all automated gates actually pass, manual checks show no unexplained foot sliding, unreachable reaches, visible clipping, asset substitution, or mouth movement on the wrong character, and one full episode meets technical QA. Collision routing handles declared geometry and conservative character footprints, not arbitrary mesh collisions or moving-object physics; phonetic mouth cues are estimates of audio articulation, not guaranteed perfect synchronization. No production uploads. Do not promise that tests pass before running them.

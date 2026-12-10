# Native Roblox Studio proof of concept

This is deliberately NOT a production renderer. It tests whether real R15 avatars and native models look better than the Blender strict fixture. It does not publish, upload, auto-sign-in, export native assets or record the desktop. The local server binds only 127.0.0.1, accepts GET /preview with a random one-session token, and serves only one validated JSON bundle. It is not a generic code execution server.

## Install (one time)

1. Use the official Roblox Studio download at https://create.roblox.com/. Sign in yourself if required. Open a new empty unsaved local place (PlaceId 0), not a real project. Remove default baseplate/spawn manually if they obscure the authored set. Never publish the test place.
2. In Studio, create a Script with the contents of `roblox/ShortForgePreview.plugin.lua`, then use Studio's Save as Local Plugin workflow (see https://create.roblox.com/docs/studio/plugins). Delete the temporary source Script from the place after saving the plugin; restart Studio if needed. Only install the reviewed local source. The plugin will appear under Plugins → ShortForge → Preview. Approve localhost HTTP and plugin permission only when prompted for this local bridge. Official Studio MCP can also be connected to your local agent following https://create.roblox.com/docs/studio/mcp; no MCP token required for the bridge.
3. Use Creator Store/your own authorized assets only. For a polished native appearance choose permitted shirt/pants/face/hair IDs. Put approved numeric IDs in a local JSON array outside Git and fill corresponding avatar fields in a copy of the comparison manifest. Pass `--approved-catalog` to the bridge. The script rejects unapproved IDs. For approved static set models, insert/review them in Studio and put Models under ServerStorage.ShortForgeApprovedAssets with exact lowercase template IDs. Use shape=roblox_asset and roblox_asset_id, uniform size multiplier. No unknown asset insertion or script loading. Check permission for commercial use before capturing content.

## Run the comparison

From the repo root:

```powershell
$Py = "$env:LOCALAPPDATA\ShortForge\runtime\Scripts\python.exe"
& $Py roblox_preview.py tests/fixtures/manifest-v2-roblox-look.json --timing tests/fixtures/manifest-v2-roblox-look-timing.json
```

Use the displayed URL and one-session token in the plugin; click Load and play preview. Actual R15 avatar templates preload once per run, then clone for shots. Use the Stop / clean preview button to remove generated objects and restore camera/light settings; Ctrl+C stops the Python bridge. The fixture uses synthetic timing and no native asset IDs so you can test it without sourcing assets. Native avatars use the default body description until approved appearance IDs are supplied.

Run the same shot geometry through the Blender backend:

```powershell
& $Py render_spike.py tests/fixtures/manifest-v2-roblox-look.json --timing tests/fixtures/manifest-v2-roblox-look-timing.json --preset balanced
```

Compare actual frames: face, proportions, shadows, scene detail, continuity, arm movement, holding props, walk, labels, door opening. Do not assume the plugin can produce a correct video capture yet. The preview runs in editor time and may stall building shots, so capture can drift.

## Real native animation probe

After stopping the editor preview, generate a native R15 rig in the disposable local place using Studio Rig Builder or an approved avatar. Add `roblox/NativeAnimationProbe.server.lua` as a Script under ServerScriptService, set its RigName string and AnimationId number attributes to the exact test rig and an approved playable animation asset, and run a local playtest. Check output for loaded track duration, visually inspect the five-second loop, stop the playtest. This tests actual Animator/AnimationTrack playback, not our handcrafted preview gait. No arbitrary asset IDs or upload. Do not infer production readiness from the probe.

## Capture and next step

Use the official Studio MCP screenshot/capture tools where available, or a user-controlled local recording of only the disposable viewport. Verify clean portrait 1080x1920, constant 30fps, no UI or personal data, correct frame timing. No automated capture adapter has been built or verified yet. Do not queue Studio jobs or publish. Report native avatar/animation appearance, asset permissions, any API/plugin error, output duration, frame rate, drops and whether clean portrait capture works. If viable, integrate an explicit native animation director and validated capture/export adapter in a follow-up; if not, focus on strict Blender.

## Follow-up controls

The dock now offers Inspect exact shot/frame (one-based shot, zero-based local frame) for a frozen pose and MCP visual review. The Play path reports expected timeline time, elapsed playback time excluding scene construction, scene construction time and late callbacks. These are not measured capture FPS. Default root Baseplate and SpawnLocation visibility is temporarily suppressed and restored on Stop; Studio editor grid and gizmos must still be disabled through Studio UI. The shared fixture's authored camera FOV is used in Studio; Blender's optional whole-shot fit is not implemented in Studio. Do not infer a 1080x1920 export capability from a viewport JPEG.

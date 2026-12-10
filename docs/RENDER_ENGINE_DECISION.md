# Renderer decision: native Blender + Roblox Studio comparison

The owner rejected the Godot preview because its character models and animations looked much worse than the original Blender renders. Godot source and active integration were removed. Shared strict staging and timing are valuable independently of engine choice.

| Criterion | Strict Blender | Roblox Studio preview |
|---|---|---|
| Visual assets | Original detailed beveled rig, eyes, brows, clothing, native set kit, approved GLB | Real R15 models, optional approved avatar catalog assets, approved native model templates |
| Automation | Existing background Blender and FFmpeg pipeline | Local plugin receives strict manifest from authenticated loopback bridge |
| Timing | Measured word timing and 30 FPS frame output | Real-time editor preview, not frame-accurate capture |
| Native animation | Explicit poses, shared locomotion paths and rig-specific IK | Explicit R15 Motor6D poses; separate native AnimationTrack playtest probe |
| Production | Candidate for unattended strict rendering after local tests | Not in production queue; no reliable portrait capture validated |

Use Blender as the production candidate, keep legacy Blender intact, and test Studio independently. Do not judge either from successful exit codes alone. The Studio official [CLI](https://create.roblox.com/docs/studio/cli), [MCP](https://create.roblox.com/docs/studio/mcp), [plugin API](https://create.roblox.com/docs/studio/plugins), [localhost plugin HTTP](https://create.roblox.com/docs/cloud-services/http-service), and [R15 creation API](https://create.roblox.com/docs/reference/engine/classes/Players) document relevant capabilities; they do not guarantee offline movie export. Account, asset permissions, capture fidelity, viewport sizing, dropped frames and locked-screen behavior remain unknown. Check [Roblox Terms](https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use) and permissions for each asset before commercial use. Do not extract Roblox-owned or third-party assets into Blender.

Read [local validation](LOCAL_RENDER_AGENT.md) and [Studio setup](ROBLOX_STUDIO_PREVIEW.md). Source-only remote implementation; full tests, Blender rendering, Studio runtime and GPU speed remain unverified.

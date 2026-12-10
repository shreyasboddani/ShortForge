# Dependencies and assets

| Dependency | Role | Verified here |
| --- | --- | --- |
| Blender 5.2.2 LTS | Procedural Eevee animation | RX 9070 XT on Windows |
| FFmpeg/ffprobe 9.1 essentials | Assembly, mastering, encoding, QA | libx264 and AMD AMF |
| Ollama 0.40.19 | Local structured inference | AMD Vulkan, cloud disabled for studio-owned server |
| Kokoro ONNX 0.4.9 and Kokoro-82M v1.0 int8 | Voice | CPU |
| faster-whisper 1.2.1 and pinned base.en | Caption alignment | CPU |
| whisper.cpp 1.8.3 and base.en | Reference transcription | CPU |
| PySide6 Addons 6.12.1 | Desktop window and native video playback | Start menu shortcut and decoded Full HD MP4 on Windows |
| Google Auth OAuthlib, Requests and keyring | Optional publishing, secure authorization | Mocked platform transport and Windows Credential Manager integration |
| Flask 3.1.3 and Pydantic 2.13.4 | Legacy local dashboard and story validation | Python 3.13.5 |

The Blender models, arrangements, poses, signs and synthesized ambience are project-authored. Blender's GPL applies to Blender itself. FFmpeg build terms vary with enabled components, including GPL components in this build. The Kokoro model card identifies Apache 2.0 weights, while the ONNX wrapper is MIT. Keep notices with redistributed packages and check the selected weights or voice when adding another. [FFmpeg license](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md) · [Kokoro model](https://huggingface.co/hexgrad/Kokoro-82M) · [ONNX wrapper](https://github.com/thewh1teagle/kokoro-onnx)

The supplied MP3 is a project-local draft soundtrack. Materia administers the published UNDERTALE music. The soundtrack FAQ distinguishes certain game-adjacent uses from general licenses. Keep clearance unverified for this independent film unless applicable permission is established. [Materia FAQ](https://materiamusicpub.com/youtube-faq/) · [Official track listing](https://www.materiacollective.com/music/undertale-soundtrack/track/AJ79UJIH38EY1BIAHSM1)

The official Remotion skill is installed in the project at revision 10b5cd071dbddba63e0cf14f651a0dea529eae53 through the documented skills CLI. For the initial vertical story, Blender and FFmpeg cover the required compositing. Remotion and external toolkit code are not runtime dependencies. Showrunner provided a pipeline pattern to compare. Narrated Video Kit showed caption timing and mastering patterns. The animation skill repositories were read for scope and license metadata, with no scripts adopted. [Remotion docs](https://www.remotion.dev/docs/agents/skills) · [Showrunner](https://github.com/scrollmark/showrunner) · [Narrated Video Kit](https://github.com/GoodHand-Off/narrated-video-kit)

## Experimental Godot backend

Godot 4 (standard Windows x86-64 build, not .NET) is optional. Download from https://godotengine.org/download/windows/ and extract outside the repository. Prefer the included `*_console.exe`. Verify `--version` reports 4.x, then set `SHORTFORGE_GODOT` to the full executable path (or select it in Setup). `setup.ps1 -GodotPath <path>` records the path for the current Windows user and still installs the existing dependencies. No Roblox assets, plugins or additional downloads are required for the new primitive renderer. Godot's Movie Maker output is documented at https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html. Do not use `--headless` for actual GPU image output. This engine has not yet been tested on the user's Radeon PC.

## Optional acoustic lip sync and static assets

Rhubarb Lip Sync is optional (MIT; see the upstream license and third-party notices). Obtain the Windows release from https://github.com/DanielSWolf/rhubarb-lip-sync/releases, extract the whole distribution outside Git, and use its `rhubarb.exe` including its bundled resources. Verify with `--version`. Set `SHORTFORGE_RHUBARB` to its absolute path. Use `SHORTFORGE_LIP_SYNC=rhubarb` to require acoustic cues, `auto` to use a configured/on-PATH Rhubarb when available, or `approximate` to explicitly use built-in mouth animation. No package installation or model download is required for the approximate path. Official documentation: https://github.com/DanielSWolf/rhubarb-lip-sync#readme .

Use `asset_library.py search` to find local approved models. The optional `--online` queries only the official Poly Haven model metadata API; results carry the required “Powered by Poly Haven” credit. See https://polyhaven.com/our-api and https://polyhaven.com/license. Other approved source pages include https://kenney.nl/assets (Kenney assets are CC0 according to https://kenney.nl/support) and https://quaternius.com/ (verify each specific asset). Only register specific CC0 models after verifying the asset page; no automatic third-party download, no Creator Store asset export. Store actual GLB files in the local registry, never Git. Self-authored CC0 assets may use provider `original` with a `urn:shortforge:original:<id>` provenance identifier. Godot's GLTFDocument imports the models at runtime (https://docs.godotengine.org/en/stable/tutorials/io/runtime_file_loading_and_saving.html).

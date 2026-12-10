# ShortForge Studio

ShortForge writes, stages and renders fictional vertical shorts on a local Windows machine. The cinematic renderer can place characters in different locations, move them through a shot, cut to evidence and hold a reveal without dialogue.

## Run it locally

- Use Blender 5.2 LTS and Python 3.13. Run `./setup.ps1 -PullModels` to prepare the local runtime, FFmpeg, speech models and the default Ollama writer.
- Open **ShortForge Studio** from the Windows Start menu or run `ShortForge Studio.cmd`. This launches a native desktop window with Create, Production queue, Review studio, Publish, and Models & accounts. The launcher does not require a hosted web app.
- Click **Create 5 videos** to run story writing, voice, music, subtitles, rendering, technical checks and post-copy preparation. New batches target 120 seconds per story in Full HD. ShortForge keeps running until finished by default and opens Publish with all five selected. Longer stories take longer to render.
- Use **Director Chat** to change the next batch. Try “Lead with the orbital station, keep the first-person story tense, and make the ending quiet.” Say “from now on” to save a creative preference. A five-video batch uses a different world for each story.
- Plot Misprint is configured with the supplied profile art, channel banner, and an automatic PM watermark. The publish packet includes channel-branded post captions and editable titles. [Connect and publish](docs/PUBLISHING.md)
- ShortForge compares new scripts and plot beats with previous jobs in its local library, including finished videos and earlier drafts from the same batch. Review studio shows the story history check.
- To write and render one draft, run `./run_today.ps1 -Count 1 -Mode block_story -Seconds 65 -Preset balanced`. Add `-Idea "A specific story setup"` or `-MaxMinutes 25` as needed. Add `-WriteOnly` to inspect the script and locations before starting Blender.
- To render the authored film, run `./shortforge.ps1 render episodes/the-morning-i-hid.json --preset balanced`. Use `./shortforge.ps1 resume BATCH_ID` to continue an interrupted render. `./shortforge.ps1 status` and `./shortforge.ps1 show JOB_ID` report real state and output paths.
- Open a finished draft in Review studio for its video, storyboard, captions and QA. In **Publish**, review the generated post text, choose the destination accounts and visibility, then approve and upload the selected batch. [Account setup and publishing](docs/PUBLISHING.md)
- Use **Setup** to download a local writer and select it under Create. Qwen 3.6 35B is the production choice for this PC. Gemma 4 26B is the fallback. To resume an earlier batch using the larger model for unfinished scripts, run `./shortforge.ps1 resume BATCH --model qwen3.6:35b-a3b`. [Local model benchmarks](docs/MODEL_BENCHMARKS.md)

Set the soundtrack in **Models & accounts** or with `./shortforge.ps1 soundtrack <path-to-local-mp3>`. The supplied Fallen Down file is already configured on this machine. ShortForge requires the configured MP3 for native production, fingerprints the source and stops if it is missing or was replaced. FFmpeg loops the track if necessary, fades it and lowers it under dialogue. The raw file and draft media are kept outside Git. Publication clearance for the attached recording is unverified. [Rights administrator FAQ](https://materiamusicpub.com/youtube-faq/)

## Verify and reproduce

- `./doctor.ps1` checks the local tools. `./benchmark_models.ps1` and `./benchmark_render.ps1` persist benchmark output locally.
- Use the runtime Python for `python -m unittest discover -s tests`.
- Run `./setup.ps1 -ReferenceTools` and then `./shortforge.ps1 references <video paths>` to regenerate scene-change times, contact sheets and local transcripts.
- An Apple Silicon setup can use Python 3.13, FFmpeg on PATH, Blender.app, and Ollama. The PowerShell installers and AMD AMF apply to Windows. Mac production has not been measured.

See [current status](docs/BUILD_STATUS.md), [architecture](docs/ARCHITECTURE.md), [style guide](docs/CONTENT_STYLE_GUIDE.md), and [handoff](docs/HANDOFF.md).

## Renderers

The original Blender pipeline remains available. Strict cloud manifests now use the detailed native Blender rig and explicit staging. Godot is retired. A separate Roblox Studio R15 preview is available for comparison. Start with [local validation](docs/LOCAL_RENDER_AGENT.md) and [Studio preview](docs/ROBLOX_STUDIO_PREVIEW.md).

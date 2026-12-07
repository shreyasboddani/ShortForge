# Local model benchmarks

The first benchmark used identical comedy, emotional story, pitches, revision, source grounding and still-image tasks at a 4K context using Windows Ollama 0.40.19 over Vulkan on the RX 9070 XT. Prompts, responses and metrics reside in the local data directory under benchmarks/models.json.

| Model | Quantization | Cold first token | Story generation | Valid old-schema stories |
| --- | --- | ---: | ---: | ---: |
| Qwen 3.5 9B | Q4_K_M | 10.98 s | 83.44–86.08 tok/s | 1/2 |
| Gemma 4 12B | Q4_K_M | 11.63 s | 96.10–122.18 tok/s | 2/2 |

Both reported GPU residency for the allocations returned by Ollama. The allocations in the response were not full adapter process peaks. Gemma 4 12B is the provisional cinematic writer based on the observed structured output. Run the updated benchmark for the location and blocking schema at 8K.

The live 8K cinematic check generated *The Red Correction*, a structurally valid 14-shot plan with four locations and 197 spoken words from three candidate pitches. The plan was held before rendering because its close-ups staged a key, letter and compass where the narration described a pencil. The machine report is in the local job folder. This check verifies plan generation and detection of this specific visual mismatch. It leaves creative fit for editorial review.

## Cinematic comparison on December 3, 2026

The 8K benchmark used the same 30-second comedy and 60-second emotional-story prompts. These are first attempts with raw schema validation. The daily pipeline normalizes shot directions and can regenerate a failed plan. Output, validation results and timing are saved locally under `benchmarks/cinematic-models-dec3.json`.

| Model | Valid plans | Generation speed | Per-prompt wall time |
| --- | ---: | ---: | ---: |
| Gemma 4 12B Q4_K_M | 1/2 | 115–123 tok/s | 17.6–18.3 s |
| Qwen 3.5 9B Q4_K_M | 1/2 | 84–88 tok/s | 20.7–23.2 s |
| Inkling 2 Mini IQ4_NL | 0/2 | 17–32 tok/s | 77.8–123.3 s |

Gemma remains the default because it generated the fastest usable plans in this test and has rendered local stories through the full pipeline. Qwen 3.5 is available as an alternative. Inkling 2 Mini is installed and selectable. Its 19 GB weights exceed 16 GB dedicated VRAM. It loaded under Vulkan and was markedly slower in this sample. [Inkling weights and hardware guidance](https://huggingface.co/thinkingmachines/Inkling-2-Mini)

Qwen 3.8 27B is an optional unmeasured download. The listed 18 GB weights also exceed dedicated VRAM. Kimi K2.6 lists one trillion total parameters and Ollama offers a cloud tag, so it is unsuitable for this workstation's offline default. [Qwen 3.8 tags](https://ollama.com/library/qwen3.8/tags) · [Kimi K2.6 model card](https://huggingface.co/moonshotai/Kimi-K2.6) · [Kimi K2.6 Ollama tags](https://ollama.com/library/kimi-k2.6/tags)

## First-person scene comparison

Gemma 4 26B A4B QAT was installed and tested locally against Gemma 4 12B on the same short station scene. Both used a 4K context and the same request for present-tense voiceover, plain dialogue, visible handoffs and a change of mind.

| Writer | Spoken words | Wall time | Generation |
| --- | ---: | ---: | ---: |
| Gemma 4 12B | 152 | 10.73 s | 86.46 tok/s |
| Gemma 4 26B A4B QAT | 166 | 22.99 s | 57.23 tok/s |

The 26B version writes a more direct exchange and uses the green clip as a visual clue. It also uses some formal narration and ends on a weaker action than the 12B scene. A single scene does not establish a better production writer. The fast 12B remains the default and 26B is selectable. The local results are in `benchmarks/live-narration-writers.json`. [Gemma 4 variants](https://ollama.com/library/gemma4/tags)

With the scene-by-scene writer, Gemma 4 26B produced the first verified automatic long preview, *The Last Bloom*. The 97-second brief yielded a 96.9-second MP4 with 20 shots across four locations. Rendering and technical QA took 239.5 seconds at 432 × 768, after writing. The scene review caught object and continuity mismatches in the draft. Gemma 26B now runs as the first installed fallback for long stories if the selected writer rejects a draft.

Qwen 3.6 35B-A3B is the higher-parameter production option. The official quantized tag is about 23 GB, and its workflow uses mixed GPU and CPU memory on the 16 GB Radeon. Qwen3-Next 80B's official 50 GB package exceeds the combined installed GPU and system memory before any runtime allocation. [Qwen 3.6 tags](https://ollama.com/library/qwen3.6/tags) · [Qwen3-Next tags](https://ollama.com/library/qwen3-next/tags)

The installed 35B model produced a valid JSON dialogue sample at 34.79 tokens per second, with 40.16 seconds wall time including cold load. Ollama reported mixed allocation including about 12.7 GiB of Vulkan model buffers. The benchmark log is `benchmarks/dec4-large-writer.log` under the local ShortForge data directory. The sample verifies that the model runs. Production output still requires the scene, voice and render checks.

For generated video, the official Wan2.2 TI2V-5B command calls for at least 24 GB of VRAM at 720p. LTX Desktop documents NVIDIA CUDA and recommends 24 GB or more on Windows. AMD publishes Windows PyTorch support for the RX 9070 XT, which alone does not validate these video workflows on this machine. The production renderer keeps scripted Blender actions and reusable camera staging. Generative video models were researched and remain untested locally. [Wan2.2 requirements](https://github.com/Wan-Video/Wan2.2) · [LTX Desktop requirements](https://github.com/lightricks/ltx-desktop/blob/main/README.md#system-requirements) · [AMD compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html?fam=radeon&gfx=gfx1201&gpu=amd-radeon-rx-9070-xt)

For object meshes, TripoSR reconstructs one object from a supplied image and reports about 6 GB of VRAM for the default example. Hunyuan3D-2mini lists 6 GB for shape alone and 24.5 GB for the documented shape and texture workflow. Microsoft TRELLIS.2 requires an NVIDIA GPU with at least 24 GB in its own setup. These models produce meshes from images. Character rigging, consistent scene blocking and precise interactions require separate work. ShortForge's installed path uses a local language model to produce bounded shape and color assemblies, then Blender creates the actual geometry. No external mesh model is required for daily production. [TripoSR](https://github.com/VAST-AI-Research/TripoSR#manual-inference) · [Hunyuan3D model zoo](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/docs/source/modelzoo.md) · [TRELLIS.2](https://github.com/microsoft/TRELLIS.2#installation)

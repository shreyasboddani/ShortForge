# Local production benchmarks

The measurements below were made on the Ryzen 7 9800X3D and Radeon RX 9070 XT. Balanced used 1080 × 1920, 30 fps, Blender Eevee with 20 samples and x264.

| Engineering baseline | Runtime | Frame count | TTS and alignment | Blender | Shot encoding | Technical QA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Two Tickets Home | 22.70 s | 679 | 5.77 s | 227.78 s | 9.26 s | 0.51 s |
| Petty Weather | 23.20 s | 696 | 5.23 s | 236.28 s | 8.01 s | 0.47 s |
| The Bell from Yesterday | 22.50 s | 675 | 4.74 s | 235.78 s | 8.68 s | 0.50 s |

The first baseline was re-encoded from cached JPEGs to fix H.264 color range. Its re-encode, assembly and QA elapsed time was 10.19 s. The other two baselines took about 250 s each from empty shot caches.

AMD AMF encoded a 110-frame balanced shot in 0.96 s and produced 4.33 MB. x264 encoded the same source and captions in 1.34 s and produced 3.07 MB. Against the same captioned frames, FFmpeg measured 0.98954 SSIM for AMF and 0.99088 for x264. The settings use different quality controls. x264 remains the default. The 22-shot baseline sample peaked at 4,014 MiB dedicated and 157 MiB shared across the sampled system. CPU utilization peaked at 53% in those samples.

Batch sizes of 1, 3, 5, 10, and 20 are queue inputs. A 20-draft throughput claim requires a representative larger-batch benchmark.

## Cinematic milestone

*The Morning I Hid* took 723.15 seconds on the first balanced pass, including 680.36 seconds in Blender and 13.36 seconds for speech and alignment. The first cut contained 2,754 frames. Replacing shot 8 reduced the film to 90 seconds and finished in 34.28 seconds with 16 shot cache hits. The final MP4 is 55.64 MB. Assembly and QA on the revised pass took 2.07 and 1.20 seconds. Both peaks and quiet intervals passed final QA.

Windows counters sampled during the latter part of the first pass reached 4,350 MiB dedicated and 147 MiB shared across the adapter. The sampled system CPU peak was 46%, and available system memory reached a low of 16,004 MiB. These are observed samples, not whole-run guarantees.

## Five-video native batch

Batch `8e0659c2537b` finished a five-video coastal run at Full HD Fast on the same PC. Recovery from two earlier writer validation failures took 31 minutes, including the remaining generation and all five renders. Each finished cut had the configured Fallen Down MP3, timed subtitles, and an editable caption or description for each destination. The app opened Publish with all five selected. Platform delivery was exercised with simulated responses.

| Draft | Finished runtime | Local render |
| --- | ---: | ---: |
| The Workshop's Secret | 56.5 s | 4:57 |
| The Needle's Debt | 62.0 s | 5:04 |
| The Trophy of No Doors | 59.7 s | 5:12 |
| The Weight of Absence | 71.3 s | 5:46 |
| The Great Bag Swap | 76.1 s | 6:20 |

This measures a recovered run with some stories already written. It is a machine-specific observation. Platform transfer and processing time are additional.

The detailed metro night look rendered a 45-frame Full HD camera and motion sample in 18.94 seconds at 12 Eevee samples while the batch was also running. The measurement includes Blender startup and excludes final encoding. The sample settings and results are under `lookdev/detailed-dec3/metro-motion`.

## Five-world native batch

Batch `a93025421e94` took 31:30 from the native Create button through generation, 70 rendered shots and the editable publishing packet. All five were selected automatically in Publish, with music and timed subtitles. Four scripts used Gemma. The garden script used Qwen after a failed Gemma attempt. This run used the earlier scene finish before the final detailed look and branding pass.

| World | Draft | Duration | Local render |
| --- | --- | ---: | ---: |
| Garden | The Empty Tin | 46.5 s | 3:16 |
| Orbital | The Archive's Toll | 71.5 s | 4:32 |
| Coast | The Compass of Secrets | 77.8 s | 5:57 |
| Alpine | The Seed of Survival | 74.7 s | 4:48 |
| Metro | The Ticket's Toll | 40.8 s | 3:02 |

The final detailed metro night sample rendered 45 frames at Full HD Fast with textured facades, separate light pools, sky and foreground detail. It took about 26 seconds including Blender startup while the batch was running. All five actual films used the supplied track. Network delivery to YouTube and Instagram remains unmeasured.

## 110-second authored calibration

The *Hold It for Me* render used 24 shots, four sets, Full HD Fast at 12 Eevee samples and x264. The final render pass took 20:03, including watermark composition and technical verification. A local Ollama writing test shared the GPU during rendering. The MP4 contains 3,300 frames at 30 fps and 106 timed caption cues. The H.264/AAC cut passed FFmpeg QA and decoded and sought to the closing scene in the native Qt player. Run `./shortforge.ps1 show 256aa2a3efee` on this machine to inspect that run. A current five-video full-resolution benchmark is still pending.

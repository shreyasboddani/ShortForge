# Classic cloud direction and Blender review · December 12, 2026

Base `e973dcb7bb76959c27aadfc29bd5fd9783ec6d3a` was current on origin/main. This pass targets Classic v2 JSON. It does not migrate old jobs, change approvals, update accounts or publish. Restart Studio to use the checkout. Use Cloud + Local → Copy Batch Prompt for a new draft. The clipboard now includes up to 20 recent Classic titles and premises from the last 100 jobs, so review that text before sharing it. No scripts, credentials or file paths are read into that list. Existing cloud chats can also use Copy Update Prompt. Importing older JSON preserves its prose, including weaknesses.

## What was repeating

Batch 07 had 18 finished videos and two duration failures at 106.2 and 106.8 seconds against a 108-second minimum. I sampled frames throughout all 18 and inspected scripts, scene cues and compiled shots. The comparison used local reference samples from the birthday and footprints stories. Their strongest device was a visible event that lets viewers predict the rule, followed by an exception that changes a relationship. In the batch, even scenes about making art or exchanging a keepsake often directed someone to point. Cinematography, colors and intros made unrelated stories feel like one template.

| Measure | Earlier | Restaged |
|---|---:|---:|
| Batch 07 pointing shots | 432/780 compiled | 47/781 |
| Batch 07 dawn lighting | 751/780 | 65/781 |
| Batch 07 first camera | 20 wide | 6 low, 5 overhead, 4 left, 4 two, 1 insert |
| Batch 08 pointing | 526/841 source cues | 30/780 compiled |

The last row compares different stages. Source beats and rendered shots need not correspond one to one. The original Batch 07 JSON had 490 pointing cues out of 844. All 20 stories introduced the lead with “My name is” in line two. The new brief asks for a personal exception there and a relationship with stakes by line three. No existing audio was rewritten. Reducing a gesture count does not measure story quality.

## Implementation

- `cloud_story.py`, `desktop.py` and `CLOUD_MASTER_PROMPT.md` add the batch comparison, recent-premise exclusions, outfit and beat contracts, continuity notes and a higher duration target. Keep the actual runtime gate. Split a two-object exchange into separate images. Keep the original spoken words. History influences casting and opening angles.
- `cloud_direction.py` interprets action, evidence and ownership before general coverage repairs. Read changes to each person's label independently, prefer an explicit owner, carry values to subsequent shots and accept exact reveal words. `writer.py` and `checks.py` preserve the actor during reframing. `story.py` validates the new fields and handles prop recipes and colors.
- `media.py` passes aligned words to Blender. `blender/rules.py` keys label visibility and spaces moving prints by distance. `blender/journey.py` adds distinct wardrobes and reactions, staggered lanes, shared travel, conversation cameras, word-timed cuts, hand contact, a chalk slate and more readable flat props. `blender/kit.py` adds setting-specific structures and landmarks. `sound.py` lowers captions for close detail and hand contact.

## Evidence and limits

167 unit tests passed with the existing runtime (`python -m unittest discover -s tests`). Both 20-story files passed coverage and visual preflight with unchanged normalized speech. This was an isolated compile with local art generation disabled to measure staging separately. Selected previews reused saved set art. No fresh full-length voice or model generation, no 40-film render, no performance or retention claims.

Local evidence under `%LOCALAPPDATA%\ShortForge\validation\cloud-quality\` stays outside Git.

- `review-sample\evidence.mp4` and `motion.jpg` in that directory show five nonconsecutive shots of The Wrong Laugh (1, 4, 10, 27, 37). Original cached voice, mix and word times, new captions. Blender 5.2.2, 629 frames, about 102 seconds for the initial render, then a 22-second drawing revision. 432 × 768, 30 fps, 20.967 s H.264/AAC. FFmpeg and ShortForge QA passed without warnings, black intervals, detected freezes or silence gaps. The smiling face appears in strokes. Ava keeps 0 while Mia advances from 48 to 49 and 50. This montage tests specific events, not story pacing.
- `jobs\000000000700\preview\preview.jpg` is The Wrong Laugh. Replace the last three digits with 702 for The Missing Ticket, 706 for The Orange Steps and 800 for The Missing Goals. Inspected stills via `shortforge.py preview` and the isolated job's technical result via `shortforge.py show`.
- The ticket and footprint checks exposed missed details. The static trail is now visible on the opening floor. A moving trail can still hide behind the walker. Small items may disappear into a grip. Late frames in shots 26 and 36 now show the ticket, Mom's 12 and the lead's gold 1. The ticket story still needs a real scanner interaction. A camera move cannot create an absent third actor. Some rooms share shelf and wall geometry, and some reactions remain stiff. Numeric inference covers common patterns and spoken zero through ninety-nine. Ambiguous speakers, bystanders and arithmetic need explicit cues and review. No automated check establishes that every line matches its frame.

## Research and next experiments

1. [YouTube's creator discussion](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/) emphasizes a first-second hook and short dramatic units. In a new film show a consequential rule immediately, let the viewer make a wrong prediction, then show what the character does about it. Keep the series opening but vary conflict, motive, route and payoff. Compare first-shot comprehension with the sound off.
2. I sampled walkthrough footage and transcript sections from [In This Town](https://www.youtube.com/watch?v=Au2QRZARddI) and [What If Animator](https://www.youtube.com/watch?v=gR6hWp8y09M). Apply the practical steps of checking boards, timing camera changes to speech and inspecting obstructions early. The [shot design skill](https://github.com/nolanx-ai/nolanx.ai/blob/main/skills/storyboard-shot-design/SKILL.md) and [continuity skill](https://github.com/jerrymama123/storyboard-continuity-guard-skill/blob/main/SKILL.md) were reference material only. Each new angle should reveal evidence, change perspective or show a response. Preserve screen direction and object ownership across it.
3. Next engineering priorities are a frame-level visibility check for hands, labels and floor evidence, reusable two-person interactions with surfaces, and a separate supporting actor for named third parties. Check pose and object contacts before increasing resolution. Compare the visual sequence of a proposed episode against recent opening, middle and ending frames.
4. [YouTube's discovery guidance](https://support.google.com/youtube/answer/11914225?co=YOUTUBE._YTVideoType%3Dshorts&hl=en) discusses viewer choice, average duration, percentage watched and satisfaction. For similarly long episodes compare stayed-to-watch, first loss of viewers, retention at the reveal, average percentage viewed and reactions per engaged view. Test one creative change at a time. For search or browse compare title and cover click-through separately from feed behavior. No channel analytics were examined. [Monetization policy](https://support.google.com/youtube/answer/1311392?hl=en) warns about repetitive mass-produced work. Different costumes alone do not resolve that risk. Review for genuinely different narratives before approving a film.

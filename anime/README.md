# Authoring a universe

1. Run `python tools/anime_profiles.py new school_festival` with a fresh lowercase ID. Work on the draft outside universes until it validates. See anime_universe.py for types.
2. Read the original work and official guides first. Cross-check translations and ranks with a reputable reference. Paraphrase. Record exact editions or real URLs and what they support. Mark unresolved facts in RESEARCH_TODO.md. Keep uncertain profiles draft. Reviewed needs two distinct primary, official or wiki citations and depth ≥70. Only a person checking the complete profile should mark verified.
3. Write testable hard rules, limits and counters before terminology. Separate ordinary applications, possible original abilities and invented threats from canon facts. In powerless worlds use skills or roles and visible label marks.
4. Define institutions, everyday life, six causal sets and original silhouettes. Give each outfit a renderer equivalent. Use original props, local colours, motivated light and a readable landmark. Composition matters more than asking a 3D rig for linework.
5. Add legal counters, at least three different arcs, a denial list with twelve character names including short forms, six specific moves or items and combination exclusions. Avoid late revelations. Finish with tone, content limits and spoiler policy. Avoid generic repeated prose.
6. Keep IDs stable. Increment version after a change. Save as UTF-8 LF under universes/<id>.json, maximum 24 KiB. Preserve previously rendered jobs.
7. Run `python tools/anime_profiles.py check <id>`, then `score`, `dupes`, `packet <id> --level 1` and `index` with the same tool. Read the packet and inspect the suggested vocabulary. Restart Studio after changing profiles. L0 is a summary, L1 is the writer context, L2 is for research.
8. Inspect the finished footage. Depth measures coverage, never factual verification. Keep any draft on manual review. Rights, music, captions and thumbnails require human checks.

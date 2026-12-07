# ShortForge Studio

Read `docs/HANDOFF.md` and `docs/BUILD_STATUS.md` first. Open the reference analysis only for visual or editorial decisions. Keep the original reference media, derived reference assets, model weights, renders, and runtime state outside Git. Run `python -m unittest discover -s tests` after code changes and validate actual video outputs with `shortforge.py`.

Work in the existing Ponytail full mode. Preserve the offline story-to-MP4 path, independent render stages, strict data manifests, local-only review, and explicit approval before export. Follow `docs/CONTENT_STYLE_GUIDE.md` for new episodes. Use the cinematic blocking manifest for new work and keep soundtrack sources outside Git. Keep setup and benchmarks reproducible. Update the handoff after meaningful milestones.

The project skill `.claude/skills/shortforge-studio/SKILL.md` (mirrored in `.agents/skills/shortforge-studio/`) explains the story-first writer, Blender staging, the quality bar and how to verify a render. Keep both copies identical when you edit it.

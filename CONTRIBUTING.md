# Contributing to Deterministic Reels Studio

Contributions are welcome for new deterministic motion primitives, scene templates, procedural SFX voices, or video analysis metrics.

## Rules
1. **Strict determinism:** Never introduce `Date.now()`, `performance.now()`, `requestAnimationFrame` clocks, or unseeded `Math.random()` in `lib/motion.js` or scenes.
2. **Zero hardcoded local paths:** Resolve external binaries (`ffmpeg`, `ffprobe`) via `PATH` or environment variables (`FFMPEG_BIN`, `FFPROBE_BIN`).
3. **Tests required:** Run both `npm test` and `python -m unittest discover -s tests -v` before opening a PR.

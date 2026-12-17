# Deterministic Reels Studio

**Pure `frame(t)` motion graphics & vertical video studio powered by analytical spring physics, Playwright Chromium (WebGL2), FFmpeg `image2pipe`, timestamped QA contact sheets, and zero-dependency procedural SFX.**

## Why Deterministic `frame(t)`?

Traditional browser recordings (`requestAnimationFrame`, `Date.now()`, screen capture) suffer from dropped frames, timing jitter, and non-reproducible renders—especially when coding agents iterate on motion graphics.

In **Deterministic Reels Studio**, every scene exposes one pure contract:

```js
window.SCENE = {
  duration: 4.0,
  fps: 30,
  width: 1080,
  height: 1920,
  frame(t) { /* pure function of timestamp t in seconds */ }
};
window.READY = true;
```

Calling `frame(1.5)` always produces the exact same pixels on any machine, making headless rendering, visual contact-sheet QA, and agent-driven iteration fast and reproducible.

## Included Tools

| Component | Path | Purpose |
|---|---|---|
| Deterministic Physics | `lib/motion.js` | Closed-form damped `spring`, `easeOutExpo`, `easeInOutCubic`, Mulberry32 seeded `rng`, organic `noise`, `stagger` |
| Frame Renderer | `tools/render.mjs` | Loopback HTTP server + Playwright WebGL2 + FFmpeg `image2pipe` (`--still`, `--scale`, `--fps`, `--from`, `--to`) |
| Visual QA Sheet | `tools/contact-sheet.mjs` | Extracts 1 frame every `0.4s` into a timestamped `5x4` contact sheet for rapid human or AI vision QA |
| Procedural SFX | `tools/sfx.py` | Zero-pip Python synth (`click`, `whoosh`, `thud`, `sub`) synced to `events.json` + optional `--voice` FFmpeg mux |
| Video Analyzer | `tools/analyze_video.py` | Extracts duration, resolution, FPS, scene cuts, cadence, hex palette, saturated accents, LUFS, and BPM via FFmpeg |
| Demo Scene | `scenes/demo-card/` | Brand-free 9:16 motion card + `events.json` ready to render |

## Quickstart

### Prerequisites
- **Node.js 20+** and **Python 3.10+**
- **FFmpeg / FFprobe** available on `PATH` (or via `FFMPEG_BIN` / `FFPROBE_BIN`)

```bash
npm install
npx playwright-core install chromium

# 1. Render a single keyframe still at t = 1.5s
node tools/render.mjs demo-card --still 1.5

# 2. Render a fast half-res preview MP4
node tools/render.mjs demo-card --scale 0.5 --fps 30

# 3. Generate a timestamped QA contact sheet
node tools/contact-sheet.mjs output/demo-card/preview.mp4

# 4. Synthesize exact-frame SFX and mux into the video
python tools/sfx.py --video output/demo-card/preview.mp4 \
                    --events scenes/demo-card/events.json \
                    --output output/demo-card/preview_sfx.mp4

# 5. Analyze any reference video's rhythm, palette, and tempo
python tools/analyze_video.py output/demo-card/preview_sfx.mp4 --json
```

## Running Tests

```bash
npm test
python -m unittest discover -s tests -v
```

## License

MIT License — see [LICENSE](LICENSE).

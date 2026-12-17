"""Procedural exact-frame SFX synthesizer and FFmpeg audio muxer.

Synthesizes clean deterministic sound effects (click, whoosh, thud, sub) synced
to exact timestamps in an events.json file and muxes them into an MP4 with an
optional voiceover track. Zero third-party Python dependencies (stdlib + FFmpeg).

Usage:
  python tools/sfx.py --video output/demo/preview.mp4 --events scenes/demo-card/events.json --output output/demo/final_audio.mp4 [--voice voice.wav]

Example events.json:
  [
    {"t": 0.15, "type": "whoosh", "vol": 0.45},
    {"t": 0.85, "type": "thud",   "vol": 0.65},
    {"t": 2.10, "type": "click",  "vol": 0.55},
    {"t": 3.40, "type": "sub",    "vol": 0.70}
  ]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

SAMPLE_RATE = 48_000


def resolve_bin(name: str) -> str:
    env_key = f"{name.upper()}_BIN"
    if os.environ.get(env_key):
        return os.environ[env_key]
    found = shutil.which(name)
    return found if found else name


def _lcg(seed: int = 42):
    s = seed
    while True:
        s = (1664525 * s + 1013904223) & 0xFFFFFFFF
        yield (s / 2147483648.0) - 1.0


def synth_event(kind: str, vol: float = 0.6) -> list[float]:
    """Deterministically synthesize a mono float [-1, 1] waveform for an SFX event."""
    gen = _lcg(101)
    out: list[float] = []
    if kind == "click":
        n = int(SAMPLE_RATE * 0.04)
        for i in range(n):
            t = i / SAMPLE_RATE
            env = math.exp(-t * 140.0)
            sig = math.sin(2 * math.pi * (2400 - 1800 * (t / 0.04)) * t) * 0.6 + next(gen) * 0.4
            out.append(sig * env * vol)
    elif kind == "whoosh":
        n = int(SAMPLE_RATE * 0.28)
        prev = 0.0
        for i in range(n):
            u = i / n
            env = math.sin(math.pi * u) ** 1.6
            alpha = 0.04 + 0.22 * math.sin(math.pi * u)
            prev = prev + alpha * (next(gen) - prev)
            out.append(prev * env * vol * 1.4)
    elif kind == "thud":
        n = int(SAMPLE_RATE * 0.18)
        for i in range(n):
            t = i / SAMPLE_RATE
            env = math.exp(-t * 28.0)
            freq = 135.0 * math.exp(-t * 14.0) + 48.0
            sig = math.sin(2 * math.pi * freq * t) * 0.85 + next(gen) * math.exp(-t * 95.0) * 0.25
            out.append(sig * env * vol)
    else:  # "sub"
        n = int(SAMPLE_RATE * 0.55)
        for i in range(n):
            t = i / SAMPLE_RATE
            env = min(1.0, t / 0.015) * math.exp(-t * 5.2)
            sig = math.sin(2 * math.pi * 65.0 * t) * 0.75 + math.sin(2 * math.pi * 130.0 * t) * 0.25
            out.append(sig * env * vol)
    return out


def render_sfx_track(events: list[dict[str, Any]], duration_sec: float, out_wav: Path) -> Path:
    """Mix a list of timed events into a 16-bit 48 kHz mono WAV file."""
    n_total = max(1, int(math.ceil(duration_sec * SAMPLE_RATE)))
    buf = [0.0] * n_total
    for ev in events:
        idx0 = int(round(float(ev["t"]) * SAMPLE_RATE))
        wave_ev = synth_event(str(ev.get("type", "click")), float(ev.get("vol", 0.55)))
        for k, sample in enumerate(wave_ev):
            pos = idx0 + k
            if 0 <= pos < n_total:
                buf[pos] += sample

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        pcm = bytearray()
        for sample in buf:
            clamped = max(-1.0, min(1.0, sample))
            pcm.extend(struct.pack("<h", int(clamped * 32767)))
        w.writeframes(pcm)
    return out_wav


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize exact-frame SFX and mux into MP4.")
    parser.add_argument("--video", required=True, help="Input silent MP4")
    parser.add_argument("--events", required=True, help="JSON list of {t, type, vol} events")
    parser.add_argument("--output", required=True, help="Output MP4 with audio")
    parser.add_argument("--voice", default=None, help="Optional voiceover WAV/MP3 track")
    args = parser.parse_args()

    dur = float(
        subprocess.check_output(
            [
                resolve_bin("ffprobe"),
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                args.video,
            ],
            text=True,
        ).strip()
    )

    events = json.loads(Path(args.events).read_text(encoding="utf-8"))
    sfx_wav = Path(args.output).with_suffix(".sfx.wav")
    render_sfx_track(events, dur, sfx_wav)

    if args.voice:
        subprocess.run(
            [
                resolve_bin("ffmpeg"), "-y", "-v", "error",
                "-i", args.video, "-i", args.voice, "-i", str(sfx_wav),
                "-filter_complex",
                "[1:a]volume=1.0[v];[2:a]volume=0.40[s];[v][s]amix=inputs=2:duration=first:dropout_transition=0[a]",
                "-map", "0:v:0", "-map", "[a]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                args.output,
            ],
            check=True,
        )
    else:
        subprocess.run(
            [
                resolve_bin("ffmpeg"), "-y", "-v", "error",
                "-i", args.video, "-i", str(sfx_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                args.output,
            ],
            check=True,
        )
    sfx_wav.unlink(missing_ok=True)
    print(f"OK audio/SFX muxed ({len(events)} events): {args.output}")


if __name__ == "__main__":
    main()

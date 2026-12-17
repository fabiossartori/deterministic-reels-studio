"""Quantitative video analyzer for style deconstruction (zero pip dependencies).

Measures duration, resolution, FPS, scene-cut timestamps, cutting cadence,
dominant hex palette, saturated accent colors, EBU R128 loudness (LUFS),
and onset autocorrelation BPM estimate using only Python stdlib + FFmpeg.

Usage:
  python tools/analyze_video.py path/to/reference.mp4 [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from typing import Any


def resolve_bin(name: str) -> str:
    env_key = f"{name.upper()}_BIN"
    if os.environ.get(env_key):
        return os.environ[env_key]
    found = shutil.which(name)
    return found if found else name


def _run_text(args: list[str]) -> str:
    cmd = [resolve_bin(args[0])] + args[1:]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return res.stdout + res.stderr


def probe_info(video: str) -> dict[str, Any]:
    out = _run_text(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate:format=duration",
            "-of", "json", video,
        ]
    )
    data = json.loads(out)
    num, den = data["streams"][0]["r_frame_rate"].split("/")
    return {
        "duration_s": round(float(data["format"]["duration"]), 2),
        "width": int(data["streams"][0]["width"]),
        "height": int(data["streams"][0]["height"]),
        "fps": round(int(num) / int(den), 2),
    }


def detect_cuts(video: str, threshold: float = 0.25) -> list[float]:
    out = _run_text(
        [
            "ffmpeg", "-hide_banner", "-i", video, "-an",
            "-vf", f"select='gt(scene,{threshold})',showinfo",
            "-f", "null", "-",
        ]
    )
    return [round(float(t), 2) for t in re.findall(r"pts_time:([\d.]+)", out)]


def extract_accent_colors_from_rgb(raw: bytes, top_n: int = 3) -> list[str]:
    """Identify saturated accent colors from packed RGB24 pixel bytes."""
    buckets: dict[tuple[int, int, int], list[int]] = {}
    for i in range(0, len(raw) - 2, 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        mx, mn = max(r, g, b), min(r, g, b)
        if mx < 120 or (mx - mn) / mx < 0.45:
            continue
        key = (r >> 5, g >> 5, b >> 5)
        acc = buckets.setdefault(key, [0, 0, 0, 0])
        acc[0] += r
        acc[1] += g
        acc[2] += b
        acc[3] += 1
    top = sorted(buckets.values(), key=lambda s: -s[3])[:top_n]
    return ["#%02X%02X%02X" % (s[0] // s[3], s[1] // s[3], s[2] // s[3]) for s in top]


def extract_palette(video: str, colors: int = 8) -> list[str]:
    raw = subprocess.run(
        [
            resolve_bin("ffmpeg"), "-v", "error", "-i", video,
            "-vf", f"fps=2,scale=160:-1,palettegen=max_colors={colors}:reserve_transparent=0:stats_mode=full",
            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        capture_output=True,
    ).stdout
    pixels = [raw[i : i + 3] for i in range(0, len(raw) - 2, 3)]
    counts = Counter(pixels)
    return ["#%02X%02X%02X" % tuple(c) for c, n in counts.items() if n < 64][:colors] or [
        "#%02X%02X%02X" % tuple(c) for c in counts
    ][:colors]


def extract_accents(video: str, top_n: int = 3) -> list[str]:
    raw = subprocess.run(
        [
            resolve_bin("ffmpeg"), "-v", "error", "-i", video,
            "-vf", "fps=2,scale=96:-1",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        capture_output=True,
    ).stdout
    return extract_accent_colors_from_rgb(raw, top_n=top_n)


def measure_lufs(video: str) -> str:
    out = _run_text(["ffmpeg", "-hide_banner", "-i", video, "-vn", "-af", "ebur128", "-f", "null", "-"])
    matches = re.findall(r"I:\s+(-?[\d.]+) LUFS", out)
    return f"{matches[-1]} LUFS" if matches else "no audio"


def estimate_bpm_from_pcm(raw: bytes) -> int | None:
    """Estimate tempo (60-180 BPM) from 8 kHz mono s16le PCM via normalized onset autocorrelation."""
    if len(raw) < 16_000:
        return None
    samples = memoryview(raw).cast("h")
    step = 80  # 10 ms at 8 kHz
    env = [sum(abs(x) for x in samples[i : i + step]) for i in range(0, len(samples) - step, step)]
    flux = [max(0.0, env[i] - env[i - 1]) for i in range(1, len(env))]
    if not flux:
        return None
    mean = sum(flux) / len(flux)
    centered = [x - mean for x in flux]
    best_lag, best_score = 0, -1e30
    n = len(centered)
    for lag in range(int(6000 / 180), int(6000 / 60) + 1):
        overlap = n - lag
        if overlap <= 0:
            continue
        score = sum(centered[i] * centered[i + lag] for i in range(overlap)) / overlap
        if score > best_score:
            best_lag, best_score = lag, score
    return round(6000 / best_lag) if best_lag > 0 else None


def estimate_bpm(video: str) -> str:
    raw = subprocess.run(
        [
            resolve_bin("ffmpeg"), "-v", "error", "-i", video, "-vn",
            "-ac", "1", "-ar", "8000",
            "-af", "highpass=f=40,lowpass=f=4000",
            "-f", "s16le", "-",
        ],
        capture_output=True,
    ).stdout
    bpm_val = estimate_bpm_from_pcm(raw)
    return f"~{bpm_val} BPM" if bpm_val is not None else "no audio"


def analyze(video: str) -> dict[str, Any]:
    meta = probe_info(video)
    cuts = detect_cuts(video)
    cadence = round(len(cuts) / meta["duration_s"], 2) if cuts and meta["duration_s"] > 0 else 0.0
    return {
        **meta,
        "cuts": cuts,
        "cuts_per_second": cadence,
        "palette": extract_palette(video),
        "accents": extract_accents(video),
        "loudness": measure_lufs(video),
        "bpm": estimate_bpm(video),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract quantitative visual/audio style metrics from a video.")
    parser.add_argument("video", help="Path to video file")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    result = analyze(args.video)
    if args.json:
        print(json.dumps(result, indent=2))
        return

    print(f"Duration: {result['duration_s']}s | {result['width']}x{result['height']} | {result['fps']} fps")
    print(f"Cuts ({len(result['cuts'])}): {', '.join(f'{t:.2f}s' for t in result['cuts'])}")
    print(f"Cadence:  {result['cuts_per_second']} cuts/s")
    print(f"Palette:  {' '.join(result['palette'])}")
    print(f"Accents:  {' '.join(result['accents']) or 'none'}")
    print(f"Loudness: {result['loudness']}")
    print(f"Tempo:    {result['bpm']}")


if __name__ == "__main__":
    main()

"""Unit tests for procedural SFX synthesis and video analysis helpers."""

from __future__ import annotations

import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import analyze_video  # noqa: E402
import sfx  # noqa: E402


class SfxTests(unittest.TestCase):
    def test_synth_is_deterministic_and_non_empty(self) -> None:
        for kind in ("click", "whoosh", "thud", "sub"):
            w1 = sfx.synth_event(kind, 0.6)
            w2 = sfx.synth_event(kind, 0.6)
            self.assertGreater(len(w1), 100)
            self.assertEqual(w1, w2)
            self.assertTrue(all(abs(x) <= 2.0 for x in w1))

    def test_render_sfx_track_writes_valid_wav(self) -> None:
        events = [
            {"t": 0.1, "type": "click", "vol": 0.5},
            {"t": 0.5, "type": "thud", "vol": 0.7},
        ]
        with tempfile.TemporaryDirectory() as td:
            wav_path = Path(td) / "out.wav"
            sfx.render_sfx_track(events, duration_sec=1.2, out_wav=wav_path)
            self.assertTrue(wav_path.exists())
            with wave.open(str(wav_path), "rb") as w:
                self.assertEqual(w.getnchannels(), 1)
                self.assertEqual(w.getsampwidth(), 2)
                self.assertEqual(w.getframerate(), sfx.SAMPLE_RATE)
                self.assertGreaterEqual(w.getnframes(), int(1.2 * sfx.SAMPLE_RATE))


class VideoAnalysisHelperTests(unittest.TestCase):
    def test_accent_color_extraction_ignores_grays(self) -> None:
        raw = bytearray()
        for _ in range(10):
            raw.extend([128, 128, 128])
        for _ in range(5):
            raw.extend([220, 30, 30])
        for _ in range(3):
            raw.extend([20, 210, 220])
        accents = analyze_video.extract_accent_colors_from_rgb(bytes(raw), top_n=2)
        self.assertEqual(len(accents), 2)
        self.assertEqual(accents[0], "#DC1E1E")
        self.assertEqual(accents[1], "#14D2DC")

    def test_bpm_estimator_detects_120_bpm_pulse(self) -> None:
        sr = 8000
        total_samples = sr * 4
        pcm = bytearray()
        for i in range(total_samples):
            t = i / sr
            in_beat = (t % 0.5) < 0.04
            amp = 24000 if in_beat else 0
            val = int(amp * math.sin(2 * math.pi * 200 * t))
            pcm.extend(struct.pack("<h", val))
        bpm = analyze_video.estimate_bpm_from_pcm(bytes(pcm))
        self.assertIsNotNone(bpm)
        self.assertTrue(116 <= bpm <= 124, f"Expected ~120 BPM, got {bpm}")


if __name__ == "__main__":
    unittest.main()

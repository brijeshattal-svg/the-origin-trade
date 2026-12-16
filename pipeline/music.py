"""Zero-copyright procedural ambient underscore for spice-trade narration."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np


def generate_ambient_bed(duration_sec: float, out_wav: Path, sample_rate: int = 44100) -> Path:
    """Synthesize a warm, non-copyrighted D-minor/drone ambient music bed."""
    total_samples = int((duration_sec + 1.0) * sample_rate)
    t = np.linspace(0.0, duration_sec + 1.0, total_samples, endpoint=False, dtype=np.float32)

    # Warm tanpura/cinematic fifths drone (D2, A2, D3, F3, A3) with slow breathing LFO
    lfo1 = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.12 * t)
    lfo2 = 0.60 + 0.40 * np.sin(2.0 * np.pi * 0.08 * t + 1.3)
    pulse = 0.78 + 0.22 * np.sin(2.0 * np.pi * 1.25 * t)

    bed = (
        0.35 * np.sin(2.0 * np.pi * 73.42 * t) * lfo1
        + 0.25 * np.sin(2.0 * np.pi * 110.00 * t) * lfo2
        + 0.18 * np.sin(2.0 * np.pi * 146.83 * t) * pulse
        + 0.12 * np.sin(2.0 * np.pi * 174.61 * t) * lfo1
        + 0.10 * np.sin(2.0 * np.pi * 220.00 * t) * lfo2
    )

    # Smooth fade-in (1.0s) and fade-out (1.5s)
    fade_in_n = min(int(1.0 * sample_rate), total_samples // 4)
    fade_out_n = min(int(1.5 * sample_rate), total_samples // 4)
    if fade_in_n > 0:
        bed[:fade_in_n] *= np.linspace(0.0, 1.0, fade_in_n, dtype=np.float32)
    if fade_out_n > 0:
        bed[-fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    # Normalize softly so downstream ffmpeg mixing has predictable headroom
    peak = float(np.max(np.abs(bed))) or 1.0
    bed = (bed / peak) * 0.45

    stereo = np.column_stack([bed, bed])
    pcm16 = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())

    return out_wav

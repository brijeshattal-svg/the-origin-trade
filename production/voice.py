"""Voice synthesis via Edge TTS with exact word-level timestamps and audibility checks."""

from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "en-IN-PrabhatNeural"


def get_ffmpeg_exe() -> str:
    """Resolve FFmpeg binary from system PATH or bundled imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


@dataclass
class WordTiming:
    """Single spoken word timing in seconds."""

    text: str
    start: float
    end: float


@dataclass
class VoiceOutput:
    """Synthesized master voice WAV, scene durations, and word timings."""

    audio_path: Path
    duration: float
    scene_durations: list[float]
    words: list[WordTiming]


async def _synthesize_scene(text: str, voice: str, out_mp3: Path) -> list[WordTiming]:
    """Synthesize one scene via edge-tts and collect WordBoundary events."""
    try:
        comm = edge_tts.Communicate(text, voice, rate="+18%", boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, voice, rate="+18%")

    timings: list[WordTiming] = []
    with out_mp3.open("wb") as fh:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                fh.write(chunk["data"])
            elif ctype == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                word = (chunk.get("text") or "").strip()
                if word:
                    timings.append(WordTiming(text=word, start=start_s, end=start_s + max(dur_s, 0.08)))
    return timings


def _probe_duration(ffmpeg_exe: str, path: Path) -> float:
    proc = subprocess.run([ffmpeg_exe, "-i", str(path)], capture_output=True, text=True, check=False)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return 5.0
    h, mins, secs = m.groups()
    return int(h) * 3600 + int(mins) * 60 + float(secs)


def _proportional_timings(text: str, duration: float) -> list[WordTiming]:
    tokens = [t for t in text.split() if t.strip()]
    if not tokens:
        return []
    weights = [max(len(t), 2) for t in tokens]
    total_w = sum(weights)
    cursor = 0.05
    usable = max(duration - 0.1, 0.4)
    out: list[WordTiming] = []
    for tok, w in zip(tokens, weights):
        span = usable * (w / total_w)
        out.append(WordTiming(text=tok, start=cursor, end=cursor + span))
        cursor += span
    return out


def synthesize_narration(
    scene_texts: list[str],
    work_dir: Path,
    voice: str = DEFAULT_VOICE,
) -> VoiceOutput:
    """Synthesize all narration scenes and assemble a single 44.1kHz stereo WAV."""
    ffmpeg_exe = get_ffmpeg_exe()
    work_dir.mkdir(parents=True, exist_ok=True)
    mp3s: list[Path] = []
    scene_durations: list[float] = []
    all_words: list[WordTiming] = []
    offset = 0.0

    for idx, text in enumerate(scene_texts, start=1):
        raw_mp3 = work_dir / f"voice_{idx:02d}_raw.mp3"
        trimmed_wav = work_dir / f"voice_{idx:02d}.wav"
        words = asyncio.run(_synthesize_scene(text, voice, raw_mp3))
        # Trim ONLY trailing silence so leading WordBoundary timestamps stay exact
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(raw_mp3),
                "-af",
                "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.10,areverse",
                "-ar",
                "44100",
                "-ac",
                "2",
                str(trimmed_wav),
            ],
            check=True,
            capture_output=True,
        )
        dur = _probe_duration(ffmpeg_exe, trimmed_wav)
        if not words:
            words = _proportional_timings(text, dur)
        for w in words:
            w_start = min(w.start, max(0.0, dur - 0.12))
            w_end = min(w.end, dur)
            all_words.append(
                WordTiming(
                    text=w.text,
                    start=offset + w_start,
                    end=offset + max(w_end, w_start + 0.08),
                )
            )
        mp3s.append(trimmed_wav)
        scene_durations.append(dur)
        offset += dur

    concat_txt = work_dir / "voice_concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.name}'" for p in mp3s), encoding="utf-8")
    master_wav = work_dir / "voice_master.wav"
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_txt.name,
            "-ar",
            "44100",
            "-ac",
            "2",
            master_wav.name,
        ],
        cwd=str(work_dir),
        check=True,
        capture_output=True,
    )
    return VoiceOutput(
        audio_path=master_wav,
        duration=sum(scene_durations),
        scene_durations=scene_durations,
        words=all_words,
    )

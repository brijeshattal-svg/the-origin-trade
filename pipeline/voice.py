"""Free natural narration + word-level timestamps using edge-tts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

import edge_tts

from .config import DEFAULT_VOICE


@dataclass
class WordTiming:
    """Single spoken word timing in seconds."""

    text: str
    start: float
    end: float


@dataclass
class VoiceTrack:
    """Generated voiceover file, total duration, and word timings."""

    audio_path: Path
    duration: float
    words: list[WordTiming]
    beat_durations: list[float]


async def _synthesize_chunk(text: str, voice: str, out_mp3: Path) -> list[WordTiming]:
    """Synthesize a single beat and capture WordBoundary events."""
    try:
        comm = edge_tts.Communicate(text, voice, rate="+4%", boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, voice, rate="+4%")

    timings: list[WordTiming] = []
    with out_mp3.open("wb") as audio_file:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                word = (chunk.get("text") or "").strip()
                if word:
                    timings.append(WordTiming(text=word, start=start_s, end=start_s + max(dur_s, 0.08)))
    return timings


def _probe_duration_seconds(ffmpeg_exe: str, media_path: Path) -> float:
    """Extract duration in seconds from ffmpeg stderr output."""
    import re
    import subprocess

    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(media_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not match:
        return 5.0
    hours, mins, secs = match.groups()
    return int(hours) * 3600 + int(mins) * 60 + float(secs)


def _fallback_word_timings(text: str, duration: float) -> list[WordTiming]:
    """Proportional fallback if WordBoundary events are unavailable."""
    tokens = [t for t in text.split() if t.strip()]
    if not tokens:
        return []
    weights = [max(len(t), 2) for t in tokens]
    total_w = sum(weights)
    cursor = 0.05
    usable = max(duration - 0.1, 0.5)
    result: list[WordTiming] = []
    for tok, w in zip(tokens, weights):
        span = usable * (w / total_w)
        result.append(WordTiming(text=tok, start=cursor, end=cursor + span))
        cursor += span
    return result


def generate_voice_beats(
    beat_texts: list[str],
    work_dir: Path,
    ffmpeg_exe: str,
    voice: str = DEFAULT_VOICE,
) -> VoiceTrack:
    """Synthesize each story beat cleanly so visual cuts match exact voice cadence."""
    import subprocess

    work_dir.mkdir(parents=True, exist_ok=True)
    beat_mp3s: list[Path] = []
    beat_durations: list[float] = []
    all_words: list[WordTiming] = []
    timeline_offset = 0.0

    for idx, text in enumerate(beat_texts, start=1):
        beat_path = work_dir / f"beat_{idx:02d}.mp3"
        words = asyncio.run(_synthesize_chunk(text, voice, beat_path))
        dur = _probe_duration_seconds(ffmpeg_exe, beat_path)
        if not words:
            words = _fallback_word_timings(text, dur)
        for w in words:
            all_words.append(
                WordTiming(
                    text=w.text,
                    start=timeline_offset + w.start,
                    end=min(timeline_offset + w.end, timeline_offset + dur),
                )
            )
        beat_mp3s.append(beat_path)
        beat_durations.append(dur)
        timeline_offset += dur

    # Concatenate beat MP3s into one master voice WAV for glitch-free audio mixing
    concat_list = work_dir / "voice_concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.name}'" for p in beat_mp3s),
        encoding="utf-8",
    )
    master_voice = work_dir / "voice_master.wav"
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_list.name,
            "-ar",
            "44100",
            "-ac",
            "2",
            master_voice.name,
        ],
        cwd=str(work_dir),
        check=True,
        capture_output=True,
    )

    total_duration = sum(beat_durations)
    return VoiceTrack(
        audio_path=master_voice,
        duration=total_duration,
        words=all_words,
        beat_durations=beat_durations,
    )

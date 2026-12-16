"""Burned-in ASS captions + SRT/transcript export in OriginTrade Charcoal/Ivory/Turmeric styling."""

from __future__ import annotations

import os
from pathlib import Path

from .voice import WordTiming

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920


def _ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100)))
    cs = cs_total % 100
    s_total = cs_total // 100
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    ms = ms_total % 1000
    s_total = ms_total // 1000
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")")


def generate_captions(
    words: list[WordTiming],
    out_ass: Path,
    out_srt: Path | None = None,
) -> Path:
    """Create non-overlapping 3-word karaoke captions (Ivory #F5F1E8 + Turmeric #E8A820 highlight)."""
    font_name = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
    # ASS BGR hex: Ivory F5F1E8 -> &H00E8F1F5& ; Turmeric E8A820 -> &H0020A8E8& ; Charcoal 121413 -> &H00131412&
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},74,&H00E8F1F5&,&H0020A8E8&,&H00131412&,&HB0131412&,-1,0,0,0,100,100,1,0,1,7,3,2,72,72,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_events: list[str] = []
    srt_blocks: list[str] = []
    chunk_size = 3
    srt_idx = 1

    for i in range(0, len(words), chunk_size):
        chunk = words[i : i + chunk_size]
        if not chunk:
            continue
        next_chunk = words[i + chunk_size : i + chunk_size + 1]

        chunk_start = chunk[0].start
        chunk_end = chunk[-1].end + 0.04
        if next_chunk:
            chunk_end = min(chunk_end, next_chunk[0].start)
        srt_text = " ".join(w.text for w in chunk)
        srt_blocks.append(f"{srt_idx}\n{_srt_time(chunk_start)} --> {_srt_time(max(chunk_end, chunk_start + 0.1))}\n{srt_text}\n")
        srt_idx += 1

        for active_idx, active_word in enumerate(chunk):
            seg_start = active_word.start
            if active_idx + 1 < len(chunk):
                seg_end = max(active_word.end, chunk[active_idx + 1].start)
            else:
                seg_end = active_word.end + 0.04
                if next_chunk:
                    seg_end = min(seg_end, next_chunk[0].start)
            if seg_end <= seg_start:
                seg_end = seg_start + 0.08

            parts: list[str] = []
            for j, w in enumerate(chunk):
                clean = _escape_ass(w.text.upper())
                if j == active_idx:
                    parts.append(r"{\c&H0020A8E8&}" + clean + r"{\c&H00E8F1F5&}")
                else:
                    parts.append(clean)

            ass_events.append(
                f"Dialogue: 0,{_ass_time(seg_start)},{_ass_time(seg_end)},Default,,0,0,0,,{' '.join(parts)}"
            )

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(header + "\n".join(ass_events) + "\n", encoding="utf-8")
    if out_srt is not None:
        out_srt.parent.mkdir(parents=True, exist_ok=True)
        out_srt.write_text("\n".join(srt_blocks), encoding="utf-8")
    return out_ass

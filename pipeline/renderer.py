"""9:16 (1080x1920) FFmpeg video renderer with Ken Burns motion, brand overlay, and big ASS captions."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .config import BRAND_TAGLINE, VIDEO_FPS, VIDEO_HEIGHT, VIDEO_WIDTH
from .visuals import SceneAsset
from .voice import WordTiming


def _ass_time(seconds: float) -> str:
    """Format seconds as ASS timestamp H:MM:SS.cs."""
    cs_total = max(0, int(round(seconds * 100)))
    cs = cs_total % 100
    s_total = cs_total // 100
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    """Escape characters that affect ASS override tags."""
    return text.replace("\\", "").replace("{", "(").replace("}", ")")


def write_word_highlight_ass(words: list[WordTiming], out_ass: Path) -> Path:
    """Generate big, readable 3-word karaoke-highlighted ASS captions."""
    font_name = "Arial" if os.name == "nt" else "DejaVu Sans"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},80,&H00FFFFFF,&H0038D4FF,&H000A0A0A,&H80000000,-1,0,0,0,100,100,1,0,1,7,3,2,70,70,340,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    chunk_size = 3
    for i in range(0, len(words), chunk_size):
        chunk = words[i : i + chunk_size]
        if not chunk:
            continue
        next_chunk = words[i + chunk_size : i + chunk_size + 1]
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
                    # Highlighted warm saffron-gold (&H0038D4FF& in ASS BGR)
                    parts.append(r"{\c&H0038D4FF&}" + clean + r"{\c&H00FFFFFF&}")
                else:
                    parts.append(clean)

            line_text = " ".join(parts)
            events.append(
                f"Dialogue: 0,{_ass_time(seg_start)},{_ass_time(seg_end)},Default,,0,0,0,,{line_text}"
            )

    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


def create_brand_overlay(spice: str, out_png: Path) -> Path:
    """Create a 1080x1920 transparent overlay with top/bottom readability gradients and brand pill."""
    overlay = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top subtle gradient (0..240px)
    for y in range(240):
        alpha = int(175 * (1.0 - y / 240.0))
        draw.line([(0, y), (VIDEO_WIDTH, y)], fill=(12, 9, 6, alpha))

    # Bottom subtle gradient (1320..1920px) for crisp caption readability
    for y in range(1320, VIDEO_HEIGHT):
        t = (y - 1320) / (VIDEO_HEIGHT - 1320)
        alpha = int(185 * (t**1.2))
        draw.line([(0, y), (VIDEO_WIDTH, y)], fill=(10, 8, 6, alpha))

    # Brand badge pill
    pill_box = [64, 72, VIDEO_WIDTH - 64, 152]
    draw.rounded_rectangle(pill_box, radius=24, fill=(18, 14, 10, 190), outline=(224, 168, 56, 220), width=2)

    try:
        font_brand = ImageFont.truetype("arialbd.ttf" if os.name == "nt" else "DejaVuSans-Bold.ttf", 28)
        font_spice = ImageFont.truetype("arialbd.ttf" if os.name == "nt" else "DejaVuSans-Bold.ttf", 34)
    except Exception:
        font_brand = ImageFont.load_default()
        font_spice = ImageFont.load_default()

    draw.text((92, 96), BRAND_TAGLINE, fill=(242, 196, 86, 255), font=font_brand)
    draw.text((68, 174), f"ORIGIN FILE: {spice.upper()}", fill=(255, 250, 240, 235), font=font_spice)

    overlay.save(out_png, format="PNG")
    return out_png


def _render_scene_clip(
    ffmpeg_exe: str,
    asset: SceneAsset,
    duration: float,
    out_clip: Path,
    zoom_in: bool,
) -> None:
    """Render a single beat into a clean 1080x1920 30fps video segment."""
    frames = max(int(round(duration * VIDEO_FPS)), 15)
    if asset.kind == "video":
        vf = (
            f"scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={VIDEO_WIDTH}:{VIDEO_HEIGHT},fps={VIDEO_FPS},setsar=1"
        )
        cmd = [
            ffmpeg_exe,
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(asset.path),
            "-t",
            f"{duration:.3f}",
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            str(out_clip),
        ]
    else:
        if zoom_in:
            zoom_expr = "min(zoom+0.0009,1.15)"
        else:
            zoom_expr = "if(eq(on,1),1.15,max(1.0,zoom-0.0009))"
        vf = (
            f"scale=1440:2560,"
            f"zoompan=z='{zoom_expr}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={VIDEO_FPS},"
            f"setsar=1"
        )
        cmd = [
            ffmpeg_exe,
            "-y",
            "-loop",
            "1",
            "-i",
            str(asset.path),
            "-t",
            f"{duration:.3f}",
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            str(out_clip),
        ]

    subprocess.run(cmd, check=True, capture_output=True)


def assemble_final_video(
    *,
    ffmpeg_exe: str,
    spice: str,
    assets: list[SceneAsset],
    beat_durations: list[float],
    words: list[WordTiming],
    voice_wav: Path,
    music_wav: Path,
    work_dir: Path,
    output_mp4: Path,
) -> Path:
    """Render all beats, composite overlay + burned-in ASS captions + audio mix into 1080x1920 MP4."""
    work_dir.mkdir(parents=True, exist_ok=True)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    clip_paths: list[Path] = []
    for idx, (asset, dur) in enumerate(zip(assets, beat_durations), start=1):
        clip_path = work_dir / f"clip_{idx:02d}.mp4"
        _render_scene_clip(ffmpeg_exe, asset, dur, clip_path, zoom_in=(idx % 2 == 1))
        clip_paths.append(clip_path)

    concat_file = work_dir / "clips_concat.txt"
    concat_file.write_text("\n".join(f"file '{p.name}'" for p in clip_paths), encoding="utf-8")

    raw_video = work_dir / "video_concat.mp4"
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_file.name,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            raw_video.name,
        ],
        cwd=str(work_dir),
        check=True,
        capture_output=True,
    )

    overlay_png = create_brand_overlay(spice, work_dir / "overlay.png")
    ass_path = write_word_highlight_ass(words, work_dir / "captions.ass")

    # Run final composite inside work_dir so relative `ass=captions.ass` avoids Windows drive-colon escaping
    filter_complex = (
        "[0:v][1:v]overlay=0:0[with_brand];"
        f"[with_brand]ass={ass_path.name}[vout];"
        "[2:a]volume=1.0[voice];"
        "[3:a]volume=0.14[bed];"
        "[voice][bed]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )

    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-i",
            raw_video.name,
            "-i",
            overlay_png.name,
            "-i",
            str(voice_wav.resolve()),
            "-i",
            str(music_wav.resolve()),
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-pix_fmt",
            "yuv420p",
            str(output_mp4.resolve()),
        ],
        cwd=str(work_dir),
        check=True,
        capture_output=True,
    )

    return output_mp4

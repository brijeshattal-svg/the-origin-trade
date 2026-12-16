"""Bespoke 1080x1920 Charcoal/Ivory/Turmeric/Emerald motion-graphics & documentary visual engine."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from agents.script_writer import ScriptScene, VideoScript

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
FPS = 30

# Brand Palette
CHARCOAL = (18, 20, 19)
CHARCOAL_CARD = (28, 31, 29)
CHARCOAL_BORDER = (54, 60, 56)
IVORY = (245, 241, 232)
MUTED_IVORY = (176, 173, 165)
TURMERIC = (232, 168, 32)
EMERALD = (24, 92, 71)
EMERALD_BRIGHT = (46, 158, 120)
SLATE_DECLINE = (130, 138, 135)
CORAL_DIP = (214, 92, 76)


def _load_font(filename_win: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_path = Path("C:/Windows/Fonts") / filename_win
    if os.name == "nt" and win_path.exists():
        return ImageFont.truetype(str(win_path), size)
    for candidate in ("DejaVuSerif-Bold.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _fonts() -> dict[str, ImageFont.ImageFont]:
    return {
        "brand": _load_font("segoeuib.ttf", 26),
        "tag": _load_font("consolab.ttf", 24),
        "serif_xl": _load_font("georgiab.ttf", 72),
        "serif_lg": _load_font("georgiab.ttf", 54),
        "sans_md": _load_font("segoeuib.ttf", 34),
        "sans_sm": _load_font("segoeui.ttf", 28),
        "mono_xl": _load_font("consolab.ttf", 88),
        "mono_lg": _load_font("consolab.ttf", 48),
        "mono_sm": _load_font("consolab.ttf", 26),
    }


def _ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _draw_base_canvas(fonts: dict, scene_idx: int, total_scenes: int, global_progress: float) -> Image.Image:
    """Create the Charcoal editorial background with subtle grid, top masthead, and progress bar."""
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), CHARCOAL)
    draw = ImageDraw.Draw(img)

    # Subtle architectural grid
    for x in range(90, VIDEO_WIDTH, 180):
        draw.line([(x, 0), (x, VIDEO_HEIGHT)], fill=(25, 28, 26), width=1)
    for y in range(180, VIDEO_HEIGHT, 180):
        draw.line([(0, y), (VIDEO_WIDTH, y)], fill=(25, 28, 26), width=1)

    # Top progress bar
    draw.rectangle([0, 0, VIDEO_WIDTH, 8], fill=(32, 36, 34))
    draw.rectangle([0, 0, int(VIDEO_WIDTH * max(0.02, min(1.0, global_progress))), 8], fill=TURMERIC)

    # Masthead
    draw.text((64, 58), "ORIGINTRADE", fill=IVORY, font=fonts["brand"])
    draw.ellipse([264, 68, 276, 80], fill=TURMERIC)
    draw.text((292, 60), "INDIA'S SPICE TRADE DECODED", fill=EMERALD_BRIGHT, font=fonts["tag"])

    # Scene badge
    badge_text = f"0{scene_idx} / 0{total_scenes}"
    draw.rounded_rectangle([VIDEO_WIDTH - 190, 50, VIDEO_WIDTH - 64, 98], radius=14, fill=CHARCOAL_CARD, outline=CHARCOAL_BORDER, width=2)
    draw.text((VIDEO_WIDTH - 127, 74), badge_text, fill=MUTED_IVORY, font=fonts["tag"], anchor="mm")
    draw.line([(64, 128), (VIDEO_WIDTH - 64, 128)], fill=CHARCOAL_BORDER, width=2)

    # Bottom caption dark band for crisp ASS caption contrast
    draw.rectangle([0, 1460, VIDEO_WIDTH, VIDEO_HEIGHT], fill=(13, 15, 14))
    draw.line([(64, 1460), (VIDEO_WIDTH - 64, 1460)], fill=(38, 42, 40), width=1)
    return img


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur: list[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_w:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def _draw_scene_1_contrast(img: Image.Image, fonts: dict, p: float) -> None:
    draw = ImageDraw.Draw(img)
    e1 = _ease_out(p / 0.25)
    e2 = _ease_out((p - 0.18) / 0.28)
    e3 = _ease_out((p - 0.35) / 0.30)

    # Top card: Overall exports fell
    y_shift = int((1.0 - e1) * 40)
    draw.rounded_rectangle([64, 240 + y_shift, VIDEO_WIDTH - 64, 620 + y_shift], radius=26, fill=CHARCOAL_CARD, outline=CHARCOAL_BORDER, width=2)
    draw.text((104, 290 + y_shift), "FY2024-25  →  FY2025-26", fill=MUTED_IVORY, font=fonts["tag"])
    draw.text((104, 355 + y_shift), "INDIA'S OVERALL", fill=IVORY, font=fonts["serif_lg"])
    draw.text((104, 425 + y_shift), "SPICE EXPORTS FELL.", fill=SLATE_DECLINE, font=fonts["serif_lg"])
    draw.text((104, 520 + y_shift), "$4,722.65M  →  $4,430.90M", fill=CORAL_DIP, font=fonts["mono_lg"])

    # Divider expanding Turmeric rule
    rule_w = int((VIDEO_WIDTH - 128) * e2)
    draw.rectangle([64, 678, 64 + rule_w, 686], fill=TURMERIC)

    # Bottom hero card: One spice surged
    y2 = int((1.0 - e3) * 50)
    draw.rounded_rectangle([64, 740 + y2, VIDEO_WIDTH - 64, 1340 + y2], radius=28, fill=EMERALD, outline=TURMERIC, width=3)
    draw.text((104, 795 + y2), "THE EXCEPTION  •  SMALL CARDAMOM", fill=TURMERIC, font=fonts["tag"])
    draw.text((104, 860 + y2), "ONE GREEN SPICE", fill=IVORY, font=fonts["serif_lg"])
    draw.text((104, 930 + y2), "WENT THE OTHER WAY.", fill=IVORY, font=fonts["serif_lg"])
    pct = int(round(124 * e3))
    draw.text((104, 1065 + y2), f"+{pct}%", fill=TURMERIC, font=fonts["mono_xl"])
    draw.text((370, 1088 + y2), "EXPORT VALUE", fill=IVORY, font=fonts["sans_md"])
    draw.text((104, 1230 + y2), "Source: Spices Board India • IBEF", fill=(210, 232, 224), font=fonts["mono_sm"])


def _draw_scene_2_decline(img: Image.Image, fonts: dict, p: float) -> None:
    draw = ImageDraw.Draw(img)
    e = _ease_out(p / 0.35)

    draw.text((64, 210), "HEADLINE BASKET CONTRACTION", fill=TURMERIC, font=fonts["tag"])
    draw.text((64, 260), "Overall Spice Export Value", fill=IVORY, font=fonts["serif_lg"])
    draw.text((64, 330), "All Indian spices combined (USD Millions)", fill=MUTED_IVORY, font=fonts["sans_sm"])

    # Chart Container
    draw.rounded_rectangle([64, 420, VIDEO_WIDTH - 64, 1290], radius=28, fill=CHARCOAL_CARD, outline=CHARCOAL_BORDER, width=2)
    base_y = 1140
    max_h = 540

    # FY25 bar ($4,722.65M)
    h1 = int(max_h * e)
    draw.rounded_rectangle([180, base_y - h1, 430, base_y], radius=16, fill=(76, 86, 82))
    v1 = 4722.65 * e
    draw.text((305, base_y - h1 - 55), f"${v1:,.2f}M", fill=IVORY, font=fonts["mono_lg"], anchor="mm")
    draw.text((305, base_y + 45), "FY 2024–25", fill=MUTED_IVORY, font=fonts["sans_md"], anchor="mm")

    # FY26 bar ($4,430.90M -> 93.8% of FY25)
    h2 = int(max_h * (4430.90 / 4722.65) * e)
    draw.rounded_rectangle([610, base_y - h2, 860, base_y], radius=16, fill=CORAL_DIP)
    v2 = 4430.90 * e
    draw.text((735, base_y - h2 - 55), f"${v2:,.2f}M", fill=TURMERIC, font=fonts["mono_lg"], anchor="mm")
    draw.text((735, base_y + 45), "FY 2025–26", fill=IVORY, font=fonts["sans_md"], anchor="mm")

    draw.line([(120, base_y), (VIDEO_WIDTH - 120, base_y)], fill=CHARCOAL_BORDER, width=3)
    draw.text((104, 1235), "Source: Spices Board India (indianspices.com/box2info.html)", fill=MUTED_IVORY, font=fonts["mono_sm"])


def _draw_scene_3_surge(img: Image.Image, fonts: dict, p: float) -> None:
    draw = ImageDraw.Draw(img)
    e = _ease_out(p / 0.38)

    draw.text((64, 210), "CATEGORY BREAKOUT", fill=TURMERIC, font=fonts["tag"])
    draw.text((64, 260), "Small Cardamom Went Up", fill=IVORY, font=fonts["serif_lg"])
    draw.text((64, 330), "Export value more than doubled year-over-year", fill=EMERALD_BRIGHT, font=fonts["sans_sm"])

    draw.rounded_rectangle([64, 420, VIDEO_WIDTH - 64, 1290], radius=28, fill=CHARCOAL_CARD, outline=EMERALD_BRIGHT, width=3)
    base_y = 1140
    max_h = 520

    # FY25 bar ($184.65M -> scaled relative to $413.24M)
    h1 = int(max_h * (184.65 / 413.24) * e)
    draw.rounded_rectangle([180, base_y - h1, 430, base_y], radius=16, fill=(76, 86, 82))
    v1 = 184.65 * e
    draw.text((305, base_y - h1 - 50), f"${v1:.2f}M", fill=MUTED_IVORY, font=fonts["mono_lg"], anchor="mm")
    draw.text((305, base_y + 45), "FY 2024–25", fill=MUTED_IVORY, font=fonts["sans_md"], anchor="mm")

    # FY26 bar ($413.24M)
    h2 = int(max_h * e)
    draw.rounded_rectangle([610, base_y - h2, 860, base_y], radius=16, fill=EMERALD)
    draw.rectangle([610, base_y - h2, 860, base_y - h2 + 16], fill=TURMERIC)
    v2 = 413.24 * e
    draw.text((735, base_y - h2 - 50), f"${v2:.2f}M", fill=TURMERIC, font=fonts["mono_lg"], anchor="mm")
    draw.text((735, base_y + 45), "FY 2025–26", fill=IVORY, font=fonts["sans_md"], anchor="mm")

    # +124% Growth Callout Pill
    pct = int(round(124 * e))
    draw.rounded_rectangle([140, 470, 500, 585], radius=22, fill=TURMERIC)
    draw.text((320, 527), f"+{pct}% VALUE", fill=CHARCOAL, font=fonts["mono_lg"], anchor="mm")

    draw.line([(120, base_y), (VIDEO_WIDTH - 120, base_y)], fill=CHARCOAL_BORDER, width=3)
    draw.text((104, 1235), "Source: Spices Board India • IBEF Trade Report", fill=MUTED_IVORY, font=fonts["mono_sm"])


def _draw_scene_4_guardrail(img: Image.Image, fonts: dict, p: float) -> None:
    draw = ImageDraw.Draw(img)
    draw.text((64, 210), "ANALYST PRECISION", fill=TURMERIC, font=fonts["tag"])
    draw.text((64, 260), "Read Trade Figures Carefully", fill=IVORY, font=fonts["serif_lg"])
    draw.text((64, 330), "What $413.24M does — and does not — tell you", fill=MUTED_IVORY, font=fonts["sans_sm"])

    rows = [
        ("VERIFIED", "USD EXPORT VALUE", "Total dollar export receipts rose ~124% YoY.", EMERALD, TURMERIC, 0.0),
        ("SEPARATE", "SHIPPING VOLUME", "Export value does not equal tonnage shipped.", CHARCOAL_CARD, SLATE_DECLINE, 0.25),
        ("SEPARATE", "PRICE & FARMER INCOME", "Does not prove unit realization or farm income.", CHARCOAL_CARD, CORAL_DIP, 0.50),
    ]
    y = 440
    for tag, title, desc, bg, accent, delay in rows:
        alpha_p = _ease_out((p - delay) / 0.30)
        dy = int((1.0 - alpha_p) * 35)
        draw.rounded_rectangle([64, y + dy, VIDEO_WIDTH - 64, y + 240 + dy], radius=24, fill=bg, outline=accent, width=3)
        draw.rounded_rectangle([100, y + 34 + dy, 280, y + 82 + dy], radius=12, fill=accent)
        draw.text((190, y + 58 + dy), tag, fill=CHARCOAL, font=fonts["tag"], anchor="mm")
        draw.text((100, y + 108 + dy), title, fill=IVORY, font=fonts["sans_md"])
        draw.text((100, y + 162 + dy), desc, fill=MUTED_IVORY if bg == CHARCOAL_CARD else (225, 240, 234), font=fonts["sans_sm"])
        y += 280

    draw.text((64, 1320), "No unverified demand or supply causality assumed.", fill=TURMERIC, font=fonts["mono_sm"])


def _draw_scene_5_endcard(img: Image.Image, fonts: dict, p: float, script: VideoScript) -> None:
    draw = ImageDraw.Draw(img)
    e = _ease_out(p / 0.45)
    dy = int((1.0 - e) * 30)

    draw.rounded_rectangle([64, 270 + dy, VIDEO_WIDTH - 64, 1270 + dy], radius=32, fill=CHARCOAL_CARD, outline=TURMERIC, width=3)
    draw.text((VIDEO_WIDTH // 2, 370 + dy), "THE TAKEAWAY", fill=TURMERIC, font=fonts["tag"], anchor="mm")

    lines = _wrap_lines(draw, "Headline averages hide single-spice breakouts.", fonts["serif_xl"], VIDEO_WIDTH - 200)
    y = 460 + dy
    for line in lines:
        draw.text((VIDEO_WIDTH // 2, y), line, fill=IVORY, font=fonts["serif_xl"], anchor="mm")
        y += 88

    draw.line([(200, 740 + dy), (VIDEO_WIDTH - 200, 740 + dy)], fill=EMERALD_BRIGHT, width=3)
    draw.text((VIDEO_WIDTH // 2, 825 + dy), "ORIGINTRADE", fill=IVORY, font=fonts["serif_lg"], anchor="mm")
    draw.text((VIDEO_WIDTH // 2, 890 + dy), "INDIA'S SPICE TRADE DECODED", fill=EMERALD_BRIGHT, font=fonts["sans_md"], anchor="mm")

    draw.rounded_rectangle([240, 975 + dy, VIDEO_WIDTH - 240, 1065 + dy], radius=45, fill=TURMERIC)
    draw.text((VIDEO_WIDTH // 2, 1020 + dy), "FOLLOW FOR TRADE BREAKDOWNS", fill=CHARCOAL, font=fonts["brand"], anchor="mm")

    draw.text((VIDEO_WIDTH // 2, 1170 + dy), "Verified Data: indianspices.com/box2info.html  |  ibef.org", fill=MUTED_IVORY, font=fonts["mono_sm"], anchor="mm")


def _draw_generic_motion_scene(img: Image.Image, fonts: dict, scene: ScriptScene, p: float) -> None:
    """Clean motion-graphic fallback for future auto-discovered topics."""
    draw = ImageDraw.Draw(img)
    e = _ease_out(p / 0.45)
    dy = int((1.0 - e) * 40)
    draw.rounded_rectangle([64, 340 + dy, VIDEO_WIDTH - 64, 1180 + dy], radius=28, fill=CHARCOAL_CARD, outline=TURMERIC, width=3)
    draw.text((108, 410 + dy), scene.role.upper(), fill=TURMERIC, font=fonts["tag"])
    lines = _wrap_lines(draw, scene.headline_overlay, fonts["serif_xl"], VIDEO_WIDTH - 216)
    y = 490 + dy
    for line in lines:
        draw.text((108, y), line, fill=IVORY, font=fonts["serif_xl"])
        y += 88
    sub_lines = _wrap_lines(draw, scene.sublabel_overlay, fonts["sans_md"], VIDEO_WIDTH - 216)
    y += 40
    for line in sub_lines:
        draw.text((108, y), line, fill=EMERALD_BRIGHT, font=fonts["sans_md"])
        y += 50


def render_motion_scene(
    *,
    ffmpeg_exe: str,
    script: VideoScript,
    scene: ScriptScene,
    duration: float,
    total_duration: float,
    scene_start_offset: float,
    out_clip: Path,
) -> Path:
    """Pipe 30fps animated 1080x1920 RGB frames directly to FFmpeg for crisp motion graphics."""
    fonts = _fonts()
    n_frames = max(int(round(duration * FPS)), 15)
    total_scenes = len(script.scenes)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{VIDEO_WIDTH}x{VIDEO_HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
        str(out_clip),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    for f in range(n_frames):
        local_p = f / max(1, n_frames - 1)
        global_p = (scene_start_offset + (f / FPS)) / max(0.1, total_duration)
        frame = _draw_base_canvas(fonts, scene.scene_number, total_scenes, global_p)

        if scene.visual_mode == "motion_contrast":
            _draw_scene_1_contrast(frame, fonts, local_p)
        elif scene.visual_mode == "motion_bar_decline":
            _draw_scene_2_decline(frame, fonts, local_p)
        elif scene.visual_mode == "motion_bar_surge":
            _draw_scene_3_surge(frame, fonts, local_p)
        elif scene.visual_mode == "motion_guardrail":
            _draw_scene_4_guardrail(frame, fonts, local_p)
        elif scene.visual_mode == "motion_endcard":
            _draw_scene_5_endcard(frame, fonts, local_p, script)
        else:
            _draw_generic_motion_scene(frame, fonts, scene, local_p)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg scene render failed for scene {scene.scene_number}: {stderr[-400:]}")
    return out_clip


def generate_thumbnail(out_png: Path) -> Path:
    """Render a crisp 1080x1920 Charcoal/Ivory/Turmeric/Emerald cover thumbnail."""
    fonts = _fonts()
    img = _draw_base_canvas(fonts, 1, 1, 1.0)
    _draw_scene_3_surge(img, fonts, 1.0)
    draw = ImageDraw.Draw(img)
    draw.text((VIDEO_WIDTH // 2, 1620), "INDIA'S SPICE EXPORTS FELL.", fill=IVORY, font=fonts["serif_lg"], anchor="mm")
    draw.text((VIDEO_WIDTH // 2, 1695), "CARDAMOM WENT +124%.", fill=TURMERIC, font=fonts["serif_lg"], anchor="mm")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    return out_png

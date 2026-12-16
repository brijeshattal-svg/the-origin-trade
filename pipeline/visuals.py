"""Hybrid visual sourcing: Pexels 9:16 stock clips + Gemini 9:16 AI images + Pillow fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import requests
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont

from .config import BRAND_NAME, IMAGE_MODELS, VIDEO_HEIGHT, VIDEO_WIDTH
from .scriptwriter import SceneBeat


@dataclass
class SceneAsset:
    """Visual asset prepared for rendering a single beat."""

    beat_number: int
    kind: str  # "video" or "image"
    path: Path
    source: str


def _fetch_pexels_vertical_clip(query: str, out_path: Path, api_key: str) -> bool:
    """Try downloading a portrait 9:16 HD stock clip from Pexels."""
    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": query, "orientation": "portrait", "per_page": 5, "size": "medium"},
            headers={"Authorization": api_key},
            timeout=12,
        )
        resp.raise_for_status()
        videos = resp.json().get("videos", [])
        for vid in videos:
            files = sorted(
                vid.get("video_files", []),
                key=lambda f: abs((f.get("height") or 0) - 1920),
            )
            for vf in files:
                link = vf.get("link")
                if link and (vf.get("height") or 0) >= 720:
                    clip_resp = requests.get(link, timeout=25)
                    clip_resp.raise_for_status()
                    out_path.write_bytes(clip_resp.content)
                    return True
    except Exception:
        return False
    return False


def _generate_gemini_image(client: genai.Client, prompt: str, out_path: Path) -> bool:
    """Generate a 9:16 editorial visual with Gemini image generation."""
    for model in IMAGE_MODELS:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(
                        aspect_ratio="9:16",
                        image_size="1K",
                    ),
                ),
            )
            candidates = getattr(resp, "candidates", None) or []
            for cand in candidates:
                for part in cand.content.parts:
                    if part.inline_data and part.inline_data.data:
                        img = Image.open(BytesIO(part.inline_data.data)).convert("RGB")
                        img = img.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.Resampling.LANCZOS)
                        img.save(out_path, format="PNG")
                        return True
        except Exception:
            continue
    return False


def _render_editorial_fallback(spice: str, beat: SceneBeat, out_path: Path) -> None:
    """Deterministic warm editorial spice-card fallback if image APIs are unavailable."""
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (20, 14, 10))
    draw = ImageDraw.Draw(img)
    # Warm spice gradient stripes
    for y in range(VIDEO_HEIGHT):
        t = y / VIDEO_HEIGHT
        r = int(28 + 42 * (1 - abs(t - 0.45)))
        g = int(16 + 22 * (1 - abs(t - 0.45)))
        b = int(10 + 8 * (1 - abs(t - 0.45)))
        draw.line([(0, y), (VIDEO_WIDTH, y)], fill=(r, g, b))

    draw.rectangle([72, 260, VIDEO_WIDTH - 72, VIDEO_HEIGHT - 420], outline=(212, 160, 65), width=3)
    try:
        font_lg = ImageFont.truetype("arialbd.ttf", 58)
        font_sm = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    draw.text((110, 320), BRAND_NAME.upper(), fill=(212, 160, 65), font=font_sm)
    draw.text((110, 410), spice.upper(), fill=(250, 243, 230), font=font_lg)
    draw.text((110, 500), f"BEAT {beat.beat_number} • {beat.role.upper()}", fill=(190, 175, 155), font=font_sm)
    img.save(out_path, format="PNG")


def acquire_scene_visuals(
    client: genai.Client,
    spice: str,
    scenes: list[SceneBeat],
    work_dir: Path,
) -> list[SceneAsset]:
    """Acquire Pexels 9:16 B-roll (when key set) and Gemini 9:16 images for every scene."""
    work_dir.mkdir(parents=True, exist_ok=True)
    pexels_key = os.getenv("PEXELS_API_KEY", "").strip()
    assets: list[SceneAsset] = []

    for beat in scenes:
        if pexels_key and beat.prefer_stock:
            vid_path = work_dir / f"scene_{beat.beat_number:02d}.mp4"
            if _fetch_pexels_vertical_clip(beat.pexels_query, vid_path, pexels_key):
                assets.append(
                    SceneAsset(
                        beat_number=beat.beat_number,
                        kind="video",
                        path=vid_path,
                        source=f"pexels:{beat.pexels_query}",
                    )
                )
                continue

        img_path = work_dir / f"scene_{beat.beat_number:02d}.png"
        if _generate_gemini_image(client, beat.image_prompt, img_path):
            assets.append(
                SceneAsset(
                    beat_number=beat.beat_number,
                    kind="image",
                    path=img_path,
                    source="gemini-image",
                )
            )
            continue

        # Fallback: try Pexels if key exists even when prefer_stock was False
        if pexels_key:
            vid_path = work_dir / f"scene_{beat.beat_number:02d}.mp4"
            if _fetch_pexels_vertical_clip(beat.pexels_query, vid_path, pexels_key):
                assets.append(
                    SceneAsset(
                        beat_number=beat.beat_number,
                        kind="video",
                        path=vid_path,
                        source=f"pexels-fallback:{beat.pexels_query}",
                    )
                )
                continue

        _render_editorial_fallback(spice, beat, img_path)
        assets.append(
            SceneAsset(
                beat_number=beat.beat_number,
                kind="image",
                path=img_path,
                source="editorial-fallback",
            )
        )

    return assets

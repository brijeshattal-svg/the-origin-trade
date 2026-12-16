"""Hybrid visual sourcing: Pexels 9:16 clips + Gemini 9:16 AI images + Wikimedia Commons open-license photos."""

from __future__ import annotations

import os
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import requests
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .config import BRAND_NAME, IMAGE_MODELS, VIDEO_HEIGHT, VIDEO_WIDTH
from .scriptwriter import SceneBeat

USER_AGENT = "TheOriginTradeBot/1.0 (https://github.com/brijeshattal-svg/the-origin-trade)"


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
                        img = ImageOps.fit(img, (VIDEO_WIDTH, VIDEO_HEIGHT), Image.Resampling.LANCZOS)
                        img.save(out_path, format="PNG")
                        return True
        except Exception:
            continue
    return False


def fetch_open_photo(query: str, out_path: Path, used_urls: set[str] | None = None) -> bool:
    """Fetch a real open-licensed photo via Openverse (CC0/CC-BY, no API key required) and fit to 9:16."""
    used = used_urls if used_urls is not None else set()
    try:
        resp = requests.get(
            "https://api.openverse.org/v1/images/",
            params={"q": query, "page_size": 12, "license_type": "commercial,modification"},
            headers={"User-Agent": USER_AGENT},
            timeout=12,
        )
        if resp.status_code != 200:
            resp = requests.get(
                "https://api.openverse.org/v1/images/",
                params={"q": query, "page_size": 12},
                headers={"User-Agent": USER_AGENT},
                timeout=12,
            )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        for item in results:
            img_url = item.get("url")
            if not img_url or img_url in used:
                continue
            if (item.get("width") or 0) < 600 or (item.get("height") or 0) < 400:
                continue
            try:
                img_resp = requests.get(img_url, headers={"User-Agent": USER_AGENT}, timeout=12)
                img_resp.raise_for_status()
                img = Image.open(BytesIO(img_resp.content)).convert("RGB")
                if img.width < 500 or img.height < 400:
                    continue
                img = ImageOps.fit(img, (VIDEO_WIDTH, VIDEO_HEIGHT), Image.Resampling.LANCZOS)
                img.save(out_path, format="PNG")
                used.add(img_url)
                return True
            except Exception:
                continue
    except Exception:
        return False
    return False


def _render_editorial_fallback(spice: str, beat: SceneBeat, out_path: Path) -> None:
    """Last-resort clean gradient card if all network image sources fail."""
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (20, 14, 10))
    draw = ImageDraw.Draw(img)
    for y in range(VIDEO_HEIGHT):
        t = y / VIDEO_HEIGHT
        r = int(28 + 42 * (1 - abs(t - 0.45)))
        g = int(16 + 22 * (1 - abs(t - 0.45)))
        b = int(10 + 8 * (1 - abs(t - 0.45)))
        draw.line([(0, y), (VIDEO_WIDTH, y)], fill=(r, g, b))
    try:
        font_lg = ImageFont.truetype("arialbd.ttf", 58)
        font_sm = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()
    draw.text((110, 460), BRAND_NAME.upper(), fill=(212, 160, 65), font=font_sm)
    draw.text((110, 540), spice.upper(), fill=(250, 243, 230), font=font_lg)
    img.save(out_path, format="PNG")


def acquire_scene_visuals(
    client: genai.Client,
    spice: str,
    scenes: list[SceneBeat],
    work_dir: Path,
) -> list[SceneAsset]:
    """Acquire Pexels 9:16 B-roll, Gemini 9:16 images, or Wikimedia Commons real photography."""
    work_dir.mkdir(parents=True, exist_ok=True)
    pexels_key = os.getenv("PEXELS_API_KEY", "").strip()
    used_wiki_urls: set[str] = set()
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

        if fetch_open_photo(beat.pexels_query, img_path, used_wiki_urls):
            assets.append(
                SceneAsset(
                    beat_number=beat.beat_number,
                    kind="image",
                    path=img_path,
                    source=f"openverse:{beat.pexels_query}",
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

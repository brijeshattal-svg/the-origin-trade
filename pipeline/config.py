"""Central configuration and path/binary helpers for The Origin Trade."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

MEMORY_DIR = ROOT_DIR / "memory"
MEMORY_FILE = MEMORY_DIR / "topics.json"
OUTPUT_DIR = ROOT_DIR / "output"
TMP_DIR = ROOT_DIR / "assets" / "tmp"

BRAND_NAME = "The Origin Trade"
BRAND_TAGLINE = "THE ORIGIN TRADE  •  INDIA TO WORLD"
NICHE = "Indian origin spices, GI-tag terroir, and global export economics"

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30

DEFAULT_VOICE = os.getenv("ORIGIN_VOICE", "en-IN-PrabhatNeural")

TEXT_MODELS = ["gemini-3.7-flash", "gemini-2.5-flash"]
IMAGE_MODELS = [
    "gemini-3.1-flash-image-preview",
    "gemini-3.1-flash-lite-image-preview",
    "gemini-2.5-flash-image",
]


def get_ffmpeg_exe() -> str:
    """Return a working ffmpeg executable path (system PATH or bundled imageio-ffmpeg)."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def ensure_dirs() -> None:
    """Ensure required runtime directories exist."""
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

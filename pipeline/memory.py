"""Persistent topic and hook memory to prevent duplicate angles across runs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from .config import MEMORY_FILE, ensure_dirs

DEFAULT_MEMORY: dict[str, Any] = {
    "brand": "The Origin Trade",
    "covered": [],
    "seed_angles": [
        "Malabar Tellicherry Black Pepper — why ships crossed oceans for Kerala's 'Black Gold'",
        "Guntur Sannam Chilli — how one Andhra market sets global hot sauce prices",
        "Pampore Kashmiri Saffron — why 150,000 hand-picked flowers make 1 kg of red gold",
        "Lakadong Turmeric (Meghalaya) — the 7%+ curcumin secret buyers pay 4x for",
        "Idukki Green Cardamom — why Middle East coffee culture depends on Kerala's hills",
        "Byadgi Chilli (Karnataka) — why lipstick and food brands buy this wrinkle-skinned chilli",
    ],
}


def load_memory() -> dict[str, Any]:
    """Load memory from disk, initializing defaults if missing."""
    ensure_dirs()
    if not MEMORY_FILE.exists():
        save_memory(DEFAULT_MEMORY)
        return json.loads(json.dumps(DEFAULT_MEMORY))
    with MEMORY_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("covered", [])
    data.setdefault("seed_angles", DEFAULT_MEMORY["seed_angles"])
    return data


def save_memory(data: dict[str, Any]) -> None:
    """Persist memory JSON cleanly."""
    ensure_dirs()
    with MEMORY_FILE.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


def format_covered_for_prompt(memory: dict[str, Any]) -> str:
    """Summarize previously produced topics/hooks so Gemini avoids repetition."""
    covered = memory.get("covered", [])
    if not covered:
        return "None yet. This is our flagship launch episode."
    lines = []
    for item in covered[-25:]:
        lines.append(
            f"- {item.get('spice', 'Unknown')} ({item.get('origin_region', '')}): "
            f"{item.get('topic', '')} | Hook used: {item.get('hook', '')}"
        )
    return "\n".join(lines)


def record_episode(
    *,
    slug: str,
    topic: str,
    spice: str,
    origin_region: str,
    hook: str,
    angle: str,
    trend_source: str,
    output_video: str,
) -> None:
    """Append a completed video episode to persistent memory."""
    memory = load_memory()
    memory["covered"].append(
        {
            "slug": slug,
            "topic": topic,
            "spice": spice,
            "origin_region": origin_region,
            "hook": hook,
            "angle": angle,
            "trend_source": trend_source,
            "output_video": output_video,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save_memory(memory)

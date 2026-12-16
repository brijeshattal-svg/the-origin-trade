"""Trend discovery via Google Trends RSS + Gemini Google Search grounding."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import requests
from google import genai
from google.genai import types

from .config import TEXT_MODELS
from .memory import format_covered_for_prompt, load_memory

TRENDS_RSS_URLS = [
    "https://trends.google.com/trending/rss?geo=IN",
    "https://trends.google.com/trending/rss?geo=US",
]


@dataclass
class TrendBrief:
    """Selected topic and factual origin/export trade context."""

    topic: str
    spice: str
    origin_region: str
    trend_signal: str
    key_facts: list[str]
    target_hook_angle: str


def fetch_google_trends_rss(limit_per_geo: int = 12) -> list[str]:
    """Fetch current Google Trends daily search headlines (best-effort)."""
    headlines: list[str] = []
    for url in TRENDS_RSS_URLS:
        try:
            resp = requests.get(url, timeout=8, headers={"User-Agent": "TheOriginTradeBot/1.0"})
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item/title")[:limit_per_geo]:
                if item.text:
                    headlines.append(item.text.strip())
        except Exception:
            continue
    return headlines


def _generate_with_search(client: genai.Client, prompt: str) -> str:
    """Run Gemini generation with Google Search grounding and model fallback."""
    grounding_tool = types.Tool(google_search=types.GoogleSearch())
    last_err: Exception | None = None
    for model in TEXT_MODELS:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[grounding_tool],
                    temperature=0.4,
                ),
            )
            if resp.text:
                return resp.text
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Gemini search grounding failed: {last_err}")


def discover_trending_topic(client: genai.Client, user_topic: str | None = None) -> TrendBrief:
    """Pick or enrich an Origin Trade spice-export topic using live search + memory."""
    memory = load_memory()
    covered_summary = format_covered_for_prompt(memory)
    rss_headlines = fetch_google_trends_rss()
    rss_block = ", ".join(rss_headlines[:20]) if rss_headlines else "Unavailable"

    if user_topic:
        directive = (
            f"The user explicitly requested this topic: '{user_topic}'.\n"
            "Use Google Search to gather 4 crisp, verified, surprising facts about its "
            "Indian origin region, GI tag or quality metric, export volume/price/global buyers, "
            "and any recent news or social buzz on X/food trade."
        )
    else:
        seed_list = "\n".join(f"- {s}" for s in memory.get("seed_angles", []))
        directive = (
            "Find ONE viral-worthy Indian spice export / origin trade story right now by "
            "searching recent news, Google Trends buzz, X/social discussions, global spice prices, "
            "GI-tag milestones, or supply-chain stories (or picking the strongest timely angle "
            "from Indian spice exports like Malabar black pepper, Guntur chilli, Kashmiri saffron, "
            "Lakadong turmeric, Idukki cardamom, or Byadgi chilli).\n"
            "Do NOT repeat any spice/hook already in our Memory below.\n\n"
            f"Candidate evergreen seeds if live news isn't stronger:\n{seed_list}"
        )

    prompt = f"""You are the Lead Trade & Viral Content Researcher for "The Origin Trade",
a short-form video brand about Indian origin spices and global export economics.

{directive}

Current Google Trends headlines (for cultural/news tie-in if relevant): {rss_block}

Previously covered episodes in Memory (DO NOT REPEAT):
{covered_summary}

Return ONLY valid JSON (no markdown fences) matching this exact schema:
{{
  "topic": "Short punchy episode topic title",
  "spice": "Primary spice name",
  "origin_region": "Specific Indian region/town/state",
  "trend_signal": "Why this is timely or viral right now (Google Trends / X / export data)",
  "key_facts": [
    "Fact 1 with concrete number or geography",
    "Fact 2 about quality/GI/chemistry/harvest",
    "Fact 3 about global buyers or export economics",
    "Fact 4 surprising takeaway"
  ],
  "target_hook_angle": "The single sharpest curiosity-gap angle for the first 2 seconds"
}}"""

    raw = _generate_with_search(client, prompt).strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw[:-3]
        raw = raw.strip()

    # Extract first JSON object defensively
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"Expected JSON from trends scout, got: {raw[:200]}")
    data = json.loads(raw[start : end + 1])

    return TrendBrief(
        topic=data["topic"],
        spice=data["spice"],
        origin_region=data["origin_region"],
        trend_signal=data["trend_signal"],
        key_facts=list(data["key_facts"]),
        target_hook_angle=data["target_hook_angle"],
    )

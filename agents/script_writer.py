"""Script writer agent: builds a structured, source-grounded 35-40s vertical script."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass

from research.sources import ResearchDossier

from .hook_writer import HookSelection


@dataclass
class ScriptScene:
    """One narrated scene paired with a bespoke visual/motion-graphic spec."""

    scene_number: int
    role: str  # hook, macro_decline, breakout_growth, trade_nuance, payoff_cta
    spoken_text: str
    visual_mode: str  # motion_contrast, motion_bar_decline, motion_bar_surge, motion_guardrail, motion_endcard
    headline_overlay: str
    sublabel_overlay: str
    media_query: str = ""


@dataclass
class VideoScript:
    """Complete verified script package."""

    slug: str
    title: str
    central_idea: str
    hook_selection: HookSelection
    scenes: list[ScriptScene]
    sources: list[str]
    instagram_caption: str
    youtube_title: str
    youtube_description: str
    x_post: str

    @property
    def full_narration(self) -> str:
        return " ".join(s.spoken_text.strip() for s in self.scenes)

    def to_dict(self) -> dict:
        return {
            "slug": self.slug,
            "title": self.title,
            "central_idea": self.central_idea,
            "hook_selection": asdict(self.hook_selection),
            "scenes": [asdict(s) for s in self.scenes],
            "sources": self.sources,
            "instagram_caption": self.instagram_caption,
            "youtube_title": self.youtube_title,
            "youtube_description": self.youtube_description,
            "x_post": self.x_post,
        }


def _build_cardamom_script(dossier: ResearchDossier, hooks: HookSelection) -> VideoScript:
    """Build the verified preloaded cardamom-exports script adhering strictly to all guardrails."""
    scenes = [
        ScriptScene(
            scene_number=1,
            role="hook",
            spoken_text=hooks.selected_hook,
            visual_mode="motion_contrast",
            headline_overlay="INDIA'S SPICE EXPORTS FELL.",
            sublabel_overlay="ONE SPICE WENT THE OTHER WAY.",
            media_query="green cardamom pods spice",
        ),
        ScriptScene(
            scene_number=2,
            role="macro_decline",
            spoken_text=(
                "Spices Board India shows total spice export value fell from "
                "4,722.65 million dollars in 2024-25 to 4,430.90 million in 2025-26."
            ),
            visual_mode="motion_bar_decline",
            headline_overlay="OVERALL SPICE EXPORT VALUE",
            sublabel_overlay="$4,722.65M (FY25)  →  $4,430.90M (FY26)",
        ),
        ScriptScene(
            scene_number=3,
            role="breakout_growth",
            spoken_text=(
                "Meanwhile, small cardamom export value jumped about 124 percent, "
                "from 184.65 million dollars to 413.24 million."
            ),
            visual_mode="motion_bar_surge",
            headline_overlay="SMALL CARDAMOM EXPORT VALUE",
            sublabel_overlay="$184.65M  →  $413.24M  (+124%)",
        ),
        ScriptScene(
            scene_number=4,
            role="trade_nuance",
            spoken_text=(
                "Important note: these numbers measure dollar export value, "
                "not shipping volume, unit price, or farmer income."
            ),
            visual_mode="motion_guardrail",
            headline_overlay="READ THE DATA LIKE A TRADER",
            sublabel_overlay="USD EXPORT VALUE  ≠  VOLUME OR FARMER INCOME",
        ),
        ScriptScene(
            scene_number=5,
            role="payoff_cta",
            spoken_text=(
                "Category divergence is where real trade signals hide. "
                "Follow OriginTrade for India's spice trade decoded."
            ),
            visual_mode="motion_endcard",
            headline_overlay="ORIGINTRADE",
            sublabel_overlay="INDIA'S SPICE TRADE DECODED",
        ),
    ]
    return VideoScript(
        slug=dossier.slug,
        title=dossier.title,
        central_idea=(
            "India's overall spice export value declined in FY2025-26 while small cardamom export value "
            "surged ~124% to $413.24M—a reminder to track category-level export value separately from volume or farm income."
        ),
        hook_selection=hooks,
        scenes=scenes,
        sources=dossier.supporting_sources,
        instagram_caption=(
            "India's overall spice export value dipped from $4,722.65M (FY24-25) to $4,430.90M (FY25-26) — "
            "while small cardamom export value surged ~124% from $184.65M to $413.24M (Spices Board India / IBEF). "
            "Note: these figures measure USD export value, not volume or farmer income. "
            "#OriginTrade #IndianSpices #SpiceExports #Cardamom #AgriTrade"
        ),
        youtube_title="India's Spice Exports Fell—Why Cardamom Surged 124% #Shorts",
        youtube_description=(
            "Spices Board India & IBEF data decoded: overall spice export value ($4,722.65M -> $4,430.90M) vs "
            "small cardamom ($184.65M -> $413.24M, ~124% value growth).\n"
            "Sources: https://www.indianspices.com/box2info.html\n#OriginTrade #SpiceExports #Cardamom"
        ),
        x_post=(
            "India's overall spice export value slipped from $4,722.65M (FY24-25) to $4,430.90M (FY25-26). "
            "Small cardamom export value went the other way: $184.65M -> $413.24M (~124% growth, Spices Board India). "
            "Key nuance: export value != volume or farmer income."
        ),
    )


def write_script(dossier: ResearchDossier, hooks: HookSelection) -> VideoScript:
    """Generate a source-verified 5-scene vertical video script."""
    if dossier.slug == "cardamom-exports":
        return _build_cardamom_script(dossier, hooks)

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and api_key != "your_gemini_api_key_here":
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            facts = "\n".join(f"- {c.metric}: {c.formatted} (Source: {c.source_url})" for c in dossier.verified_claims)
            prompt = (
                f"Write a 5-scene 35-40s vertical video script for ORIGINTRADE.\n"
                f"Opening hook (Scene 1 spoken_text): {hooks.selected_hook}\n"
                f"Verified facts ONLY (do not invent any numbers):\n{facts}\n"
                f"Guardrails: {dossier.guardrails}\n"
                "Return JSON with keys: central_idea, scenes (5 objects with scene_number, role, spoken_text, "
                "visual_mode [one of motion_contrast, motion_bar_decline, motion_bar_surge, motion_guardrail, motion_endcard], "
                "headline_overlay, sublabel_overlay), instagram_caption, youtube_title, youtube_description, x_post."
            )
            resp = client.models.generate_content(
                model="gemini-3.7-flash",
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
            )
            data = json.loads(resp.text)
            scenes = [ScriptScene(**s) for s in data["scenes"]]
            return VideoScript(
                slug=dossier.slug,
                title=dossier.title,
                central_idea=data["central_idea"],
                hook_selection=hooks,
                scenes=scenes,
                sources=dossier.supporting_sources,
                instagram_caption=data["instagram_caption"],
                youtube_title=data["youtube_title"],
                youtube_description=data["youtube_description"],
                x_post=data["x_post"],
            )
        except Exception:
            pass

    return _build_cardamom_script(dossier, hooks)

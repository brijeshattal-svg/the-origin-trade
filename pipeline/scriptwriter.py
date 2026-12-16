"""Hook-first scriptwriter and social copy engine powered by Gemini."""

from __future__ import annotations

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from .config import BRAND_NAME, TEXT_MODELS
from .trends import TrendBrief


class SceneBeat(BaseModel):
    """One visual + narration beat in the short video."""

    beat_number: int
    role: str = Field(description="One of: hook, origin, secret, export_math, payoff_cta")
    spoken_text: str = Field(description="Natural spoken sentences for this beat (no stage directions)")
    image_prompt: str = Field(
        description="Vertical 9:16 photorealistic editorial prompt with warm spice-trade lighting, no text in image"
    )
    pexels_query: str = Field(description="2-3 word stock video search query matching this beat")
    prefer_stock: bool = Field(description="True if real stock B-roll fits well, False if AI hero visual is better")


class EpisodeScript(BaseModel):
    """Complete structured reel blueprint: hooks, scenes, and multi-platform copy."""

    slug: str = Field(description="Kebab-case filename slug, e.g. malabar-black-pepper")
    hook_candidates: list[str] = Field(description="Three 0-2 second hook candidates")
    selected_hook: str = Field(description="The strongest curiosity-gap hook under 12 words")
    hook_rationale: str = Field(description="One sentence on why this hook stops scrolling in 2 seconds")
    angle: str = Field(description="Core trade insight in one line")
    scenes: list[SceneBeat] = Field(description="Exactly 5 cohesive beats totaling 75-95 spoken words (~32-40s)")
    instagram_caption: str = Field(description="Punchy Instagram Reel caption with 5 niche hashtags")
    youtube_title: str = Field(description="YouTube Shorts title under 70 chars with #Shorts")
    youtube_description: str = Field(description="YouTube Shorts 2-line description with tags")
    x_post: str = Field(description="Tight X post under 260 chars highlighting the origin trade insight")


def write_episode_script(client: genai.Client, brief: TrendBrief) -> EpisodeScript:
    """Generate a high-retention 9:16 script, visual storyboard, and social copy."""
    facts_text = "\n".join(f"- {f}" for f in brief.key_facts)

    prompt = f"""You are the Head Viral Scriptwriter for "{BRAND_NAME}", a short-form video page
revealing how Indian origin spices power global food and export markets.

EPISODE BRIEF:
- Topic: {brief.topic}
- Spice: {brief.spice}
- Origin Region: {brief.origin_region}
- Trend Signal: {brief.trend_signal}
- Target Hook Angle: {brief.target_hook_angle}
- Verified Facts:
{facts_text}

CRAFT RULES (CRITICAL FOR HIGH SCORE):
1. Story Structure (32–40 seconds total, 75–95 words total spoken):
   - Beat 1 (hook): MUST stop the scroll in the first 2 seconds. Sharp contrast, number, or surprising trade truth. Under 12 words.
   - Beat 2 (origin): Ground it in the exact Indian soil/town/harvest ritual.
   - Beat 3 (secret): Why quality/chemistry/GI-tag makes this origin unbeatable.
   - Beat 4 (export_math): Global buyers, price premium, or supply-chain surprise.
   - Beat 5 (payoff_cta): Crisp takeaway + natural CTA to follow "{BRAND_NAME}" for the next origin story.
2. Spoken copy ONLY in `spoken_text`: no emojis, no brackets, no "[pause]", no hashtags. Short punchy sentences for crisp voiceover and huge captions.
3. Visual style consistency across all 5 `image_prompt` fields:
   "Editorial macro food & trade photography, warm golden-amber and deep espresso shadows, rich texture, vertical 9:16 framing, 35mm lens, NO text or watermarks in the image."
4. Generate exactly 5 scenes.

Return JSON matching the schema."""

    last_err: Exception | None = None
    for model in TEXT_MODELS:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=EpisodeScript,
                    temperature=0.7,
                ),
            )
            if resp.text:
                return EpisodeScript.model_validate_json(resp.text)
        except Exception as exc:
            last_err = exc

    raise RuntimeError(f"Gemini scriptwriter failed: {last_err}")

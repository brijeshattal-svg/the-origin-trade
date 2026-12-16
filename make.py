"""One-command CLI for The Origin Trade automated short-form video pipeline."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from google import genai

from pipeline.config import DEFAULT_VOICE, OUTPUT_DIR, TMP_DIR, ensure_dirs, get_ffmpeg_exe
from pipeline.memory import record_episode
from pipeline.music import generate_ambient_bed
from pipeline.renderer import assemble_final_video
from pipeline.scriptwriter import EpisodeScript, SceneBeat, write_episode_script
from pipeline.trends import TrendBrief, discover_trending_topic
from pipeline.visuals import acquire_scene_visuals
from pipeline.voice import generate_voice_beats


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:48] or "origin-episode"


def _write_social_pack(script: EpisodeScript, brief: TrendBrief, out_dir: Path, video_path: Path) -> Path:
    """Save ready-to-post captions & hook analysis alongside the final MP4."""
    pack_path = out_dir / f"{script.slug}_post_pack.md"
    content = f"""# {script.slug} — Post Pack

- **Video File:** `{video_path.name}`
- **Spice / Origin:** {brief.spice} ({brief.origin_region})
- **Trend Signal:** {brief.trend_signal}
- **Selected Hook (0-2s):** {script.selected_hook}
- **Hook Candidates Considered:**
  1. {script.hook_candidates[0] if len(script.hook_candidates) > 0 else ""}
  2. {script.hook_candidates[1] if len(script.hook_candidates) > 1 else ""}
  3. {script.hook_candidates[2] if len(script.hook_candidates) > 2 else ""}
- **Why It Works:** {script.hook_rationale}

## Instagram Reels Caption
{script.instagram_caption}

## YouTube Shorts
**Title:** {script.youtube_title}

**Description:**
{script.youtube_description}

## X (Twitter) Post
{script.x_post}
"""
    pack_path.write_text(content, encoding="utf-8")
    return pack_path


def _mock_brief_and_script(topic: str | None) -> tuple[TrendBrief, EpisodeScript]:
    """Offline deterministic smoke-test fixture (no API key required)."""
    chosen = topic or "Why Malabar Black Pepper Once Traded Gram for Gram With Gold"
    brief = TrendBrief(
        topic=chosen,
        spice="Malabar Black Pepper",
        origin_region="Kozhikode & Wayanad, Kerala",
        trend_signal="Global culinary & spice supply chain interest in GI-tagged Indian Tellicherry pepper",
        key_facts=[
            "Tellicherry Garbled Extra Bold berries are left on the vine longer for deeper piperine oil.",
            "Ancient Roman ships sailed to Kerala's Malabar coast purely for this black gold.",
            "Today India exports GI-tagged Malabar pepper to over 100 countries worldwide.",
            "Single-origin peppercorns command up to 3x the price of generic bulk blends.",
        ],
        target_hook_angle="Roman fleets crossed oceans for one berry grown on Kerala vines.",
    )
    script = EpisodeScript(
        slug=_slugify(chosen),
        hook_candidates=[
            "Roman fleets crossed oceans for one tiny Kerala berry.",
            "Why does one Indian peppercorn sell for three times bulk price?",
            "This black seed was literally spent like gold coins.",
        ],
        selected_hook="Roman fleets crossed oceans for one tiny Kerala berry.",
        hook_rationale="Pairs an epic historical visual with a hyper-specific Indian origin in under 2 seconds.",
        angle="How GI-tagged Malabar Tellicherry pepper turns terroir into global export value.",
        scenes=[
            SceneBeat(
                beat_number=1,
                role="hook",
                spoken_text="Roman fleets crossed oceans for one tiny Kerala berry.",
                image_prompt="Macro cinematic shot of black peppercorns spilling onto dark teak wood, golden light",
                pexels_query="black pepper spices",
                prefer_stock=False,
            ),
            SceneBeat(
                beat_number=2,
                role="origin",
                spoken_text="In the misty hills of Wayanad and Malabar, pepper vines climb ancient shade trees.",
                image_prompt="Lush green Kerala spice plantation pepper vines in morning mist",
                pexels_query="green forest plantation",
                prefer_stock=True,
            ),
            SceneBeat(
                beat_number=3,
                role="secret",
                spoken_text="Farmers leave Tellicherry berries on the vine longer, locking in intense piperine aroma.",
                image_prompt="Close up of vibrant green and black peppercorn clusters on vine",
                pexels_query="harvest spices",
                prefer_stock=False,
            ),
            SceneBeat(
                beat_number=4,
                role="export_math",
                spoken_text="That single-origin GI tag commands up to three times the price of generic bulk pepper.",
                image_prompt="Burlap export sacks stamped India Origin filled with glossy black peppercorns",
                pexels_query="shipping cargo spices",
                prefer_stock=True,
            ),
            SceneBeat(
                beat_number=5,
                role="payoff_cta",
                spoken_text="Real spice value starts at the soil. Follow The Origin Trade for the next export secret.",
                image_prompt="Artisan copper bowl of Tellicherry black pepper in moody golden studio light",
                pexels_query="gourmet spices cooking",
                prefer_stock=False,
            ),
        ],
        instagram_caption=(
            "Before oil, this Kerala berry moved the global economy. Malabar Tellicherry black pepper "
            "proves origin terroir beats commodity volume every time. #TheOriginTrade #IndianSpices "
            "#MalabarPepper #SpiceExports #OriginMatters"
        ),
        youtube_title="Why Kerala's Black Pepper Was Traded Like Gold #Shorts",
        youtube_description=(
            "From Wayanad vines to 100+ export markets — how GI-tagged Malabar Tellicherry pepper earns 3x bulk prices.\n"
            "#TheOriginTrade #IndianSpices #GlobalTrade"
        ),
        x_post=(
            "Roman ships crossed oceans for Malabar black pepper. Today, GI-tagged Tellicherry peppercorns "
            "still earn up to 3x generic bulk blends in global spice exports. Origin is the moat."
        ),
    )
    return brief, script


def run_pipeline(topic: str | None = None, voice: str = DEFAULT_VOICE, dry_run: bool = False) -> Path:
    """Execute the full end-to-end Topic -> 1080x1920 MP4 pipeline."""
    ensure_dirs()
    ffmpeg_exe = get_ffmpeg_exe()

    if dry_run:
        print("[1/6] Dry-run mode: loading deterministic Origin Trade fixture...")
        brief, script = _mock_brief_and_script(topic)
        client = genai.Client(api_key="dry-run-placeholder")
    else:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "your_gemini_api_key_here":
            raise SystemExit(
                "Missing GEMINI_API_KEY! Copy .env.example to .env and add your Gemini API key, "
                "or run `python make.py --dry-run` to test the offline render pipeline."
            )
        client = genai.Client(api_key=api_key)
        print("[1/6] Scouting Google Trends + Gemini Search + Memory...")
        brief = discover_trending_topic(client, user_topic=topic)
        print(f"      -> Topic: {brief.topic} ({brief.origin_region})")

        print("[2/6] Engineering hooks, 5-beat script, and social copy with Gemini...")
        script = write_episode_script(client, brief)
        print(f"      -> Hook (0-2s): {script.selected_hook}")

    slug = _slugify(script.slug or brief.spice)
    script.slug = slug
    work_dir = TMP_DIR / slug
    work_dir.mkdir(parents=True, exist_ok=True)

    print("[3/6] Generating natural voiceover + word-level timestamps...")
    beat_texts = [s.spoken_text for s in script.scenes]
    voice_track = generate_voice_beats(beat_texts, work_dir, ffmpeg_exe, voice=voice)
    print(f"      -> Voice ready ({voice_track.duration:.1f}s, {len(voice_track.words)} word timings)")

    print("[4/6] Acquiring 9:16 visuals (Pexels B-roll + Gemini AI images)...")
    if dry_run:
        # Use editorial fallback cards directly in dry-run without hitting network image API
        from pipeline.visuals import SceneAsset, _render_editorial_fallback

        assets = []
        for beat in script.scenes:
            img_path = work_dir / f"scene_{beat.beat_number:02d}.png"
            _render_editorial_fallback(brief.spice, beat, img_path)
            assets.append(SceneAsset(beat_number=beat.beat_number, kind="image", path=img_path, source="dry-run-card"))
    else:
        assets = acquire_scene_visuals(client, brief.spice, script.scenes, work_dir)
    print(f"      -> Prepared {len(assets)} visual scenes: {[a.source for a in assets]}")

    print("[5/6] Synthesizing zero-copyright ambient music bed...")
    music_wav = generate_ambient_bed(voice_track.duration, work_dir / "music_bed.wav")

    output_mp4 = OUTPUT_DIR / f"{slug}.mp4"
    print("[6/6] Rendering 1080x1920 MP4 with Ken Burns motion + burned-in captions...")
    assemble_final_video(
        ffmpeg_exe=ffmpeg_exe,
        spice=brief.spice,
        assets=assets,
        beat_durations=voice_track.beat_durations,
        words=voice_track.words,
        voice_wav=voice_track.audio_path,
        music_wav=music_wav,
        work_dir=work_dir,
        output_mp4=output_mp4,
    )

    pack_path = _write_social_pack(script, brief, OUTPUT_DIR, output_mp4)
    (work_dir / "episode_metadata.json").write_text(
        json.dumps({"brief": brief.__dict__, "script": script.model_dump()}, indent=2),
        encoding="utf-8",
    )

    if not dry_run:
        record_episode(
            slug=slug,
            topic=brief.topic,
            spice=brief.spice,
            origin_region=brief.origin_region,
            hook=script.selected_hook,
            angle=script.angle,
            trend_source=brief.trend_signal,
            output_video=str(output_mp4.relative_to(OUTPUT_DIR.parent)),
        )

    print(f"\nDONE! Video saved to: {output_mp4}")
    print(f"Social captions saved to: {pack_path}")
    return output_mp4


def main() -> int:
    parser = argparse.ArgumentParser(
        description="The Origin Trade: one-command AI short-form video generator for Indian spice exports."
    )
    parser.add_argument(
        "topic",
        nargs="?",
        default=None,
        help="Optional spice/export topic. Omit to auto-pick from live Google Trends + Gemini + Memory.",
    )
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="edge-tts voice name (default: en-IN-PrabhatNeural)")
    parser.add_argument("--dry-run", action="store_true", help="Render an offline test video without API calls")
    args = parser.parse_args()

    try:
        run_pipeline(topic=args.topic, voice=args.voice, dry_run=args.dry_run)
        return 0
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

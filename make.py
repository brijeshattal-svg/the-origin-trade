"""OriginTrade — India's Spice Trade Decoded: One-command automated vertical video pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

OUTPUT_DIR = ROOT_DIR / "output"
REPORTS_DIR = ROOT_DIR / "reports"
TMP_DIR = ROOT_DIR / "assets" / "tmp"


def run_environment_check() -> int:
    """Verify Python dependencies, FFmpeg, local dossiers, and secret hygiene."""
    import importlib

    print("Running OriginTrade preflight checks...")
    required_pkgs = ["edge_tts", "PIL", "numpy", "imageio_ffmpeg", "requests", "pydantic", "dotenv"]
    for pkg in required_pkgs:
        importlib.import_module(pkg)
    print(f"  [OK] Python {sys.version.split()[0]} and core packages available")

    from production.voice import get_ffmpeg_exe

    ffmpeg_exe = get_ffmpeg_exe()
    print(f"  [OK] FFmpeg resolved: {ffmpeg_exe}")

    from research.sources import resolve_topic_dossier

    dossier = resolve_topic_dossier(topic="cardamom-exports")
    assert dossier is not None
    print(f"  [OK] Preloaded dossier verified: {dossier.title} ({len(dossier.verified_claims)} claims)")

    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8") if (ROOT_DIR / ".gitignore").exists() else ""
    if ".env" not in gitignore:
        print("  [FAIL] .env missing from .gitignore", file=sys.stderr)
        return 1
    print("  [OK] .env protected by .gitignore")
    return 0


def run_pipeline(*, topic: str | None = None, topic_file: str | None = None, voice: str = "en-IN-PrabhatNeural") -> int:
    """Execute: Research -> Score -> Hook -> Script -> Verify -> Voice -> Visuals -> Captions -> Render -> Audit."""
    from agents.fact_checker import audit_script
    from agents.hook_writer import generate_hooks
    from agents.researcher import run_research
    from agents.script_writer import write_script
    from production.audit import run_quality_audit
    from production.render import render_final_video
    from production.voice import synthesize_narration

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/7] Researching & scoring topic...")
    dossier, score = run_research(topic=topic, topic_file=topic_file)
    print(f"      -> {dossier.title} (Score: {score.total}/100)")

    print("[2/7] Generating & selecting opening hook...")
    hooks = generate_hooks(dossier)
    print(f"      -> Hook: {hooks.selected_hook}")

    print("[3/7] Writing structured vertical script...")
    script = write_script(dossier, hooks)

    print("[4/7] Fact-checking all claims against verified sources...")
    verification = audit_script(script.full_narration, dossier)
    print(f"      -> Verified {len(verification.verified_numbers_found)} numerical claims against official sources")

    work_dir = TMP_DIR / script.slug
    work_dir.mkdir(parents=True, exist_ok=True)

    print("[5/7] Synthesizing natural voiceover + word timestamps (Edge TTS)...")
    voice_out = synthesize_narration([s.spoken_text for s in script.scenes], work_dir, voice=voice)
    print(f"      -> Voiceover ready: {voice_out.duration:.2f}s, {len(voice_out.words)} words")

    print("[6/7] Rendering 1080x1920 motion graphics, captions, thumbnail, and H.264 MP4...")
    artifacts = render_final_video(script=script, voice=voice_out, work_dir=work_dir, output_dir=OUTPUT_DIR)

    # Save script, sources, and social copy alongside MP4
    (OUTPUT_DIR / f"{script.slug}_script.json").write_text(
        json.dumps(script.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (OUTPUT_DIR / f"{script.slug}_sources.json").write_text(
        json.dumps(dossier.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    post_md = f"""# {script.title}

- **Video:** `{artifacts['mp4'].name}`
- **Thumbnail:** `{artifacts['thumbnail'].name}`
- **Captions:** `{artifacts['srt'].name}`
- **Hook:** {hooks.selected_hook}

## Instagram Reels
{script.instagram_caption}

## YouTube Shorts
**{script.youtube_title}**
{script.youtube_description}

## X
{script.x_post}
"""
    (OUTPUT_DIR / f"{script.slug}_post_pack.md").write_text(post_md, encoding="utf-8")

    print("[7/7] Running FFmpeg QC audit & generating production report...")
    report = run_quality_audit(
        mp4_path=artifacts["mp4"],
        srt_path=artifacts["srt"],
        thumb_path=artifacts["thumbnail"],
        script=script,
        dossier=dossier,
        topic_score=score,
        verification=verification,
        reports_dir=REPORTS_DIR,
    )

    print(f"\nAudit status: {'PASSED' if report.passed else 'FAILED'}")
    print(f"Video:     {artifacts['mp4']}")
    print(f"Thumbnail: {artifacts['thumbnail']}")
    print(f"Captions:  {artifacts['srt']}")
    print(f"Report:    {REPORTS_DIR / f'{script.slug}_report.md'}")

    if not report.passed:
        print(f"Audit failures: {report.failures}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="OriginTrade — India's Spice Trade Decoded: automated 9:16 video pipeline."
    )
    parser.add_argument(
        "--topic",
        default="auto",
        help="Topic slug ('auto' or 'cardamom-exports', default: auto).",
    )
    parser.add_argument(
        "--topic-file",
        default=None,
        help="Path to a manual verified research JSON file (e.g. research/cardamom.json).",
    )
    parser.add_argument("--voice", default="en-IN-PrabhatNeural", help="Edge TTS voice name.")
    parser.add_argument("--check", action="store_true", help="Run preflight environment and config checks.")
    args = parser.parse_args()

    try:
        if args.check:
            return run_environment_check()
        return run_pipeline(topic=args.topic, topic_file=args.topic_file, voice=args.voice)
    except Exception as exc:
        print(f"Pipeline error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

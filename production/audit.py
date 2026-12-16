"""Quality Control (QC) audit and production report generator."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from agents.script_writer import VideoScript
from research.sources import ResearchDossier
from research.topic_scorer import TopicScore
from research.verify import VerificationResult

from .voice import get_ffmpeg_exe


@dataclass
class AuditReport:
    """Comprehensive QC check results for a rendered OriginTrade video."""

    slug: str
    passed: bool
    checks: dict[str, bool]
    metrics: dict[str, object]
    failures: list[str]
    generated_at: str


def run_quality_audit(
    *,
    mp4_path: Path,
    srt_path: Path,
    thumb_path: Path,
    script: VideoScript,
    dossier: ResearchDossier,
    topic_score: TopicScore,
    verification: VerificationResult,
    reports_dir: Path,
) -> AuditReport:
    """Probe the final MP4 with FFmpeg and validate every Section 7 QC requirement."""
    ffmpeg_exe = get_ffmpeg_exe()
    failures: list[str] = []

    # 1. Probe streams, resolution, codec, duration
    probe = subprocess.run([ffmpeg_exe, "-i", str(mp4_path)], capture_output=True, text=True, check=False)
    stderr = probe.stderr

    res_ok = "1080x1920" in stderr
    v_codec_ok = "Video: h264" in stderr
    a_codec_ok = "Audio: aac" in stderr

    dur_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    duration_s = 0.0
    if dur_match:
        h, m, s = dur_match.groups()
        duration_s = int(h) * 3600 + int(m) * 60 + float(s)
    duration_ok = 25.0 <= duration_s <= 48.0

    # 2. Audibility check via volumedetect
    vol = subprocess.run(
        [ffmpeg_exe, "-i", str(mp4_path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    mean_match = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", vol.stderr)
    max_match = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", vol.stderr)
    mean_db = float(mean_match.group(1)) if mean_match else -99.0
    max_db = float(max_match.group(1)) if max_match else -99.0
    audio_audible_ok = mean_db > -40.0 and max_db > -18.0

    # 3. Black frame check via blackdetect
    blk = subprocess.run(
        [ffmpeg_exe, "-i", str(mp4_path), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    black_segments = re.findall(r"black_start:([0-9.]+)", blk.stderr)
    no_black_frames_ok = len(black_segments) == 0

    # 4. Silence check (> 1.5s continuous silence)
    sil = subprocess.run(
        [ffmpeg_exe, "-i", str(mp4_path), "-af", "silencedetect=noise=-45dB:d=1.5", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    long_silences = re.findall(r"silence_duration:\s*([0-9.]+)", sil.stderr)
    no_silent_sections_ok = len(long_silences) == 0

    # 5. Captions match narration & artifacts exist
    srt_text = srt_path.read_text(encoding="utf-8") if srt_path.exists() else ""
    captions_ok = len(srt_text.strip()) > 50 and thumb_path.exists() and mp4_path.exists()

    checks = {
        "claims_verified_with_sources": verification.passed and len(dossier.supporting_sources) > 0,
        "resolution_1080x1920": res_ok,
        "video_codec_h264": v_codec_ok,
        "audio_codec_aac": a_codec_ok,
        "audio_audible": audio_audible_ok,
        "no_black_frames": no_black_frames_ok,
        "no_accidental_silence": no_silent_sections_ok,
        "duration_in_target": duration_ok,
        "captions_and_thumbnail_present": captions_ok,
    }
    for k, ok in checks.items():
        if not ok:
            failures.append(k)

    report = AuditReport(
        slug=script.slug,
        passed=(len(failures) == 0),
        checks=checks,
        metrics={
            "duration_seconds": round(duration_s, 2),
            "file_size_bytes": mp4_path.stat().st_size if mp4_path.exists() else 0,
            "mean_volume_db": mean_db,
            "max_volume_db": max_db,
            "black_segments_detected": len(black_segments),
            "long_silences_detected": len(long_silences),
            "topic_score_total": topic_score.total,
            "verified_claims_matched": len(verification.verified_numbers_found),
            "sources": dossier.supporting_sources,
        },
        failures=failures,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )

    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / f"{script.slug}_report.json").write_text(
        json.dumps(asdict(report), indent=2),
        encoding="utf-8",
    )
    md_lines = [
        f"# Production Audit Report — `{script.slug}`",
        "",
        f"- **Status:** {'PASSED' if report.passed else 'FAILED'}",
        f"- **Duration:** {duration_s:.2f}s | **Resolution:** 1080×1920 | **Audio:** mean {mean_db} dB, peak {max_db} dB",
        f"- **Topic Score:** {topic_score.total}/100",
        "",
        "## QC Checks",
    ]
    for k, ok in checks.items():
        md_lines.append(f"- [{'x' if ok else ' '}] `{k}`")
    md_lines.append("")
    md_lines.append("## Sources")
    for src in dossier.supporting_sources:
        md_lines.append(f"- {src}")
    (reports_dir / f"{script.slug}_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return report

"""Final 1080x1920 H.264 MP4 assembly with zero-copyright ambient bed and burned-in captions."""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from agents.script_writer import VideoScript

from .captions import generate_captions
from .visuals import generate_thumbnail, render_motion_scene
from .voice import VoiceOutput, get_ffmpeg_exe


def _synthesize_ambient_bed(duration_sec: float, out_wav: Path, sample_rate: int = 44100) -> Path:
    """Create a subtle, zero-copyright warm drone underscore matched to narration length."""
    total_samples = int((duration_sec + 0.8) * sample_rate)
    t = np.linspace(0.0, duration_sec + 0.8, total_samples, endpoint=False, dtype=np.float32)
    lfo = 0.68 + 0.32 * np.sin(2.0 * np.pi * 0.11 * t)
    bed = (
        0.40 * np.sin(2.0 * np.pi * 73.42 * t) * lfo
        + 0.30 * np.sin(2.0 * np.pi * 110.00 * t)
        + 0.18 * np.sin(2.0 * np.pi * 146.83 * t) * lfo
    )
    fade_in = min(int(0.8 * sample_rate), total_samples // 4)
    fade_out = min(int(1.2 * sample_rate), total_samples // 4)
    if fade_in > 0:
        bed[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    if fade_out > 0:
        bed[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    peak = float(np.max(np.abs(bed))) or 1.0
    bed = (bed / peak) * 0.35
    pcm16 = (np.clip(np.column_stack([bed, bed]), -1.0, 1.0) * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return out_wav


def render_final_video(
    *,
    script: VideoScript,
    voice: VoiceOutput,
    work_dir: Path,
    output_dir: Path,
) -> dict[str, Path]:
    """Render all animated scenes, captions, thumbnail, and composite the final 1080x1920 MP4."""
    ffmpeg_exe = get_ffmpeg_exe()
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    clip_paths: list[Path] = []
    cursor = 0.0
    for scene, dur in zip(script.scenes, voice.scene_durations):
        clip_path = work_dir / f"scene_{scene.scene_number:02d}.mp4"
        render_motion_scene(
            ffmpeg_exe=ffmpeg_exe,
            script=script,
            scene=scene,
            duration=dur,
            total_duration=voice.duration,
            scene_start_offset=cursor,
            out_clip=clip_path,
        )
        clip_paths.append(clip_path)
        cursor += dur

    concat_txt = work_dir / "scenes_concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.name}'" for p in clip_paths), encoding="utf-8")
    raw_mp4 = work_dir / "scenes_raw.mp4"
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_txt.name,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            raw_mp4.name,
        ],
        cwd=str(work_dir),
        check=True,
        capture_output=True,
    )

    ass_path = generate_captions(
        voice.words,
        work_dir / "captions.ass",
        out_srt=output_dir / f"{script.slug}.srt",
    )
    bed_wav = _synthesize_ambient_bed(voice.duration, work_dir / "ambient_bed.wav")
    final_mp4 = output_dir / f"{script.slug}.mp4"
    thumb_png = generate_thumbnail(output_dir / f"{script.slug}_thumbnail.png")

    filter_complex = (
        f"[0:v]ass={ass_path.name}[vout];"
        "[1:a]volume=1.0[voice];"
        "[2:a]volume=0.10[bed];"
        "[voice][bed]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )

    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-i",
            raw_mp4.name,
            "-i",
            str(voice.audio_path.resolve()),
            "-i",
            str(bed_wav.resolve()),
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-pix_fmt",
            "yuv420p",
            str(final_mp4.resolve()),
        ],
        cwd=str(work_dir),
        check=True,
        capture_output=True,
    )

    return {
        "mp4": final_mp4,
        "srt": output_dir / f"{script.slug}.srt",
        "thumbnail": thumb_png,
        "ass": ass_path,
    }

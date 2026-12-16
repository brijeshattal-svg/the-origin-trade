# ORIGINTRADE — India's Spice Trade Decoded

Automated vertical (`1080×1920`, 9:16) short-form video engine for Indian spice export market intelligence.

**Pipeline:** `Research → Verify → Score → Select → Hook → Script → Voice → Visuals → Captions → Render → Audit`

## Repository Layout

- `research/` — Trend discovery (`trends.py`), verified source loader (`sources.py`, `cardamom.json`), 100-point rubric (`topic_scorer.py`), and numerical/guardrail verification (`verify.py`)
- `agents/` — Editorial pipeline (`researcher.py`, `fact_checker.py`, `hook_writer.py`, `script_writer.py`)
- `production/` — Edge TTS narration (`voice.py`), Charcoal/Ivory/Turmeric/Emerald 30fps animated data visuals (`visuals.py`), ASS/SRT captions (`captions.py`), H.264 MP4 assembly (`render.py`), and FFmpeg QC audit (`audit.py`)
- `prompts/` — Versioned hook and script prompt templates
- `output/` — Generated `.mp4`, `_thumbnail.png`, `.srt`, `_script.json`, `_sources.json`, and `_post_pack.md`
- `reports/` — Automated production audit reports (`.json` and `.md`)

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # optional: add GEMINI_API_KEY / PEXELS_API_KEY (never commit .env!)
```

## Required Commands

```powershell
# Preflight environment & security check
python make.py --check

# Run preloaded verified Cardamom Exports story
python make.py --topic cardamom-exports

# Run from a manual research JSON file
python make.py --topic-file research/cardamom.json

# Auto-discover and render
python make.py --topic auto
```

## Quality Control Audit

Every run probes the final MP4 with FFmpeg (`1080×1920`, H.264/AAC, duration, `volumedetect` audibility, `blackdetect`, `silencedetect`), verifies all numerical claims against cited URLs (`indianspices.com`, `ibef.org`), and writes a pass/fail report under `reports/`.

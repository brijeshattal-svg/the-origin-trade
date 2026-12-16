# The Origin Trade — Automated Spice Export Video Engine

> **One command in, one `1080×1920` vertical short video out.**  
> Built for **The Origin Trade**: uncovering how Indian origin spices, GI tags, and terroir power global export markets.

## How the Pipeline Works

1. **Trend & Signal Scout (`pipeline/trends.py`)**  
   Reads live Google Trends RSS feeds (`IN` + `US`) and queries **Gemini 3.7 Flash with Google Search grounding** to find timely spice export, pricing, and origin stories.
2. **Topic & Hook Memory (`pipeline/memory.py`)**  
   Reads and updates `memory/topics.json` so the channel never repeats a spice or hook angle across runs.
3. **Hook-First Scriptwriter (`pipeline/scriptwriter.py`)**  
   Generates 3 scroll-stopping 0–2s hooks, selects the sharpest one, writes a tight 32–40s 5-beat story, and outputs ready-to-post copy for **Instagram Reels**, **YouTube Shorts**, and **X**.
4. **Natural Voice + Word Timings (`pipeline/voice.py`)**  
   Synthesizes crisp Indian-English narration (`edge-tts`) with exact `WordBoundary` timestamps.
5. **Hybrid 9:16 Visuals (`pipeline/visuals.py`)**  
   Uses **Gemini 9:16 editorial image generation** (`gemini-3.1-flash-image-preview`) plus optional **Pexels 9:16 stock B-roll** (`PEXELS_API_KEY`).
6. **Audio Bed + FFmpeg Composite (`pipeline/music.py`, `pipeline/renderer.py`)**  
   Generates a zero-copyright warm ambient underscore, applies smooth Ken Burns motion, brand header badge, and **large word-highlighted burned-in captions** into `output/<slug>.mp4`.

---

## Quick Start (One Command)

```bash
# 1. Install dependencies
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure API key (never commit .env!)
copy .env.example .env          # add GEMINI_API_KEY=...

# 3. Auto-pick a trending spice export topic and render MP4
python make.py

# Or pass any custom topic directly:
python make.py "Why Kashmiri Saffron Costs More Than Gold"
```

Outputs are written to `output/`:
- `output/<slug>.mp4` — `1080×1920` H.264/AAC vertical video ready for Reels, Shorts & X
- `output/<slug>_post_pack.md` — 3 hook candidates + tailored captions for IG, YT Shorts & X

## Scheduled Automation

[`.github/workflows/daily_reel.yml`](.github/workflows/daily_reel.yml) runs `python make.py` daily at **08:30 IST** (or via manual `workflow_dispatch`) and commits the new MP4 and updated `memory/topics.json`. Add `GEMINI_API_KEY` (and optionally `PEXELS_API_KEY`) in **Repo Settings → Secrets and variables → Actions**.

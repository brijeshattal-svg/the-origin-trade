"""Live trend discovery with strict separation of observed signals vs inferred relevance."""

from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import date

import requests

from .sources import ResearchDossier, VerifiedClaim, load_dossier_file, RESEARCH_DIR

TRENDS_RSS_URLS = [
    ("IN", "https://trends.google.com/trending/rss?geo=IN"),
    ("US", "https://trends.google.com/trending/rss?geo=US"),
]

INDUSTRY_PAGES = [
    "https://www.indianspices.com/box2info.html",
]


def fetch_google_trends_rss(limit_per_geo: int = 12) -> list[dict[str, str]]:
    """Fetch observed Google Trends RSS items without inventing search volume."""
    observed: list[dict[str, str]] = []
    for geo, url in TRENDS_RSS_URLS:
        try:
            resp = requests.get(url, timeout=8, headers={"User-Agent": "OriginTradeResearch/1.0"})
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item")[:limit_per_geo]:
                title_el = item.find("title")
                traffic_el = item.find("{https://trends.google.com/trending/rss}approx_traffic")
                if title_el is not None and title_el.text:
                    observed.append(
                        {
                            "geo": geo,
                            "term": title_el.text.strip(),
                            "observed_approx_traffic": traffic_el.text.strip() if traffic_el is not None and traffic_el.text else "unreported",
                            "source_url": url,
                        }
                    )
        except Exception:
            continue
    return observed


def fetch_spices_board_snapshot() -> dict[str, str]:
    """Fetch observed text snippet from Spices Board India official page if reachable."""
    url = INDUSTRY_PAGES[0]
    try:
        resp = requests.get(url, timeout=10, headers={"User-Agent": "OriginTradeResearch/1.0"})
        resp.raise_for_status()
        clean = re.sub(r"<[^>]+>", " ", resp.text)
        clean = re.sub(r"\s+", " ", clean).strip()
        return {"url": url, "status": "reachable", "excerpt": clean[:1200]}
    except Exception as exc:
        return {"url": url, "status": f"unreachable ({type(exc).__name__})", "excerpt": ""}


def discover_auto_dossier() -> ResearchDossier:
    """Discover a live verified spice-trade topic, falling back transparently to local verified dossiers."""
    trends = fetch_google_trends_rss()
    board = fetch_spices_board_snapshot()

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and api_key != "your_gemini_api_key_here":
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            prompt = (
                "Find ONE verified recent Indian spice export news item from official industry sources "
                "(Spices Board India indianspices.com, IBEF, PIB, APEDA, or DGCI&S). "
                "Return ONLY JSON with keys: slug, title, category, spice, origin_region, "
                "publication_date, primary_source_url, supporting_sources (list of URLs), "
                "verified_claims (list of {id, metric, value, unit, formatted, source_url}), "
                "guardrails (list of factual caveats). Never invent numbers or social engagement."
            )
            resp = client.models.generate_content(
                model="gemini-3.7-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                    temperature=0.2,
                ),
            )
            raw = (resp.text or "").strip()
            s, e = raw.find("{"), raw.rfind("}")
            if s != -1 and e != -1:
                data = json.loads(raw[s : e + 1])
                claims = [VerifiedClaim(**c) for c in data.get("verified_claims", [])]
                if claims and data.get("supporting_sources"):
                    return ResearchDossier(
                        slug=data["slug"],
                        title=data["title"],
                        category=data.get("category", "Spice market intelligence"),
                        spice=data.get("spice", "Indian Spices"),
                        origin_region=data.get("origin_region", "India"),
                        publication_date=data.get("publication_date", str(date.today())),
                        research_date=str(date.today()),
                        primary_source_url=data["primary_source_url"],
                        supporting_sources=list(data["supporting_sources"]),
                        verified_claims=claims,
                        guardrails=list(data.get("guardrails", [])),
                        search_social_evidence={
                            "observed": f"Google Trends RSS items scanned: {len(trends)}; Spices Board status: {board['status']}",
                            "inferred": "Selected via Gemini Google Search grounding on official trade publications.",
                        },
                    )
        except Exception:
            pass

    # Deterministic verified fallback if live LLM search is unconfigured/unavailable
    dossier = load_dossier_file(RESEARCH_DIR / "cardamom.json")
    dossier.research_date = str(date.today())
    dossier.search_social_evidence["observed"] = (
        f"{dossier.search_social_evidence.get('observed', '')} | "
        f"Live check: Google Trends RSS items={len(trends)}, Spices Board HTTP={board['status']}."
    ).strip(" |")
    return dossier

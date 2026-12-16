"""Source registry and structured research dossier loader."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RESEARCH_DIR = Path(__file__).resolve().parent

TOPIC_ALIASES: dict[str, Path] = {
    "cardamom-exports": RESEARCH_DIR / "cardamom.json",
    "cardamom": RESEARCH_DIR / "cardamom.json",
}


@dataclass
class VerifiedClaim:
    """One source-backed numerical or factual claim."""

    id: str
    metric: str
    value: float | str
    unit: str
    formatted: str
    source_url: str


@dataclass
class ResearchDossier:
    """Structured, verified research package consumed by editorial and production."""

    slug: str
    title: str
    category: str
    spice: str
    origin_region: str
    publication_date: str
    research_date: str
    primary_source_url: str
    supporting_sources: list[str]
    verified_claims: list[VerifiedClaim]
    guardrails: list[str] = field(default_factory=list)
    search_social_evidence: dict[str, str] = field(default_factory=dict)
    competitor_references: list[str] = field(default_factory=list)
    visual_opportunities: list[str] = field(default_factory=list)
    scores_seed: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "title": self.title,
            "category": self.category,
            "spice": self.spice,
            "origin_region": self.origin_region,
            "publication_date": self.publication_date,
            "research_date": self.research_date,
            "primary_source_url": self.primary_source_url,
            "supporting_sources": self.supporting_sources,
            "verified_claims": [c.__dict__ for c in self.verified_claims],
            "guardrails": self.guardrails,
            "search_social_evidence": self.search_social_evidence,
            "competitor_references": self.competitor_references,
            "visual_opportunities": self.visual_opportunities,
            "scores_seed": self.scores_seed,
        }


def load_dossier_file(path: Path) -> ResearchDossier:
    """Load and validate a structured research JSON file."""
    if not path.exists():
        raise FileNotFoundError(f"Research file not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    claims = [VerifiedClaim(**c) for c in raw.get("verified_claims", [])]
    if not claims or not raw.get("supporting_sources"):
        raise ValueError(f"Research file {path} must include verified_claims and supporting_sources.")
    return ResearchDossier(
        slug=raw["slug"],
        title=raw["title"],
        category=raw.get("category", "Export economics"),
        spice=raw.get("spice", "Indian Spices"),
        origin_region=raw.get("origin_region", "India"),
        publication_date=raw.get("publication_date", ""),
        research_date=raw.get("research_date", ""),
        primary_source_url=raw["primary_source_url"],
        supporting_sources=list(raw["supporting_sources"]),
        verified_claims=claims,
        guardrails=list(raw.get("guardrails", [])),
        search_social_evidence=dict(raw.get("search_social_evidence", {})),
        competitor_references=list(raw.get("competitor_references", [])),
        visual_opportunities=list(raw.get("visual_opportunities", [])),
        scores_seed=dict(raw.get("scores_seed", {})),
    )


def resolve_topic_dossier(topic: str | None = None, topic_file: str | None = None) -> ResearchDossier | None:
    """Resolve a manual topic slug or JSON file to a ResearchDossier if present locally."""
    if topic_file:
        return load_dossier_file(Path(topic_file))
    if topic and topic.lower() in TOPIC_ALIASES:
        return load_dossier_file(TOPIC_ALIASES[topic.lower()])
    if topic:
        candidate = RESEARCH_DIR / f"{topic.lower()}.json"
        if candidate.exists():
            return load_dossier_file(candidate)
    return None

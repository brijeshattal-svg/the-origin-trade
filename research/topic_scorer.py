"""100-point editorial topic scorer matching the OriginTrade rubric."""

from __future__ import annotations

from dataclasses import dataclass

from .sources import ResearchDossier


@dataclass
class TopicScore:
    """Breakdown of the 100-point topic selection score."""

    trend_velocity: int  # /20
    audience_relevance: int  # /20
    evidence_quality: int  # /20
    hook_potential: int  # /20
    visual_potential: int  # /10
    freshness: int  # /10

    @property
    def total(self) -> int:
        return (
            self.trend_velocity
            + self.audience_relevance
            + self.evidence_quality
            + self.hook_potential
            + self.visual_potential
            + self.freshness
        )

    def to_dict(self) -> dict[str, int]:
        return {
            "trend_velocity": self.trend_velocity,
            "audience_relevance": self.audience_relevance,
            "evidence_quality": self.evidence_quality,
            "hook_potential": self.hook_potential,
            "visual_potential": self.visual_potential,
            "freshness": self.freshness,
            "total": self.total,
        }


def score_dossier(dossier: ResearchDossier) -> TopicScore:
    """Score a verified dossier across all 6 editorial criteria (max 100)."""
    seed = dossier.scores_seed or {}
    evidence_pts = min(20, 8 + 3 * len(dossier.verified_claims) + 2 * len(dossier.supporting_sources))
    visual_pts = min(10, 5 + len(dossier.visual_opportunities))

    return TopicScore(
        trend_velocity=int(seed.get("trend_velocity", 16)),
        audience_relevance=int(seed.get("audience_relevance", 18)),
        evidence_quality=int(seed.get("evidence_quality", evidence_pts)),
        hook_potential=int(seed.get("hook_potential", 18)),
        visual_potential=int(seed.get("visual_potential", visual_pts)),
        freshness=int(seed.get("freshness", 9)),
    )

"""Researcher agent: discovers or loads verified spice-trade dossiers."""

from __future__ import annotations

from research.sources import ResearchDossier, resolve_topic_dossier
from research.topic_scorer import TopicScore, score_dossier
from research.trends import discover_auto_dossier


def run_research(topic: str | None = None, topic_file: str | None = None) -> tuple[ResearchDossier, TopicScore]:
    """Resolve manual topic/file or run auto discovery, then score the dossier."""
    if topic_file:
        dossier = resolve_topic_dossier(topic_file=topic_file)
    elif topic and topic.lower() != "auto":
        dossier = resolve_topic_dossier(topic=topic)
        if dossier is None:
            raise ValueError(
                f"Unknown local topic '{topic}'. Use '--topic auto', '--topic cardamom-exports', "
                "or '--topic-file path/to/research.json'."
            )
    else:
        dossier = discover_auto_dossier()

    assert dossier is not None
    score = score_dossier(dossier)
    return dossier, score

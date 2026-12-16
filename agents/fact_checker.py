"""Fact checker agent: audits generated script claims against verified dossier sources."""

from __future__ import annotations

from research.sources import ResearchDossier
from research.verify import VerificationResult, verify_script_claims


def audit_script(spoken_text: str, dossier: ResearchDossier) -> VerificationResult:
    """Verify all claims and guardrails; raise on hard factual violations."""
    result = verify_script_claims(spoken_text, dossier)
    if not result.passed:
        reasons = "; ".join(result.guardrail_violations)
        raise ValueError(f"Fact-check failed: {reasons}")
    return result

"""Claim-to-source verification and factual guardrail audit."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .sources import ResearchDossier


@dataclass
class VerificationResult:
    """Result of auditing script text against verified dossier figures and guardrails."""

    passed: bool
    verified_numbers_found: list[str]
    unverified_numbers: list[str]
    guardrail_violations: list[str]
    warnings: list[str]


# Numbers allowed as structural/fiscal/formatting markers rather than factual claims
ALLOWED_STRUCTURAL_NUMBERS = {
    "2024",
    "25",
    "2025",
    "26",
    "1",
    "2",
    "3",
    "100",
}


def verify_script_claims(script_text: str, dossier: ResearchDossier) -> VerificationResult:
    """Verify every numerical claim in narration against dossier claims and guardrails."""
    lower = script_text.lower()
    violations: list[str] = []
    warnings: list[str] = []

    forbidden_patterns = [
        (r"\bfarmer income\b", r"\bnot[^.]{0,90}farmer income\b", "Script mentions 'farmer income' as a claim without independent verification."),
        (r"\bfarmers earned\b", None, "Script conflates export value with farmer earnings."),
        (r"\bexport volume\b", r"\bnot[^.]{0,90}(?:export )?volume\b", "Script cites 'export volume' when verified figures are export VALUE."),
        (r"\btonnes\b|\btons\b", r"\bnot[^.]{0,90}(?:tonnes|tons)\b", "Script cites tonnage when verified figures are USD export value."),
        (r"caused by higher demand|due to global demand|shortage drove", None, "Script makes unverified demand/supply causality claim."),
    ]
    for pattern, allow_if_negated, reason in forbidden_patterns:
        if re.search(pattern, lower):
            if allow_if_negated and re.search(allow_if_negated, lower):
                continue
            violations.append(reason)

    # Extract all numeric tokens from script text
    raw_nums = re.findall(r"\d[\d,]*(?:\.\d+)?", script_text)
    allowed_values: set[str] = set(ALLOWED_STRUCTURAL_NUMBERS)
    matched_claims: list[str] = []

    for claim in dossier.verified_claims:
        val_str = str(claim.value).replace(",", "")
        allowed_values.add(val_str)
        # Also allow rounded integer forms like 4722 / 4723 / 4430 / 4431 / 184 / 185 / 413
        try:
            fval = float(val_str)
            allowed_values.add(str(int(fval)))
            allowed_values.add(str(round(fval)))
            allowed_values.add(f"{fval:.2f}")
        except ValueError:
            pass
        if val_str in script_text.replace(",", "") or str(round(float(val_str))) in script_text.replace(",", ""):
            matched_claims.append(f"{claim.metric}: {claim.formatted} ({claim.source_url})")

    unverified: list[str] = []
    for num in raw_nums:
        norm = num.replace(",", "")
        if norm not in allowed_values:
            unverified.append(num)

    if unverified:
        violations.append(f"Unverified numerical tokens found in narration: {unverified}")
    if not matched_claims:
        warnings.append("No dossier verified numerical claims were referenced in narration.")

    return VerificationResult(
        passed=(len(violations) == 0),
        verified_numbers_found=matched_claims,
        unverified_numbers=unverified,
        guardrail_violations=violations,
        warnings=warnings,
    )

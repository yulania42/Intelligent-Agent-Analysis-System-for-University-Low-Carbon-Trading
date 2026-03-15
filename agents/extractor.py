"""Extraction agent: filters questionnaires into valid/invalid sets.

Two-phase approach:
1. Rule-based hard filter (free, no API) — below border_low → reject immediately.
2. Claude review for border cases (border_low ≤ score < min_valid_score).
   Score ≥ min_valid_score → accept directly without extra API call.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from agents.base import BaseAgent
from config.prompts import EXTRACTOR_SYSTEM, EXTRACTOR_USER
from config.settings import settings
from core.exceptions import JSONParseError
from core.models import (
    ClassificationResult,
    ExtractionResult,
    Questionnaire,
    Recommendation,
    ValidationResult,
)

logger = logging.getLogger(__name__)

FilterCriteria = dict[str, Any]


class ExtractionAgent(BaseAgent):
    """Extracts valid questionnaires based on scores and optional filter criteria."""

    def extract(
        self,
        questionnaires: list[Questionnaire],
        classifications: dict[str, ClassificationResult],
        validations: dict[str, ValidationResult],
        *,
        min_score: float | None = None,
        filter_topic: str | None = None,
    ) -> ExtractionResult:
        min_s = min_score if min_score is not None else settings.min_valid_score
        border = settings.border_low

        valid_ids: list[str] = []
        invalid_ids: list[str] = []
        rejection_reasons: dict[str, str] = {}
        border_cases: list[Questionnaire] = []

        for q in questionnaires:
            val = validations.get(q.id)
            cls = classifications.get(q.id)

            # --- Topic filter ---
            if filter_topic and cls:
                if filter_topic.lower() not in cls.topic.lower():
                    invalid_ids.append(q.id)
                    rejection_reasons[q.id] = f"Topic filter: required '{filter_topic}', got '{cls.topic}'"
                    continue

            if val is None:
                invalid_ids.append(q.id)
                rejection_reasons[q.id] = "No validation result available"
                continue

            score = val.overall_score

            # Hard reject: critical issues or well below threshold
            if val.has_critical_issues:
                invalid_ids.append(q.id)
                rejection_reasons[q.id] = "Critical validation issues found"
                continue

            if val.recommendation == Recommendation.REJECT or score < border:
                invalid_ids.append(q.id)
                rejection_reasons[q.id] = (
                    f"Score {score:.2f} below minimum threshold {border:.2f}"
                )
                continue

            # Clear accept
            if score >= min_s:
                valid_ids.append(q.id)
                continue

            # Border case: needs AI review
            border_cases.append(q)

        # --- AI review for border cases ---
        ai_reviewed: list[str] = []
        if border_cases:
            logger.info("Sending %d border-case questionnaire(s) for AI review", len(border_cases))
            ai_reviewed, ai_valid, ai_invalid, ai_reasons = self._ai_review(
                border_cases, classifications, validations
            )
            valid_ids.extend(ai_valid)
            invalid_ids.extend(ai_invalid)
            rejection_reasons.update(ai_reasons)

        summary = {
            "total": len(questionnaires),
            "accepted": len(valid_ids),
            "rejected": len(invalid_ids),
            "ai_reviewed": len(ai_reviewed),
            "min_score_threshold": min_s,
            "border_low_threshold": border,
        }
        if filter_topic:
            summary["topic_filter"] = filter_topic

        return ExtractionResult(
            valid_questionnaires=valid_ids,
            invalid_questionnaires=invalid_ids,
            rejection_reasons=rejection_reasons,
            ai_reviewed=ai_reviewed,
            summary=summary,
        )

    def _ai_review(
        self,
        border_cases: list[Questionnaire],
        classifications: dict[str, ClassificationResult],
        validations: dict[str, ValidationResult],
    ) -> tuple[list[str], list[str], list[str], dict[str, str]]:
        """Send border cases to Claude for a final accept/reject decision."""
        cases_data = []
        for q in border_cases:
            cases_data.append({
                "questionnaire": q.model_dump(mode="json"),
                "classification": (
                    classifications[q.id].model_dump(mode="json") if q.id in classifications else {}
                ),
                "validation": (
                    validations[q.id].model_dump(mode="json") if q.id in validations else {}
                ),
            })

        user_msg = EXTRACTOR_USER.format(
            count=len(border_cases),
            cases_json=json.dumps(cases_data, ensure_ascii=False, indent=2),
        )

        ai_reviewed = [q.id for q in border_cases]
        valid_ids: list[str] = []
        invalid_ids: list[str] = []
        rejection_reasons: dict[str, str] = {}

        try:
            raw_data = self._call_json(EXTRACTOR_SYSTEM, user_msg)
        except JSONParseError as exc:
            logger.error("AI review JSON parse error: %s", exc)
            # Fallback: reject all border cases
            for q in border_cases:
                invalid_ids.append(q.id)
                rejection_reasons[q.id] = f"AI review failed: {exc}"
            return ai_reviewed, valid_ids, invalid_ids, rejection_reasons

        for q in border_cases:
            entry = raw_data.get(q.id) or raw_data.get(str(q.id)) or {}
            decision = str(entry.get("decision", "reject")).lower()
            reason = entry.get("reason", "No reason provided by AI")

            if decision == "accept":
                valid_ids.append(q.id)
            else:
                invalid_ids.append(q.id)
                rejection_reasons[q.id] = f"AI review: {reason}"

        return ai_reviewed, valid_ids, invalid_ids, rejection_reasons

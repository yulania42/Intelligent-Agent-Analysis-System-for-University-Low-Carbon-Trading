"""Validation agent: scores questionnaire quality and flags logic issues."""

from __future__ import annotations

import json
import logging
from typing import Any

from agents.base import BaseAgent
from config.prompts import VALIDATOR_SYSTEM, VALIDATOR_USER
from config.settings import settings
from core.exceptions import JSONParseError
from core.models import (
    ClassificationResult,
    Questionnaire,
    Recommendation,
    Severity,
    ValidationIssue,
    ValidationResult,
)

logger = logging.getLogger(__name__)


def _parse_issue(raw: dict[str, Any]) -> ValidationIssue:
    severity_raw = raw.get("severity", "medium").lower()
    try:
        severity = Severity(severity_raw)
    except ValueError:
        severity = Severity.MEDIUM
    return ValidationIssue(
        type=raw.get("type", "other"),
        severity=severity,
        affected_questions=raw.get("affected_questions", []),
        description=raw.get("description", ""),
    )


def _parse_one(raw: dict[str, Any], qid: str) -> ValidationResult:
    recommendation_raw = raw.get("recommendation", "review").lower()
    try:
        recommendation = Recommendation(recommendation_raw)
    except ValueError:
        recommendation = Recommendation.REVIEW

    issues = [_parse_issue(i) for i in raw.get("logic_issues", [])]

    return ValidationResult(
        questionnaire_id=qid,
        completeness_score=float(raw.get("completeness_score", 0.5)),
        logic_issues=issues,
        overall_score=float(raw.get("overall_score", 0.5)),
        recommendation=recommendation,
        notes=raw.get("notes", ""),
    )


class ValidationAgent(BaseAgent):
    """Validates questionnaires using Claude, augmented by classification context."""

    def validate(
        self,
        questionnaires: list[Questionnaire],
        classifications: dict[str, ClassificationResult],
    ) -> dict[str, ValidationResult]:
        results: dict[str, ValidationResult] = {}
        batch_size = settings.batch_size

        for batch_start in range(0, len(questionnaires), batch_size):
            batch = questionnaires[batch_start : batch_start + batch_size]
            logger.info(
                "Validating batch %d–%d of %d",
                batch_start + 1,
                batch_start + len(batch),
                len(questionnaires),
            )
            batch_results = self._validate_batch(batch, classifications)
            results.update(batch_results)

        return results

    def _validate_batch(
        self,
        batch: list[Questionnaire],
        classifications: dict[str, ClassificationResult],
    ) -> dict[str, ValidationResult]:
        qs_dicts = [q.model_dump(mode="json") for q in batch]
        qs_json = json.dumps(qs_dicts, ensure_ascii=False, indent=2)

        # Include classification context only for questionnaires in this batch
        cls_context = {
            q.id: classifications[q.id].model_dump(mode="json")
            for q in batch
            if q.id in classifications
        }
        cls_json = json.dumps(cls_context, ensure_ascii=False, indent=2)

        user_msg = VALIDATOR_USER.format(
            count=len(batch),
            questionnaires_json=qs_json,
            classifications_json=cls_json,
        )

        try:
            raw_data = self._call_json(VALIDATOR_SYSTEM, user_msg)
        except JSONParseError as exc:
            logger.error("JSON parse error in validation: %s", exc)
            return {
                q.id: ValidationResult(
                    questionnaire_id=q.id,
                    completeness_score=0.0,
                    overall_score=0.0,
                    recommendation=Recommendation.REVIEW,
                    notes=f"Validation failed: {exc}",
                )
                for q in batch
            }

        batch_results: dict[str, ValidationResult] = {}
        for q in batch:
            entry = raw_data.get(q.id) or raw_data.get(str(q.id))
            if entry is None:
                logger.warning("No validation returned for questionnaire '%s'", q.id)
                batch_results[q.id] = ValidationResult(
                    questionnaire_id=q.id,
                    completeness_score=0.0,
                    overall_score=0.0,
                    recommendation=Recommendation.REVIEW,
                    notes="Not returned by model",
                )
                continue
            try:
                batch_results[q.id] = _parse_one(entry, q.id)
            except Exception as exc:
                logger.error("Error parsing validation for '%s': %s", q.id, exc)
                batch_results[q.id] = ValidationResult(
                    questionnaire_id=q.id,
                    completeness_score=0.0,
                    overall_score=0.0,
                    recommendation=Recommendation.REVIEW,
                    notes=f"Parse error: {exc}",
                )

        return batch_results

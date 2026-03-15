"""Classification agent: assigns topic, domain, and question types to questionnaires."""

from __future__ import annotations

import json
import logging
from typing import Any

from agents.base import BaseAgent
from config.prompts import CLASSIFIER_SYSTEM, CLASSIFIER_USER
from config.settings import settings
from core.exceptions import JSONParseError
from core.models import ClassificationResult, Complexity, QuestionType, Questionnaire

logger = logging.getLogger(__name__)


def _parse_one(raw: dict[str, Any], qid: str) -> ClassificationResult:
    """Convert a raw dict from Claude into a ClassificationResult."""
    # Normalise question_types values
    qt_raw: dict[str, str] = raw.get("question_types", {})
    qt: dict[str, QuestionType] = {}
    for k, v in qt_raw.items():
        try:
            qt[k] = QuestionType(v)
        except ValueError:
            qt[k] = QuestionType.OTHER

    complexity_raw = raw.get("complexity", "medium").lower()
    try:
        complexity = Complexity(complexity_raw)
    except ValueError:
        complexity = Complexity.MEDIUM

    return ClassificationResult(
        questionnaire_id=qid,
        topic=raw.get("topic", "Unknown"),
        domain=raw.get("domain", "General"),
        question_types=qt,
        complexity=complexity,
        tags=raw.get("tags", []),
        confidence=float(raw.get("confidence", 0.5)),
        notes=raw.get("notes", ""),
    )


class ClassificationAgent(BaseAgent):
    """Batch-classifies questionnaires using Claude.

    Each batch contains up to `settings.batch_size` questionnaires.
    """

    def classify(
        self, questionnaires: list[Questionnaire]
    ) -> dict[str, ClassificationResult]:
        results: dict[str, ClassificationResult] = {}
        batch_size = settings.batch_size

        for batch_start in range(0, len(questionnaires), batch_size):
            batch = questionnaires[batch_start : batch_start + batch_size]
            logger.info(
                "Classifying batch %d–%d of %d",
                batch_start + 1,
                batch_start + len(batch),
                len(questionnaires),
            )
            batch_results = self._classify_batch(batch)
            results.update(batch_results)

        return results

    def _classify_batch(
        self, batch: list[Questionnaire]
    ) -> dict[str, ClassificationResult]:
        # Serialise questionnaires to JSON (without internal python types)
        qs_dicts = [q.model_dump(mode="json") for q in batch]
        qs_json = json.dumps(qs_dicts, ensure_ascii=False, indent=2)

        user_msg = CLASSIFIER_USER.format(
            count=len(batch),
            questionnaires_json=qs_json,
        )

        try:
            raw_data = self._call_json(CLASSIFIER_SYSTEM, user_msg)
        except JSONParseError as exc:
            logger.error("JSON parse error in classification: %s", exc)
            # Fall back: return minimal results for each questionnaire in batch
            return {q.id: ClassificationResult(
                questionnaire_id=q.id,
                topic="Unknown",
                domain="Unknown",
                confidence=0.0,
                notes=f"Classification failed: {exc}",
            ) for q in batch}

        batch_results: dict[str, ClassificationResult] = {}
        for q in batch:
            # Claude may key by id directly or nest under questionnaire_id
            entry = raw_data.get(q.id) or raw_data.get(str(q.id))
            if entry is None:
                logger.warning("No classification returned for questionnaire '%s'", q.id)
                batch_results[q.id] = ClassificationResult(
                    questionnaire_id=q.id,
                    topic="Unknown",
                    domain="Unknown",
                    confidence=0.0,
                    notes="Not returned by model",
                )
                continue
            try:
                batch_results[q.id] = _parse_one(entry, q.id)
            except Exception as exc:
                logger.error("Error parsing classification for '%s': %s", q.id, exc)
                batch_results[q.id] = ClassificationResult(
                    questionnaire_id=q.id,
                    topic="Unknown",
                    domain="Unknown",
                    confidence=0.0,
                    notes=f"Parse error: {exc}",
                )

        return batch_results

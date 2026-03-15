"""Pipeline orchestrator: chains Classification → Validation → Extraction."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

from agents.classifier import ClassificationAgent
from agents.extractor import ExtractionAgent
from agents.validator import ValidationAgent
from core.models import (
    PipelineMetadata,
    PipelineResult,
    Questionnaire,
)

logger = logging.getLogger(__name__)


class Pipeline:
    """Orchestrates the three-agent pipeline for questionnaire analysis.

    Usage::

        pipeline = Pipeline()
        result = pipeline.run(questionnaires)
    """

    def __init__(self) -> None:
        self.classifier = ClassificationAgent()
        self.validator = ValidationAgent()
        self.extractor = ExtractionAgent()

    def run(
        self,
        questionnaires: list[Questionnaire],
        *,
        min_score: float | None = None,
        filter_topic: str | None = None,
    ) -> PipelineResult:
        """Execute the full pipeline and return a combined PipelineResult."""
        started_at = datetime.now(timezone.utc)
        t0 = time.monotonic()

        logger.info("Pipeline starting with %d questionnaire(s)", len(questionnaires))

        # Stage 1 — Classification
        logger.info("Stage 1: Classification")
        classifications = self.classifier.classify(questionnaires)

        # Stage 2 — Validation
        logger.info("Stage 2: Validation")
        validations = self.validator.validate(questionnaires, classifications)

        # Stage 3 — Extraction
        logger.info("Stage 3: Extraction")
        extraction = self.extractor.extract(
            questionnaires,
            classifications,
            validations,
            min_score=min_score,
            filter_topic=filter_topic,
        )

        elapsed = time.monotonic() - t0

        # Aggregate token usage from all agents
        total_input = (
            self.classifier.total_input_tokens
            + self.validator.total_input_tokens
            + self.extractor.total_input_tokens
        )
        total_output = (
            self.classifier.total_output_tokens
            + self.validator.total_output_tokens
            + self.extractor.total_output_tokens
        )

        metadata = PipelineMetadata(
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
            total_input_tokens=total_input,
            total_output_tokens=total_output,
            total_questionnaires=len(questionnaires),
            elapsed_seconds=round(elapsed, 2),
        )

        result = PipelineResult(
            classifications=classifications,
            validations=validations,
            extraction=extraction,
            metadata=metadata,
        )

        logger.info(
            "Pipeline complete in %.1fs — %d valid / %d rejected / %d AI-reviewed",
            elapsed,
            len(extraction.valid_questionnaires),
            len(extraction.invalid_questionnaires),
            len(extraction.ai_reviewed),
        )
        return result

"""Tests for the Pipeline orchestrator (mocked agents)."""

from __future__ import annotations

import pytest

from core.models import (
    ClassificationResult,
    Complexity,
    ExtractionResult,
    PipelineResult,
    ValidationResult,
    Recommendation,
)


@pytest.fixture
def pipeline(mocker):
    mocker.patch("config.settings.settings.anthropic_api_key", "test-key")
    mocker.patch("anthropic.Anthropic")
    from core.pipeline import Pipeline

    return Pipeline()


def test_pipeline_run(pipeline, mocker, sample_questionnaire, sample_classification, high_score_validation):
    mocker.patch.object(
        pipeline.classifier,
        "classify",
        return_value={sample_questionnaire.id: sample_classification},
    )
    mocker.patch.object(
        pipeline.validator,
        "validate",
        return_value={sample_questionnaire.id: high_score_validation},
    )
    mock_extraction = ExtractionResult(
        valid_questionnaires=[sample_questionnaire.id],
        invalid_questionnaires=[],
    )
    mocker.patch.object(pipeline.extractor, "extract", return_value=mock_extraction)

    result = pipeline.run([sample_questionnaire])

    assert isinstance(result, PipelineResult)
    assert sample_questionnaire.id in result.classifications
    assert sample_questionnaire.id in result.validations
    assert sample_questionnaire.id in result.extraction.valid_questionnaires
    assert result.metadata.total_questionnaires == 1


def test_pipeline_metadata_timing(pipeline, mocker, sample_questionnaire, sample_classification, high_score_validation):
    mocker.patch.object(pipeline.classifier, "classify", return_value={sample_questionnaire.id: sample_classification})
    mocker.patch.object(pipeline.validator, "validate", return_value={sample_questionnaire.id: high_score_validation})
    mocker.patch.object(pipeline.extractor, "extract", return_value=ExtractionResult(valid_questionnaires=[sample_questionnaire.id]))

    result = pipeline.run([sample_questionnaire])
    assert result.metadata.elapsed_seconds >= 0
    assert result.metadata.finished_at is not None

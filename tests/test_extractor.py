"""Tests for ExtractionAgent (mocked API)."""

from __future__ import annotations

import pytest

from agents.extractor import ExtractionAgent
from core.models import Recommendation


@pytest.fixture
def agent(mocker):
    mocker.patch("config.settings.settings.anthropic_api_key", "test-key")
    mocker.patch("anthropic.Anthropic")
    return ExtractionAgent()


def test_extract_accepts_high_score(
    agent, sample_questionnaire, sample_classification, high_score_validation
):
    result = agent.extract(
        [sample_questionnaire],
        {sample_questionnaire.id: sample_classification},
        {sample_questionnaire.id: high_score_validation},
    )
    assert sample_questionnaire.id in result.valid_questionnaires
    assert sample_questionnaire.id not in result.invalid_questionnaires


def test_extract_rejects_low_score(
    agent, invalid_questionnaire, sample_classification, low_score_validation
):
    result = agent.extract(
        [invalid_questionnaire],
        {invalid_questionnaire.id: sample_classification},
        {invalid_questionnaire.id: low_score_validation},
    )
    assert invalid_questionnaire.id in result.invalid_questionnaires
    assert invalid_questionnaire.id not in result.valid_questionnaires


def test_extract_topic_filter(
    agent, sample_questionnaire, sample_classification, high_score_validation
):
    result = agent.extract(
        [sample_questionnaire],
        {sample_questionnaire.id: sample_classification},
        {sample_questionnaire.id: high_score_validation},
        filter_topic="Healthcare",  # Won't match "Customer Satisfaction"
    )
    assert sample_questionnaire.id in result.invalid_questionnaires
    assert "Topic filter" in result.rejection_reasons[sample_questionnaire.id]


def test_extract_border_case_calls_ai(
    agent, mocker, sample_questionnaire, sample_classification
):
    """A questionnaire scoring in the border zone should trigger AI review."""
    from core.models import ValidationResult

    border_validation = ValidationResult(
        questionnaire_id=sample_questionnaire.id,
        completeness_score=0.6,
        logic_issues=[],
        overall_score=0.6,  # Between border_low (0.5) and min_valid_score (0.7)
        recommendation=Recommendation.REVIEW,
    )

    ai_accept_response = {sample_questionnaire.id: {"decision": "accept", "reason": "Good enough"}}
    mocker.patch.object(agent, "_call_json", return_value=ai_accept_response)
    mocker.patch("config.settings.settings.min_valid_score", 0.7)
    mocker.patch("config.settings.settings.border_low", 0.5)

    result = agent.extract(
        [sample_questionnaire],
        {sample_questionnaire.id: sample_classification},
        {sample_questionnaire.id: border_validation},
    )
    assert sample_questionnaire.id in result.ai_reviewed
    assert sample_questionnaire.id in result.valid_questionnaires


def test_extract_no_validation_result(agent, sample_questionnaire, sample_classification):
    result = agent.extract(
        [sample_questionnaire],
        {sample_questionnaire.id: sample_classification},
        {},  # No validation results
    )
    assert sample_questionnaire.id in result.invalid_questionnaires

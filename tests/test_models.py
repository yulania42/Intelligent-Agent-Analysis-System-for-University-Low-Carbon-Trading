"""Tests for Pydantic data models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from core.models import (
    Complexity,
    ExtractionResult,
    PipelineMetadata,
    PipelineResult,
    Question,
    QuestionType,
    Questionnaire,
    Recommendation,
    Severity,
    ValidationIssue,
    ValidationResult,
)


def test_question_defaults():
    q = Question(id="q1", text="Test question")
    assert q.type == QuestionType.OTHER
    assert q.options == []
    assert q.required is True


def test_questionnaire_rejects_empty_questions():
    with pytest.raises(ValidationError):
        Questionnaire(id="qs1", title="Empty", questions=[])


def test_questionnaire_valid(sample_questionnaire):
    assert sample_questionnaire.id == "qs001"
    assert len(sample_questionnaire.questions) == 2


def test_validation_result_has_critical_issues(low_score_validation):
    assert low_score_validation.has_critical_issues is True


def test_validation_result_no_critical_issues(high_score_validation):
    assert high_score_validation.has_critical_issues is False


def test_extraction_result_defaults():
    er = ExtractionResult()
    assert er.valid_questionnaires == []
    assert er.invalid_questionnaires == []
    assert er.summary == {}


def test_pipeline_metadata_defaults():
    pm = PipelineMetadata()
    assert pm.total_input_tokens == 0
    assert pm.total_output_tokens == 0


def test_pipeline_result_defaults():
    pr = PipelineResult()
    assert pr.classifications == {}
    assert pr.validations == {}

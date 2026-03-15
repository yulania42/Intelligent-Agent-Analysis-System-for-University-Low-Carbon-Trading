"""Shared test fixtures."""

from __future__ import annotations

import pytest

from core.models import (
    ClassificationResult,
    Complexity,
    Question,
    QuestionType,
    Questionnaire,
    Recommendation,
    ValidationIssue,
    ValidationResult,
    Severity,
)


@pytest.fixture
def sample_question() -> Question:
    return Question(
        id="q1",
        text="How satisfied are you with our service?",
        type=QuestionType.RATING,
        options=["1", "2", "3", "4", "5"],
        required=True,
    )


@pytest.fixture
def sample_questionnaire(sample_question: Question) -> Questionnaire:
    return Questionnaire(
        id="qs001",
        title="Customer Satisfaction Survey",
        description="Quarterly satisfaction survey",
        questions=[
            sample_question,
            Question(
                id="q2",
                text="Which features do you use most?",
                type=QuestionType.MULTIPLE_CHOICE,
                options=["Feature A", "Feature B", "Feature C"],
                required=False,
            ),
        ],
    )


@pytest.fixture
def invalid_questionnaire() -> Questionnaire:
    return Questionnaire(
        id="qs_bad",
        title="Broken Survey",
        questions=[
            Question(
                id="q_bad_1",
                text="",  # Missing text — invalid
                type=QuestionType.SINGLE_CHOICE,
                options=[],  # Missing options — invalid
            ),
        ],
    )


@pytest.fixture
def sample_classification(sample_questionnaire: Questionnaire) -> ClassificationResult:
    return ClassificationResult(
        questionnaire_id=sample_questionnaire.id,
        topic="Customer Satisfaction",
        domain="Retail",
        question_types={"q1": QuestionType.RATING, "q2": QuestionType.MULTIPLE_CHOICE},
        complexity=Complexity.LOW,
        tags=["satisfaction", "retail"],
        confidence=0.95,
    )


@pytest.fixture
def high_score_validation(sample_questionnaire: Questionnaire) -> ValidationResult:
    return ValidationResult(
        questionnaire_id=sample_questionnaire.id,
        completeness_score=0.95,
        logic_issues=[],
        overall_score=0.92,
        recommendation=Recommendation.ACCEPT,
    )


@pytest.fixture
def low_score_validation(invalid_questionnaire: Questionnaire) -> ValidationResult:
    return ValidationResult(
        questionnaire_id=invalid_questionnaire.id,
        completeness_score=0.1,
        logic_issues=[
            ValidationIssue(
                type="missing_text",
                severity=Severity.CRITICAL,
                affected_questions=["q_bad_1"],
                description="Question text is empty",
            )
        ],
        overall_score=0.1,
        recommendation=Recommendation.REJECT,
    )

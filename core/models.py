"""Pydantic v2 data models — the core contract of the system."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class QuestionType(str, Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    SINGLE_CHOICE = "single_choice"
    TEXT = "text"
    RATING = "rating"
    RANKING = "ranking"
    MATRIX = "matrix"
    DATE = "date"
    NUMBER = "number"
    BOOLEAN = "boolean"
    OTHER = "other"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Recommendation(str, Enum):
    ACCEPT = "accept"
    REVIEW = "review"
    REJECT = "reject"


class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------


class Question(BaseModel):
    """Represents a single question inside a questionnaire."""

    id: str = Field(..., description="Unique identifier for the question")
    text: str = Field(..., description="Question text / prompt")
    type: QuestionType = Field(default=QuestionType.OTHER)
    options: list[str] = Field(default_factory=list, description="Answer choices, if any")
    required: bool = Field(default=True)
    logic: dict[str, Any] = Field(
        default_factory=dict,
        description="Skip/branch logic rules, e.g. {option: next_question_id}",
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class Questionnaire(BaseModel):
    """A complete questionnaire with all its questions."""

    id: str = Field(..., description="Unique identifier for the questionnaire")
    title: str = Field(..., description="Questionnaire title")
    description: str = Field(default="", description="Optional description / purpose")
    questions: list[Question] = Field(..., description="Ordered list of questions")
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = Field(default=None)

    @field_validator("questions")
    @classmethod
    def questions_not_empty(cls, v: list[Question]) -> list[Question]:
        if not v:
            raise ValueError("A questionnaire must have at least one question")
        return v


# ---------------------------------------------------------------------------
# Classification result
# ---------------------------------------------------------------------------


class ClassificationResult(BaseModel):
    """Output of the ClassificationAgent for a single questionnaire."""

    questionnaire_id: str
    topic: str = Field(..., description="Primary topic, e.g. Healthcare, Education, Market Research")
    domain: str = Field(..., description="Specific domain within the topic")
    question_types: dict[str, QuestionType] = Field(
        default_factory=dict,
        description="Mapping of question_id → detected type",
    )
    complexity: Complexity = Field(default=Complexity.MEDIUM)
    tags: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence 0-1")
    notes: str = Field(default="")


# ---------------------------------------------------------------------------
# Validation result
# ---------------------------------------------------------------------------


class ValidationIssue(BaseModel):
    """A single problem found during validation."""

    type: str = Field(..., description="Issue category, e.g. missing_text, contradiction")
    severity: Severity
    affected_questions: list[str] = Field(
        default_factory=list,
        description="Question IDs involved",
    )
    description: str


class ValidationResult(BaseModel):
    """Output of the ValidationAgent for a single questionnaire."""

    questionnaire_id: str
    completeness_score: float = Field(..., ge=0.0, le=1.0)
    logic_issues: list[ValidationIssue] = Field(default_factory=list)
    overall_score: float = Field(..., ge=0.0, le=1.0)
    recommendation: Recommendation
    notes: str = Field(default="")

    @property
    def has_critical_issues(self) -> bool:
        return any(i.severity == Severity.CRITICAL for i in self.logic_issues)


# ---------------------------------------------------------------------------
# Extraction result
# ---------------------------------------------------------------------------


class ExtractionResult(BaseModel):
    """Output of the ExtractionAgent."""

    valid_questionnaires: list[str] = Field(
        default_factory=list,
        description="IDs of questionnaires that passed extraction",
    )
    invalid_questionnaires: list[str] = Field(
        default_factory=list,
        description="IDs that were rejected",
    )
    rejection_reasons: dict[str, str] = Field(
        default_factory=dict,
        description="questionnaire_id → human-readable rejection reason",
    )
    ai_reviewed: list[str] = Field(
        default_factory=list,
        description="IDs that went through Claude border-case review",
    )
    summary: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Pipeline result
# ---------------------------------------------------------------------------


class PipelineMetadata(BaseModel):
    """Timing and token usage for a pipeline run."""

    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_questionnaires: int = 0
    elapsed_seconds: float = 0.0


class PipelineResult(BaseModel):
    """Combined output of all three agents for one run."""

    classifications: dict[str, ClassificationResult] = Field(default_factory=dict)
    validations: dict[str, ValidationResult] = Field(default_factory=dict)
    extraction: ExtractionResult = Field(default_factory=ExtractionResult)
    metadata: PipelineMetadata = Field(default_factory=PipelineMetadata)

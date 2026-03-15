"""Custom exception hierarchy for the questionnaire analysis system."""

from __future__ import annotations


class QuestionnaireAnalysisError(Exception):
    """Base exception for all project errors."""


class ConfigurationError(QuestionnaireAnalysisError):
    """Raised when configuration is missing or invalid."""


class IOError(QuestionnaireAnalysisError):
    """Raised for input/output failures."""


class ParseError(IOError):
    """Raised when an input file cannot be parsed."""


class AgentError(QuestionnaireAnalysisError):
    """Base class for agent-level errors."""


class APIError(AgentError):
    """Raised when the Claude API call fails after all retries."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class RateLimitError(APIError):
    """Raised when the API rate limit is hit."""


class JSONParseError(AgentError):
    """Raised when the model response cannot be parsed as JSON."""

    def __init__(self, message: str, raw_response: str = "") -> None:
        super().__init__(message)
        self.raw_response = raw_response


class ValidationError(QuestionnaireAnalysisError):
    """Raised when data fails internal validation (not questionnaire validation)."""


class PipelineError(QuestionnaireAnalysisError):
    """Raised when the pipeline fails to complete."""

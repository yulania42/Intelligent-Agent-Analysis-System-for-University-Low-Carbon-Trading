"""Tests for ValidationAgent (mocked API)."""

from __future__ import annotations

import pytest

from agents.validator import ValidationAgent
from core.models import Recommendation, Severity


MOCK_RESPONSE = {
    "qs001": {
        "questionnaire_id": "qs001",
        "completeness_score": 0.95,
        "logic_issues": [],
        "overall_score": 0.92,
        "recommendation": "accept",
        "notes": "Well structured survey",
    }
}

MOCK_RESPONSE_WITH_ISSUES = {
    "qs_bad": {
        "questionnaire_id": "qs_bad",
        "completeness_score": 0.1,
        "logic_issues": [
            {
                "type": "missing_text",
                "severity": "critical",
                "affected_questions": ["q_bad_1"],
                "description": "Question text is empty",
            }
        ],
        "overall_score": 0.1,
        "recommendation": "reject",
        "notes": "Missing required fields",
    }
}


@pytest.fixture
def agent(mocker):
    mocker.patch("config.settings.settings.anthropic_api_key", "test-key")
    mocker.patch("anthropic.Anthropic")
    return ValidationAgent()


def test_validate_accept(agent, mocker, sample_questionnaire, sample_classification):
    mocker.patch.object(agent, "_call_json", return_value=MOCK_RESPONSE)
    results = agent.validate(
        [sample_questionnaire],
        {sample_questionnaire.id: sample_classification},
    )
    r = results["qs001"]
    assert r.overall_score == 0.92
    assert r.recommendation == Recommendation.ACCEPT
    assert r.logic_issues == []


def test_validate_with_critical_issue(agent, mocker, invalid_questionnaire, sample_classification):
    mocker.patch.object(agent, "_call_json", return_value=MOCK_RESPONSE_WITH_ISSUES)
    results = agent.validate(
        [invalid_questionnaire],
        {invalid_questionnaire.id: sample_classification},
    )
    r = results["qs_bad"]
    assert r.recommendation == Recommendation.REJECT
    assert r.has_critical_issues is True
    assert r.logic_issues[0].severity == Severity.CRITICAL


def test_validate_missing_entry(agent, mocker, sample_questionnaire, sample_classification):
    mocker.patch.object(agent, "_call_json", return_value={})
    results = agent.validate(
        [sample_questionnaire], {sample_questionnaire.id: sample_classification}
    )
    assert results["qs001"].recommendation == Recommendation.REVIEW


def test_validate_json_parse_error(agent, mocker, sample_questionnaire, sample_classification):
    from core.exceptions import JSONParseError

    mocker.patch.object(
        agent, "_call_json", side_effect=JSONParseError("bad json", "not json")
    )
    results = agent.validate(
        [sample_questionnaire], {sample_questionnaire.id: sample_classification}
    )
    assert results["qs001"].overall_score == 0.0

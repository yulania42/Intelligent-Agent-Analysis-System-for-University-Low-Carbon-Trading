"""Tests for ClassificationAgent (mocked API)."""

from __future__ import annotations

import json

import pytest

from agents.classifier import ClassificationAgent
from core.models import Complexity, QuestionType


MOCK_RESPONSE = {
    "qs001": {
        "questionnaire_id": "qs001",
        "topic": "Customer Satisfaction",
        "domain": "Retail",
        "question_types": {"q1": "rating", "q2": "multiple_choice"},
        "complexity": "low",
        "tags": ["satisfaction", "retail"],
        "confidence": 0.95,
        "notes": "",
    }
}


@pytest.fixture
def agent(mocker):
    mocker.patch("config.settings.settings.anthropic_api_key", "test-key")
    mocker.patch("anthropic.Anthropic")
    return ClassificationAgent()


def test_classify_returns_result(agent, mocker, sample_questionnaire):
    mocker.patch.object(agent, "_call_json", return_value=MOCK_RESPONSE)

    results = agent.classify([sample_questionnaire])

    assert "qs001" in results
    r = results["qs001"]
    assert r.topic == "Customer Satisfaction"
    assert r.complexity == Complexity.LOW
    assert r.confidence == 0.95
    assert r.question_types["q1"] == QuestionType.RATING


def test_classify_missing_entry(agent, mocker, sample_questionnaire):
    # Model returns empty dict — agent should handle gracefully
    mocker.patch.object(agent, "_call_json", return_value={})
    results = agent.classify([sample_questionnaire])
    assert results["qs001"].topic == "Unknown"
    assert results["qs001"].confidence == 0.0


def test_classify_json_parse_error(agent, mocker, sample_questionnaire):
    from core.exceptions import JSONParseError

    mocker.patch.object(agent, "_call_json", side_effect=JSONParseError("bad json", "not json"))
    results = agent.classify([sample_questionnaire])
    assert results["qs001"].topic == "Unknown"


def test_classify_batches(agent, mocker):
    """Check that large input is split into batches."""
    from core.models import Question, QuestionType, Questionnaire

    qs = [
        Questionnaire(
            id=f"q{i:03d}",
            title=f"Survey {i}",
            questions=[Question(id=f"q{i:03d}_1", text="Question 1")],
        )
        for i in range(12)
    ]
    call_count = {"n": 0}

    def fake_call_json(system, user, **kwargs):
        call_count["n"] += 1
        # Return a classification for each id found in the user prompt
        import re

        ids = re.findall(r'"id":\s*"(q\d+)"', user)
        return {qid: {**MOCK_RESPONSE["qs001"], "questionnaire_id": qid} for qid in ids}

    mocker.patch.object(agent, "_call_json", side_effect=fake_call_json)
    mocker.patch("config.settings.settings.batch_size", 5)

    results = agent.classify(qs)
    assert len(results) == 12
    # With batch_size=5, 12 items → 3 batches
    assert call_count["n"] == 3

"""Tests for the I/O layer (reader and writer)."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from core.models import Questionnaire


# ---------------------------------------------------------------------------
# Reader tests
# ---------------------------------------------------------------------------


def test_read_json_list(tmp_path):
    from ioutils.reader import read_json

    data = [
        {
            "id": "q1",
            "title": "Survey 1",
            "questions": [{"id": "q1_1", "text": "Question 1"}],
        }
    ]
    p = tmp_path / "input.json"
    p.write_text(json.dumps(data), encoding="utf-8")

    result = read_json(p)
    assert len(result) == 1
    assert result[0].id == "q1"


def test_read_json_wrapped(tmp_path):
    from ioutils.reader import read_json

    data = {
        "questionnaires": [
            {
                "id": "q2",
                "title": "Survey 2",
                "questions": [{"id": "q2_1", "text": "Q1"}],
            }
        ]
    }
    p = tmp_path / "input.json"
    p.write_text(json.dumps(data), encoding="utf-8")

    result = read_json(p)
    assert result[0].id == "q2"


def test_read_json_single_object(tmp_path):
    from ioutils.reader import read_json

    data = {"id": "q3", "title": "Survey 3", "questions": [{"id": "q3_1", "text": "Q"}]}
    p = tmp_path / "input.json"
    p.write_text(json.dumps(data), encoding="utf-8")

    result = read_json(p)
    assert result[0].id == "q3"


def test_read_json_invalid_raises(tmp_path):
    from core.exceptions import ParseError
    from ioutils.reader import read_json

    p = tmp_path / "bad.json"
    p.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ParseError):
        read_json(p)


def test_read_csv(tmp_path):
    from ioutils.reader import read_csv

    content = textwrap.dedent("""\
        questionnaire_id,questionnaire_title,questionnaire_description,question_id,question_text,question_type,options,required
        q10,My Survey,A description,q10_1,How are you?,single_choice,Good|Bad|Okay,true
        q10,My Survey,A description,q10_2,Any comments?,text,,false
    """)
    p = tmp_path / "input.csv"
    p.write_text(content, encoding="utf-8")

    result = read_csv(p)
    assert len(result) == 1
    assert result[0].id == "q10"
    assert len(result[0].questions) == 2


def test_read_file_auto_detect_json(tmp_path):
    from ioutils.reader import read_file

    data = [{"id": "q1", "title": "T", "questions": [{"id": "q1_1", "text": "Q"}]}]
    p = tmp_path / "auto.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    result = read_file(p)
    assert result[0].id == "q1"


def test_read_file_unsupported_format(tmp_path):
    from core.exceptions import ParseError
    from ioutils.reader import read_file

    p = tmp_path / "data.xlsx"
    p.write_bytes(b"fake")
    with pytest.raises(ParseError, match="Unsupported"):
        read_file(p)


# ---------------------------------------------------------------------------
# Writer tests
# ---------------------------------------------------------------------------


def test_write_results_creates_files(tmp_path, sample_questionnaire, sample_classification, high_score_validation):
    from core.models import ExtractionResult, PipelineMetadata, PipelineResult
    from ioutils.writer import write_results

    result = PipelineResult(
        classifications={sample_questionnaire.id: sample_classification},
        validations={sample_questionnaire.id: high_score_validation},
        extraction=ExtractionResult(valid_questionnaires=[sample_questionnaire.id]),
        metadata=PipelineMetadata(total_questionnaires=1),
    )

    output_path = tmp_path / "output" / "results.json"
    paths = write_results([sample_questionnaire], result, output_path)

    assert paths["results"].exists()
    assert paths["rejected"].exists()
    assert paths["summary"].exists()

    valid_data = json.loads(paths["results"].read_text())
    assert len(valid_data) == 1
    assert valid_data[0]["id"] == sample_questionnaire.id

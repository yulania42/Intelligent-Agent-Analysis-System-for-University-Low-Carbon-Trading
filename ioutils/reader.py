"""Input parsing: JSON / CSV files → List[Questionnaire]."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from core.exceptions import ParseError
from core.models import Question, QuestionType, Questionnaire


def _questionnaire_from_dict(raw: dict[str, Any]) -> Questionnaire:
    """Convert a raw dict (from JSON or CSV) to a Questionnaire."""
    questions_raw = raw.get("questions", [])
    questions = []
    for q in questions_raw:
        q_type = q.get("type", "other")
        try:
            q_type = QuestionType(q_type)
        except ValueError:
            q_type = QuestionType.OTHER
        questions.append(
            Question(
                id=str(q.get("id", "")),
                text=q.get("text", ""),
                type=q_type,
                options=q.get("options", []),
                required=q.get("required", True),
                logic=q.get("logic", {}),
                metadata=q.get("metadata", {}),
            )
        )
    return Questionnaire(
        id=str(raw["id"]),
        title=raw.get("title", ""),
        description=raw.get("description", ""),
        questions=questions,
        metadata=raw.get("metadata", {}),
    )


def read_json(path: Path) -> list[Questionnaire]:
    """Parse a JSON file containing one or many questionnaires."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ParseError(f"Cannot read JSON from {path}: {exc}") from exc

    if isinstance(data, list):
        raws = data
    elif isinstance(data, dict) and "questionnaires" in data:
        raws = data["questionnaires"]
    elif isinstance(data, dict):
        raws = [data]
    else:
        raise ParseError(f"Unexpected JSON structure in {path}")

    results: list[Questionnaire] = []
    for i, raw in enumerate(raws):
        try:
            results.append(_questionnaire_from_dict(raw))
        except Exception as exc:
            raise ParseError(f"Error parsing questionnaire at index {i}: {exc}") from exc
    return results


def _csv_rows_to_questionnaire(rows: list[dict[str, str]]) -> Questionnaire:
    """
    CSV format expected (one row per question):
      questionnaire_id, questionnaire_title, questionnaire_description,
      question_id, question_text, question_type, options (pipe-separated),
      required (true/false)
    """
    first = rows[0]
    questions = []
    for row in rows:
        options = [o.strip() for o in row.get("options", "").split("|") if o.strip()]
        q_type = row.get("question_type", "other").strip().lower()
        try:
            q_type = QuestionType(q_type)
        except ValueError:
            q_type = QuestionType.OTHER
        questions.append(
            Question(
                id=row["question_id"].strip(),
                text=row.get("question_text", "").strip(),
                type=q_type,
                options=options,
                required=row.get("required", "true").strip().lower() != "false",
            )
        )
    return Questionnaire(
        id=first["questionnaire_id"].strip(),
        title=first.get("questionnaire_title", "").strip(),
        description=first.get("questionnaire_description", "").strip(),
        questions=questions,
    )


def read_csv(path: Path) -> list[Questionnaire]:
    """Parse a CSV file where multiple rows share the same questionnaire_id."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            rows = list(reader)
    except OSError as exc:
        raise ParseError(f"Cannot read CSV from {path}: {exc}") from exc

    if not rows:
        raise ParseError(f"CSV file is empty: {path}")

    # Group rows by questionnaire_id
    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        qid = row.get("questionnaire_id", "").strip()
        if not qid:
            raise ParseError("CSV row missing 'questionnaire_id' column")
        groups.setdefault(qid, []).append(row)

    results: list[Questionnaire] = []
    for qid, group_rows in groups.items():
        try:
            results.append(_csv_rows_to_questionnaire(group_rows))
        except Exception as exc:
            raise ParseError(f"Error parsing questionnaire '{qid}' from CSV: {exc}") from exc
    return results


def read_file(path: str | Path) -> list[Questionnaire]:
    """Auto-detect format and parse the input file."""
    p = Path(path)
    if not p.exists():
        raise ParseError(f"Input file not found: {p}")
    suffix = p.suffix.lower()
    if suffix == ".json":
        return read_json(p)
    if suffix == ".csv":
        return read_csv(p)
    raise ParseError(f"Unsupported file format: {suffix}. Use .json or .csv")

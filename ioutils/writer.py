"""Output serialisation: internal models → JSON / CSV files."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from core.models import (
    ExtractionResult,
    PipelineResult,
    Questionnaire,
    ValidationResult,
)


def _default(obj: Any) -> Any:
    """JSON serialiser fallback for non-standard types."""
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return str(obj)


def write_json(data: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, default=_default)


def write_results(
    questionnaires: list[Questionnaire],
    result: PipelineResult,
    output_path: str | Path,
) -> dict[str, Path]:
    """Write three output files derived from *result*.

    Returns a dict mapping file role → Path for easy CLI reporting.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    stem = out.stem
    parent = out.parent

    # --- results.json (valid questionnaires with full metadata) ---
    valid_ids = set(result.extraction.valid_questionnaires)
    valid_qs = [q for q in questionnaires if q.id in valid_ids]
    valid_payload = []
    for q in valid_qs:
        entry = q.model_dump()
        entry["classification"] = (
            result.classifications[q.id].model_dump() if q.id in result.classifications else {}
        )
        entry["validation"] = (
            result.validations[q.id].model_dump() if q.id in result.validations else {}
        )
        valid_payload.append(entry)

    valid_path = parent / f"{stem}.json"
    write_json(valid_payload, valid_path)

    # --- results_rejected.json ---
    invalid_ids = set(result.extraction.invalid_questionnaires)
    rejected_payload = []
    for q in questionnaires:
        if q.id not in invalid_ids:
            continue
        entry = q.model_dump()
        entry["rejection_reason"] = result.extraction.rejection_reasons.get(q.id, "")
        entry["validation"] = (
            result.validations[q.id].model_dump() if q.id in result.validations else {}
        )
        rejected_payload.append(entry)

    rejected_path = parent / f"{stem}_rejected.json"
    write_json(rejected_payload, rejected_path)

    # --- results_summary.json ---
    summary = {
        "total": result.metadata.total_questionnaires,
        "valid": len(valid_ids),
        "rejected": len(invalid_ids),
        "ai_reviewed": len(result.extraction.ai_reviewed),
        "token_usage": {
            "input": result.metadata.total_input_tokens,
            "output": result.metadata.total_output_tokens,
        },
        "elapsed_seconds": result.metadata.elapsed_seconds,
        "extraction_summary": result.extraction.summary,
    }
    summary_path = parent / f"{stem}_summary.json"
    write_json(summary, summary_path)

    return {
        "results": valid_path,
        "rejected": rejected_path,
        "summary": summary_path,
    }

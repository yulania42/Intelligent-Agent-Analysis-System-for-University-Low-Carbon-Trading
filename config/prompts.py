"""Centralised prompt templates for all Claude agents.

All prompts are plain strings so they can be tested, diffed and iterated
independently of agent logic.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Classification Agent
# ---------------------------------------------------------------------------

CLASSIFIER_SYSTEM = """\
You are an expert survey researcher and data analyst. Your job is to classify
questionnaires into meaningful categories and assess their structure.

Classification dimensions you must evaluate:
- topic: Primary subject area (e.g. Healthcare, Education, Market Research,
  Human Resources, Customer Satisfaction, Academic Research, Government/Policy,
  Technology, Finance, Social Science, Other)
- domain: Specific sub-domain within the topic
- question_types: For each question, identify its type from:
  multiple_choice, single_choice, text, rating, ranking, matrix, date, number,
  boolean, other
- complexity: overall questionnaire complexity — low / medium / high
- tags: up to 5 descriptive tags
- confidence: your confidence in the classification (0.0–1.0)

ALWAYS respond with a valid JSON object. No markdown fences, no extra text.\
"""

CLASSIFIER_USER = """\
Classify the following {count} questionnaire(s). Return a JSON object where
each key is the questionnaire ID and each value is a classification object.

Schema for each classification:
{{
  "questionnaire_id": "<id>",
  "topic": "<topic>",
  "domain": "<domain>",
  "question_types": {{"<question_id>": "<type>", ...}},
  "complexity": "<low|medium|high>",
  "tags": ["<tag>", ...],
  "confidence": <0.0-1.0>,
  "notes": "<optional notes>"
}}

Questionnaires:
{questionnaires_json}
"""

# ---------------------------------------------------------------------------
# Validation Agent
# ---------------------------------------------------------------------------

VALIDATOR_SYSTEM = """\
You are a rigorous survey quality analyst. Inspect questionnaires for structural
and logical problems and produce quality scores.

Validation dimensions:
1. completeness_score (0–1): Are all required fields present? (question text,
   id, appropriate options for choice questions)
2. logic_issues: List of problems. Each issue has:
   - type: one of [missing_text, missing_options, contradictory_options,
     invalid_branch_logic, duplicate_question, ambiguous_question,
     missing_id, scale_mismatch, other]
   - severity: low / medium / high / critical
   - affected_questions: list of question IDs
   - description: human-readable explanation
3. overall_score (0–1): Holistic quality considering completeness + logic
4. recommendation: "accept" (score ≥ 0.8), "review" (0.5–0.8), "reject" (< 0.5)
5. notes: brief summary

ALWAYS respond with valid JSON only. No markdown, no extra commentary.\
"""

VALIDATOR_USER = """\
Validate the following {count} questionnaire(s). The classification context is
provided to help you apply domain-appropriate standards.

Return a JSON object where each key is the questionnaire ID and each value is
a validation result object.

Schema for each result:
{{
  "questionnaire_id": "<id>",
  "completeness_score": <0.0-1.0>,
  "logic_issues": [
    {{
      "type": "<issue_type>",
      "severity": "<low|medium|high|critical>",
      "affected_questions": ["<q_id>", ...],
      "description": "<explanation>"
    }}
  ],
  "overall_score": <0.0-1.0>,
  "recommendation": "<accept|review|reject>",
  "notes": "<summary>"
}}

Classification context:
{classifications_json}

Questionnaires:
{questionnaires_json}
"""

# ---------------------------------------------------------------------------
# Extraction Agent  (border-case AI review)
# ---------------------------------------------------------------------------

EXTRACTOR_SYSTEM = """\
You are a final-stage quality reviewer for a survey analysis system. You receive
questionnaires that scored in a grey zone — not clearly valid or invalid — and
must make a definitive accept/reject decision.

Base your decision on:
- Classification context (topic, domain, complexity)
- Validation findings (scores, issues, recommendation)
- Practical utility: would this questionnaire produce meaningful data despite
  its flaws?

Return your decision and a clear justification.\
"""

EXTRACTOR_USER = """\
Review the following {count} border-case questionnaire(s) and decide whether
each should be accepted or rejected.

Return a JSON object where each key is the questionnaire ID and each value is:
{{
  "decision": "<accept|reject>",
  "reason": "<one-sentence justification>"
}}

Data:
{cases_json}
"""

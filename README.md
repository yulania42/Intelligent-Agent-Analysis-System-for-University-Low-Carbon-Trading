# 问卷智能分析系统 (Questionnaire Intelligence Analysis System)

A Python project that uses the Claude API to automatically classify, validate, and extract valid questionnaires from a dataset.

## Features

- **Classification** — assigns topic, domain, question types, complexity, and tags to each questionnaire
- **Validation** — scores questionnaire quality and flags structural/logic issues
- **Extraction** — two-phase filtering: rule-based hard rejection + Claude AI review for borderline cases
- **CLI** — full pipeline via a single command with Rich-formatted output
- **I/O** — reads JSON and CSV input; writes three output files (valid, rejected, summary)

## Project Structure

```
testc/
├── config/         # Settings (pydantic-settings) and prompt templates
├── core/           # Data models (Pydantic v2), exceptions, pipeline orchestrator
├── agents/         # Base agent + classifier, validator, extractor
├── io/             # Input reader (JSON/CSV) and output writer
├── cli/            # Click + Rich CLI
├── data/samples/   # Example input files
├── data/output/    # Generated results (git-ignored)
└── tests/          # pytest test suite (mocked — no real API calls)
```

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API key

```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY=your_actual_key
```

### 3. Validate configuration

```bash
python -m cli.main validate-config
```

### 4. Run the pipeline

```bash
# Full pipeline with default settings
python -m cli.main run --input data/samples/sample_input.json --output data/output/results.json

# With verbose logging
python -m cli.main run --input data/samples/sample_input.json --verbose

# Filter by topic and override minimum score
python -m cli.main run \
    --input data/samples/sample_input.json \
    --output data/output/results.json \
    --min-score 0.7 \
    --filter-topic "Healthcare" \
    --verbose

# CSV input
python -m cli.main run --input data/samples/sample_input.csv
```

## Output Files

| File | Contents |
|------|----------|
| `results.json` | Valid questionnaires with classification and validation metadata |
| `results_rejected.json` | Rejected questionnaires with rejection reasons |
| `results_summary.json` | Aggregate statistics, token usage, timing |

## Configuration

All settings can be overridden via environment variables (or in `.env`):

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | *(required)* | Your Claude API key |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Model ID |
| `BATCH_SIZE` | `5` | Questionnaires per API call |
| `MAX_RETRIES` | `3` | Retry attempts on transient errors |
| `TEMPERATURE` | `0.1` | Model temperature (low = deterministic) |
| `MAX_TOKENS` | `4096` | Max response tokens |
| `MIN_VALID_SCORE` | `0.7` | Minimum score to auto-accept |
| `BORDER_LOW` | `0.5` | Scores below this are auto-rejected; between `BORDER_LOW` and `MIN_VALID_SCORE` go to AI review |

## Running Tests

```bash
# All tests (no real API calls — uses mocks)
pytest tests/ -v

# Specific module
pytest tests/test_classifier.py -v
```

## Pipeline Architecture

```
Input file (JSON/CSV)
      ↓
 [io/reader.py] → List[Questionnaire]
      ↓
 [ClassificationAgent] → Dict[id, ClassificationResult]
      ↓  (questionnaires + classifications)
 [ValidationAgent] → Dict[id, ValidationResult]
      ↓  (questionnaires + classifications + validations)
 [ExtractionAgent]
   Phase 1: Rule-based hard filter (free, no API)
   Phase 2: Claude AI review for border cases
      ↓
 [io/writer.py] → results.json, results_rejected.json, results_summary.json
```

## Design Decisions

- **Low temperature (0.1)**: Classification and validation require deterministic, structured JSON output.
- **Centralised prompts** (`config/prompts.py`): Decouples prompt engineering from agent logic — iterate prompts without touching business code.
- **Two-phase extraction**: Rule-based filtering is free and instant; AI review only for borderline questionnaires, minimising API costs.
- **Batch processing**: Default batch size of 5 questionnaires per API call reduces latency and request count.
- **Graceful degradation**: All agents handle JSON parse errors and missing entries without crashing — they log warnings and return safe defaults.

# Development

This document describes the current codebase structure.

## Runtime Flow

The MCP server is defined in `server.py`.

It exposes:

- `research_and_write`
- `doctor`
- `preview_research_plan`
- `get_research_history`

`research_and_write` runs:

1. executor research loop
2. synthesizer
3. memory save during synthesis
4. diagram generation
5. document writing

The MCP response includes the output path, source count, loop count, optional diagram path, and any warnings collected during synthesis or writing.
It also includes the resolved document type and `RunUsage` token/cost metadata for
planning, writing, and vision calls.

`doctor` validates the local provider, search API, memory, and output setup without
running a research job.

`preview_research_plan` runs only the planner so callers can inspect inferred document
type, search queries, video need, focus areas, and rough depth estimates before spending
on a full run.

## Main Modules

| Area | Files | Purpose |
|---|---|---|
| Server | `server.py` | FastMCP tools and response shape |
| Agent | `agent/` | planning, execution, synthesis, schemas, JSON parsing |
| Providers | `providers/` | model provider interface, adapters, errors, retries |
| Tools | `tools/` | web search, deep read, video, diagrams, document writing |
| Memory | `memory/` | ChromaDB persistence and preferences |
| Templates | `templates/` | document section definitions |
| Tests | `tests/` | unit tests for core behaviors |

## Schemas

TypedDict contracts live in `agent/schemas.py`.

Important types:

- `ResearchPlan`
- `GapAnalysis`
- `RawBundle`
- `VideoSummary`
- `ResearchOutput`
- `WriteResult`
- `RunUsage`

These are plain dicts at runtime, but give the codebase a shared contract.

`WriteResult` exists as a schema type, but the current writer function returns a tuple:

```python
tuple[str, list[str]]
```

The first value is the output path or URL. The second value is a list of warnings.

`ResearchOutput` includes `citations`, a list of claim/source mappings. The synthesizer
validates citation URLs against the collected source list, and the writer appends a
deterministic Citations section when citations are present.

## JSON Handling

LLM JSON parsing is centralized in `agent/json_utils.py`.

Use:

- `parse_json`
- `parse_json_with_retry`

Do not add ad hoc JSON parsing in new agent code if the shared helper fits.

## Provider Layer (legacy)

This layer is removed in roadmap phase 1; resnyn will make no model calls. Do not extend it.

The base interface is in `providers/base.py`.

Provider errors are normalized in provider adapters and represented by `ProviderError`.

Retry behavior lives in `providers/_retry.py`.

Current adapters:

- `providers/azure.py` — Azure OpenAI deployments
- `providers/custom.py` — any OpenAI-compatible endpoint (configurable `base_url`)

Provider selection happens in `config.py` (`MODEL_PROVIDER` = `azure` | `custom`). An
unregistered value fails fast with a message pointing to `guides/PROVIDERS.md`.

## Research Loop

`agent/executor.py` runs external-evidence tracks:

- web search and deep read
- video search and summarization when planned

After each iteration, gap detection reviews only collected external evidence. It can
generate follow-up search queries for the next loop. If the maximum depth is reached
with unresolved gaps, those gaps are preserved for synthesis as open questions rather
than filled with model-only facts.

Source URLs are normalized with `tools/url_safety.py` before being returned or persisted:
credentials, query strings, and fragments are stripped from public HTTP(S) URLs.

Depth limits:

| Depth | Max iterations |
|---|---|
| `quick` | 1 |
| `deep` | 3 |
| `exhaustive` | 5 |

## Document Writing

`tools/write_document.py` writes:

- Markdown
- Word document
- PDF through LibreOffice
- Notion page

PDF can fall back to Word output if LibreOffice is unavailable or conversion fails.

The writer also appends a deterministic Citations section from `ResearchOutput.citations` when citations are available.

Writer warnings can include section generation failures, PDF fallback, and partial Notion append failures.

## Memory

`memory/store.py` uses ChromaDB under `MEMORY_DIR`, defaulting to:

```text
./memory/db
```

Full research outputs are stored in sidecar JSON files because ChromaDB metadata has size limits.

## Tests

Run all tests:

```bash
pytest
```

Useful targeted tests:

```bash
pytest tests/test_providers.py
pytest tests/test_server.py
pytest tests/test_executor.py
pytest tests/test_write_document.py
```

Static compile check:

```bash
python3 -m py_compile server.py config.py agent/*.py tools/*.py memory/*.py providers/*.py templates/*.py
```

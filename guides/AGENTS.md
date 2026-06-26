# Agent Instructions

These instructions are for coding agents working on this repository.

## Boundaries

- Do not edit `.env`.
- Do not commit secrets.
- Do not commit generated outputs from `outputs/`.
- Do not commit local memory from `memory/db/`.
- Do not commit caches such as `__pycache__/` or `.pytest_cache/`.
- `CLAUDE.md` and `.claude/` are local Claude-specific files and are ignored.

## Current Commands

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the server:

```bash
python server.py
```

Run tests:

```bash
pytest
```

Run static compile check:

```bash
python3 -m py_compile server.py config.py agent/*.py tools/*.py memory/*.py providers/*.py templates/*.py
```

Check installed dependencies:

```bash
python3 -m pip check
```

## Safe E2E Test

Use a quick, low-cost MCP run:

- `depth="quick"`
- `output_format="md"`
- `output_destination="file"`

After the run:

- confirm output file exists
- confirm `loops_run == 1`
- confirm `sources_count > 0`
- call `get_research_history`

## Provider Work

Current built-in text providers are:

- Azure OpenAI (`azure`)
- Any OpenAI-compatible endpoint (`custom`) — configurable `base_url`

Vision (`VISION_PROVIDER`) supports the same two values: `azure` and `custom`.

OpenAI-compatible endpoints work through `custom` with no new code. APIs that are *not*
OpenAI-compatible (e.g. Anthropic's native API) require an adapter and config work — do
not claim they work automatically.

When adding provider support:

- implement `ModelProvider`
- normalize errors into `ProviderError`
- use retry helper for transient errors
- add tests
- update manuals under `guides/`

The `docs/` folder is reserved for GitHub Pages assets. Do not put project manuals there.

## Debugging Flow

For a failed research run:

1. Check env vars and provider selection.
2. Check provider error category.
3. Check Tavily/Firecrawl/YouTube failures.
4. Check JSON parsing failures from planner, executor, or synthesizer.
5. Check output writer warnings, especially PDF fallback.
6. Check memory write/read behavior.

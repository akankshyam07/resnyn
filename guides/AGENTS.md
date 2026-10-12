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

## No Model Calls

resnyn is being rebuilt so that it makes no model calls and needs no model API keys;
the host agent does the reasoning (see `ROADMAP.md`).

- Do not add model providers, model API keys, or new server-side LLM calls.
- Do not add model keys to `.env.example`.
- The existing `providers/` package and model-backed tools are legacy and are removed
  in roadmap phase 1.

The `docs/` folder is reserved for GitHub Pages assets. Do not put project manuals there.

## Debugging Flow

For a failed research run:

1. Check env vars and provider selection.
2. Check provider error category.
3. Check Tavily/Firecrawl/YouTube failures.
4. Check JSON parsing failures from planner, executor, or synthesizer.
5. Check output writer warnings, especially PDF fallback.
6. Check memory write/read behavior.

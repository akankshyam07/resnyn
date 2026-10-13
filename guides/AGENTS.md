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

Install the package with every extra and the dev tools:

```bash
pip install -e ".[dev]"
```

Run the server:

```bash
resnyn-mcp          # or: python -m resnyn
```

Run tests:

```bash
pytest
```

Run lint:

```bash
ruff check .
```

Package code lives under `src/resnyn/`; import it as `resnyn.<module>`. Optional
dependencies must be imported lazily and raise an error naming their extra (see
`guides/DEVELOPMENT.md`).

Check installed dependencies:

```bash
python3 -m pip check
```

## Safe E2E Test

The server makes no model or paid calls on its own. From an MCP client:

- call `doctor` and confirm `ready` is true
- call `get_research_history`

## No Model Calls

resnyn makes no model calls and needs no model API keys; the host agent does the
reasoning (see `ROADMAP.md`).

- Do not add model providers, model API keys, or server-side LLM calls.
- Do not add model keys to `.env.example`.

The `docs/` folder is reserved for GitHub Pages assets. Do not put project manuals there.

## Debugging Flow

For a failing tool or module:

1. Run `doctor` and check which optional keys are set and which extras are installed.
2. Check Tavily/Firecrawl/YouTube failures.
3. Check document renderer warnings, especially PDF fallback.
4. Check memory read behavior.

# Development

This document describes the current codebase structure.

## Runtime Flow

The MCP server is defined in `server.py`. resnyn makes no model calls; the host agent
does all the reasoning.

It exposes:

- `doctor` — checks optional search keys, memory, and the output directory
- `get_research_history` — lists past v0.1 runs stored in memory

The v0.1 `research_and_write` and `preview_research_plan` tools were removed in roadmap
phase 1, together with the planner, research loop, synthesizer and model providers.
The research harness tools arrive in phase 2 (see `ROADMAP.md`).

## Main Modules

| Area | Files | Purpose |
|---|---|---|
| Server | `server.py` | FastMCP tools and response shape |
| Agent | `agent/` | untrusted-content sanitising, schemas |
| Tools | `tools/` | web search, deep read, video transcripts, diagram and document renderers, URL safety |
| Memory | `memory/` | ChromaDB persistence of past runs |
| Templates | `templates/` | v0.1 section definitions (not used by the renderer) |
| Tests | `tests/` | unit tests for core behaviors |

None of the `tools/` modules are exposed as MCP tools yet.

## Schemas

TypedDict contracts live in `agent/schemas.py`.

Important types:

- `SearchResult`, `DeepReadResult`, `VideoResult`
- `VideoTranscript`
- `Section` — one host-written report section (`name`, `content`)
- `ResearchOutput` — the shape of past runs stored in memory
- `WriteResult`

These are plain dicts at runtime, but give the codebase a shared contract.

`WriteResult` exists as a schema type, but the current writer function returns a tuple:

```python
tuple[str, list[str]]
```

The first value is the output path or URL. The second value is a list of warnings.

Source URLs are normalized with `tools/url_safety.py` before being returned or persisted:
credentials, query strings, and fragments are stripped from public HTTP(S) URLs.

## Video Transcripts

`tools/video_summarize.py` fetches a YouTube video's metadata and full transcript,
wrapped in `<untrusted_source>` tags, plus up to five evenly-spaced key moments. With
`extract_frames=True` it also saves a frame per key moment. It does not summarise or
annotate; the host agent reads the transcript itself.

## Diagrams

`tools/diagram_generator.py` renders a component map written by the host agent
(`{"nodes": [...], "edges": [...]}`) to a PNG with the `diagrams` library.

## Document Writing

`tools/write_document.py` renders sections written by the host agent, in the order
given; it generates nothing. It writes:

- Markdown
- Word document
- PDF through LibreOffice
- Notion page

PDF can fall back to Word output if LibreOffice is unavailable or conversion fails.

If `citations` are passed, the writer appends a deterministic Citations section.
Malformed sections (not a non-empty list of `{name, content}` strings) raise `ValueError`.

Writer warnings can include PDF fallback and partial Notion append failures.

## Memory

`memory/store.py` uses ChromaDB under `MEMORY_DIR`, defaulting to:

```text
./memory/db
```

Full research outputs are stored in sidecar JSON files because ChromaDB metadata has size limits.
Sidecars are re-validated on read; citations whose URL isn't in the stored source list
are dropped.

## Tests

Run all tests:

```bash
pytest
```

Useful targeted tests:

```bash
pytest tests/test_server.py
pytest tests/test_write_document.py
pytest tests/test_video_summarize.py
```

Static compile check:

```bash
python3 -m py_compile server.py config.py agent/*.py tools/*.py memory/*.py templates/*.py
```

# Troubleshooting

## First Check

Run the `doctor` MCP tool first. It reports on optional search keys, memory and the
output directory. resnyn makes no model calls, so there are no model checks.

## Server Does Not Start

Check that dependencies are installed:

```bash
pip install -r requirements.txt
```

Check that `.env` exists:

```bash
cp .env.example .env
```

## `research_and_write` Or `preview_research_plan` Is Missing

These v0.1 tools called models from inside the server and were removed in roadmap
phase 1. Their research loop returns as the `iterative` playbook in phase 3; see
[ROADMAP.md](../ROADMAP.md).

## Search Or Deep Read Fails

Check:

```env
TAVILY_API_KEY=
FIRECRAWL_API_KEY=
```

Tavily failures affect search. Firecrawl failures affect deep page reads.

## YouTube Fails

Check:

```env
YOUTUBE_API_KEY=
```

Some videos have transcripts disabled. Fetching those raises a `RuntimeError`.

## Video Frame Extraction Fails

Install `ffmpeg`.

Also make sure `yt-dlp` is installed from `requirements.txt`.

Frame extraction failure should not prevent transcript fetching.

## Diagram Fails

Install Graphviz.

The Python package `graphviz` is not enough by itself; the system `dot` command must also be available.

## PDF Output Becomes DOCX

PDF export requires LibreOffice.

If LibreOffice is missing or conversion fails, the writer can fall back to Word output and report a warning.

## Notion Output Fails

Set:

```env
NOTION_API_KEY=
```

Also provide `notion_parent_id` or `NOTION_PARENT_ID`.

The integration must have access to the target parent page.

## No Output File

Check:

```env
DEFAULT_OUTPUT_DIR=./outputs
```

Also check logs from `tools/write_document.py`.

## Memory Problems

Memory is stored under:

```env
MEMORY_DIR=./memory/db
```

If memory is corrupt during local development, move the directory aside and rerun. Do not commit `memory/db/`.

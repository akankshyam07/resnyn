# Setup

## What you need

**Required:**
- Python 3.11+
- A model provider key (OpenAI, Azure OpenAI, or Anthropic — pick one)
- [Tavily](https://tavily.com) API key — for web search
- [Firecrawl](https://firecrawl.dev) API key — for reading web pages in full

**Optional:**
- YouTube Data API key — video summarization (skip if you don't need it)
- Graphviz system package — architecture diagram rendering
- LibreOffice — PDF output (falls back to Word if missing)
- Notion API key — write output to a Notion page

---

## 1. Clone and install

```bash
git clone https://github.com/S-3-ai/resnyn
cd resnyn
pip install -r requirements.txt
```

---

## 2. Configure

```bash
cp .env.example .env
```

Open `.env` and fill in the section for your chosen provider. You only need one of the three blocks below.

### OpenAI (simplest path)

```env
MODEL_PROVIDER=openai

OPENAI_API_KEY=sk-...
OPENAI_NANO_MODEL=gpt-4.1-nano
OPENAI_SMART_MODEL=gpt-4.1-mini

TAVILY_API_KEY=tvly-...
FIRECRAWL_API_KEY=fc-...
```

### Azure OpenAI

```env
MODEL_PROVIDER=azure

AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=...
AZURE_API_VERSION=2025-01-01-preview
AZURE_NANO_DEPLOYMENT=gpt-4.1-nano
AZURE_SMART_DEPLOYMENT=gpt-4.1-mini

TAVILY_API_KEY=tvly-...
FIRECRAWL_API_KEY=fc-...
```

### Anthropic

```env
MODEL_PROVIDER=anthropic

ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-haiku-4-5-20251001

TAVILY_API_KEY=tvly-...
FIRECRAWL_API_KEY=fc-...
```

These defaults work for everything else — you can leave them as-is:

```env
DEFAULT_OUTPUT_DIR=./outputs
MEMORY_DIR=./memory/db
DEFAULT_DEPTH=deep
DEFAULT_OUTPUT_FORMAT=docx
DEFAULT_DOC_TYPE=research
DEFAULT_OUTPUT_DESTINATION=file
```

---

## 3. Start the server

```bash
python server.py
```

Leave this running. Your MCP client connects to it.

---

## 4. Connect your MCP client

Replace `/absolute/path/to/resnyn` with the actual path. Run `pwd` in the repo directory to get it.

**Claude Code** — add to your project's `.claude/mcp.json` (or create it):

```json
{
  "mcpServers": {
    "research-mcp": {
      "command": "python3",
      "args": ["/absolute/path/to/resnyn/server.py"]
    }
  }
}
```

**Cursor** — add to `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "research-mcp": {
      "command": "python3",
      "args": ["/absolute/path/to/resnyn/server.py"]
    }
  }
}
```

**Codex** — add to your config:

```toml
[mcp_servers.research-mcp]
command = "python3"
args = ["/absolute/path/to/resnyn/server.py"]
```

Restart the client after saving.

---

## 5. Use it

Once the server is running and the client is connected, ask your agent:

```
Research [topic] and write a document
```

Examples:

```
Research RAG architecture patterns and write an architecture doc
Research LLM fine-tuning approaches and write a PRD
Research pgvector vs Pinecone for a production vector store
```

The tool is called `research_and_write`. You can also invoke it directly with parameters:

| Parameter | Default | Options |
|---|---|---|
| `depth` | `deep` | `quick` (1 loop), `deep` (3 loops), `exhaustive` (5 loops) |
| `doc_type` | inferred | `research`, `architecture`, `prd`, `security`, `frontend_spec`, `feature_ticket` |
| `output_format` | `docx` | `md`, `docx`, `pdf` |
| `output_destination` | `file` | `file`, `notion` |

Use `depth=quick` for your first test run — it costs less and finishes faster.

Output files appear in `outputs/`.

---

## Optional features

| Feature | What to add to `.env` |
|---|---|
| YouTube summarization | `YOUTUBE_API_KEY=...` |
| Architecture diagrams | Install [Graphviz](https://graphviz.org/download/) system package |
| PDF output | Install [LibreOffice](https://www.libreoffice.org/) |
| Notion output | `NOTION_API_KEY=...`, pass `notion_parent_id` when calling the tool |
| Video frame annotation | `VISION_PROVIDER=azure` + `AZURE_VISION_DEPLOYMENT=...` |

If `YOUTUBE_API_KEY` is not set, the video track is skipped silently. All other features degrade gracefully with a warning in the response.

---

## Verify it works

After your first run:

- a file appears in `outputs/`
- `loops_run` is `1` (for a quick run)
- `sources_count` is greater than `0`
- calling `get_research_history` returns the run

If something fails, check [TROUBLESHOOTING.md](./TROUBLESHOOTING.md).

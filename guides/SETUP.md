# Setup

## What you need

**Required:**
- Python 3.11+
- A model provider: **Azure OpenAI**, or **any OpenAI-compatible endpoint** (OpenAI, OpenRouter, Groq, Together, a local Ollama/vLLM server, …)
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

Open `.env` and fill in the section for your chosen provider. You only need one of the two blocks below. The two models do different jobs: **planning** = cheap/fast (search queries, gap detection), **writing** = stronger (synthesis, document writing). See [PROVIDERS.md](./PROVIDERS.md) for model suggestions.

### Custom — any OpenAI-compatible endpoint (simplest path)

Works with OpenAI, OpenRouter, Groq, Together, DeepSeek, or a local server (Ollama, vLLM, LM Studio). Just change `CUSTOM_BASE_URL`.

```env
MODEL_PROVIDER=custom

CUSTOM_BASE_URL=https://api.openai.com/v1   # or openrouter.ai/api/v1, localhost:11434/v1, ...
CUSTOM_API_KEY=sk-...                        # may be blank for local servers
CUSTOM_PLANNING_MODEL=gpt-4.1-nano           # cheap/fast
CUSTOM_WRITING_MODEL=gpt-4.1-mini            # stronger

TAVILY_API_KEY=tvly-...
FIRECRAWL_API_KEY=fc-...
```

### Azure OpenAI

```env
MODEL_PROVIDER=azure

AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=...
AZURE_API_VERSION=2025-01-01-preview
AZURE_NANO_DEPLOYMENT=gpt-4.1-nano           # planning (cheap/fast)
AZURE_SMART_DEPLOYMENT=gpt-4.1-mini          # writing (stronger)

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
    "resnyn": {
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
    "resnyn": {
      "command": "python3",
      "args": ["/absolute/path/to/resnyn/server.py"]
    }
  }
}
```

**Codex** — add to your config:

```toml
[mcp_servers.resnyn]
command = "python3"
args = ["/absolute/path/to/resnyn/server.py"]
```

Restart the client after saving.

---

## 5. Use it

Once the server is running and the client is connected, ask your agent:

```
Run resnyn doctor
```

`doctor` checks provider credentials, search keys, optional vision setup, local memory,
and the output directory before you spend tokens on a full run.

You can also preview the research plan first:

```
Preview a resnyn research plan for pgvector vs Pinecone
```

`preview_research_plan` runs only the planner and returns the inferred document type,
initial queries, video-search decision, focus areas, and rough depth estimates.

Then run the full tool:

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
| Video frame annotation | Azure: `VISION_PROVIDER=azure` + `AZURE_VISION_DEPLOYMENT=...` · Custom: `VISION_PROVIDER=custom` + `CUSTOM_VISION_MODEL=...` |

If `YOUTUBE_API_KEY` is not set, the video track is skipped silently. All other features degrade gracefully with a warning in the response.

---

## Verify it works

After your first run:

- a file appears in `outputs/`
- `loops_run` is `1` (for a quick run)
- `sources_count` is greater than `0`
- `doc_type_used` matches the requested or inferred document type
- `usage.total_tokens` is present
- calling `get_research_history` returns the run
- `warnings` is empty, or only contains expected degraded-path messages

If something fails, check [TROUBLESHOOTING.md](./TROUBLESHOOTING.md).

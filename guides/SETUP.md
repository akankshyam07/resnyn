# Setup

resnyn runs as a local MCP server next to Claude Code, Codex or another MCP client.
It **needs no model API keys**: the agent you connect it to does the reasoning on its
own plan. See [ROADMAP.md](../ROADMAP.md) for the design.

> The server currently exposes `doctor` and `get_research_history`. The model-backed
> v0.1 tools were removed in phase 1; the research harness tools arrive in phase 2.

## Requirements

- Python 3.11+
- An MCP client: Claude Code, Codex, or similar

Optional, and off unless you install the extra and set a key in `.env`:

- Tavily / Firecrawl keys (`[search]` extra): web search and page reading. Both have
  free tiers.
- YouTube Data API key (`[video]` extra): video search
- Notion API key (`[notion]` extra): Notion output

## Install

```bash
git clone https://github.com/akankshyam07/resnyn
cd resnyn
pip install -e .            # core only: fastmcp + python-dotenv
cp .env.example .env        # every key in it is optional and blank by default
```

Add extras as you need them, for example `pip install -e ".[search,memory]"`, or
everything with `pip install -e ".[all]"`:

| Extra | Enables |
|---|---|
| `search` | Tavily search, Firecrawl page reading |
| `video` | YouTube search and transcripts (yt-dlp) |
| `docx` | DOCX output (PDF also needs LibreOffice) |
| `notion` | Notion output |
| `diagrams` | diagram rendering (also needs the Graphviz binary) |
| `memory` | ChromaDB memory and `get_research_history` |
| `all` | every extra above |

`doctor` reports which extras are installed. Without `[memory]`, its memory check says
`skipped — install resnyn[memory]` and `get_research_history` returns an empty list.

## Connect to your agent

Claude Code (`.mcp.json` in your project, or `claude mcp add`):

```json
{
  "mcpServers": {
    "resnyn": {
      "command": "resnyn-mcp"
    }
  }
}
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.resnyn]
command = "resnyn-mcp"
```

`pip install` puts `resnyn-mcp` on your PATH. If your client can't find it (common when
resnyn lives in a virtualenv), give the full path, such as
`/path/to/venv/bin/resnyn-mcp`, or run the module instead:
`"command": "/path/to/venv/bin/python", "args": ["-m", "resnyn"]`.

Then ask your agent to call `doctor` to check that the server is reachable.

## Avoiding charges

- resnyn never calls a model. Your agent's usage is billed by your agent plan as usual.
- A blank key in `.env` means that service is never called.
- If an older `.env` still has model-provider keys (`AZURE_*`, `CUSTOM_*`, `OPENAI_*`,
  `ANTHROPIC_*`), delete those lines. If you're worried a key leaked, revoke it in that
  provider's dashboard.

## Development

```bash
pip install -e ".[dev]"   # core + every extra + pytest/ruff
pytest          # every external call is mocked; no keys needed
ruff check .
```

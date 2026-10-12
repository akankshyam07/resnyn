# Setup

resnyn runs as a local MCP server next to Claude Code, Codex or another MCP client.
It **needs no model API keys**: the agent you connect it to does the reasoning on its
own plan. See [ROADMAP.md](../ROADMAP.md) for the design.

> The v0.1 code still includes model-backed tools (`research_and_write`,
> `preview_research_plan`). They're being removed and won't run without model keys,
> which are no longer part of the setup. The harness tools arrive in phases 1 and 2.

## Requirements

- Python 3.11+
- An MCP client: Claude Code, Codex, or similar

Optional, and off unless you set a key in `.env`:

- Tavily / Firecrawl keys: paid web search and page reading
- YouTube Data API key: video search
- Notion API key: Notion output

## Install

```bash
git clone https://github.com/akankshyam07/resnyn
cd resnyn
pip install -e .
cp .env.example .env    # every key in it is optional and blank by default
```

## Connect to your agent

Claude Code (`.mcp.json` in your project, or `claude mcp add`):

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

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.resnyn]
command = "python3"
args = ["/absolute/path/to/resnyn/server.py"]
```

Then ask your agent to call `doctor` to check that the server is reachable.

## Avoiding charges

- resnyn never calls a model. Your agent's usage is billed by your agent plan as usual.
- A blank key in `.env` means that service is never called.
- If an older `.env` still has model-provider keys (`AZURE_*`, `CUSTOM_*`, `OPENAI_*`,
  `ANTHROPIC_*`), delete those lines. If you're worried a key leaked, revoke it in that
  provider's dashboard.

## Development

```bash
pip install -e ".[dev]"
pytest          # every external call is mocked; no keys needed
ruff check .
```

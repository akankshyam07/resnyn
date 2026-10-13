# resnyn

*Pronounced "reasonin'".*

**A research harness for the coding agent you already use.** resnyn runs as an MCP
server next to Claude Code, Codex or any other MCP client. Your agent does the
thinking. resnyn gives it research tools that need no API keys, keeps a ledger that
ties every claim to a quoted passage, records each run so you can inspect or replay it,
and renders the final report.

**resnyn makes no model calls and needs no model API keys.** Your model usage stays on
the agent's own plan, and resnyn adds nothing to your bill.

- Website: <https://akankshyam07.github.io/resnyn/>
- Plan: [ROADMAP.md](ROADMAP.md)

> **Status: being rebuilt.** Server-side models are gone (phase 1): the code makes no
> model calls. The research tools in this README are the target, and
> [ROADMAP.md](ROADMAP.md) describes the phases to get there. Don't add model-provider
> keys back.

---

## How it will work

```
 Claude Code / Codex  ── plans, reads, judges, writes (its own model)
        │
        │  MCP tool calls; resnyn never calls a model back
        ▼
 resnyn
   runs       start_run · get_run · finish_run
   sources    search_arxiv · search_openalex · fetch · add_source · local files
   evidence   find_passages · add_claim · check_quotes · record_verdict
   reports    render_report  →  report.md / report.json
   playbooks  iterative · survey · fact_check · literature_review · compare
        │
        ▼
 runs/<id>/   manifest · trace · documents · passages · claims · report
```

1. Your agent starts a run and gets back a **playbook**: short instructions for a
   research approach, such as iterative gap-filling, a survey, or a fact-check.
2. It finds sources using free scholarly APIs, a plain HTTP fetch, local files, or its
   own web search, and stores what it reads in the run.
3. It pulls exact passages and records claims against them. resnyn checks that every
   quote really appears in the stored source; the agent records whether each passage
   supports its claim.
4. Gaps it can't close are recorded as open questions.
5. It hands over its written sections; resnyn renders a report with citations and
   quoted evidence, and the whole run stays on disk.

### Design principles

- **Host agent is the model.** No LLM calls and no LLM keys in resnyn.
- **Free by default.** Built-in sources need no key. Hosted search (Tavily, Firecrawl,
  both with free tiers) is an optional extra that stays off unless you set a key.
- **Every run is an artifact.** Inspect it, replay it offline from cache, diff it.
- **Claims are grounded in passages,** not just URLs.
- **Strategies are playbooks** that you can swap and compare.
- **Measurable.** An eval runner drives your agent headless (`claude -p`,
  `codex exec`) over task sets and scores runs from their ledgers.

## What the current code does

v0.1 was a fixed pipeline behind one MCP tool, `research_and_write`, that called a
planning model and a writing model **from inside the server**. Phase 1 removed it, along
with the model providers, planner, research loop, synthesizer and cost tracking. The
server now exposes only tools that need no model:

| Tool | Status |
|---|---|
| `doctor` | checks optional search keys, memory, the output directory and installed extras |
| `get_research_history` | lists past v0.1 runs from memory; moves onto run directories later |

`research_and_write` and `preview_research_plan` are gone; their research loop returns
as the `iterative` playbook in phase 3. The remaining modules make no model calls:
search and deep-read wrappers (Tavily, Firecrawl), a YouTube transcript fetcher, a
diagram renderer for host-written component maps, and a document renderer that writes
host-written sections to Markdown, DOCX, PDF or Notion. They aren't exposed as MCP
tools yet.

Worth carrying forward from v0.1:

- unclosed gaps become open questions rather than guesses
- citations to URLs that were never retrieved are dropped
- third-party text is sanitised and fenced in `<untrusted_source>` tags
- the test suite mocks every external call

Why it needed rebuilding, in short: it duplicated the agent calling it, recorded nothing
about a run, checked citations by URL rather than content, had one hard-wired strategy,
truncated evidence to a few hundred characters, depended on paid sources, and had no way
to evaluate changes. The full audit is in
[ROADMAP.md](ROADMAP.md#2-why-it-feels-out-of-date).

## Roadmap at a glance

| Phase | Goal |
|---|---|
| 0 | Honest baseline: audit, this README, new site, model keys removed |
| 1 | Remove server-side models, `src/` layout, light core with optional extras *(done)* |
| 2 | Run directories, evidence ledger, quote checks, free sources, offline replay |
| 3 | Playbooks as MCP prompts, a Claude Code skill and Codex `AGENTS.md` guidance |
| 4 | Claim-linked reports (MD / JSON core, DOCX / Notion extras), `resnyn` CLI |
| 5 | Evaluation through headless Claude Code / Codex, metrics from ledgers |
| 6 | Optional: memory as a corpus of past evidence |

## Development

```bash
git clone https://github.com/akankshyam07/resnyn
cd resnyn
pip install -e ".[dev]"   # core + every extra + pytest/ruff
pytest                    # every external call is mocked; no keys needed
ruff check .
```

The core install (`pip install -e .`) needs only `fastmcp` and `python-dotenv`.
Everything else is an optional extra:

| Extra | Installs | Enables |
|---|---|---|
| `search` | tavily-python, firecrawl-py | Tavily search and Firecrawl page reading (both have free tiers) |
| `video` | google-api-python-client, youtube-transcript-api, yt-dlp | YouTube search and transcripts |
| `docx` | python-docx | DOCX output (PDF also needs LibreOffice) |
| `notion` | notion-client | Notion output |
| `diagrams` | diagrams, graphviz | diagram rendering (also needs the Graphviz binary) |
| `memory` | chromadb | `get_research_history` and the memory store |
| `all` | all of the above | |

For example `pip install -e ".[search,memory]"`. A tool whose extra is missing raises an
error naming the extra to install, and `doctor` lists which extras are present.

Connecting the server to an MCP client (today it exposes only `doctor` and
`get_research_history`). Installing the package puts a `resnyn-mcp` command on your
PATH; `python -m resnyn` does the same thing.

```json
{
  "mcpServers": {
    "resnyn": { "command": "resnyn-mcp" }
  }
}
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.resnyn]
command = "resnyn-mcp"
```

If the client can't find `resnyn-mcp` on its PATH (for example, it's installed in a
virtualenv), use its full path, or `"command": "/path/to/venv/bin/python", "args": ["-m", "resnyn"]`.

Current layout:

```
src/resnyn/
  server.py      MCP tools; main() runs the server (resnyn-mcp, python -m resnyn)
  config.py      env loading (no model keys)
  agent/         untrusted-content sanitising, schemas
  tools/         search, deep read, video transcripts, diagram and document renderers, URL safety
  templates/     v0.1 section definitions per doc type (not used by the renderer)
  memory/        ChromaDB store of past runs
tests/           pytest suite
docs/            GitHub Pages site
guides/          setup, development, troubleshooting, agent notes
```

To contribute, pick an item from [ROADMAP.md](ROADMAP.md), open an issue describing
the approach, then send a PR. Coding agents should read
[guides/AGENTS.md](guides/AGENTS.md).

## Security notes

- **Third-party content is untrusted.** Sanitising and tagging reduce prompt-injection
  risk for the host agent but don't remove it. Review reports before acting on them.
- **Local storage is plaintext.** `memory/db/` (and later `runs/`) is created with
  owner-only permissions but isn't encrypted.
- **No authentication.** The MCP server is meant for local, trusted clients.
- `.env`, `outputs/` and `memory/db/` are git-ignored. Don't commit secrets.

## License

MIT. See [LICENSE](LICENSE).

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

> **Status: being rebuilt.** The code in this repository is still the v0.1 pipeline,
> which calls models from inside the server (see [below](#what-the-current-code-does)).
> The design in this README is the target, and [ROADMAP.md](ROADMAP.md) describes
> the phases to get there. Model-provider keys have been removed from `.env.example`
> and the setup docs; don't add them back.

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
- **Free by default.** Built-in sources need no key. Paid search (Tavily, Firecrawl)
  becomes an optional plug-in that stays off unless you set a key.
- **Every run is an artifact.** Inspect it, replay it offline from cache, diff it.
- **Claims are grounded in passages,** not just URLs.
- **Strategies are playbooks** that you can swap and compare.
- **Measurable.** An eval runner drives your agent headless (`claude -p`,
  `codex exec`) over task sets and scores runs from their ledgers.

## What the current code does

The v0.1 code is a fixed pipeline behind one MCP tool, `research_and_write`. It calls
a planning model and a writing model **from inside the server** through Azure OpenAI or
an OpenAI-compatible endpoint, and uses Tavily and Firecrawl for search. That means a
second, separate bill on top of your agent. Removing it is
[phase 1](ROADMAP.md#phase-1-remove-server-side-models) of the roadmap.

| Tool (v0.1) | Needs model keys | Status |
|---|---|---|
| `research_and_write` | yes | to be retired; becomes the `iterative` playbook |
| `preview_research_plan` | yes | to be retired |
| `doctor` | no | kept; model checks removed |
| `get_research_history` | no | kept; moves onto run directories |

Since `.env.example` no longer has model keys, the two model-backed tools fail with a
clear configuration error instead of calling a paid API. Nothing is billed unless you
add keys to your own local `.env`, which is git-ignored.

Worth carrying forward from v0.1:

- unclosed gaps become open questions rather than guesses
- citations to URLs that were never retrieved are dropped
- third-party text is sanitised and fenced in `<untrusted_source>` tags
- the test suite mocks every external call

Why it needs rebuilding, in short: it duplicates the agent calling it, records nothing
about a run, checks citations by URL rather than content, has one hard-wired strategy,
truncates evidence to a few hundred characters, depends on paid sources, and has no way
to evaluate changes. The full audit is in
[ROADMAP.md](ROADMAP.md#2-why-it-feels-out-of-date).

## Roadmap at a glance

| Phase | Goal |
|---|---|
| 0 | Honest baseline: audit, this README, new site, model keys removed *(in progress)* |
| 1 | Remove server-side models, `src/` layout, light core with optional extras |
| 2 | Run directories, evidence ledger, quote checks, free sources, offline replay |
| 3 | Playbooks as MCP prompts, a Claude Code skill and Codex `AGENTS.md` guidance |
| 4 | Claim-linked reports (MD / JSON core, DOCX / Notion extras), `resnyn` CLI |
| 5 | Evaluation through headless Claude Code / Codex, metrics from ledgers |
| 6 | Optional: memory as a corpus of past evidence |

## Development

```bash
git clone https://github.com/akankshyam07/resnyn
cd resnyn
pip install -e ".[dev]"
pytest          # every external call is mocked; no keys needed
ruff check .
```

Connecting the server to an MCP client (works today, though the main tool needs the
model keys we've removed):

```json
{
  "mcpServers": {
    "resnyn": { "command": "python3", "args": ["/absolute/path/to/resnyn/server.py"] }
  }
}
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.resnyn]
command = "python3"
args = ["/absolute/path/to/resnyn/server.py"]
```

Current layout (phase 1 moves this under `src/resnyn/`):

```
server.py        MCP tools
config.py        env loading (model factories to be removed)
agent/           planner, research loop, synthesizer, sanitising, schemas
providers/       server-side model providers (to be removed)
tools/           search, deep read, video, diagrams, document writer, URL safety
templates/       section definitions per doc type
memory/          ChromaDB store and preferences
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

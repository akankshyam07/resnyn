# resnyn

*Pronounced "reasonin'".*

<p align="center">
  <a href="https://akankshyam07.github.io/resnyn/#demo"><img src="docs/demo.svg" width="100%" alt="resnyn in 20 seconds: a paraphrased quote is rejected, the exact quote is verified, one real run with 15 sources and 28 claims at quote validity 1.0, and a replay that matches 76 of 76 calls." /></a>
</p>

**A research harness for the coding agent you already use.** resnyn runs as an MCP
server next to Claude Code, Codex or any other MCP client. Your agent does the
thinking. resnyn gives it research tools that need no API keys, keeps a ledger that
ties every claim to a quoted passage, records each run so you can inspect or replay it,
and renders the final report.

**resnyn makes no model calls and needs no model API keys.** Your model usage stays on
the agent's own plan, and resnyn adds nothing to your bill.

- Website: <https://akankshyam07.github.io/resnyn/>
- Plan: [ROADMAP.md](ROADMAP.md)

> **Status: phases 2 and 3 are in, plus evaluation.** Research runs, the evidence ledger,
> quote checking, free scholarly search (OpenAlex, arXiv, Crossref, Semantic Scholar),
> keyless fetch that explains blocked pages, local files, reuse of past runs, five
> playbooks, a Claude Code skill, a Codex `AGENTS.md` snippet and the `resnyn` CLI
> (inspect, render to md/html/pdf/docx, replay, eval, bench, doctor) work today.
> Don't add model-provider keys back.

---

## How it works

```
 Claude Code / Codex  ── plans, reads, judges, writes (its own model)
        │
        │  MCP tool calls; resnyn never calls a model back
        ▼
 resnyn
   runs       start_run · get_run · search_past_runs · search_past_sources · finish_run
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

Your agent drives a **run**; resnyn stores everything about it and checks the evidence.

| Tool | What it does |
|---|---|
| `start_run` | creates a run for a question (+ the user's constraints) and returns a playbook with the section headings the report should have: the playbook's own report `profile` by default, or the one named (`brief`, `literature_review`, `comparison`, `fact_check`, `survey`, a legacy document shape: `prd`, `architecture`, `security`, `frontend_spec`, `feature_ticket`, or `none`) |
| `set_outline` | sub-questions the report must answer; claims attach to them |
| `search_papers` | OpenAlex, arXiv, Crossref or Semantic Scholar, no key; retries with backoff when throttled |
| `search_web` | Tavily, only if `TAVILY_API_KEY` is set; otherwise the agent uses its own search |
| `fetch` | downloads a page or PDF (SSRF-checked on every redirect) and stores its full text; reuses the local fetch cache unless `refresh=true` |
| `add_source` | stores text the agent fetched itself |
| `add_files` | stores a local file, or a folder of them (text, Markdown, HTML, PDF) |
| `find_passages` | BM25 search over stored passages, or `exact=true` for a literal phrase; returns exact spans with offsets |
| `add_claim` | one atomic claim + verbatim quotes; **rejected if a quote isn't in the source** |
| `record_verdict` | the agent's judgement: supported / partial / unsupported |
| `add_open_question` | gaps that couldn't be closed, instead of guesses |
| `check_sufficiency` | per section: enough supported claims from enough independent sources? |
| `get_section_evidence` | everything needed to write one section, without re-reading sources |
| `get_run` / `list_runs` | compact run state (for resuming after context compaction) / recent runs |
| `search_past_runs` | BM25 over the supported and partial claims of finished runs, with quotes and source URLs, so a new run can re-verify instead of re-searching |
| `search_past_sources` | BM25 over the stored text of every source finished runs read, cited or not; one hit per URL, its best passage |
| `finish_run` | renders `report.md` + `report.json` with quoted footnotes, a source list that says which URLs resnyn fetched itself, quality stats and warnings (unknown or unsupported citations, sentences that cite no claim, sections resting on one source, sections the run's profile expects but the report lacks). `report.json` links each sentence to its claims, quotes (passage ids and offsets) and sources. `dry_run=true` returns the warnings without writing anything or closing the run |
| `get_playbook` | playbook text, for clients without MCP prompt support; with `profile`, the profile's section list too |
| `doctor`, `get_research_history` | config check (keys, extras, run directory, fetch cache, how the skill is served); v0.1 memory history |

Every tool declares an MCP `outputSchema` (field names, types, nullable fields, the verdict
enum), so clients that read `structuredContent` get typed results. The same fields are
listed in each tool's description for hosts that only show the model the description.

Playbooks (`iterative`, `survey`, `fact_check`, `literature_review`, `compare`) are also
MCP prompts, so in Claude Code they appear as `/resnyn:iterative` and so on.

To have the agent reach for resnyn without being told, give it the host guide. Both
are short pointers to the playbooks, and a test keeps the tool names in them in step with
the server:

- **Claude Code:** the server serves the skill itself as
  `skill://resnyn-research/SKILL.md` through the MCP Skills extension (`skills/list`,
  `skills/get`) when it runs on fastmcp 4.2 or later, and Claude Code 2.1.332 and later
  list MCP skills as `<server name>:resnyn-research` (beta; not yet tried with resnyn). On older fastmcp the file is only a
  resource; then copy
  [`src/resnyn/skills/resnyn-research/`](src/resnyn/skills/resnyn-research/SKILL.md) into
  `~/.claude/skills/` (or a project's `.claude/skills/`).
- **Codex:** paste [`src/resnyn/skills/codex-AGENTS.md`](src/resnyn/skills/codex-AGENTS.md)
  into your project's `AGENTS.md` (or `~/.codex/AGENTS.md`).

Each run lives in `~/.resnyn/runs/<run_id>/` (set `RESNYN_RUNS_DIR` to move it):
`manifest.json`, an append-only `trace.jsonl` of every tool call, `ledger.json`, the
full text of every source under `documents/`, and the report.

Every response `fetch` downloads is also kept in a content-addressed cache at
`~/.resnyn/cache/` (`RESNYN_CACHE_DIR`). A page fetched in the last 24 hours
(`RESNYN_CACHE_MAX_AGE_HOURS`) is served from it, and the result's `cached_at` says so.
Set `RESNYN_OFFLINE=1` to stop all network access: `fetch` then serves cached pages of
any age and fails on a miss, and the search tools refuse to run. That is how a recorded
run is re-fetched byte for byte without the network.

The ledger is what the literature says research agents lack. Audits of commercial deep
research tools find many cited sources don't support the sentence they're attached to
([DeepTRACE](https://arxiv.org/abs/2509.04499)); resnyn makes that impossible at the
quote level and leaves the support judgement to an explicit, recorded verdict. Exact and
near-duplicate sources are detected, so a syndicated article doesn't count as
corroboration, and the report states how many claims rest on a single source.

The older modules (Firecrawl deep read, YouTube transcripts, diagram and DOCX / Notion
renderers) make no model calls and aren't exposed as tools yet.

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

### Reading runs from the terminal

Installing the package also puts a read-only `resnyn` command on your PATH, so a run can
be checked without an MCP client:

```bash
resnyn inspect                       # recent runs, newest first
resnyn inspect <run_id>              # sources, outline readiness, claims, open questions, trace summary
resnyn inspect <run_id> --verdict partial   # only claims with that verdict (or: unjudged)
resnyn render <run_id> -o report.md  # rebuild a finished run's report (--format json for the data)
resnyn render <run_id> --format html -o report.html   # one self-contained page; citations link to their quotes
resnyn render <run_id> --format docx -o report.docx   # Word file; needs the docx extra
resnyn render <run_id> --format pdf -o report.pdf     # prints the HTML page with headless Chrome, Chromium, Edge or Brave
resnyn render <run_id> --format notion --notion-parent <page id or URL>   # a page in your Notion workspace; notion extra + NOTION_API_KEY
resnyn replay <run_id>               # re-drive the run's trace offline; exit status 1 if the ledger differs
resnyn eval                          # score recent runs from their ledgers; Markdown table per playbook
resnyn eval --tasks tasks.jsonl      # only runs answering a task set; adds gold-source recall and answer match
resnyn eval --by host                # one column per host agent (MCP client, plus the model bench was given) instead of per playbook
resnyn bench --tasks tasks.jsonl     # drive `claude -p` through each task, then score the runs (--host codex for `codex exec`)
resnyn doctor                        # same checks as the doctor tool; exit status 1 if not ready
```

`inspect`, `replay`, `eval`, `bench` and `doctor` take `--json`. None of these change a
run or its trace.

`bench` is the only one that starts anything: once per task it runs the host agent
headless in an empty directory, with this resnyn as its only MCP server, and tells it to
research the question and finish the run. The agent uses the plan it is already signed in
to, so there are still no model keys. Only the question reaches the agent; reference
answers and gold sources stay behind for scoring. Claude Code is allowed the resnyn tools
plus its own WebSearch and WebFetch and nothing else; Codex runs in its read-only sandbox.
`--playbook`, `--model`, `--timeout` (seconds per task, default 1800) and `--limit` narrow
a pass. Exit status 1 means some task ended without a finished run. Each run's manifest
records the MCP client that drove it (`host`: name and version). Clients don't announce
their model, so `bench --model M` passes it to the server as `RESNYN_HOST_MODEL` and it is
stored beside the name: a label for `resnyn eval --by host`, never a model resnyn calls.
To compare two hosts, run the same task set once per host and then `resnyn eval --tasks
tasks.jsonl --by host`; the output says how many questions every host has a run for, and
when only some are shared it repeats the tables over those questions alone.

A task set is JSONL, one task per line: `question`, optional `id`, `reference_answer` and
`gold_sources` (URLs, DOIs or arXiv ids). A gold source can be a list of alternative
addresses of one work, such as `["arXiv:2605.21482", "10.1000/journal.123"]` for a
preprint and its published version; reading any one of them recalls it.

`bench --repeat N` runs the task set N times; for every question run more than once
with a reference answer, `eval` then gives the share some run answered and the share every
run answered, since one correct run overstates how reliably a host gets it right.

`replay` repeats every recorded call that changed the run into a scratch copy, using
only the fetch cache (no network), and compares the result with the run's ledger. A
match means the same cached pages still give the same text, passages and quote matches.
It stops at the first call it cannot repeat, for example a page that is no longer in
the cache. Text you supplied through `add_source` or `add_files` is taken from the run's
own `documents/` folder. Each fetched page is re-extracted with the extractor the run
recorded, so installing the `extract` extra later does not make old runs look changed.

## Roadmap at a glance

| Phase | Goal |
|---|---|
| 0 | Honest baseline: audit, this README, new site, model keys removed |
| 1 | Remove server-side models, `src/` layout, light core with optional extras *(done)* |
| 2 | Run directories, evidence ledger, quote checks, free sources *(core done)*, offline replay |
| 3 | Playbooks as MCP prompts, a Claude Code skill and Codex `AGENTS.md` guidance *(done)* |
| 4 | `resnyn` CLI (`inspect`, `render`, `replay`, `eval`, `doctor`) and claim-linked reports (MD / JSON / HTML core, DOCX extra, PDF through an installed Chromium-family browser, Notion page as an extra) and report profiles *done* |
| 5 | Metrics from ledgers and playbook comparison (`resnyn eval`) *done*; offline smoke set of recorded runs in CI *done*; headless Claude Code / Codex runner (`resnyn bench`) *done*; side-by-side host comparison (`resnyn eval --by host`) *done* |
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
| `docx` | python-docx | DOCX output |
| `notion` | notion-client | `resnyn render --format notion`: the report as a page under a Notion page you share with your own integration (`NOTION_API_KEY`, `NOTION_PARENT_ID` or `--notion-parent`). The only output that leaves your machine |
| `diagrams` | diagrams, graphviz | diagram rendering (also needs the Graphviz binary) |
| `memory` | chromadb | `get_research_history` and the memory store |
| `pdf` | pypdf | PDF sources in `fetch` |
| `extract` | trafilatura | better main-text extraction from web pages (a stdlib extractor is the fallback) |
| `all` | all of the above | |

For example `pip install -e ".[search,memory]"`. A tool whose extra is missing raises an
error naming the extra to install, and `doctor` lists which extras are present.

Connecting the server to an MCP client. Installing the package puts a `resnyn-mcp` command on your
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
  cli.py         the read-only `resnyn` command: inspect, render, doctor
  config.py      env loading (no model keys)
  runs/          run directories, evidence ledger, quote checks, report renderer, playbooks, report profiles
  sources/       keyless fetch (HTML / PDF) with a content-addressed cache, local files, scholarly search (arXiv, OpenAlex, Crossref, Semantic Scholar)
  agent/         untrusted-content sanitising, schemas
  tools/         search, deep read, video transcripts, diagram and document renderers, URL safety
  memory/        ChromaDB store of past runs
tests/           pytest suite; tests/smoke is a recorded run and fetch cache replayed offline in CI
docs/            GitHub Pages site
guides/          setup, development, troubleshooting, agent notes
skills/          Claude Code skill and Codex AGENTS.md snippet for agents using resnyn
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

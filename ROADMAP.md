# Resnyn Roadmap: from document generator to research harness

This is the plan for turning resnyn from a "research a topic and write a doc" MCP tool
into a **research harness that runs alongside the coding agent you already use**:
Claude Code, Codex, or any other MCP client.

The main design decision: **resnyn makes no model calls and needs no model API keys.**
The host agent does the thinking: planning, reading, judging, writing. resnyn gives it
research tools that don't need keys, keeps the evidence ledger, records every run, and
renders reports. Your model usage stays on the subscription or plan you already pay for
in the host agent, and resnyn adds no separate billing.

The plan starts with an honest audit of the current code, then sets out the target
design and a phased migration.

---

## 1. Where the project is today

The current pipeline (`server.py` → `agent/executor.py` → `agent/synthesizer.py` →
`tools/write_document.py`) is a fixed sequence that calls models **from inside the
server**:

```
prompt ─► planner (server-side model call) ─► loop × {1,3,5}:
              Tavily search ─► Firecrawl top-3..6 ─► gap check (server-side model call)
          ─► synthesizer (server-side model call)
          ─► one server-side model call per template section
          ─► docx / md / pdf / Notion  (+ ChromaDB memory save)
```

So a single tool call from Claude Code makes a second, separately billed set of model
calls through Azure OpenAI or an OpenAI-compatible endpoint, plus paid Tavily and
Firecrawl calls. The host agent, which is a capable model, just waits for the result.

Some ideas here are worth keeping: evidence-first behaviour, untrusted-content wrapping,
unresolved gaps carried into open questions, dropping citations to URLs that were never
retrieved, and a test suite that mocks every external call.

## 2. Why it feels out of date

| # | Problem | Where it shows up |
|---|---|---|
| 1 | **It duplicates the host agent.** It runs its own planner and writer models behind an MCP tool, when the agent calling the tool is already a strong model. That means a second set of API keys, a second bill, and a black box the host can't steer. | `providers/`, `config.py`, `agent/planner.py`, `agent/synthesizer.py` |
| 2 | **It is a document generator, not a research tool.** Five of six templates are product artifacts (PRD, architecture, security, frontend spec, feature ticket), and even `research` runs use a product-shaped schema (`target_users`, `technical_approach`, `key_components`). | `agent/schemas.py::ResearchOutput`, `templates/` |
| 3 | **Nothing is recorded.** A run returns a document and a summary. Queries, fetched pages, intermediate gap analyses and prompts are lost, so runs can't be inspected, replayed, compared or evaluated. | transient `RawBundle` in `agent/executor.py` |
| 4 | **Citations are checked for existence, not support.** A citation survives if its URL is in the source list. There are no quoted spans and nothing checks that the page says the claim. | `agent/synthesizer.py::_validate_output` |
| 5 | **One hard-wired strategy.** Fixed loop counts (1/3/5), a fixed deep-read score threshold, and no way to try a different approach or compare two. | `_DEPTH_LIMITS`, `_HIGH_SCORE_THRESHOLD` |
| 6 | **2024-era model plumbing.** `gpt-4.1-nano` / `gpt-4o` defaults, a hand-maintained cost table, JSON obtained by asking for "ONLY valid JSON" and retrying. Under the new design all of this is deleted rather than updated. | `.env.example` (old), `agent/schemas.py::_COST_PER_1M`, `agent/json_utils.py` |
| 7 | **Small-context truncation.** Evidence is cut to 300–1500 characters, silently, so you can't tell what was actually read. | `executor.py::_bundle_snapshot`, `synthesizer.py::_build_user_prompt` |
| 8 | **Paid sources only.** Search needs Tavily and reading needs Firecrawl. There are no free scholarly APIs, no plain HTTP fetch, and no local files. | `tools/web_search.py`, `tools/deep_read.py` |
| 9 | **No evaluation.** Nothing tells you whether a change made research better or worse. | — |
| 10 | **Heavy dependencies and awkward packaging.** ChromaDB, yt-dlp, Graphviz, Notion, python-docx and LibreOffice are all needed for a basic run; top-level modules named `config` and `server` get installed into site-packages; a `nest_asyncio` patch works around sync code. | `pyproject.toml`, `executor.run` |
| 11 | **Marketing ahead of the code.** The old site listed roadmap items with no plan behind them, and quoted fixed per-run costs. | `docs/` (old) |

## 3. Design principles

1. **Host agent is the model.** resnyn never calls an LLM and never asks for an LLM API
   key. Anything that needs judgement (choosing queries, deciding a source is relevant,
   judging whether a passage supports a claim, writing prose) is done by the host agent
   through tool calls.
2. **Free by default.** Built-in sources use free endpoints that need no key (plain HTTP
   fetch, arXiv, OpenAlex, Crossref, Semantic Scholar's public tier, local files) or
   evidence the host agent got with its own web tools. Hosted search APIs (Tavily,
   Firecrawl; both have free tiers) are optional extras and stay off unless you
   configure them.
3. **Every run is an artifact.** A run directory holds the question, the playbook used,
   every source and passage, every claim with its evidence, the full tool-call trace,
   and the report.
4. **Claims are grounded in passages.** The unit of evidence is a quoted span with a
   document id and offsets. Claims link to passages; resnyn checks deterministically
   that the quote really occurs in the stored source, and the host records its own
   support verdict.
5. **Strategies are playbooks, not code paths.** A research approach (iterative
   gap-filling, breadth-first survey, fact-check, literature review) is a short
   instruction document the host agent follows, shipped as MCP prompts, Claude Code
   skills and an `AGENTS.md` section for Codex. Playbooks can be swapped and compared.
6. **Measurable.** An eval runner drives the host agent in headless mode over task sets
   and scores runs from their ledgers.
7. **Light core.** `pip install resnyn` gives the MCP server, ledger, free sources and
   Markdown/JSON reports. DOCX, Notion, hosted search and vector memory are extras.

## 4. Target architecture

```
                ┌───────────────────────────────────────────┐
                │ Host agent: Claude Code / Codex / any MCP │
                │ plans · reads · judges · writes           │
                │ (its own model, its own billing)          │
                └──────────────┬────────────────────────────┘
                               │ MCP tool calls (no model calls back)
                ┌──────────────▼────────────────────────────┐
                │ resnyn MCP server                          │
                │  runs      start_run · get_run · finish_run│
                │  sources   search_* · fetch · add_source   │
                │  evidence  find_passages · add_claim       │
                │            check_quotes · record_verdict   │
                │  reports   render_report                   │
                │  prompts   playbooks (iterative, survey…)  │
                └──────────────┬────────────────────────────┘
                               ▼
                 runs/<id>/  manifest · trace · evidence · report
```

```
src/resnyn/
  core/
    run.py          # Run, RunDirectory: manifest, trace, artifacts
    trace.py        # append-only JSONL log of every tool call and result
    cache.py        # content-addressed cache for search + fetch (offline replay)
  evidence/
    document.py     # Document: id, url, title, fetched_at, text, content hash
    passage.py      # Passage: doc_id, start, end, text (the citation unit)
    ledger.py       # docs, passages, claims, claim↔passage links, verdicts
    quotes.py       # deterministic quote checks (exact + normalised match)
  sources/
    base.py         # SearchBackend / Fetcher protocols
    fetch_http.py   # httpx + readability, robots-aware, no key
    arxiv.py  openalex.py  crossref.py  semantic_scholar.py   # free scholarly APIs
    local.py        # folders of PDF / Markdown / text
    host.py         # add_source: content the host fetched with its own tools
    extras/         # optional: tavily.py, firecrawl.py, searxng.py, brave.py
  reports/
    schema.py       # Report: sections, claims, citations, open questions
    render_md.py  render_json.py  extras/render_docx.py  extras/render_notion.py
  playbooks/
    iterative.md  survey.md  fact_check.md  literature_review.md  compare.md
  eval/
    tasks.py        # task sets (JSONL) + adapters for public benchmarks
    metrics.py      # computed from ledgers: quote validity, support rate, coverage…
    runner.py       # drives `claude -p` / `codex exec` headless over a task set
  interfaces/
    mcp_server.py
    cli.py          # resnyn inspect | replay | render | eval | doctor
```

### Run directory

```
runs/2026-10-12T14-03_pgvector-vs-pinecone/
  manifest.json      # question, playbook, host agent, resnyn version, source config
  trace.jsonl        # every MCP call: args, result summary, timing
  evidence/
    documents.jsonl
    passages.jsonl
    claims.jsonl     # claim text, passage ids, quote check, host verdict
  report.md
  report.json
```

### How a run works

1. The host agent calls `start_run(question, playbook="iterative")` and gets the
   playbook text back.
2. It searches with free sources (`search_arxiv`, `search_openalex`, …), its own web
   search, or an optional hosted-search extra, and stores what it reads with `fetch(url)` or
   `add_source(url, title, text)`.
3. It calls `find_passages(doc_id, query)` to get exact spans, then
   `add_claim(text, passage_ids, quote)`.
4. `check_quotes()` confirms every quote occurs in its stored source. The host reviews
   the claim–passage pairs and calls `record_verdict(claim_id, supported | partial |
   unsupported, note)`.
5. Gaps the host can't close are recorded with `add_open_question`.
6. `finish_run(sections)` takes the host-written prose, links it to claims, and renders
   `report.md` / `report.json` with citations and quoted evidence.

## 5. Migration plan

Each phase ends with a working, tested project and a changelog entry.

### Phase 0: Honest baseline *(this change)*
- [x] Audit the codebase and record the problems above.
- [x] Rewrite the README and the GitHub Pages site to match the code and this plan.
- [x] Remove model-provider keys from `.env.example` and from the setup instructions.
- [x] Tag the current state as `v0.1.0` so the old pipeline stays reachable. The
  annotated tag `v0.1.0` points at commit `9601357` (2026-06-25), the last state with
  `providers/`, `agent/planner.py` and `agent/synthesizer.py`: `git checkout v0.1.0`.

### Phase 1: Remove server-side models *(done)*
- [x] Delete `providers/`, the model factories in `config.py`, `agent/planner.py`,
  `agent/synthesizer.py`, `agent/json_utils.py`, the cost table and `RunUsage`.
- [x] Retire `research_and_write` and `preview_research_plan`. Their behaviour moves into
  the `iterative` playbook, which the host agent follows.
- [x] Remove LLM section-writing from `tools/write_document.py`; it becomes a deterministic
  renderer over host-written sections.
- [x] Drop vision frame annotation from the video track (it needed a vision model); keep
  transcript fetching as an optional extra.
- [x] Move to a `src/resnyn/` layout, async throughout, no `nest_asyncio`. The server runs
  as `resnyn-mcp` or `python -m resnyn`; the bare `resnyn` command is kept for the
  phase 4 CLI.
- [x] Split dependencies: core (`fastmcp`, `python-dotenv`; httpx, or httpx2 on
  FastMCP 4, and pydantic arrive through fastmcp) plus extras `[search]` (Tavily and Firecrawl, both with free tiers),
  `[video]`, `[docx]`, `[notion]`, `[diagrams]`, `[memory]`, and `[all]`. Optional
  imports are lazy and name the extra to install; `doctor` reports installed extras.
- [x] Port tests; keep the untrusted-content sanitiser for text returned to the host.

### Phase 2: Runs, ledger and free sources *(core done)*
- [x] Run directories under `~/.resnyn/runs/`: `manifest.json`, `trace.jsonl` (every MCP
  call), `ledger.json`, full source text in `documents/`. The ledger is one JSON file
  rewritten atomically rather than several JSONL files; it holds only metadata and
  offsets, so this stays small.
- [x] Documents, passages (paragraph/sentence spans with offsets), claims, verdicts,
  open questions, an outline, and the user's constraints.
- [x] Deterministic quote checking at `add_claim`: exact, then case/typography/whitespace
  folded; claims with unfound quotes are rejected. Read-before-cite follows for free.
- [x] Exact and near-duplicate detection (5-word shingles, Jaccard ≥ 0.6);
  `independent_sources` per claim collapses duplicates.
- [x] `check_sufficiency` and `get_section_evidence`, from "Don't Stop Early"
  (arXiv 2604.24978) and WebWeaver (2509.13312): evidence-based stopping per section,
  and writing one section at a time from its own evidence.
- [x] Claim fields from the attribution literature: `verifiable` (VeriScore), `stance`
  and `contradicts` (DeepTRACE one-sidedness, PaperQA2 contradictions).
- [x] Ledger metrics: support rate, single-source claims, uncited documents,
  contradictions, independent documents and domains.
- [x] Free sources: keyless HTTP fetch (stdlib or trafilatura extraction, pypdf for PDFs,
  SSRF checks on every redirect hop), arXiv, OpenAlex, and `add_source`.
- [x] `finish_run` renders `report.md` / `report.json` with quoted footnotes and
  warnings; playbooks served as MCP prompts and via `get_playbook` (pulled forward from
  phase 3).
- [x] Crossref and Semantic Scholar through `search_papers`, with retry and backoff on
  429 / 5xx (Crossref's public pool allows one list query per second; Semantic Scholar's
  keyless pool is shared by all anonymous users). Local files and folders through
  `add_files` (text, Markdown, HTML, PDF).
- [x] Content-addressed fetch cache (`~/.resnyn/cache`: raw response bodies by SHA-256,
  an index keyed by hashed URL) and `RESNYN_OFFLINE`, under which `fetch` serves only
  cached pages and the search tools refuse to run (BrowseComp-Plus-style frozen corpora
  for evaluation). Scholarly search responses are not cached yet; the `resnyn replay
  <run>` command that re-drives a trace against the cache is the phase 4 CLI item.
- [x] `outputSchema` on tools, with key fields repeated in descriptions (Claude Code
  doesn't show the schema to the model). Result shapes are TypedDicts in
  `runs/results.py`; FastMCP derives each tool's schema from its return annotation, and
  the client tests validate every result against it. Tools that return a list are wrapped
  as `{"result": [...]}` in `structuredContent`, since MCP requires an object there.
- [x] Exact-phrase lookup: `find_passages(..., exact=true)` returns every passage that
  contains the query as a phrase, folded the way `add_claim` folds quotes, in document
  order. BM25 tokenises to `[a-z0-9]+` and ignores word order, so "4 ms at 95%" and
  "95 ms" rank alike; lossless literal recall beats lossy recall for exact details
  (GrepMem, <https://arxiv.org/abs/2611.25123>). A literal phrase rather than a regex,
  since Python's `re` has no timeout and a host pattern could backtrack without end.

### Phase 3: Playbooks and host integration *(done)*
- [x] Playbooks as MCP prompts: `iterative` (today's loop, rewritten as instructions),
  `survey` (breadth-first: search wide first, then outline from the categories found),
  `fact_check`, `literature_review`, `compare`.
- [x] A Claude Code skill (`src/resnyn/skills/resnyn-research/SKILL.md`) and an `AGENTS.md` snippet
  for Codex (`src/resnyn/skills/codex-AGENTS.md`). Both are thin: they say when to use resnyn, how
  to pick a playbook and the rules that hold for all of them, and defer to the playbook
  text `start_run` returns, so there is one copy of the protocol. A test fails if either
  names a tool or playbook the server doesn't have.
- [x] Serve the skill from the server, so connecting resnyn is enough to install it. The
  MCP Skills extension (SEP-2640, Final; skills/list and skills/get over resources, on
  protocol 2026-07-28) serves Agent Skills as `skill://` resources, and Claude Code 2.1.332
  lists skills from MCP servers (beta) as `server:skill`. The guides moved into the package
  (`src/resnyn/skills/`, shipped as package data) and the server registers the skill at
  start-up: on fastmcp 4.2 and later through fastmcp's SEP-2640 provider, on fastmcp 3 to
  4.1 as a plain `skill://resnyn-research/SKILL.md` resource, on older fastmcp not at all.
  A test reads the served file back and compares it with the one on disk. `doctor` (tool
  and CLI) has a `skill` line saying which of the three applies, so a user whose host
  lists no resnyn skill can tell whether their fastmcp serves it at all; serving none
  only skips, it does not make the server not ready.
- [x] The `doctor` tool checks the run directory, cache, optional keys and extras, with
  no model checks because there are no models. The `resnyn doctor` command is the
  phase 4 CLI item.

### Phase 4: Reports and CLI
- [x] CLI, first slice: `resnyn inspect` (list runs; one run's sources, outline
  readiness, claims by verdict, open questions and tool-call trace summary), `resnyn
  render` (rebuild a finished run's report as Markdown or JSON, to stdout or a file
  outside the run) and `resnyn doctor`. All three are read-only and print third-party
  text with control characters removed. Motivation: a reviewer has to be able to check
  a run without an MCP client; a survey of research agents (arXiv 2608.05179) found
  only 38% release execution traces and names reviewer verification as the bottleneck.
- [x] `resnyn replay <run>`: re-drive a run's trace against the fetch cache offline and
  report where the rebuilt ledger differs (document hashes, passage offsets, claims,
  verdicts). It never touches the network or the run: fetched pages are re-extracted
  from the cached bodies, and exit status 1 means the ledger did not come out the same,
  so it works as a regression check on the extractor, splitter and quote matcher (the
  recorded-trace smoke set of phase 5). The trace now keeps tool arguments in full;
  only results are shortened. Text the host supplied (`add_source`, `add_files`) is not
  duplicated into the trace: replay reads it from the run's `documents/`, so those
  sources are checked for consistency, not re-derived. Replay stops at the first call
  it cannot repeat, because later document and claim ids depend on it; runs traced
  before this change stop where an argument was shortened.
- [x] Report schema built around claims and passages; Markdown and JSON in core, DOCX as
  an extra. `report.json` (schema version 2, `results.Report`) links the prose down to
  the evidence: each statement sentence lists the claims it cites, each cited claim
  carries its footnote number and verified quotes with passage ids and offsets, and each
  cited source lists the claims resting on it and its `origin`. The report gains a
  Sources section that says which URLs resnyn fetched itself and which text the host
  supplied (arXiv 2604.03173: 3-13% of URLs cited by deep research agents are
  hallucinated; only a fetched URL was resolved by resnyn). Renderers read the report
  and never the run, so `report.json` alone is enough to re-render: Markdown in core,
  and `resnyn render --format docx` with the `docx` extra (inline Markdown stays literal
  in the Word file).
- [x] HTML and PDF renderers over the same report structure. `resnyn render --format
  html` writes one self-contained page from `report.json` alone, in core: citations link
  to their footnotes, pipe tables and code blocks are kept, every piece of text is
  escaped, only http(s) URLs become links, and a content-security policy stops the page
  loading anything, because source titles, URLs and quotes are third-party text.
  `--format pdf` prints that page with a headless Chromium-family browser (Chrome,
  Chromium, Edge or Brave) under a throwaway profile, so PDF output needs no Python
  package and no LibreOffice; without such a browser the error points to the HTML output,
  which any browser can print. The converter walks the Markdown line by line, so nested
  lists and block quotes come out as plain paragraphs.
- [x] Notion renderer over the same report structure, as the `notion` extra. `resnyn
  render --format notion` creates one page from `report.json` alone and prints its URL:
  headings, paragraphs, lists, pipe tables and code blocks become Notion blocks, bold,
  emphasis, code spans and http(s) links become rich-text annotations, and each footnote
  keeps its verdict, quotes and source links. It writes to a workspace, so nothing happens
  without both a token (`NOTION_API_KEY`, the user's own integration) and a parent page
  (`--notion-parent` or `NOTION_PARENT_ID`, an id or a page URL) shared with that
  integration; it is the only output that leaves the machine, and it is a CLI command,
  not an MCP tool, so a host agent cannot trigger it through resnyn. Text is split to fit
  Notion's limits (2,000 characters per text object, 100 blocks per request, 100 rows per
  table) and never cut. Notion blocks cannot be linked to before they exist, so a citation
  is the footnote's number in brackets, not a link. If a later batch fails, the error
  names the half-written page; nothing retries, and rendering twice makes two pages. The
  request shapes were checked against a stand-in client, not the live API. The v0.1 writer
  in `tools/write_document.py` takes plain sections and stays unwired.
- [x] `finish_run` warnings per sentence, not per paragraph: uncited sentences and
  sections resting on one source (the two error types in arXiv 2608.24306 that can be
  detected without a model). Each section, and the summary, is split into sentences;
  those of eight words or more with no `[cN]` marker are counted and the first is quoted
  in the warning. A section whose cited claims all trace to one independent document
  (near-duplicates collapsed) is flagged. `report.json` stores the uncited sentences and
  source ids per section. These stay warnings: the run is already closed when they
  appear, so a pre-flight check before `finish_run` is the natural follow-up.
- [x] Pre-flight check: `finish_run(..., dry_run=true)` builds the report from the draft
  and returns the same stats and warnings without writing `report.md` / `report.json` or
  closing the run, so the host can cite, rewrite or research a thin section while that is
  still possible. Results gain `finished`. The playbooks, the Claude Code skill and the
  Codex snippet tell the host to dry-run first. The trace records `dry_run`; replay skips
  `finish_run` either way. This answers the open question on enforcement for now: warn,
  but before the run closes, rather than reject.
- [x] Report profiles for research outputs; the old product templates (PRD, architecture,
  security, frontend spec, feature ticket) move to an optional `legacy` profile set.
  A profile (`runs/profiles.py`) is a short list of section headings with one line on what
  each holds: `brief`, `literature_review`, `comparison`, `fact_check` and `survey`.
  `start_run(profile=...)` stores the name in the manifest and returns the section list,
  both as data and appended to the playbook text (`get_playbook(name, profile)` returns
  the same text after context compaction). `finish_run` warns about each expected heading
  no section carries and `report.json` lists them under `profile`; headings are compared
  whole-word with case and punctuation folded, so "Recommendation: pgvector" counts.
  Motivation: FINDER (arXiv 2512.01948) scores deep research reports against checklists
  that standardise report structure, and structure is the one checklist dimension that
  can be checked without a model. The five v0.1 templates survive as legacy profiles with
  their headings only; `src/resnyn/templates/`, whose per-section prompts fed the deleted
  server-side writer and which nothing imported, is removed. A profile is opt-in and only
  warns: extra sections are allowed and nothing is rejected. `resnyn eval` counts the
  expected headings a run's report lacks (`checked.missing_profile_sections`, null when
  the run asked for no profile), so structure conformance sits beside the other
  deterministic metrics. Each playbook now carries a default profile (`iterative`:
  `brief`, `compare`: `comparison`, the others their namesake), applied when the host
  names none, so structure is checked on every run rather than only on runs whose host
  remembered to ask; `profile="none"` opts out. The trace keeps the argument as given
  and the manifest the profile applied.

### Phase 5: Evaluation
- [x] Task-set format (JSONL, one task per line: `question`, optional `id`,
  `reference_answer` and `gold_sources`). `resnyn eval --tasks FILE` matches runs to
  tasks by question (case and whitespace folded) and lists tasks no run answered.
- [x] Runner that drives the host agent headless (`claude -p`, `codex exec`) through
  resnyn, so evaluation uses your existing agent plan, not separate API keys. `resnyn
  bench --tasks FILE [--host claude|codex] [--playbook P] [--model M]` starts the agent
  once per task in an empty directory, with this interpreter's resnyn as its only MCP
  server (same runs and cache directories), sends the prompt on stdin, and afterwards
  finds the run by its question and prints the `resnyn eval` tables. Only the question
  reaches the agent, so a task's reference answer and gold sources cannot leak into the
  run. Claude Code gets the resnyn tools, WebSearch and WebFetch and no others
  (`--strict-mcp-config`, `--allowedTools`); Codex runs under `--sandbox read-only`. A
  task that times out or ends without `finish_run` is reported and its open run is still
  scored; exit status 1 says so. `start_run` now stores the MCP client's announced name
  and version in the manifest (`host`), for every run, headless or not. Tasks run one
  after another; nothing retries a failed task or skips tasks that already have a run.
- [x] Metrics from ledgers (`runs/metrics.py`, `resnyn eval`): quote validity, verdict-supported rate, unsupported-claim rate,
  gold-source recall, source diversity, tool calls, wall-clock. Answer accuracy where a
  reference answer exists. Also: the `partial` rate on its own (DeepWeb-Bench, arXiv
  2605.21482: over 70% of frontier-model errors are derivation and calibration, not
  retrieval), and cited sources split by `origin`, since only `fetch`ed URLs were
  resolved by resnyn itself (arXiv 2604.03173: 3-13% of URLs cited by deep research
  agents are hallucinated). Report the deterministic metrics (quote validity, uncited
  sentences, single-source sections, source counts) apart from those that rest on the
  host's own verdicts: REFLECT (arXiv 2605.19196) finds the best LLM judges under 55%
  accurate at spotting injected failures in research-agent traces, worst on evidence
  verification, and arXiv 2607.08700 finds judges with equal F1 differ widely in
  false-positive rate, so a verdict-based support rate is a self-report, not a score.
  Shipped as two groups. `checked` is re-derived from the run directory with no model:
  each stored quote is compared again with the document text at its recorded offsets,
  the report is rebuilt to count uncited sentences and single-source sections, cited
  sources are split by `origin`, and gold-source recall (stored and cited) and a folded
  containment check for short reference answers are added when a task supplies them.
  `self_reported` is the full verdict distribution as shares of all claims. ResearchQA
  (arXiv 2607.11074) supports leading with the first group: its deterministic citation
  matcher separated eight models more clearly than LLM rubric scores, which stayed
  tightly compressed. Gold sources match by identifier where there is one: an arXiv
  paper counts whichever page the host read (abs, pdf, html, any version, or arXiv's own
  DOI), and a DOI counts however it is written (doi.org link, `doi:` or bare); a task may
  list either in place of a URL. Other URLs still match after dropping scheme, `www`,
  fragment and trailing slash. Without this an agent that read the PDF of a gold paper
  scored zero recall for it, so recall measured link spelling (CiteCheck, arXiv
  2605.27700, treats a reference whose metadata drifted as a different case from a
  fabricated one for the same reason: the work is the unit, not the string). A gold DOI
  also matches the publisher's landing page: `fetch` stores the DOI an HTML page declares
  in its citation metadata (`citation_doi`, `dc.identifier`, `prism.doi`,
  `bepress_citation_doi`, the tags Google Scholar indexing asks publishers for) on the
  document, and eval matches it alongside the URL. This also separates articles whose
  landing URL is the same once resnyn drops the query string (PLOS serves every article
  at `/article?id=<doi>`). Text the host stores with `add_source` carries no DOI. A gold
  source may also be a list of alternative addresses of one work (a preprint and its
  published version, whose DOIs differ and which no identifier ties together), any of
  which counts once: CiteCheck's unit is the work, and without alternatives an agent
  that read the journal version of an arXiv gold paper scored zero recall for it. Not
  done: alternative gold passages within a source.
  `self_reported` also carries `any_unsupported` per run, so its mean is the share of
  reports with at least one claim the host judged unsupported: arXiv 2611.04375 finds
  1-2% of claims refuted but 37-41% of LLM-written memos holding at least one, a gap a
  claim-level rate hides.
  Beside `answer_found` (the reference answer appears in the report's prose), `checked`
  carries `answer_quoted`: the answer appears, after the same folding, in a verified quote
  of a claim the report cites. A run whose answer is right but quoted nowhere got it from
  the host's prior or from text it never stored, and an answer-accuracy column alone
  cannot tell the two apart. AcquaBench (arXiv 2607.24054) finds that a correct answer
  "can conceal why an agent succeeded" and asks benchmarks to report whether the
  information state supported it; for a harness that stores every quote, that check needs
  no model.
  `checked` also carries `longest_stall`, the most consecutive traced calls that added no
  claim and no verdict. PoS (arXiv 2610.01415) names an agent that keeps acting without
  progress "belief trapping"; resnyn cannot see the host's beliefs, but the stretch shows
  in the trace. Gathering sources counts towards it too, so it is read as a comparison
  between runs of one question, not as a threshold.
  `checked` also carries `answer_queried_first`: a traced query (`find_passages`,
  `search_past_runs`, `search_past_sources`) contained the reference answer before any
  stored document did. LiveBrowseComp (arXiv 2605.28721) finds search agents answer up to
  44.5% of BrowseComp without tools and draw over half their queries from hypotheses they
  already hold, so they verify a guess rather than find the answer; a query naming the
  answer ahead of every source that holds it is that guess, read from the trace. It is
  None when the question itself names the answer, and blind to the host's own web
  searches, which never reach resnyn: a False says no such query was seen, not that none
  was made.
  `checked` also carries `contradictions_both_cited`: of the `contradicts` links the host
  recorded, among those the report cites at least one side of, the share it cites both
  sides of. A report that cites one side of a conflict its own ledger holds hides that
  conflict; contradiction transparency is one of the four measures of the Auditable
  Autonomous Research standard (arXiv 2602.13855). None for an unfinished run or when the
  report cites neither side of any link.
- [x] Compare playbooks side by side; a Markdown summary for PRs. `resnyn eval` prints
  Markdown tables of per-playbook means and a per-run table; `--json` for the data.
- [x] Compare hosts side by side. `resnyn eval --by host` prints one column of means per
  host in place of one per playbook; `--json` carries both groupings (`by_playbook`,
  `by_host`), and the per-run table names each run's host. A host is the MCP client name
  from the manifest, with the model in brackets when one is known. MCP clients do not
  announce their model, so `resnyn bench --model M` hands it to the server it starts as
  `RESNYN_HOST_MODEL` and `start_run` stores it in the manifest: a label saying what the
  agent was asked to use, which resnyn neither calls nor verifies. Client versions are
  kept in the manifest but do not split the columns. Whenever there are two or more
  columns, the output says how many questions have a run in every one, because a mean
  over different questions compares the questions, not the hosts. Runs from before the
  manifest kept the client fall under `-`. When only some questions are shared, a second
  pair of tables repeats the means over those questions alone (for playbook columns
  too), and a question one column ran several times counts once: its runs are averaged
  first. `--json` carries this as `paired_by_host` / `paired_by_playbook`, with the run
  ids each column has for every shared question. ResearchQA (arXiv 2607.11074) ranks its
  eight systems on one fixed question set; the paired tables give that comparison when
  two bench passes did not complete the same tasks. No significance test: with a handful of questions it
  would claim more than the data holds. Not done: recording the model of a run that
  `bench` did not start or started without `--model`.
- [x] Repeated runs of a question. `resnyn bench --repeat N` runs the task set N times,
  and `resnyn eval` gives, per playbook or host, the questions with a reference answer
  that column ran more than once: the share some run answered (`answer_found_any_run`,
  pass@k style), the share every run answered (`answer_found_every_run`, pass^k with k the
  runs made) and the share where every run's answer sat in a cited quote
  (`answer_quoted_every_run`). `--json` carries it as `repeated_by_playbook` /
  `repeated_by_host`. Thinkingbox (arXiv 2608.19741) sees the strongest model fall from
  66.5% pass@1 to 47.5% pass^20, and PhysClosureBench (arXiv 2610.21767) finds every model
  closes far fewer tasks in all three runs than in one, so a mean over single runs
  overstates reliability. Runs per question differ, so "every run" means pass^3 for one
  question and pass^5 for the next; each column therefore also carries `k`, the fewest runs
  any repeated question has across all columns, and the unbiased estimators at that k
  (arXiv 2611.19614): `answer_pass_at_k` = mean of 1 - C(n-c, k)/C(n, k) and
  `answer_pass_hat_k` = mean of C(c, k)/C(n, k) for c of n runs answered, so hosts are
  compared at the same k. Each estimate also carries its standard error over questions
  (`answer_pass_at_k_se`, `answer_pass_hat_k_se`; none below two questions), the
  scenario-level spread of the same paper's hierarchy: with a handful of questions the
  error is often wider than the gap between hosts, and the table now says so instead of
  leaving the gap to look decisive. Not done: the paper's exact finite-sample variance
  of each per-question estimator.
  Each column also carries `cited_source_overlap`: per question, the mean pairwise
  Jaccard of the runs' cited sources (matched by the same keys as gold sources), averaged
  over questions. One deep research system prompted ten times with the same question
  shares under 2% of its citations between runs (arXiv 2610.26421), so the same answer can
  rest on different evidence each time, which answer agreement alone hides. Pairs where
  neither run cites anything are left out. Each run's score lists its `cited_sources`.
- [x] A small offline smoke set in CI using recorded traces (no network, no agent).
  `tests/smoke/` holds one finished run exactly as the MCP tools wrote it (an HTML page, a
  syndicated near-duplicate, host-supplied text, a typography-folded quote, a
  contradiction, an unjudged claim), the cached response bodies it fetched, a task set and
  the scores `resnyn eval` gave it. `tests/test_smoke.py` replays the trace, rebuilds the
  report and re-scores the run, and fails if the ledger, `report.md`, `report.json` or
  any metric comes out different; the core-only CI job also runs `resnyn replay` on it.
  `python3 -m tests.smoke.record` re-records it when a change is intended. To make the
  recording hold on every install, replay now re-extracts each fetched page with the
  extractor the run recorded: a page first read by the stdlib extractor no longer looks
  changed once the `extract` extra is installed, and a run recorded with trafilatura
  stops with a message naming the extra when it is missing. One recorded run is a
  regression check on resnyn's own code, not a benchmark: it says nothing about how well
  a host researches.

### Phase 6: Memory, done properly *(optional)*
- [x] Past ledgers become a searchable local corpus, so a new run can reuse sources and
  verified claims instead of an old summary. First slice: `search_past_runs(query,
  run_id?)` ranks the supported and partial claims of finished runs with the same BM25
  as `find_passages` and returns each with its quotes and source URLs. Nothing is copied
  between runs: the host fetches the URL into its own run (a fetch-cache hit when fresh)
  and re-adds the claim, so the quote is checked again against that run's text. Hits
  whose sources the current run already stores are marked `in_run`: MemUse (arXiv
  2611.01718) found most memory delivered to agents restated what they could still see
  or went unused, so resnyn says which hits add nothing new rather than hiding them.
  Second slice: `search_past_sources(query, run_id?)` ranks the passages of every
  document a finished run stored, cited or not, and returns the best passage per URL
  (marked `in_run` the same way). An earlier run often reads more than it cites; that
  reading was lost to later runs until now. Not done: a persisted index (each call
  rescans finished runs and their document text).
- [x] Pluggable vector store; ChromaDB becomes an extra. Decided against the vector
  store, kept the extra. Embedding past ledgers needs an embedding model, and resnyn
  never runs or calls a model (a local ONNX encoder such as ChromaDB's default is still
  one, and it downloads weights on first use). The keyless corpus is the BM25 search
  over finished runs above, which returns checkable quotes, not neighbours by vector
  similarity. ChromaDB already lives in the `memory` extra and is imported only by
  `doctor` and `get_research_history`, which read the v0.1 store; nothing writes to it
  since the v0.1 executor was removed.

## 6. What stays the same

- Local-first: runs, caches and memory live on your machine.
- Untrusted-content handling for anything returned to the host agent.
- Evidence-first: gaps are recorded as open questions, not filled with guesses.
- The test suite is ported, not thrown away.

## 7. Open questions

- How much structure to enforce on the host: should `finish_run` reject sections that
  contain uncited factual sentences, or only warn? For now it warns, and `dry_run` lets
  the host see the warnings before the run closes.
- Which public benchmarks to adapt first, given licensing and run time. Candidate added
  2026-11-24: MisciteBench (BibAgent, arXiv 2601.16993), licence unchecked.
- Whether to keep the YouTube transcript source at all once vision annotation is gone.
- Whether Notion export stays in-tree or moves to a separate plugin package.
- When to move to MCP 2026-07-28. FastMCP 4 (with `mcp` SDK 2) serves it and falls back
  per connection; resnyn passes its suite on fastmcp 4.2.5 and 3.4.2 and negotiates
  2026-07-28 over stdio (see `guides/RESEARCH_LOG.md`, 2026-11-23 second pass). Left:
  confirm Claude Code against a fastmcp 4 resnyn, then raise the floor to `fastmcp>=4`.
  Found 2026-11-30: a fresh install against fastmcp 4.2.6 fails to import
  (`No module named 'httpx'`), because fastmcp 4 (`fastmcp-slim[client,server]`) no
  longer pulls in httpx, which `sources/fetch.py` imports at module level. Either declare
  `httpx` as a core dependency (a third one) or pin `fastmcp<4` until the move.
  A third option (FastMCP's 3-to-4 upgrade guide, read 2026-11-30): FastMCP 4 moved to
  httpx2, a drop-in fork with the same API, so the two source modules could import httpx
  and fall back to httpx2, keeping two core dependencies on both FastMCP majors.
  Done 2026-11-30 with that third option: `sources/fetch.py` imports httpx and falls back
  to httpx2 (installed by `mcp` SDK 2); `scholarly.py` and the tests take it from there.
  On fastmcp 4.2.6 without httpx the suite passes apart from tests of uninstalled extras,
  and a live `fetch` and Crossref `search_papers` succeed through httpx2. Still left:
  confirm Claude Code against a fastmcp 4 resnyn, then raise the floor.

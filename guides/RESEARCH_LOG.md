# Research log

Findings from the scheduled research passes that steer resnyn's roadmap. Newest first.

## 2026-11-20

Verified means the abstract or official page was read; anything taken from a search
snippet only is marked unverified.

### Cited but Not Verified: Parsing and Evaluating Source Attribution in LLM Deep Research Agents
<https://arxiv.org/abs/2605.06635> (May 2026, verified from abstract)

- Finding: an AST parser pulls inline citations out of Markdown reports and scores each
  on Link Works, Relevant Content and Fact Check. Across 14 models link validity stays
  above 94% and relevance above 80%, but factual accuracy is only 39-77%, and Fact Check
  accuracy falls about 42% as tool calls grow from 2 to 150.
- Implication: a live link and an on-topic page say little about support. resnyn's
  quote check already covers "the source contains this text"; the eval metrics should
  report quote validity and host-verdict support separately, and track both against the
  run's tool-call count from `trace.jsonl`.
- Roadmap: no new item; sharpens the phase 5 metric list (support rate vs. tool calls).

### Who is the Agent to Blame? Localizing Faithfulness and Citation Mistakes in Agentic Deep Research
<https://arxiv.org/abs/2608.24306> (Aug 2026, EMNLP 2026, verified from abstract)

- Finding: checking each agent invocation against its own inputs localises errors; in
  one system 84.7% of final-report errors start at the orchestrator, mostly citation
  mistakes. Taxonomy: hallucination, uncited input reliance, uncited output,
  insufficient citations.
- Implication: the writing step is where citations break. `finish_run` can detect two
  of the four types deterministically: report sentences with no `[cN]` marker (uncited
  output) and claims supported by a single source (insufficient citations).
- Roadmap: supports the open question in section 7 (warn on uncited sentences in
  `finish_run`); worth a phase 4 item.

### DeepFact: Co-Evolving Benchmarks and Agents for Deep Research Factuality
<https://arxiv.org/abs/2603.05912> (Mar 2026, verified from abstract)

- Finding: static expert labels are brittle (unassisted PhD experts reach 60.8% on a
  hidden gold set); an audit-then-score process with revisable, evidence-backed labels
  raises that to 90.9% after four rounds.
- Implication: verdicts should be revisable with a history, not overwritten. Today
  `record_verdict` replaces the previous verdict and note.
- Roadmap: candidate small item (verdict history in the ledger). Unverified: the
  search snippet's claim that the paper argues citation checking misses uncited claims;
  the abstract does not say this.

### ACM: Agentic Context Management for Long Horizon Tasks
<https://arxiv.org/abs/2607.23809> (Jul 2026, verified from abstract)

- Finding: agents get context-editing tools, decide when to compress, offload discarded
  content to external memory and query it on demand.
- Implication: matches resnyn's handle-based design (ids and short previews in context,
  full text in the run directory, `get_run` to resume). No change needed; keep tool
  results small.
- Roadmap: none.

### MCP specification 2026-07-28
<https://modelcontextprotocol.io/specification/2026-07-28/changelog> (verified)

- Finding: the core becomes stateless (no initialize handshake or protocol sessions),
  every result carries a required `resultType`, Tasks move to an extension, Sampling,
  Roots and Logging are deprecated, `tools/list` should be in deterministic order, and
  `outputSchema` accepts any JSON Schema 2020-12 with `structuredContent` any JSON value.
- Implication: resnyn already keeps all state in run directories keyed by an explicit
  `run_id` and never uses sampling, so it fits the stateless model. The protocol work is
  fastmcp's; the `outputSchema` roadmap item should be done against a fastmcp release
  that speaks 2026-07-28.
- Roadmap: no reorder; note added to the `outputSchema` item's context here.

### Scholarly API limits (for the Crossref / Semantic Scholar sources)
<https://www.crossref.org/blog/announcing-changes-to-rest-api-rate-limits/> and
<https://www.semanticscholar.org/product/api> (both verified)

- Finding: Crossref list queries are limited to 1 request/s with concurrency 1 on the
  public pool (3/s with a `mailto`), in force since 1 December 2025. Semantic Scholar's
  keyless tier shares one pool among all unauthenticated users and is throttled further
  under load.
- Implication: both need retry with backoff on 429 and 5xx, and Semantic Scholar should
  never be the default source. resnyn sends no contact address, so it stays on
  Crossref's public pool.
- Roadmap: implemented in this run.

### Not opened (unverified, from search snippets only)

- DEER (<https://arxiv.org/abs/2512.17776>), DREAM (<https://arxiv.org/abs/2602.18940>),
  MR DRE (<https://arxiv.org/abs/2601.13217>): deep-research report benchmarks that
  check claims against cited pages.
- Structured context eviction (<https://arxiv.org/abs/2606.11213>) and source-judged
  compaction (<https://arxiv.org/abs/2610.20927>): context management for long runs.

# Research log

Findings from the scheduled research passes that steer resnyn's roadmap. Newest first.

## 2026-12-03 (second pass)

Two searches (citation verification in deep research, context management for long-horizon
agents). Four abstracts were new; full texts were not read.

### Self-Consistency of Entity Sets and Citations in a Deep Research System under Repeated Prompting
<https://arxiv.org/abs/2610.26421> (2026-10-19; abstract read)

- Finding: ten runs of one open-ended prompt through a commercial deep research system give
  a median pairwise entity Jaccard of 0.12 and a citation Jaccard below 0.02; discovery
  curves do not saturate.
- Implication: repeated runs of a question can agree on the answer while citing disjoint
  evidence; the cited-source sets in the ledgers show this with set arithmetic alone.
- Roadmap: Phase 5 gains `cited_source_overlap` in `resnyn eval`'s repeated-question table
  (added the same day). Unverified: one system, one prompt; the paper's entity schema is
  not reproduced.

### Quantifying Claim Smoothing by LLM Research Agents
<https://arxiv.org/abs/2610.35793> (2026-10-26; abstract read)

- Finding: reports collapse diverse or conflicting sources into one narrative and state
  conclusions more decisively than their citations support; SmoothScore clusters retrieved
  evidence by aspect and scores each conclusive claim against it, across 7 systems and 4
  datasets. The abstract gives no numbers.
- Implication: a ledger could flag a claim whose every supporting quote hedges ("may",
  "suggests") while the claim does not, but that is a lexical proxy for a judgement;
  `contradictions_both_cited` already covers the conflicting-sources half.
- Roadmap: no change. Unverified: whether the paper measures hedge loss at all.

### DRBench Pro: A Knowledge-Centric Benchmark for Professional Deep Research Agents
<https://arxiv.org/abs/2611.34852> (2026-11-25; abstract read)

- Finding: 144 cases across 24 domains with 44,102 rubrics built from Wikipedia knowledge
  trees; coverage is breadth across directions and depth along knowledge chains, combined
  by geometric mean. The best of 16 agents reaches 57.04%.
- Implication: rubric grading needs a judge, so it stays with the host; resnyn's task set
  could carry rubric items the way it carries gold sources if a licence allows reuse.
- Roadmap: no change. Licence and data release not checked.

### Semantic Context Handoff with On-Demand Evidence for Long-Horizon Agents
<https://arxiv.org/abs/2611.24357> (2026-11-18; abstract read)

- Finding: keeping a compact semantic state apart from addressable action-observation
  evidence that can re-enter context lifts SWE-bench Pass@1 from 80.0% to 86.9% with 43%
  fewer tokens than the strongest baseline.
- Implication: this is resnyn's handle design (ids and previews in results, full text on
  request through `get_section_evidence` and `find_passages`); it supports keeping tool
  results small rather than adding anything.
- Roadmap: no change.

## 2026-12-03

Five searches (deep-research citation verification, MCP specification releases, long-form
factuality, evidence ledgers and provenance in deep research, BrowseComp-Plus successors).
The citation and factuality hits (2605.06635, 2603.05912, 2512.17776, 2508.15804) were
already logged; 2026-07-28 is still the latest MCP release (the draft changelog now marks
the `includeContext` values deprecated, which resnyn does not use, since it never samples).
Three abstracts were new.

### LiveBrowseComp: Are Search Agents Searching, or Just Verifying What They Already Know?
<https://arxiv.org/abs/2605.28721> (2026-05-27; abstract read)

- Finding: agents answer up to 44.5% of BrowseComp with no tools, generate over half their
  queries from internal hypotheses, and do worse than closed-book when supporting evidence
  is removed; a 335-question set on facts from the prior 90 days drops scores 25-40 points.
- Implication: a query that names the answer before any stored source holds it is a guess
  being verified, visible in the trace without a model.
- Roadmap: Phase 5 gains `answer_queried_first` in `resnyn eval`'s `checked` group (added
  the same day). Only queries resnyn traces count; the host's own web searches are unseen.

### From Fluent to Verifiable: Claim-Level Auditability for Deep Research Agents
<https://arxiv.org/abs/2602.13855> (2026-02-14, older than the six-month window; abstract read)

- Finding: a perspective paper proposing the Auditable Autonomous Research standard with
  four measures (provenance coverage, provenance soundness, contradiction transparency,
  audit effort) and provenance graphs validated during synthesis, not after.
- Implication: resnyn's ledger is such a graph, and `finish_run(dry_run=true)` validates
  during synthesis. Contradiction transparency (does the report cite both sides of a
  recorded `contradicts` link?) could be counted from the ledger.
- Roadmap: Phase 5 gains `contradictions_both_cited` in `resnyn eval`'s `checked` group
  (added later the same day), resnyn's own reading of contradiction transparency.
  Unverified: the abstract does not define the four measures; the body was not read.

### LEDGER: Auditable Agent Memory Under Change
<https://arxiv.org/abs/2611.20927> (2026-11-16; abstract and section III of the HTML read)

- Finding: a memory layer where rules, not the model, decide the current value; each fact
  keeps its source and a validity interval, deletions leave tombstones. On a synthetic
  coding workload it answers 91.1% on held-out seeds against 83.3% for full replay.
- Implication: resnyn's past-run corpus has no notion of a superseded claim; a later run
  contradicting an earlier one is not marked in `search_past_runs` results.
- Roadmap: no change; noted for Phase 6. Unverified: token and forbidden-value figures came
  from a summary of the truncated HTML.

## 2026-12-02 (second pass)

Five searches (deep-research citation benchmarks, BrowseComp-Plus and Mind2Web 2
successors, MCP specification releases, context management for long agent runs,
long-form factuality). The benchmark and factuality hits (2605.06635, 2603.05912,
2512.17776, 2508.15804, 2608.05179, 2605.21482, 2604.03141, 2510.12839) were already
logged. No MCP release after 2026-07-28 was found. Two November papers on context
management were new.

### Forget Freely, Grep Later: Lossless, Index-Free Memory for Long-Horizon LLM Agents
<https://arxiv.org/abs/2611.25123> (2026-11-18; abstract and the first part of the HTML read)

- Finding: GrepMem keeps an append-only plain-text log of the agent's history and a
  case-insensitive regex tool (`grep_history`) for recall, with no embeddings or index;
  95-97% on ContextBench against at most 21% for lossy baselines, and 8.8 points over
  SUPO's summarisation on BCP-Multi.
- Implication: resnyn already stores every source in full; what it lacked was literal
  recall over that text. `find_passages` ranks with BM25 over `[a-z0-9]+` tokens, which
  blurs numbers and word order. An exact-phrase mode gives the host lossless lookup
  of a specific figure or name without a model.
- Roadmap: Phase 2 gains exact-phrase `find_passages` (added the same day). Unverified:
  the tool's output format (context lines, per-line clipping, pagination limits) comes
  from the part of the HTML that was only read in summary.

### CarryOn: Learning What to Keep in Context for Long-Horizon LLM Agents
<https://arxiv.org/abs/2611.17808> (2026-11-13; abstract read)

- Finding: an external context manager keeps compact execution state plus fine-grained,
  source-linked evidence, chosen by a learned selector with no extra LLM calls; 75.7%
  macro task success on AppWorld, OfficeBench and Tau2 Telecom, 6.7 points over the best
  baseline, and the best normalised cost per success.
- Implication: this matches resnyn's split between compact run state (`get_run`) and
  evidence fetched per section by id (`get_section_evidence`). A learned selector is a
  model, so it stays out of resnyn.
- Roadmap: no change.

## 2026-12-02

Five searches (deep-research citation benchmarks, long-form factuality, MCP specification
releases, context management for long agent runs, Codex CLI MCP changes). The citation and
factuality hits (2512.17776, 2605.06635, 2603.05912, 2604.03173, 2604.03141, 2510.12839,
2508.15804) were already logged; VeriFact (2505.09701) predates the six-month window. No
MCP release after 2026-07-28 was found. The arXiv API answered 403; abstracts were read from
the arXiv abstract and HTML pages. Every roadmap item through Phase 6 is ticked.

### CliffCompaction: Cost-Efficient Compaction for Long-Horizon Coding Agents
<https://arxiv.org/abs/2609.26779> (2026-09-22; abstract and section 2 of the HTML read)

- Finding: compaction that only truncates or drops, never rephrases: tool results over 500
  characters are dropped, tool calls kept as signatures (name, path, key arguments) so the
  agent can re-issue them; up to 50% lower cost at equal or better Terminal-Bench scores.
- Implication: a host compacting this way keeps resnyn's short results (ids, previews,
  verdicts) and drops long ones, so every long result must be cheap to re-issue from its
  arguments. It already is: `find_passages`, `get_section_evidence` and `get_run` are
  read-only and rebuild the same answer from the run directory.
- Roadmap: no change. Unverified: the later sections (a microcompaction baseline with
  token thresholds) were read only in summary.

### Beyond Memory: Harnessing Long-Horizon Agents with Explicit Belief States
<https://arxiv.org/abs/2610.01415> (2026-10-01; abstract read)

- Finding: PoS keeps an explicit belief state (world-state estimate plus unresolved
  requirements) and detects "belief trapping", acting without progress, then applies a
  recovery matched to the pattern; best on four benchmarks with three backbones (no
  numbers in the abstract).
- Implication: resnyn's outline, open questions and `check_sufficiency` already form an
  explicit, host-readable record of unresolved requirements; a stalled run shows up as
  trace steps that add no claims or verdicts, countable without a model.
- Roadmap: Phase 5 gains `longest_stall` in `resnyn eval`'s `checked` group (added the
  same day).

### Codex CLI 0.167 to 0.170 (November 2026)
<https://developers.openai.com/codex/changelog> (read through search snippets and
third-party release aggregators only; unverified)

- Finding: 0.169 stops the terminal waiting on MCP servers a shared app server did not
  report; a changelog entry (date not confirmed) removes the deprecated `codex mcp-server`
  entry point.
- Implication: `resnyn bench` starts Codex with `codex exec`, and neither the runner nor
  `skills/codex-AGENTS.md` uses `codex mcp-server`, so nothing breaks.
- Roadmap: no change.

## 2026-12-01 (second pass)

Two searches (deep-research benchmarks, MCP specification releases). Of the benchmark hits
only DRBench was not yet logged; the rest (2510.02190, 2602.11685, 2605.21482, 2601.20975)
were. The MCP roadmap still targets 2027-03-30 for the next specification release, so
2026-07-28 stays the latest. The arXiv API answered 403; the abstract was read from the
arXiv abstract page instead.

### DRBench: A Realistic Benchmark for Enterprise Deep Research
<https://arxiv.org/abs/2510.00172> (2025-09-30, older than the six-month window; abstract read)

- Finding: 100 tasks across 10 enterprise domains whose supporting facts sit partly on the
  public web and partly in a private knowledge base (files, email, chat); agents are scored
  on insight recall, factual accuracy and report structure.
- Implication: a run that mixes `add_files` documents with fetched pages already records
  which claims rest on local sources; an eval split by source kind is a count over the
  ledger, no model.
- Roadmap: no change; noted as a possible task set alongside the benchmark open question.

## 2026-12-01

Three searches (deep-research citation verification, MCP specification releases, pass^k
and repeated-run reliability of agents) and two abstracts read through the arXiv API.
Citation-benchmark hits (2605.06635, 2603.05912, 2512.17776, 2608.05179) were already
logged; 2026-07-28 is still the latest MCP release, and the newer changelog items (SEP-414
trace context in `_meta`, resource-not-found as -32602) need no change in resnyn.

### One Success Isn't Reliability: Thinkingbox
<https://arxiv.org/abs/2608.19741> (2026-08-20, v5 2026-10-31; abstract read)

- Finding: 507 policy-conditioned workflows with MCP-compatible tool sessions; Claude Opus
  5 falls from 66.50% pass@1 to 47.53% pass^20, Kimi-K3 from 57.37% to 17.60%.
- Implication: a mean over single runs overstates how reliably a host answers; with runs
  stored per question, the all-runs-correct share is a count, no model.
- Roadmap: built as `bench --repeat` and the repeated-questions table in `resnyn eval`.

### A Hierarchical Statistical Framework for Evaluating Agent Reliability
<https://arxiv.org/abs/2611.19614> (2026-11-14; abstract read)

- Finding: scenario / instance / sample hierarchy over mean pass rate, pass@k and pass^k,
  with exact finite-sample variances of the unbiased pass@k and pass^k estimators.
- Implication: once bench passes are larger, eval can report pass^k at a fixed k with an
  error bar instead of the plain all-runs share.
- Roadmap: noted as not done under the repeated-runs item.

### On Randomness in Agentic Evals
<https://arxiv.org/abs/2602.07150> (2026-02; search result only, not read, unverified)

- Finding (per the search summary): ten runs of six agent setups on SWE-Bench-Verified
  differ by up to 24.9 points between best and worst case; recommends reporting pass^k.
- Implication: same as above; supports repeating tasks before comparing hosts.
- Roadmap: no further change.

## 2026-11-30 (fourth pass)

Three searches (deep-research citation verification, gold-evidence attribution in agent
evaluation, MCP specification releases) and three abstracts read through the arXiv API.
The citation-benchmark hits (2605.06635, 2512.17776, 2603.05912, 2608.05179, 2607.12257)
were already logged or older than six months. 2026-07-28 is still the latest MCP release.

### Success Is Not Self-Explanatory: Auditing Success Provenance in Agent Evaluation (AcquaBench)
<https://arxiv.org/abs/2607.24054> (2026-07-27; abstract read)

- Finding: swaps the target value in sources for the correct one (GOLD) or a matched wrong
  one (SHAM); GOLD beats SHAM by 19.1-25.9 points, and a 5.0-point model gap shrinks to
  -0.6 once the correct value is available. Correctness alone hides where success came from.
- Implication: an answer-accuracy column should sit beside a check that the answer rests on
  stored evidence. resnyn has every cited quote, so this is a string check, no model.
- Roadmap: built as `checked.answer_quoted` in `resnyn eval` (phase 5 metrics item).

### From Research Goals to Scientific Closure (PhysClosureBench)
<https://arxiv.org/abs/2610.21767> (2026-10-15; abstract read)

- Finding: 50 physics research tasks; the best model reaches full closure (RC4) in 32.7%
  of attempts, 36.2% of attempts scoring 8/10 or more still fall short of it, and every
  model closes far fewer tasks in all three runs than in at least one.
- Implication: one run per question overstates reliability. `resnyn eval` averages
  repeated runs of a question; reporting the share of questions every run got right
  (pass^k style) is a possible follow-up once bench repeats tasks.
- Roadmap: no change yet.

### Auditing Agent Actions through Query-Conditioned Attribution (A^3Bench)
<https://arxiv.org/abs/2609.33676> (2026-09-27; abstract read)

- Finding: 1,396 auditing queries asking which history units an agent action rests on;
  small open-weight proposers using gradient saliency beat a frontier-model baseline on
  source accuracy (64.5% vs 60.4%).
- Implication: needs model internals, so nothing transfers directly; resnyn's trace and
  claim-to-quote links already give deterministic provenance for the report, which is
  the cheaper path when the harness records it at write time.
- Roadmap: no change.

## 2026-11-30 (third pass)

Five searches (deep-research citation benchmarks, MCP specification changes, long-form
factuality, context management for long agent runs, successors to BrowseComp-Plus) and
three abstracts read through the arXiv API. Citation, factuality and benchmark hits were
already logged (2605.06635, 2603.05912, 2512.17776, 2608.05179, 2608.26118) or older than
six months; BrowseComp-Plus still has no successor, and no MCP revision after 2026-07-28
appeared. Three context-management papers are new.

### Not Worth Another Token: Marginal Value Estimation for Efficient Deep Research Agents
<https://arxiv.org/abs/2608.08389> (2026-08-09; abstract read)

- Finding: compares evidence pruning at pre-retrieval, post-retrieval and pre-synthesis
  stages; where pruning happens matters more than the scoring rule, early pruning saves
  most, and lightweight heuristics cut tokens by up to 73% with little quality loss.
- Implication: resnyn already prunes at the latest stage it can without a model
  (`get_section_evidence` returns one section's claims, not the run). The cheaper win is
  earlier: `find_passages` returns ranked passages rather than whole documents, and
  `search_past_sources` marks hits the run already holds (`in_run`). Nothing new to build without a value model.
- Roadmap: no change.

### Self-GC: Self-Governing Context for Long-Horizon LLM Agents
<https://arxiv.org/abs/2607.00692> (2026-07-01; abstract read)

- Finding: treats tool spans and state as indexed objects that a planner folds, masks or
  prunes while the harness keeps recoverable sidecars; 43.95% of prefix tokens pruned
  with 84.85% of continuations unaffected, against 54.55-69.70% for heuristic baselines.
  It notes that summaries "often hide exact evidence, locators" (abstract).
- Implication: supports resnyn's design of returning handles (`d3:p7`, `c12`) and short
  previews, with the full text recoverable on disk: a host can drop a tool result and
  re-read it by id after compaction. `get_run` is that recovery path.
- Roadmap: no change.

### SciLENS: RL-Driven Autonomous Agents for Scientific Localized Evidence Navigation and Synthesis
<https://arxiv.org/abs/2609.03338> (2026-09-03; abstract read; context-pruning numbers
seen only in a search snippet, unverified)

- Finding: a fully local literature-synthesis agent over about 12 million records, with
  rewards for strict evidence grounding; motivated by reproducibility and offline use.
  A search snippet reports that keeping the five latest tool observations beat keeping
  twenty.
- Implication: same reproducibility case as resnyn's fetch cache and `replay`. Keeping
  recent observations short is the host's choice; resnyn's part is that older ones stay
  addressable by id.
- Roadmap: no change.

## 2026-11-30 (second pass)

Five searches (deep-research citation benchmarks, long-form factuality, MCP specification
changes, successors to BrowseComp-Plus / Mind2Web 2 / DeepScholar-Bench, Codex CLI MCP
changes) and one page read (FastMCP's 3-to-4 upgrade guide). Every paper hit was already
logged (2605.06635, 2603.05912, 2512.17776, 2608.05179, 2609.22223) or older than six
months; BrowseComp-Plus now appears in ACL 2026 proceedings with no successor found. No MCP
revision after 2026-07-28. One find bears on resnyn's dependencies.

### FastMCP 4 replaces httpx with httpx2
<https://gofastmcp.com/getting-started/upgrading/from-fastmcp-3.md> (section "FastMCP now
uses httpx2 exclusively", read verbatim)

- Finding: FastMCP 4 uses httpx2, "a drop-in fork with the same public API", across its
  whole HTTP stack, and httpx is no longer a dependency. Exceptions raised inside tools
  from either library are still mapped to `ToolError` during the transition.
- Implication: explains the `No module named 'httpx'` failure logged earlier today.
  A third option beside a new core dependency or a `fastmcp<4` pin: `sources/fetch.py` and
  `sources/scholarly.py` import httpx when present and httpx2 otherwise (their only uses
  are `AsyncClient` and `except httpx.HTTPError`), keeping the core at fastmcp +
  python-dotenv on both majors. Not checked: that httpx2 is installed by `fastmcp-slim`
  (the guide says FastMCP uses it, not which package declares it).
- Roadmap: open question on MCP 2026-07-28 extended with this option; not built, since
  the dependency choice was left to the owner.

### Codex CLI drops `codex mcp-server` (unverified)
<https://developers.openai.com/codex/changelog> (seen only as a search snippet, undated)

- Finding: the deprecated `codex mcp-server` entry point is reported as removed; the
  November releases (0.167-0.170) otherwise show no MCP change in the snippets read.
- Implication: none for resnyn. `resnyn bench` passes its server to `codex exec` through
  `-c mcp_servers.*` overrides, not through `codex mcp-server`.
- Roadmap: no change.

## 2026-11-30

Six searches (deep-research citation benchmarks, long-form factuality, MCP specification,
benchmark successors, Claude Code MCP changes, MCP skills) and two page reads (Claude Code changelog; SEP-2640 and the Skills extension overview). Again no November
2026 arXiv paper on citation verification, long-form factuality or a successor to
BrowseComp-Plus, Mind2Web 2 or DeepScholar-Bench; the search hits were already logged or
older than six months (FaStFact 2510.12839, MAD-Fact 2510.22967, 2512.13059). Two finds
change resnyn, and this pass built the first.

### MCP Skills extension (SEP-2640)
<https://modelcontextprotocol.io/seps/2640-skills-extension>,
<https://modelcontextprotocol.io/extensions/skills/overview> (SEP status Final, created
2026-04-23; read verbatim up to "Directory Listing", the rest of the SEP only as a summary)

- Finding: servers serve Agent Skills as `skill://<path>/SKILL.md` resources and, when
  they declare `io.modelcontextprotocol/skills` under `capabilities.extensions`, MUST
  answer `skills/list` and `skills/get` (frontmatter plus a manifest of sha256 digests and
  sizes). The overview says SDK and host support is still being implemented.
- Implication: resnyn's Claude Code skill no longer has to be copied by hand; the server
  can serve it. fastmcp 4.2.6 implements the extension (`fastmcp.skills.provider`),
  fastmcp 3 has only the resource-only `SkillProvider` (deprecated in 4.2, removed in 4.3).
- Roadmap: new Phase 3 item, shipped this pass. Checked: over stdio on fastmcp 4.2.6,
  `skills/list`, `skills/get` and `resources/read` return the packaged SKILL.md byte for
  byte. Not checked: Claude Code actually listing it.

### Claude Code 2.1.331 and 2.1.332
<https://code.claude.com/docs/en/changelog> (2.1.332, 25 Nov 2026; 2.1.331, 23 Nov)

- Finding: 2.1.332 adds "skills from MCP servers (beta)", shown as `server:skill` in the `/`
  menu; it also fixes task-backed MCP calls with task ids over 128 characters, and both
  releases show more of a long MCP tool description in Code Mode's tool search.
- Implication: the host side of SEP-2640 exists in the agent resnyn targets first. Long
  tool docstrings are less likely to be cut, so the key-fields-in-descriptions rule from
  the outputSchema item still holds and costs less.
- Roadmap: covered by the item above.

### fastmcp 4 no longer installs httpx (found while testing, not from a search)

- Finding: `pip install resnyn fastmcp==4.2.6` imports fail with `No module named
  'httpx'`; fastmcp 4 depends on `fastmcp-slim[client,server]`, which does not bring
  httpx, and `sources/fetch.py` imports it at module level.
- Implication: the "httpx arrives with fastmcp" assumption behind the two-dependency core
  breaks on fastmcp 4. Recorded under the MCP 2026-07-28 open question in ROADMAP.md;
  not fixed here, because the fix (a third core dependency or a `fastmcp<4` pin) is the
  owner's call.
- Roadmap: open question extended.

## 2026-11-29

Five searches (deep-research citation benchmarks, long-form factuality, MCP specification,
context management, benchmark successors) found no November 2026 arXiv paper on these
topics and three June 2026 context-management papers not yet logged; only the abstracts were read. 2026-07-28 is still the latest MCP release (the 2027-03-30 target is
still unconfirmed). No successor to BrowseComp-Plus, Mind2Web 2 or DeepScholar-Bench
surfaced. Every roadmap item is still ticked and none of the finds justifies a new one,
so this pass built nothing.

### LLM Agents Are Latent Context Managers: Eliciting Self-Managed Context via State Proprioception
<https://arxiv.org/abs/2606.30005> (Xu, Li, Zhang, 29 Jun 2026, v5 31 Jul; abstract only)

- Finding: frontier models cannot infer their own context state from the prompt; VISTA, a
  training-free layer of typed addressable blocks, a budget dashboard and full-fidelity
  archives, lifts Gemini-3-Flash from 22.7% to 50.7% on LOCA-Bench and reaches 58.0% on
  BrowseComp-Plus; ablations credit the dashboard beyond the archive.
- Implication: an explicit state summary helps an agent decide what to keep. resnyn's
  `get_run` is already that summary for the evidence (counts in `stats`, documents and
  claims by id), and stored text is the recoverable archive. No code release listed.
- Roadmap: no change.

### Less Context, Better Agents: Efficient Context Engineering for Long-Horizon Tool-Using LLM Agents
<https://arxiv.org/abs/2606.10209> (Lodha, Pahlavikhah Varnosfaderani, Chakraborty et al.,
8 Jun 2026; abstract only)

- Finding: on 50 MCP-driven expense tasks with GPT-5, keeping only the last 5 tool
  call/response pairs beat full history (79.0% vs 71.0% complete, 64% fewer tokens), and
  pruning plus summarisation reached 91.6%.
- Implication: hosts may drop old tool results, so a resnyn result must not be the only
  place a fact lives. It already is not: results carry ids and previews, and the ledger
  holds the rest. One enterprise domain; no data release listed.
- Roadmap: no change.

### SWE-MeM: Learning Adaptive Memory Management for Long-Horizon Coding Agents
<https://arxiv.org/abs/2606.28434> (Gao, Zeng, Yu et al., 26 Jun 2026; abstract only)

- Finding: a memory tool trained with memory-aware GRPO to choose when and what to
  compress reaches 43.4% (4B) and 60.2% (30B) on SWE-Bench Verified; the abstract gives no
  baseline numbers.
- Implication: none for a harness that trains nothing; logged so later passes skip it.
- Roadmap: no change.

## 2026-11-28

Three searches (deep-research citation benchmarks, long-form factuality and attribution,
MCP specification) found three papers from October and November 2026 not yet logged; only the abstracts were read. 2026-07-28 is still the latest MCP release. One
find justified a small eval addition, built this pass.

### LLM-Generated Investment Research Memos Need Validation
<https://arxiv.org/abs/2611.04375> (Gong, Luo, Yu et al., 3 Nov 2026; NeurIPS 2026 TAE
workshop; abstract only)

- Finding: 1,440 memos from four LLM agents, split into 77,272 claims checked against
  filings: only 1.17-1.77% of claims were refuted, yet 36.94-41.11% of memos held at least
  one refuted claim. Errors cluster as time, unit, context and concept mistakes.
- Implication: a claim-level rate understates how often a reader gets a flawed report.
  `resnyn eval` now adds `any_unsupported` per run (self-reported group); its mean is the
  share of runs with at least one claim the host judged unsupported. No data release
  listed.
- Roadmap: extends the Phase 5 metrics item (ticked already); noted there.

### From Twisted Facts to Rogue Agents: Can LLMs Reliably Detect Multi-Dimensional Hallucinations?
<https://arxiv.org/abs/2611.08231> (Qiu, Liu, Zhao et al., 5 Nov 2026; abstract only)

- Finding: HaluCheck, 42k+ bilingual instances covering factual hallucination in text and
  faithfulness hallucination in agent trajectories; fourteen LLMs detect at sample level
  but fail at localisation, correction and agent-trajectory hallucination.
- Implication: one more result that host judgement of its own trace is weak, supporting
  resnyn's split between `checked` and `self_reported` metrics and its exact-quote gate at
  `add_claim`. Not verified: whether the data is released or licensed for reuse.
- Roadmap: no change.

### Do Factuality Methods Make LLMs More Factual? Reproducibility and Fair Comparison
<https://arxiv.org/abs/2610.18415> (Amatya, Setty, Venktesh et al., 13 Oct 2026; abstract
only)

- Finding: independent reproduction of PPO, GRPO, Dr. GRPO, DPO and KTO factuality
  alignment; none reproduced in full and none beat the base model significantly on a
  common benchmark; rewards tended to optimise format and length, and LLM-judge-based
  evaluation proved fragile.
- Implication: metrics that a judge model computes can be gamed by length and format;
  resnyn's deterministic metrics (quote validity, uncited sentences) carry no such reward
  to game. Code release mentioned, URL not on the abstract page.
- Roadmap: no change.

## 2026-11-25 (second pass)

Three searches (deep-research benchmarks and citation verification, long-form report
evaluation, MCP specification) found one paper from the last six months not yet logged; only its abstract was read. No November 2026 arXiv paper on these topics
surfaced, and 2026-07-28 is still the latest MCP release (a 2027-03-30 target appears in a
truncated roadmap image; not verified). ResearchRubrics (2511.07685), ReportBench
(2508.15804) and DeepResearch Bench II (2601.08536) also came up but fall outside the
six-month window. Every roadmap item is still ticked and the find justifies no new one, so
this pass built nothing.

### Benchmarking LLM-as-a-Judge for Long-Form Output Evaluation
<https://arxiv.org/abs/2606.01629> (Chen, Dong, Li et al., 1 Jun 2026, v4 28 Aug; EMNLP 2026
main; abstract only)

- Finding: LongJudgeBench meta-evaluates LLM judges on long-form outputs across scenarios
  and judging protocols and reports a substantial reliability gap: judges are unstable
  across scenarios, and rubrics or references help but are not always enough. The abstract
  gives no numbers; code at github.com/cjj826/LongJudgeBench (not visited).
- Implication: a host's judgement of a whole report is the least reliable signal, so
  resnyn's eval should keep leaning on what it re-derives itself. `resnyn eval` already
  keeps `checked` metrics (quote matches, source recall) apart from `self_reported` host
  verdicts, which is the split this paper argues for. Not verified: whether human scores
  are released.
- Roadmap: no change.

## 2026-11-25

Four searches (deep-research benchmarks and citation verification, benchmark successors,
MCP specification, context management) found two October 2026 context-compaction papers
not yet logged; only the abstracts were read. No November 2026 arXiv paper on
these topics surfaced. BrowseComp-Plus now has an ACL 2026 version (2026.acl-long.1023),
same benchmark as logged before; no Mind2Web 2 or DeepScholar-Bench successor turned up.
2026-07-28 is still the latest MCP release. Every roadmap item is still ticked and neither
find justifies a new one, so this pass built nothing.

### Evaluating Context Compaction on the Questions That Come Later
<https://arxiv.org/abs/2610.27301> (Yao, Zhou, Yang et al., 19 Oct 2026; abstract only)

- Finding: compaction tuned to the current question helps that question (+11.4 points on
  MultiRC at 25% of tokens) but on later questions no question-aware sentence selection
  beats random deletion at the same budget; the method ranking shifts across corpora.
- Implication: evidence an agent drops from its context should stay recoverable outside
  it. resnyn already stores every document in full and serves it again by id through
  `find_passages` and `get_section_evidence`, so a host that compacts loses only its
  working copy, not the evidence. Not verified: whether the recorded trajectories are
  released (the page lists result CSVs only).
- Roadmap: no change.

### Benchmarks Are Surprisingly Compaction-Friendly
<https://arxiv.org/abs/2610.31778> (Salle, Bhatnagar, Bethge et al., 22 Oct 2026, v2 20 Nov;
abstract only)

- Finding: in OpenCode on PaperBench, ProgramBench and PostTrainBench, the compaction
  threshold barely matters for 1M-context models and no strategy beats self-summarisation,
  but summaries silently drop task constraints: about a third of anticheating rules on
  ProgramBench, and working instructions about six times more often than build specs on
  real SWE-chat sessions.
- Implication: constraints that live only in the conversation are what compaction loses.
  resnyn already keeps the user's constraints in the run manifest (`start_run(constraints=)`)
  and returns them in `get_run`, and the playbooks tell the host to call `get_run` when
  resuming, so the constraints survive. Checked in `server.py` this pass.
- Roadmap: no change.

## 2026-11-24 (second pass)

Three searches (deep-research benchmarks and citation verification, long-form factuality,
MCP specification) turned up two long-form factuality papers not yet logged; only the abstracts were read. No November 2026 arXiv paper on these topics surfaced,
and 2026-07-28 is still the latest MCP release (a roadmap image may name 2027-03-30 as
the next target; truncated, not verified). Every roadmap item is still ticked and
neither find justifies a new one, so this pass built nothing.

### EAVer: Long-Form Factuality Verification as an End-to-End Agentic Policy
<https://arxiv.org/abs/2609.22223> (Zheng, Zheng, Chang et al., 2 Sep 2026; abstract only)

- Finding: one trained policy (Qwen3-8B) groups related claims, verifies confident groups
  directly and searches only for the rest, keeping evidence as short memos reused across
  claims. +2.88 Macro-F1 on VeriFastScore, +4.73 on FaStFact-Bench, about 80% fewer
  searches than the most search-efficient baseline.
- Implication: evidence reuse across claims is where verification cost goes; resnyn's
  ledger already lets many claims cite one stored document and `find_passages` searches
  stored text without a new fetch, so the eval's tool-call count is the right place to
  see the saving. Not verified: whether training trajectories are released.
- Roadmap: no change.

### Beyond Precision: Importance-Aware Recall for Factuality Evaluation in Long-Form LLM Generation
<https://arxiv.org/abs/2604.03141> (Jafari, Allan, Iyyer, 3 Apr 2026; abstract only)

- Finding: factuality scores check only precision; the paper adds recall against
  reference facts weighted by relevance and salience. Models score far better on
  precision than recall, and cover important facts better than the full relevant set.
  The abstract gives no numbers and names no released dataset.
- Implication: resnyn's eval measures gold-source recall but not fact recall. Deciding
  whether a claim covers a reference fact is a judgement, so a keyless harness could at
  most store weighted `gold_facts` in the task set and leave matching to the host or a
  human grader. Not verified: the weighting scheme.
- Roadmap: no change (worth revisiting if a task set with weighted reference facts
  appears).

## 2026-11-24

Three searches (deep-research benchmarks, citation verification, MCP specification)
found two papers not yet logged; only the abstracts were read. No
deep-research benchmark newer than those already logged turned up, and the MCP blog still
lists 2026-07-28 as the latest release (the draft changelog was logged on 2026-11-23).
Every roadmap item through phase 6 was already ticked and neither find justifies a new
one, so this pass built nothing.

### Auditing AI peer reviewers: a benchmark on real scientific papers (Skepthical)
<https://arxiv.org/abs/2611.17052> (Zubeldia, Bolliet, Villaescusa-Navarro et al.,
12 Nov 2026, NeurIPS 2026; abstract only)

- Finding: 357 injected errors (general, maths, numerics, citations) across 30 arXiv
  preprints and 12 reviewers. Skepthical checks citation-backed claims by retrieving the
  cited paper; it led clearly on astrophysics but tied the best plain LLM on ML papers,
  which the authors put down to models already knowing the ML literature.
- Implication: retrieval-enforced citation checking (what `add_claim` enforces) pays off
  most where the host's prior knowledge is thin, so resnyn's eval task sets should include
  out-of-distribution fields, not only ML questions. Not verified: per-type detection rates.
- Roadmap: no change (a note for task-set curation, not a feature).

### BibAgent: An Agentic Framework for Traceable Miscitation Detection in Scientific Literature
<https://arxiv.org/abs/2601.16993> (Li, Lin, Xing et al., Jan 2026; abstract only)

- Finding: verifies citations by retrieving the cited text; for paywalled references it
  infers validity from how later papers cite the same work ("Evidence Committee").
  Releases MisciteBench (6,350 miscitations, 254 fields) and a 5-category miscitation
  taxonomy; the abstract gives no numbers.
- Implication: resnyn cannot quote a paywalled source, and inferring support from other
  papers' citations is judgement that belongs to the host. MisciteBench could become an
  eval task set if its licence allows. Not verified: the taxonomy's categories, licence.
- Roadmap: no change; named as a candidate in ROADMAP.md's benchmark open question.

## 2026-11-23 (third pass)

Three searches (deep-research benchmarks, citation verification with memory reuse, MCP
specification changes) found two papers not yet logged; only the abstracts were read. No MCP revision after 2026-07-28 was found. Every roadmap item through
phase 5 was already ticked, so this pass built the first slice of phase 6 (memory).

### Delivered, Not Used: Evaluating Agent Memory at Its Point of Use
<https://arxiv.org/abs/2611.01718> (Xu, Li, Xu, 1 Nov 2026; abstract only)

- Finding: MemUse scores each memory delivery against what the agent could already see
  and follows it through later actions. On 8,000 SWE-bench Verified episodes, three
  memory systems stayed within 0.4 points of a no-memory baseline; most deliveries were
  irrelevant, most relevant ones went unused, and in two systems most restated content
  still in view.
- Implication: a harness that hands past findings to a host should say which ones the
  host already holds, and hand back checkable evidence (quote + URL) rather than a summary.
  Built as `search_past_runs`, which marks hits whose sources the current run stores as
  `in_run`. Not verified: what the full paper recommends as a remedy.
- Roadmap: phase 6 first bullet built and ticked.

### On-Device Deep Research at 4B: Exposure Bounds Faithfulness, Retrieval Bounds Coverage
<https://arxiv.org/abs/2607.12257> (Chaganti, 14 Jul 2026; abstract only)

- Finding: with one 4B generator, raising per-source text shown from 400 to 1,500
  characters lifted cited-claim faithfulness from 0.45 to 0.58, while coverage of the
  right sources stayed near 0.22 whatever the exposure; retrieval recall is the other lever.
- Implication: supports resnyn's choice to return whole passages from `find_passages`
  (not snippets) and to keep previews short only where nothing is cited from them. A
  future check: warn when a claim's quotes come from a document the host only saw as a
  preview. No roadmap change.

### Not opened (from search snippets only)

- ADORE (<https://arxiv.org/abs/2601.18267>, Jan 2026): report generation constrained to
  a claim-evidence memory bank. Close to resnyn's ledger; older than the window.

## 2026-11-23 (second pass)

One search for deep-research and citation papers again found nothing newer than the
entries below (DEER, DeepFact, "Cited but Not Verified" are logged). The host-side search
answered the open question from the first pass: FastMCP 4 ships MCP 2026-07-28. This pass
checked resnyn against it and fixed the one break.

### FastMCP 4 serves MCP 2026-07-28 with per-connection fallback
<https://gofastmcp.com/development/v4-notes/protocol-2026> and
<https://gofastmcp.com/getting-started/upgrading> (FastMCP docs, search snippets; PyPI
lists fastmcp 4.2.5 over `mcp` 2.3.0, checked with `pip index`)

- Finding: FastMCP 4 is GA and serves the sessionless 2026-07-28 revision and the older
  handshake revisions from one server, chosen per connection. Server-initiated requests
  are gone in the new revision; `ctx.sample` is removed and `ctx.elicit` raises on it.
  MCP SDK 2 renames camelCase model fields (`clientInfo` -> `client_info`,
  `outputSchema` -> `output_schema`).
- Checked here, in a scratch venv with fastmcp 4.2.5: the suite passed except the test
  that the host's name lands in the manifest. `_host` read `client_params.clientInfo`, so
  under SDK 2 every run recorded no host and `resnyn eval --by host` lost its label.
  Because pyproject asks only for `fastmcp>=2.0.0`, a fresh install already gets 4.x, so
  this was live for new users. After the fix, 178 tests pass on fastmcp 4.2.5 and on
  3.4.2. Driven over stdio with the fastmcp 4 client, resnyn negotiated 2026-07-28,
  listed 19 tools and all five playbook prompts, and recorded the client in the manifest.
- Not verified: Claude Code 2.1.296 against a fastmcp 4 resnyn (no `claude -p` run was
  made, to avoid a billed model call). resnyn uses no sampling, elicitation or roots, so
  the removed features don't touch it.
- Implication: resnyn can move to 2026-07-28 without code changes beyond the field
  rename. The local editable install still runs fastmcp 3.4.2; upgrading it is the
  owner's call (`pip install -U fastmcp` in the 3.11 framework Python).
- Separate, pre-existing: `test_replay_reports_a_changed_cached_page` fails whenever the
  `extract` extra is installed (trafilatura rejects the rewritten one-line page, the
  stdlib extractor takes over, and replay stops at the fetch, correctly). The test
  assumes a core-only install.
- Roadmap: the open question on MCP 2026-07-28 is updated.

## 2026-11-23

Five searches (deep-research benchmarks, citation verification, long-form factuality,
MCP specification, Claude Code MCP changes) found no paper from the last month that is
not already logged; the newest benchmark hits (DeepWeb-Bench, DRACO, DeepSearchQA,
DeepFact, DEER) are all in earlier entries. One host-side change was new and was checked
against this machine. Every roadmap item through phase 5 was already ticked, so nothing
was built in this pass.

### Claude Code 2.1.292 negotiates MCP 2026-07-28 with stdio servers by default
<https://mixed-news.com/en/?p=35796> (Oct 2026, third-party report of the release notes) and <https://claude.com/blog/bringing-mcp-2026-07-28-to-claude>
(Jul 2026, official, covers the spec only and says nothing about stdio negotiation)

- Finding: from 2.1.292, Claude Code offers revision 2026-07-28 to local stdio servers on
  every install; servers that don't support it connect on the earlier handshake, and a
  server that fails the probe once is remembered for seven days. `MCP_PROTOCOL_NEGOTIATION=legacy`
  opts out. Tool names over 128 characters are now dropped with an error.
- Checked here: the installed `mcp` SDK is 1.27.2 (under fastmcp 3.4.2) and its latest
  protocol version is 2025-11-25, so resnyn speaks the older revision. Claude Code 2.1.296
  on this machine still connects to it and lists every resnyn tool, so the fallback works.
  All resnyn tool names are short.
- Implication: nothing breaks today, but resnyn depends on the fallback. When fastmcp
  ships 2026-07-28 support, upgrading is the move; resnyn already keeps state in run
  directories keyed by `run_id` and uses no sampling, roots or logging, so the stateless
  core should need no code change. Verify the playbook prompts still list after the
  upgrade.
- Roadmap: one line added under open questions; no new item.

### Not opened (unverified, from search snippets only)

- CiteGuard (<https://arxiv.org/abs/2510.17853>, ACL 2026): citation evaluation recast as
  attribution alignment against the citations a human author would choose. Oct 2025
  preprint, older than six months.
- LiveResearchBench (<https://arxiv.org/abs/2510.14240>), Dr. Bench
  (<https://arxiv.org/abs/2510.02190>): Oct 2025 deep research task sets, older than six
  months.

## 2026-11-22 (third pass)

Three searches (deep-research benchmarks, citation verification, context management)
again found nothing from November 2026. The two papers below were not in the log; each
was read from its abstract page only. Every roadmap item through phase 5 was
already ticked, so this pass closed a gap recorded under the phase 5 metrics item.

### CiteCheck: Retrieval-Grounded Detection of LLM Citation Hallucinations in Scientific Text
<https://arxiv.org/abs/2605.27700> (May 2026, v2 Oct 2026, verified from abstract)

- Finding: candidates are retrieved from scholarly sources, a structured LLM verifier
  compares the citation with the candidate, and the result is labelled Exact, Minor or
  Major. On a 982-citation physics benchmark with metadata drift and fabricated
  references it reaches 88.7 macro-F1 and 88.9% accuracy. The abstract does not name the
  fields compared, the databases, or whether DOIs or arXiv ids are used.
- Implication: the comparison step is a model's, so it is not resnyn's to do. What
  transfers is the unit: a reference is judged as a work, not as a string, and "same work,
  different spelling" is kept apart from "no such work". resnyn's gold-source recall
  compared link strings, so the PDF link of a gold paper counted as a miss.
- Roadmap: cited in the phase 5 metrics item; gold sources now match by arXiv id and DOI,
  built in this pass.

### Persistent Context Graphs for Efficient Memory Compaction in LLM Agents (ReCAP)
<https://arxiv.org/abs/2609.40118> (Sep 2026, verified from abstract)

- Finding: attention-derived importance scores and dependency links between messages are
  kept in a persistent graph; messages are selected per request with no extra model call.
  Reported against Codex's default compaction: about 95% lower estimated compaction and
  cold-restoration latency, and about half the historical context per call on
  SWE-Together at comparable quality. The abstract says nothing about ids or handles to
  external state.
- Implication: host-side, and it needs attention scores resnyn never sees. The dependency
  links are the part with an analogue: the ledger already links claims to passages and
  documents, so `get_run` is the dependency graph a host can restore from. Nothing to build.
- Roadmap: no change.

### Not opened (unverified, from search snippets only)

- CiteAudit (<https://arxiv.org/abs/2602.23452>): benchmark for hallucinated-reference
  detection. DRACO (<https://arxiv.org/abs/2602.11685>), DeepSearchQA
  (<https://arxiv.org/abs/2601.20975>): deep research task sets from early 2026.
- Adaptive Consistency Graph (2609.32754), Memory Control Signals (2609.27286): context
  management, host-side by their titles.

## 2026-11-22 (second pass)

Three searches (deep-research report benchmarks, citation verification, Claude Code MCP
changes) found no October or November 2026 papers that are not already logged. The two
papers below are older than six months but were not in the log and bear on report
structure, the item built in this pass. Each was read from its abstract page only.

### How Far Are We from Genuinely Useful Deep Research Agents? (FINDER, DEFT)
<https://arxiv.org/abs/2512.01948> (Dec 2025, verified from abstract; the "419
structured checklist items" quote was also stored and quote-checked in a resnyn run)

- Finding: FINDER is 100 human-curated research tasks with 419 checklist items that
  standardise report structure, analytical depth and factual grounding. DEFT is a failure
  taxonomy of 14 modes in three categories (reasoning, retrieval, generation) built from
  about 1,000 agent reports. Agents fail at evidence integration, verification and
  planning, not at understanding the task. The abstract gives no per-category rates.
- Implication: of the three checklist dimensions, structure is the one a harness can
  check with no model: compare the headings the host wrote with the headings the report
  kind calls for. Depth and grounding stay with the claim ledger and the host's verdicts.
- Roadmap: cited in the phase 4 report-profiles item, built in this pass.

### From Intent to Evidence: A Categorical Approach for Structural Evaluation of Deep Research Agents
<https://arxiv.org/abs/2603.25342> (Mar 2026, verified from abstract)

- Finding: 296 bilingual questions testing multi-hop evidence chains, cross-source
  verification, re-ordering fragmented information and rejecting unsupported assumptions.
  The best of 16 systems reaches 19.9% average accuracy. "Tracked search" interventions
  gave gains in API-based systems; the abstract gives no figures and does not say whether
  scoring is deterministic.
- Implication: "structural" here means the shape of the evidence chain, not of the
  report, so it does not bear on profiles. A claim cannot yet name the claims it is
  derived from, so a multi-hop conclusion looks the same in the ledger as a single quoted
  fact; a `derived_from` field on `add_claim` would make the chain inspectable.
- Roadmap: no change. `derived_from` is a candidate, unverified beyond the abstract.

### Claude Code changelog, November 2026 (versions 2.1.323 to 2.1.330)
<https://code.claude.com/docs/en/changelog.md> (partly verified: the newest part of the page was read verbatim; September and October entries were not reached)

- Finding: 2.1.326 warns at startup about `--allowedTools` entries that do not look like
  complete rules, and fixes parallel MCP tool calls reading another call's result.
  2.1.325 fixes headless elicitation requests being cancelled. 2.1.327 adds `claude mcp
  add-json <name> -` (JSON from stdin). 2.1.330 fixes turns failing when the API refuses
  an MCP tool's input schema.
- Implication: `resnyn bench` passes `--allowedTools mcp__resnyn,WebSearch,WebFetch`.
  Whether the bare server name `mcp__resnyn` still counts as a complete rule under
  2.1.326 was not tested in this pass; a bench run on a current Claude Code would show
  the warning if not. Runs recorded by hosts older than 2.1.326 that issued parallel
  resnyn calls could have acted on swapped results; the trace has what each call returned.
- Roadmap: no change. Check the allow-list spelling on the next bench run.

## 2026-11-22

Two searches for October or November 2026 deep-research evaluation papers again returned
nothing newer than what is logged. Each page below is summarised from a reading of it: abstract pages only for the papers, not the full text.

### ResearchQA: Benchmarking Citation-Grounded Question-Answering on Scientific Papers
<https://arxiv.org/abs/2607.11074> (Jul 2026, verified from abstract)

- Finding: 6,211 single-paper question-answer pairs from 494 open-access papers, scored
  with a deterministic citation matcher and an LLM rubric evaluator. The citation metrics
  separate the eight models more clearly than the evaluator scores, which stay tightly
  compressed. Several supporting passages can be valid for one claim, and a grounded
  refusal is rewarded when the paper does not support an answer.
- Implication: more support for reporting what resnyn can check without a model ahead of
  verdict-based rates. Two gaps in the task format follow: a task cannot list alternative
  gold passages, and there is no credit for a run that correctly records an open
  question instead of an answer.
- Roadmap: cited in the phase 5 metrics item, which notes the first gap as not done.

### Multimodal Fact-Level Attribution for Verifiable Reasoning (MuRGAt)
<https://arxiv.org/abs/2602.11509> (Feb 2026, ICML 2026, verified from abstract)

- Finding: a fact-level attribution benchmark over video and audio. Strong multimodal
  models often hallucinate citations even when their reasoning is correct, and forcing
  structured grounding often lowers accuracy. The abstract gives no numbers and does not
  say whether the automatic evaluator uses an LLM judge.
- Implication: answer accuracy and citation correctness move independently, so
  `answer_found` and the citation metrics must stay separate columns and never be folded
  into one score. resnyn stores text only; nothing else transfers.
- Roadmap: no change.

### MCP specification 2026-07-28 changelog, tool-facing details
<https://modelcontextprotocol.io/specification/2026-07-28/changelog> (verified; the
draft changelog lists no tool changes since. The version index was not checked, so a
newer revision is not ruled out by this pass.)

- Finding: beyond the stateless core already logged on 2026-11-20: `tools/list` results
  must carry `ttlMs` and `cacheScope` and should come in a deterministic order, every
  result carries `resultType`, `outputSchema` may use any JSON Schema 2020-12 keyword
  (SEP-2106), and tasks move to an extension polled with `tasks/get`.
- Implication: all of this is FastMCP's to implement. resnyn's tool list is static and
  the same for every client, so `cacheScope` "public" fits, and `run_id` is already the
  server-minted handle the spec recommends in place of sessions. Check these when the
  FastMCP pin is raised; nothing to build now.
- Roadmap: no change.

## 2026-11-21 (second pass)

All three papers verified from their arXiv abstract pages. A search for the MCP
specification again found 2026-07-28 as the latest revision. No October or November 2026
deep-research evaluation paper turned up in two searches.

### Time to REFLECT: Can We Trust LLM Judges for Evidence-based Research Agents?
<https://arxiv.org/abs/2605.19196> (May 2026, verified from abstract)

- Finding: a meta-evaluation that injects controlled, localised failures into screened
  research-agent traces. The best judges stay under 55% overall accuracy across
  reasoning, tool-use and report-quality failures, and do worst on evidence verification.
- Implication: `record_verdict` is the host judging its own evidence, the task judges
  are weakest at. The eval metrics must keep what resnyn checks deterministically (quote
  found in source, uncited sentences, single-source sections, independent source counts)
  apart from verdict-based rates, and label the latter as self-reported.
- Roadmap: added to the phase 5 metric list.

### Do You Need a Frontier Model as a Citation Verifier? Benchmarking Rubric LLMs for Deep-Research Source Attribution
<https://arxiv.org/abs/2607.08700> (Jul 2026, verified from abstract)

- Finding: 8 judges scored against 1,248 human-reviewed rubric decisions on source
  relevance and factual support. Cheap judges match expensive ones on F1 (best
  source-relevance F1 0.908), but at equal F1 they differ substantially in pass-rate
  drift, false-positive and false-negative rate.
- Implication: a single support rate hides directional bias. When phase 5 compares
  hosts, report the verdict distribution (supported / partial / unsupported shares) per
  host, not just one rate; a host that passes everything looks best otherwise.
- Roadmap: cited in the same phase 5 note as REFLECT.

### Addressable Recall Compaction for Long Context-Window Control in AI Agents
<https://arxiv.org/abs/2607.25066> (Jul 2026, verified from abstract)

- Finding: ARC keeps tool observations in an append-only, ID-addressable log and
  replaces older ones in context with compact citations the agent can dereference.
  99.40% exact-answer accuracy on Needle-in-a-Haystack against 88.12% for the best
  baseline; a small gain on LongBench-v2 Hard (29.97% vs 28.25%). Small open models only.
- Implication: this is resnyn's existing handle design (doc, passage and claim ids,
  previews instead of full text, `get_run` after compaction). The missing piece is a
  way to dereference one handle: there is no tool that returns a single passage or
  claim by id, so a host that lost a passage must re-run `find_passages`.
- Roadmap: none yet; a `get_passage(id)` read tool is a candidate if the eval runner
  shows hosts re-searching for passages they already saw.

### Not opened (unverified, from search snippets only)

- ReFold (arXiv 2610.07863), REMORY (2610.11287), ContextPilot (2608.28476), Reliable
  Context Compression (2608.06503): context compaction methods, all host-side.
- MiroEval (2603.28407), DREAM (2602.18940), DeepHalluBench (2601.22984): deep research
  evaluation benchmarks from early 2026.

## 2026-11-21

All four papers verified from their arXiv abstract pages. No MCP specification revision
after 2026-07-28 was found.

### Detecting and Correcting Reference Hallucinations in Commercial LLMs and Deep Research Agents
<https://arxiv.org/abs/2604.03173> (Apr 2026, verified from abstract)

- Finding: across 10 models and agents, 3-13% of cited URLs are hallucinated (no Wayback
  Machine record) and 5-18% do not resolve; deep research agents cite more and
  hallucinate at higher rates. Giving the model a liveness checker cuts non-resolving
  citations to under 1%.
- Implication: resnyn's read-before-cite rule already excludes this failure for
  `fetch`ed sources, because a claim can only quote a stored document. It does not hold
  for `add_source`, where the host supplies both URL and text. The report and the eval
  metrics should split cited documents by `origin` (fetched by resnyn vs. supplied by
  the host) so a reader can see which URLs resnyn itself resolved.
- Roadmap: added to the phase 5 metric list (cited sources by origin).

### DeepWeb-Bench: A Deep Research Benchmark Demanding Massive Cross-Source Evidence and Long-Horizon Derivation
<https://arxiv.org/abs/2605.21482> (May 2026, work in progress, verified from abstract)

- Finding: over nine frontier models, retrieval failures are only 12-14% of errors;
  derivation and calibration failures are over 70%. Strong models fail by incomplete
  derivation, weak ones by hallucinated precision.
- Implication: most errors happen after the evidence is found, in the step from quotes
  to a conclusion. That is the `partial` verdict ("needs an inference") in resnyn's
  ledger. Metrics should report the partial rate on its own instead of folding it into
  "not supported", and `inspect` should make partial claims easy to find.
- Roadmap: sharpens phase 5 metrics (partial rate reported separately); `resnyn
  inspect` lists claims by verdict.

### Autonomous Research Agents: A Survey of AI Scientists and the Verification Gap
<https://arxiv.org/abs/2608.05179> (Jun 2026 per the abstract page, verified from abstract)

- Finding: of 24 runnable research-agent systems, 83% release code but only 38% release
  seeds or execution traces; the authors argue the bottleneck is whether a reviewer can
  verify agent-produced claims, not whether the agent can finish the task.
- Implication: the run directory (trace, ledger, full source text) is the product. A
  reviewer needs to read it without an MCP client, which is the case for the phase 4
  CLI (`resnyn inspect`, `resnyn render`).
- Roadmap: no new item; supports doing the CLI before more report formats.

### ElementCheck: Complexity-Aware Long-Form Text Factuality Evaluation via Sentence Elements
<https://arxiv.org/abs/2608.26118> (EMNLP 2026 Findings, verified from abstract)

- Finding: decompose-retrieve-verify is noisy because of claim decomposition and a fixed
  verification granularity; verifying simple sentences whole and refining only complex
  ones works better. The abstract gives no headline numbers.
- Implication: resnyn leaves decomposition to the host ("one atomic claim"), which is
  where this noise would enter. Nothing deterministic to add; the playbooks could say
  that a simple sentence may stay one claim.
- Roadmap: none.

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

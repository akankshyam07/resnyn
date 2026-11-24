"""Playbooks: research procedures the host agent follows, served as MCP prompts and tools.

Each playbook is plain instructions. resnyn never runs a model; the host reads the
playbook and drives the tools. The shared protocol is the same for every playbook; the
playbooks differ in how they plan and when they stop.
"""

PROTOCOL = """\
## Tool protocol (all playbooks)

1. `start_run(question, playbook, constraints)` — record the user's hard requirements
   (date range, region, source types, exclusions) as constraints.
2. `set_outline(run_id, sections)` — 3-7 sections, each a sub-question the report must
   answer. Revise it with another set_outline call as you learn.
3. Gather sources:
   - `search_past_runs(query, run_id)` first: claims earlier runs verified, with their
     quotes and URLs. To reuse one, `fetch` its URL into this run and `add_claim` with
     the same quote; skip hits marked in_run, whose sources you already hold.
     `search_past_sources(query, run_id)` finds sources past runs read but never cited;
     fetch the URL into this run before quoting it.
   - `search_papers(query, source="openalex"|"arxiv"|"crossref"|"semantic_scholar")`
     for scholarly work.
   - `add_files(run_id, path)` stores a local file or folder the user points you at.
   - `search_web(query)` if the server has a search key, or your own web search tool.
   - `fetch(run_id, url)` stores a page or PDF; `add_source(run_id, url, title, text)`
     stores text you fetched yourself. Both return a doc_id and a short preview, not the
     whole text.
   - When fetch fails, its error names the cause (bot check, CAPTCHA, JavaScript-only
     page, paywall) and a next route: an official API, an open-access copy via
     search_papers, or your own browser tool followed by add_source. Take that route;
     never disguise requests to get past a block, and leave CAPTCHAs and logins to the
     user.
   Prefer primary sources (papers, official docs, specs, filings, changelogs) over
   blogs and aggregators. Search for evidence AGAINST your emerging answer too.
4. `find_passages(run_id, query, doc_ids?)` returns exact spans. Read them.
5. `add_claim(run_id, claim, evidence=[{passage_id, quote}], section, stance?, contradicts?)`
   - One atomic, checkable fact per claim.
   - Quotes must be copied verbatim from the passage; resnyn rejects quotes it can't find.
   - Set verifiable=false for framing, definitions or opinions.
   - Cite 1-3 quotes; prefer quotes from independent documents (not near-duplicates).
6. `record_verdict(run_id, claim_id, supported|partial|unsupported, note)` — judge
   strictly: does the quoted text alone establish the claim, and does it respect the
   run's constraints? "partial" if it needs an inference the quote doesn't make.
7. `add_open_question(run_id, question, reason)` for anything you could not establish.
   Never fill a gap from memory.
8. `check_sufficiency(run_id)` before writing. Keep researching thin sections, or record
   why they can't be filled as open questions.
9. Write section by section using `get_section_evidence(run_id, section)`. Cite claims
   inline as [c3] or [c1, c4]. Only cite claims judged supported or partial; say
   explicitly when a point is contested or rests on one source.
10. `finish_run(run_id, title, summary, sections=[{heading, body}], dry_run=true)` first:
    it returns the warnings (uncited sentences, single-source sections, unjudged or
    unsupported citations) without closing the run. Fix the prose, or research and cite
    more, then call `finish_run` again without `dry_run` and give the user the report
    path, the quality line and any warnings left. If the run has a report profile, its
    section headings are listed at the end of this text: use them.

`get_run(run_id)` returns compact state at any time — use it after context compaction
instead of re-fetching sources.
"""

PLAYBOOKS: dict[str, str] = {
    "iterative": """\
# Playbook: iterative deep research

For open questions that need a synthesised answer ("how does X work", "what are the
options for Y", "state of the art in Z").

Plan: break the question into an outline of sub-questions. Write 3-5 diverse queries per
section (synonyms, primary-source phrasing, "limitations of", "vs", recent years).

Loop until check_sufficiency is ready or progress stalls:
- Search and fetch for the thinnest section first.
- Extract claims with quotes, then judge them.
- If two rounds in a row add no new supported claims to a section, stop searching for it
  and record an open question explaining what is missing.

Stop when every section is ready, or when the remaining gaps are recorded as open
questions. Do not keep searching for sources that don't exist.
""",
    "survey": """\
# Playbook: breadth-first survey

For mapping a space before going deep ("what exists for X", "who is working on Y",
"what are the approaches to Z"). Coverage matters more than depth.

1. First pass, before the outline: run 5-8 broad queries across different source types
   (papers, official docs, vendor pages, independent write-ups) and fetch the best one
   or two results for each. Note the categories the sources themselves use.
2. Outline from what you found: one section per category or approach, plus one for
   things that fit nowhere. Set the outline only now, and revise it if a category splits.
3. Per section, aim for 2-3 claims saying what the item is, who makes or studies it and
   how it differs from its neighbours. One good source per item is enough; do not chase
   corroboration for descriptive facts, but say when an item rests on its own marketing.
4. Before stopping, search once for what you may have missed ("alternatives to",
   "comparison", "survey of"). Record categories you found but could not source as open
   questions.
5. Report: a map of the space (a table of items by category works well), then where a
   deeper run with another playbook would pay off.
""",
    "fact_check": """\
# Playbook: fact check

For verifying specific statements (a draft, a claim from a user, numbers in a document).

1. Split the input into atomic, checkable statements; make each one an outline section.
2. For each, search for the primary source of the fact (original paper, official
   statistic, filing, documentation), not articles repeating it.
3. Add claims with quotes for and against; tag stance "for" / "against".
4. Verdict each claim strictly. A statement is confirmed only by a supported claim from
   a primary or independent source; near-duplicate articles count once.
5. Report per statement: confirmed / contradicted / unverified, with the quotes.
""",
    "literature_review": """\
# Playbook: literature review

For surveying research on a topic.

1. Outline by theme or method family, not by paper.
2. Use search_papers on both openalex (citation counts, venues) and arxiv (recent
   preprints). Note cited_by counts and publication dates.
3. Follow up important papers: fetch the paper itself (arXiv abs or PDF), not a summary.
4. Claims should capture each paper's method, setting and headline result with quotes.
   Record disagreements between papers with `contradicts`.
5. Report: themes, what is established vs. contested, and open problems.
""",
    "compare": """\
# Playbook: compare options

For "X vs Y vs Z" decisions.

1. Outline: one section per comparison criterion (from the user's constraints first),
   plus a section per option for things that don't fit the criteria.
2. Search each option's own documentation and independent evaluations; record stance
   "for:<option>" / "against:<option>" on claims.
3. Prefer dated evidence and note version numbers; mark claims older than the user's
   timeframe as partial.
4. Report with a comparison table whose cells cite claims, then a recommendation that
   follows from the supported claims only.
""",
}


def playbook_text(name: str) -> str:
    """Full instructions for a playbook: its procedure plus the shared tool protocol."""
    if name not in PLAYBOOKS:
        raise ValueError(f"unknown playbook {name!r}; choose from {', '.join(PLAYBOOKS)}")
    return PLAYBOOKS[name] + "\n" + PROTOCOL

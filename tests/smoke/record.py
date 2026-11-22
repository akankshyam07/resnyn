"""Record the offline smoke set: one finished run and the fetch cache it read.

    python3 -m tests.smoke.record

Rewrites tests/smoke/runs, tests/smoke/cache and tests/smoke/expected.json. Run it only
when a change is meant to alter ledgers, reports or scores, and review the diff: the
point of tests/test_smoke.py is that this recording stays reproducible by later code.
The pages are invented and seeded straight into the cache, so recording needs no network.
"""

import asyncio
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).parent
SCRATCH = Path("/tmp/resnyn-smoke")
QUESTION = "Which pgvector index answers queries faster, HNSW or IVFFlat?"

# Long enough to split into several passages, so passage offsets are part of the recording.
BENCHMARK_PARAGRAPHS = [
    "We loaded one million 768-dimensional embeddings into PostgreSQL 16 with pgvector and "
    "compared the two approximate indexes it offers. Every number below is the median of "
    "five runs on the same machine, a 16-core server with 64 GB of memory and local NVMe "
    "storage, with the table and both indexes fully cached before the first measurement.",
    "With HNSW, the median query returned in 4 ms at 95% recall. The team called the result "
    "\u201cfast enough that the network dominates\u201d for their workload. Raising ef_search "
    "from 40 to 200 lifted recall to 99% and the median to 7 ms, which was still below "
    "anything IVFFlat reached in these runs.",
    "IVFFlat with 1,000 lists needed 11 ms to reach the same recall, because more lists had to "
    "be probed. It was the slower index at every recall target we tried. Halving the number "
    "of lists made each probe more expensive and did not help, and doubling it lowered recall "
    "at a fixed probe count, so 1,000 lists is the setting reported here.",
    "Build time went the other way: IVFFlat finished indexing in 6 minutes, HNSW took 41 "
    "minutes and used about three times the memory while building. Teams that rebuild "
    "indexes nightly, or that load data in large batches, should weigh that cost against "
    "the query latency above.",
    "None of these runs used a WHERE clause. Filtered queries change how both indexes behave, "
    "because rows are discarded after the index has returned its candidates, and we did not "
    "measure them. Treat the numbers as an upper bound on what an unfiltered workload of "
    "this size can expect, not as a prediction for a multi-tenant table.",
]
BENCHMARK_URL = "https://bench.example/pgvector-index-latency"
BENCHMARK_HTML = ("""<!doctype html>
<html><head><title>Pgvector index latency, measured</title>
<meta property="article:published_time" content="2025-03-04">
<script>window.analytics = {track: function () {}};</script>
<style>nav { display: none }</style></head>
<body><nav><a href="/">Home</a> <a href="/posts">Posts</a></nav>
<article><h1>Pgvector index latency, measured</h1>
""" + "\n".join(f"<p>{p}</p>" for p in BENCHMARK_PARAGRAPHS) + """
</article><footer>Copyright Example Benchmarks</footer></body></html>
""").encode()

# A syndicated copy with straight quotes: stored, but flagged as a near-duplicate.
SYNDICATED_URL = "https://mirror.example/feeds/pgvector-index-latency.txt"
SYNDICATED_TEXT = "\n\n".join(
    ["Pgvector index latency, measured (syndicated)", *BENCHMARK_PARAGRAPHS]
).replace("\u201c", '"').replace("\u201d", '"').encode()

FORUM_URL = "https://forum.example/t/ivfflat-beat-hnsw-for-us"
FORUM_TEXT = """IVFFlat beat HNSW for us

Our table holds 40 million rows and almost every query carries a selective tenant filter.

Under that filter IVFFlat answered in 9 ms while HNSW took 23 ms, because the HNSW graph
kept visiting rows the filter then threw away.

Without the filter the order flipped and HNSW was faster, so the right index depends on
how selective your filters are.
"""


async def record() -> str:
    """Drive the MCP tools through one run against the seeded cache; return the run id."""
    from fastmcp import Client

    from resnyn import config
    from resnyn.runs import metrics, store
    from resnyn.server import mcp
    from resnyn.sources import cache

    # finish_run's trace entry holds the report paths, so the run is recorded in a neutral
    # directory and copied in: no home directory ends up in the repository.
    shutil.rmtree(SCRATCH, ignore_errors=True)
    config.RUNS_DIR, config.CACHE_DIR = str(SCRATCH / "runs"), str(SCRATCH / "cache")
    config.OFFLINE = True
    # The recording must replay on a core-only install, so trafilatura stays out of it.
    sys.modules["trafilatura"] = None  # type: ignore[assignment]
    cache.store(BENCHMARK_URL, BENCHMARK_URL, BENCHMARK_HTML, "text/html", "utf-8")
    cache.store(SYNDICATED_URL, SYNDICATED_URL, SYNDICATED_TEXT, "text/plain", "utf-8")

    async with Client(mcp) as client:
        async def tool(name: str, **args):
            return (await client.call_tool(name, args)).structured_content

        run_id = (await tool("start_run", question=QUESTION, playbook="compare",
                             constraints=["pgvector only"]))["run_id"]
        await tool("set_outline", run_id=run_id, sections=[
            {"id": "latency", "heading": "Query latency"},
            {"id": "build", "heading": "Build cost"}])
        await tool("fetch", run_id=run_id, url=BENCHMARK_URL)
        await tool("fetch", run_id=run_id, url=SYNDICATED_URL)
        await tool("add_source", run_id=run_id, url=FORUM_URL, title="IVFFlat beat HNSW for us",
                   text=FORUM_TEXT, published="2025-06-18")
        await tool("find_passages", run_id=run_id, query="HNSW median query recall")
        await tool("add_claim", run_id=run_id, section="latency", stance="for",
                   claim="HNSW answered in 4 ms at 95% recall on one million vectors.",
                   evidence=[
                       {"doc_id": "d1", "quote": "the median query returned in 4 ms at 95% recall"},
                       # Straight quotes against the page's curly ones: the folded match.
                       {"doc_id": "d1", "quote": '"fast enough that the network dominates"'},
                       {"doc_id": "d2", "quote": "the median query returned in 4 ms at 95% recall"}])
        await tool("add_claim", run_id=run_id, section="latency", stance="for",
                   claim="IVFFlat needed 11 ms for the same recall.",
                   evidence=[{"doc_id": "d1",
                              "quote": "IVFFlat with 1,000 lists needed 11 ms to reach the same recall"}])
        await tool("add_claim", run_id=run_id, section="latency", stance="against",
                   contradicts=["c1"],
                   claim="Under a selective filter IVFFlat was faster than HNSW.",
                   evidence=[{"doc_id": "d3",
                              "quote": "IVFFlat answered in 9 ms while HNSW took 23 ms"}])
        await tool("add_claim", run_id=run_id, section="build",
                   claim="HNSW took far longer to build than IVFFlat.",
                   evidence=[{"doc_id": "d1",
                              "quote": "IVFFlat finished indexing in 6 minutes, HNSW took 41 minutes"}])
        await tool("record_verdict", run_id=run_id, claim_id="c1", verdict="supported",
                   note="stated directly; d2 is a copy of d1")
        await tool("record_verdict", run_id=run_id, claim_id="c2", verdict="supported", note="")
        await tool("record_verdict", run_id=run_id, claim_id="c3", verdict="partial",
                   note="one forum report, no method given")
        await tool("add_open_question", run_id=run_id,
                   question="How selective must a filter be before IVFFlat wins?",
                   reason="the forum post gives one data point")
        await tool("check_sufficiency", run_id=run_id)
        await tool("get_section_evidence", run_id=run_id, section="latency")
        await tool("finish_run", run_id=run_id, title="HNSW or IVFFlat in pgvector",
                   summary="HNSW is the faster index to query unless filters are selective [c1] [c3].",
                   sections=[
                       {"heading": "Query latency", "body":
                        "Without filters HNSW answered in 4 ms where IVFFlat needed 11 ms [c1] [c2]. "
                        "One report found the order reversed under a selective tenant filter [c3]. "
                        "Most teams should therefore start with HNSW and measure their own filters."},
                       {"heading": "Build cost", "body":
                        "HNSW took roughly seven times longer to build than IVFFlat [c4]."}])

    for name in ("runs", "cache"):
        shutil.rmtree(HERE / name, ignore_errors=True)
        shutil.copytree(SCRATCH / name, HERE / name)
    tasks = metrics.load_tasks(HERE / "tasks.jsonl")
    run = store.Run.open(run_id)
    (HERE / "expected.json").write_text(json.dumps(
        {run_id: metrics.score(run, metrics.task_for(run, tasks))}, indent=2) + "\n")
    shutil.rmtree(SCRATCH)
    return run_id


if __name__ == "__main__":
    print(asyncio.run(record()))

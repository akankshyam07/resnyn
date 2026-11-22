# HNSW or IVFFlat in pgvector

**Question:** Which pgvector index answers queries faster, HNSW or IVFFlat?  
**Constraints:** pgvector only  
**Run:** `20261122-083457-which-pgvector-index-answers-queries-fas` · 2026-11-22T08:34:57+00:00

HNSW is the faster index to query unless filters are selective [^1] [^2].

## Query latency

Without filters HNSW answered in 4 ms where IVFFlat needed 11 ms [^1] [^3]. One report found the order reversed under a selective tenant filter [^2]. Most teams should therefore start with HNSW and measure their own filters.

## Build cost

HNSW took roughly seven times longer to build than IVFFlat [^4].

## Open questions

- How selective must a filter be before IVFFlat wins? — the forum post gives one data point

## Sources

- d1: [Pgvector index latency, measured](https://bench.example/pgvector-index-latency) (fetched by resnyn; cited by 3 claims)
- d2: [https://mirror.example/feeds/pgvector-index-latency.txt](https://mirror.example/feeds/pgvector-index-latency.txt) (fetched by resnyn; cited by 1 claim; near-duplicate of d1)
- d3: [IVFFlat beat HNSW for us](https://forum.example/t/ivfflat-beat-hnsw-for-us) (text supplied by the host agent; cited by 1 claim)

## About this report

4 claims from 2 independent sources across 3 domains; 67% of judged claims supported; 4 claims rest on a single source; 1 open questions.

Warnings:

- section "Query latency": 1 of 3 sentences cite no claims, e.g. "Most teams should therefore start with HNSW and measure their own filters."
- c4 is cited but has no verdict
- section "Build cost" rests on a single source (d1)

[^1]: *supported* · “the median query returned in 4 ms at 95% recall” — [Pgvector index latency, measured](https://bench.example/pgvector-index-latency) · ““fast enough that the network dominates”” — [Pgvector index latency, measured](https://bench.example/pgvector-index-latency) · “the median query returned in 4 ms at 95% recall” — [https://mirror.example/feeds/pgvector-index-latency.txt](https://mirror.example/feeds/pgvector-index-latency.txt)
[^2]: *partial* · “IVFFlat answered in 9 ms while HNSW took 23 ms” — [IVFFlat beat HNSW for us](https://forum.example/t/ivfflat-beat-hnsw-for-us)
[^3]: *supported* · “IVFFlat with 1,000 lists needed 11 ms to reach the same recall” — [Pgvector index latency, measured](https://bench.example/pgvector-index-latency)
[^4]: *not judged* · “IVFFlat finished indexing in 6 minutes, HNSW took 41 minutes” — [Pgvector index latency, measured](https://bench.example/pgvector-index-latency)

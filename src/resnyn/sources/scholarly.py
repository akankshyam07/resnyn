"""Free scholarly search: arXiv, OpenAlex, Crossref and Semantic Scholar. No API keys.

Results carry identifiers (arXiv id, DOI) and citation counts, so the host can judge
source quality and the ledger can record where a document came from.
"""

import asyncio
import html
import logging
import re
import time
import xml.etree.ElementTree as ET

import httpx

# pydantic (the tool output schema) refuses typing.TypedDict before Python 3.12.
from typing_extensions import TypedDict

from resnyn.sources.fetch import USER_AGENT

logger = logging.getLogger(__name__)

ARXIV_API = "https://export.arxiv.org/api/query"
OPENALEX_API = "https://api.openalex.org/works"
CROSSREF_API = "https://api.crossref.org/works"
SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1/paper/search"
# arXiv asks clients to wait 3 seconds between requests.
ARXIV_MIN_INTERVAL = 3.0
TIMEOUT_SECONDS = 30.0
SOURCES = ("arxiv", "openalex", "crossref", "semantic_scholar")
# Keyless tiers throttle with 429 (Semantic Scholar shares one pool among all anonymous
# users; Crossref allows 1 list query per second), so JSON sources retry with backoff.
MAX_RETRIES = 3
BACKOFF_SECONDS = 1.0
MAX_RETRY_WAIT = 30.0

_ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom",
         "os": "http://a9.com/-/spec/opensearch/1.1/"}
_arxiv_lock = asyncio.Lock()
_arxiv_last_call = 0.0


class PaperResult(TypedDict):
    """One scholarly search hit."""
    source: str
    title: str
    url: str
    pdf_url: str
    authors: list[str]
    published: str
    abstract: str
    doi: str
    arxiv_id: str
    cited_by: int | None


class SearchError(RuntimeError):
    """A scholarly API failed or throttled us; the message says which."""


async def search(query: str, source: str = "openalex", limit: int = 10) -> list[PaperResult]:
    """Search one scholarly source."""
    limit = max(1, min(limit, 50))
    if source == "arxiv":
        return await search_arxiv(query, limit)
    if source == "openalex":
        return await search_openalex(query, limit)
    if source == "crossref":
        return await search_crossref(query, limit)
    if source == "semantic_scholar":
        return await search_semantic_scholar(query, limit)
    raise SearchError(f"unknown source {source!r}; use one of {', '.join(SOURCES)}")


def _client() -> httpx.AsyncClient:
    """HTTP client for the JSON APIs. Redirects are not followed: the hosts are fixed."""
    return httpx.AsyncClient(timeout=TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT})


async def _get_json(name: str, url: str, params: dict[str, str | int]) -> dict:
    """GET a JSON API, retrying 429 and 5xx with exponential backoff.

    A numeric Retry-After header overrides the backoff delay, capped at MAX_RETRY_WAIT so
    one tool call can't hang for minutes.
    """
    async with _client() as client:
        for attempt in range(MAX_RETRIES + 1):
            try:
                response = await client.get(url, params=params)
            except httpx.HTTPError as exc:
                raise SearchError(f"{name} request failed: {type(exc).__name__}") from exc
            status = response.status_code
            if status == 200:
                try:
                    data = response.json()
                except ValueError as exc:
                    raise SearchError(f"{name} returned an unreadable response") from exc
                if not isinstance(data, dict):
                    raise SearchError(f"{name} returned an unreadable response")
                return data
            if (status != 429 and status < 500) or attempt == MAX_RETRIES:
                hint = " (rate limited; retry later or use another source)" if status == 429 else ""
                raise SearchError(f"{name} returned HTTP {status}{hint}")
            delay = BACKOFF_SECONDS * 2 ** attempt
            retry_after = response.headers.get("retry-after", "")
            if retry_after.isdigit():
                delay = float(retry_after)
            logger.info("%s returned HTTP %s; retrying in %.0fs", name, status, delay)
            await asyncio.sleep(min(delay, MAX_RETRY_WAIT))
    raise SearchError(f"{name} gave no response")  # unreachable; keeps the return type total


async def search_arxiv(query: str, limit: int = 10) -> list[PaperResult]:
    """Search arXiv's Atom API, spacing calls as arXiv requests."""
    global _arxiv_last_call
    async with _arxiv_lock:
        wait = ARXIV_MIN_INTERVAL - (time.monotonic() - _arxiv_last_call)
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS,
                                         headers={"User-Agent": USER_AGENT}) as client:
                response = await client.get(ARXIV_API, params={
                    "search_query": _arxiv_query(query), "start": 0, "max_results": limit,
                    "sortBy": "relevance",
                })
        except httpx.HTTPError as exc:
            raise SearchError(f"arXiv request failed: {type(exc).__name__}") from exc
        finally:
            _arxiv_last_call = time.monotonic()
    if response.status_code != 200:
        raise SearchError(f"arXiv returned HTTP {response.status_code}")
    return parse_arxiv(response.text)


def _arxiv_query(query: str) -> str:
    """AND every term across all fields; arXiv's `all:` prefix binds to one term only."""
    terms = [t for t in re.findall(r"[\w.-]+", query) if t.upper() not in {"AND", "OR", "NOT"}]
    return " AND ".join(f"all:{t}" for t in terms) or "all:*"


def parse_arxiv(feed: str) -> list[PaperResult]:
    """Parse an arXiv Atom feed.

    arXiv sometimes throttles by answering 200 with an empty or malformed feed, so an
    unparseable body is reported as throttling rather than as "no results".
    """
    try:
        root = ET.fromstring(feed)
    except ET.ParseError as exc:
        raise SearchError("arXiv returned an unreadable feed (likely throttled; retry later)") from exc
    out: list[PaperResult] = []
    for entry in root.findall("a:entry", _ATOM):
        abs_url = (entry.findtext("a:id", "", _ATOM) or "").strip()
        if "/abs/" not in abs_url:
            continue
        arxiv_id = abs_url.rsplit("/abs/", 1)[1]
        pdf_url = ""
        for link in entry.findall("a:link", _ATOM):
            if link.get("title") == "pdf":
                pdf_url = link.get("href", "")
        out.append(PaperResult(
            source="arxiv",
            title=" ".join((entry.findtext("a:title", "", _ATOM) or "").split()),
            url=abs_url.replace("http://", "https://"),
            pdf_url=pdf_url.replace("http://", "https://"),
            authors=[(a.findtext("a:name", "", _ATOM) or "").strip()
                     for a in entry.findall("a:author", _ATOM)],
            published=(entry.findtext("a:published", "", _ATOM) or "")[:10],
            abstract=" ".join((entry.findtext("a:summary", "", _ATOM) or "").split()),
            doi=(entry.findtext("arxiv:doi", "", _ATOM) or "").strip(),
            arxiv_id=arxiv_id,
            cited_by=None,
        ))
    return out


async def search_openalex(query: str, limit: int = 10) -> list[PaperResult]:
    """Search OpenAlex works."""
    data = await _get_json("OpenAlex", OPENALEX_API, {"search": query, "per-page": limit})
    return [_openalex_result(work) for work in data.get("results") or []]


def _openalex_result(work: dict) -> PaperResult:
    """Convert one OpenAlex work into a PaperResult."""
    location = work.get("primary_location") or {}
    best_oa = work.get("best_oa_location") or {}
    doi = (work.get("doi") or "").removeprefix("https://doi.org/")
    landing = location.get("landing_page_url") or work.get("doi") or work.get("id") or ""
    arxiv_id = ""
    for loc in work.get("locations") or []:
        landing_url = loc.get("landing_page_url") or ""
        if "arxiv.org/abs/" in landing_url:
            arxiv_id = landing_url.rsplit("/abs/", 1)[1]
    return PaperResult(
        source="openalex",
        title=work.get("display_name") or work.get("title") or "",
        url=landing,
        pdf_url=best_oa.get("pdf_url") or location.get("pdf_url") or "",
        authors=[(a.get("author") or {}).get("display_name", "")
                 for a in (work.get("authorships") or [])][:10],
        published=work.get("publication_date") or "",
        abstract=_rebuild_abstract(work.get("abstract_inverted_index")),
        doi=doi,
        arxiv_id=arxiv_id,
        cited_by=work.get("cited_by_count"),
    )


def _rebuild_abstract(inverted: dict[str, list[int]] | None) -> str:
    """OpenAlex stores abstracts as word → positions; rebuild the plain text."""
    if not inverted:
        return ""
    positions = {pos: word for word, places in inverted.items() for pos in places}
    return " ".join(positions[i] for i in sorted(positions))


async def search_crossref(query: str, limit: int = 10) -> list[PaperResult]:
    """Search Crossref works (DOI registry metadata; abstracts are often missing)."""
    data = await _get_json("Crossref", CROSSREF_API, {"query": query, "rows": limit})
    return [_crossref_result(item) for item in (data.get("message") or {}).get("items") or []]


def _crossref_result(item: dict) -> PaperResult:
    """Convert one Crossref work into a PaperResult."""
    doi = item.get("DOI") or ""
    date_parts = ((item.get("issued") or {}).get("date-parts") or [[]])[0] or []
    pdf_url = ""
    for link in item.get("link") or []:
        if link.get("content-type") == "application/pdf":
            pdf_url = link.get("URL") or ""
            break
    authors = [
        " ".join(p for p in (a.get("given"), a.get("family")) if p) or a.get("name") or ""
        for a in item.get("author") or []
    ]
    # Crossref abstracts are JATS XML fragments; keep the text only.
    abstract = html.unescape(re.sub(r"<[^>]+>", " ", item.get("abstract") or ""))
    return PaperResult(
        source="crossref",
        title=" ".join(" ".join(item.get("title") or []).split()),
        url=item.get("URL") or (f"https://doi.org/{doi}" if doi else ""),
        pdf_url=pdf_url,
        authors=authors[:10],
        published="-".join(f"{part:02d}" for part in date_parts if isinstance(part, int)),
        abstract=" ".join(abstract.split()),
        doi=doi,
        arxiv_id=_arxiv_id_from_doi(doi),
        cited_by=item.get("is-referenced-by-count"),
    )


def _arxiv_id_from_doi(doi: str) -> str:
    """arXiv registers DOIs as 10.48550/arXiv.<id>; recover the id from one."""
    prefix = "10.48550/arxiv."
    return doi[len(prefix):] if doi.lower().startswith(prefix) else ""


async def search_semantic_scholar(query: str, limit: int = 10) -> list[PaperResult]:
    """Search Semantic Scholar's keyless tier, which throttles often; backoff applies."""
    data = await _get_json("Semantic Scholar", SEMANTIC_SCHOLAR_API, {
        "query": query, "limit": limit,
        "fields": "title,url,abstract,authors,year,publicationDate,externalIds,"
                  "citationCount,openAccessPdf",
    })
    return [_semantic_scholar_result(paper) for paper in data.get("data") or []]


def _semantic_scholar_result(paper: dict) -> PaperResult:
    """Convert one Semantic Scholar paper into a PaperResult."""
    ids = paper.get("externalIds") or {}
    return PaperResult(
        source="semantic_scholar",
        title=paper.get("title") or "",
        url=paper.get("url") or "",
        pdf_url=(paper.get("openAccessPdf") or {}).get("url") or "",
        authors=[a.get("name") or "" for a in paper.get("authors") or []][:10],
        published=paper.get("publicationDate") or str(paper.get("year") or ""),
        abstract=" ".join((paper.get("abstract") or "").split()),
        doi=ids.get("DOI") or "",
        arxiv_id=ids.get("ArXiv") or "",
        cited_by=paper.get("citationCount"),
    )

"""Free scholarly search: arXiv and OpenAlex. No API keys.

Results carry identifiers (arXiv id, DOI) and citation counts, so the host can judge
source quality and the ledger can record where a document came from.
"""

import asyncio
import logging
import re
import time
import xml.etree.ElementTree as ET
from typing import TypedDict

import httpx

from resnyn.sources.fetch import USER_AGENT

logger = logging.getLogger(__name__)

ARXIV_API = "https://export.arxiv.org/api/query"
OPENALEX_API = "https://api.openalex.org/works"
# arXiv asks clients to wait 3 seconds between requests.
ARXIV_MIN_INTERVAL = 3.0
TIMEOUT_SECONDS = 30.0
SOURCES = ("arxiv", "openalex")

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
    raise SearchError(f"unknown source {source!r}; use one of {', '.join(SOURCES)}")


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
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS,
                                     headers={"User-Agent": USER_AGENT}) as client:
            response = await client.get(OPENALEX_API, params={"search": query, "per-page": limit})
    except httpx.HTTPError as exc:
        raise SearchError(f"OpenAlex request failed: {type(exc).__name__}") from exc
    if response.status_code != 200:
        raise SearchError(f"OpenAlex returned HTTP {response.status_code}")
    return [_openalex_result(work) for work in response.json().get("results", [])]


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

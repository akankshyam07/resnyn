"""Tavily web search wrapper — supports parallel queries via asyncio.gather()."""

import asyncio
import logging

from resnyn import config
from resnyn.agent.schemas import SearchResult
from resnyn.tools.url_safety import safe_source_url

logger = logging.getLogger(__name__)


async def search(query: str, max_results: int = 5) -> list[SearchResult]:
    """Run a single Tavily search and return cleaned results."""
    logger.debug("web_search.search query=%r max_results=%d", query, max_results)
    if not config.TAVILY_API_KEY:
        raise ValueError("TAVILY_API_KEY is not set")
    try:
        from tavily import TavilyClient
    except ImportError as exc:
        raise RuntimeError("Web search needs: pip install 'resnyn[search]'") from exc
    try:
        client = TavilyClient(api_key=config.TAVILY_API_KEY)
        response = await asyncio.to_thread(
            client.search,
            query,
            max_results=max_results,
            include_raw_content=False,
        )
        results: list[SearchResult] = []
        for item in response.get("results", []):
            results.append({
                "url": safe_source_url(item.get("url", "")),
                "title": item.get("title", ""),
                "content": item.get("content", ""),
                "score": item.get("score", 0.0),
            })
        logger.debug("web_search.search got %d results for %r", len(results), query)
        return results
    except Exception as exc:
        logger.error("web_search.search error (query=%r): %s", query, exc)
        raise


async def search_many(queries: list[str], max_results: int = 5) -> list[list[SearchResult]]:
    """Run multiple searches in parallel. Failed individual queries return [] instead of raising."""
    raw = await asyncio.gather(*[search(q, max_results) for q in queries], return_exceptions=True)
    out: list[list[SearchResult]] = []
    for query, result in zip(queries, raw):
        if isinstance(result, Exception):
            logger.warning("web_search.search_many: query %r failed — %s", query, result)
            out.append([])
        else:
            out.append(result)
    return out

"""YouTube Data API v3 wrapper — search for relevant videos on a topic."""

import asyncio
import logging

from resnyn import config
from resnyn.agent.schemas import VideoResult

logger = logging.getLogger(__name__)


async def search(query: str, max_results: int = 5) -> list[VideoResult]:
    """Search YouTube for videos matching query and return structured results."""
    logger.debug("video_search.search query=%r max_results=%d", query, max_results)
    if not config.YOUTUBE_API_KEY:
        raise ValueError("YOUTUBE_API_KEY is not set")
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Video search needs: pip install 'resnyn[video]'") from exc
    try:
        def _call() -> list[VideoResult]:
            youtube = build("youtube", "v3", developerKey=config.YOUTUBE_API_KEY)
            response = (
                youtube.search()
                .list(
                    q=query,
                    part="snippet",
                    maxResults=max_results,
                    type="video",
                    order="relevance",
                )
                .execute()
            )
            results: list[VideoResult] = []
            for item in response.get("items", []):
                video_id = item["id"]["videoId"]
                snippet = item.get("snippet", {})
                results.append({
                    "video_id": video_id,
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "title": snippet.get("title", ""),
                    "description": snippet.get("description", ""),
                    "channel": snippet.get("channelTitle", ""),
                    "published_at": snippet.get("publishedAt", ""),
                })
            return results

        results = await asyncio.to_thread(_call)
        logger.debug("video_search.search got %d results for %r", len(results), query)
        return results
    except Exception as exc:
        logger.error("video_search.search error (query=%r): %s", query, exc)
        raise


async def search_many(queries: list[str], max_results: int = 5) -> list[list[VideoResult]]:
    """Run multiple video searches in parallel. Failed individual queries return [] instead of raising."""
    raw = await asyncio.gather(*[search(q, max_results) for q in queries], return_exceptions=True)
    out: list[list[VideoResult]] = []
    for query, result in zip(queries, raw):
        if isinstance(result, Exception):
            logger.warning("video_search.search_many: query %r failed — %s", query, result)
            out.append([])
        else:
            out.append(result)
    return out

"""Tests for tools/web_search.py — source URL hygiene."""

from unittest.mock import MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_search_strips_credentials_query_and_fragment_from_result_urls():
    from resnyn.tools.web_search import search

    mock_client = MagicMock()
    mock_client.search.return_value = {
        "results": [
            {
                "url": "https://user:pass@example.com/path?token=secret#frag",
                "title": "Title",
                "content": "Content",
                "score": 0.9,
            }
        ]
    }

    with (
        patch("resnyn.tools.web_search.config") as mock_config,
        patch("tavily.TavilyClient", return_value=mock_client),
    ):
        mock_config.TAVILY_API_KEY = "stub"
        results = await search("query")

    assert results[0]["url"] == "https://example.com/path"

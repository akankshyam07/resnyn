"""Tests for server.py — the MCP surface makes no model calls."""

from unittest.mock import MagicMock, patch


def test_model_backed_tools_are_removed():
    import server

    assert not hasattr(server, "research_and_write")
    assert not hasattr(server, "preview_research_plan")


def test_doctor_reports_no_model_checks(tmp_path):
    import server

    mock_memory = MagicMock()
    mock_memory._collection.count.return_value = 2
    with (
        patch("server.ResearchMemory", return_value=mock_memory),
        patch("server.config") as mock_config,
    ):
        mock_config.TAVILY_API_KEY = ""
        mock_config.FIRECRAWL_API_KEY = "stub"
        mock_config.YOUTUBE_API_KEY = ""
        mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)
        result = server.doctor()

    assert set(result) == {"checks", "ready"}
    assert set(result["checks"]) == {"tavily", "firecrawl", "youtube", "memory", "output_dir"}
    assert result["checks"]["tavily"].startswith("skipped")
    assert result["checks"]["memory"] == "ok — 2 past runs found"
    assert result["ready"] is True

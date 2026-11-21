"""Tests for server.py — the MCP surface makes no model calls."""

import importlib
import sys
from unittest.mock import MagicMock, patch


def test_model_backed_tools_are_removed():
    from resnyn import server

    assert not hasattr(server, "research_and_write")
    assert not hasattr(server, "preview_research_plan")


def test_doctor_reports_no_model_checks(tmp_path):
    from resnyn import server

    mock_memory = MagicMock()
    mock_memory._collection.count.return_value = 2
    with (
        patch("resnyn.server._extra_installed", return_value=True),
        patch("resnyn.memory.store.ResearchMemory", return_value=mock_memory),
        patch("resnyn.server.config") as mock_config,
    ):
        mock_config.TAVILY_API_KEY = ""
        mock_config.FIRECRAWL_API_KEY = "stub"
        mock_config.YOUTUBE_API_KEY = ""
        mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)
        result = server.doctor()

    assert set(result) == {"checks", "extras", "ready"}
    assert set(result["checks"]) == {"tavily", "firecrawl", "youtube", "memory", "output_dir",
                                     "fetch_cache"}
    assert set(result["extras"]) == {"search", "video", "docx", "notion", "diagrams", "memory",
                                  "pdf", "extract"}
    assert result["checks"]["tavily"].startswith("skipped")
    assert result["checks"]["memory"] == "ok — 2 past runs found"
    assert result["ready"] is True


def test_server_runs_without_chromadb(tmp_path):
    """Core-only installs have no chromadb: the server still imports and doctor is ready."""
    with patch.dict(sys.modules, {"chromadb": None}):
        sys.modules.pop("resnyn.server", None)
        server = importlib.import_module("resnyn.server")
        with patch("resnyn.server.config") as mock_config:
            mock_config.TAVILY_API_KEY = ""
            mock_config.FIRECRAWL_API_KEY = ""
            mock_config.YOUTUBE_API_KEY = ""
            mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)
            result = server.doctor()
        history = server.get_research_history()

    assert result["checks"]["memory"] == "skipped — install resnyn[memory]"
    assert result["extras"]["memory"] is False
    assert result["ready"] is True
    assert history == []


async def test_every_tool_declares_a_typed_output_schema():
    """Hosts get field names and types for each result, not a bare 'object'."""
    from fastmcp import Client

    from resnyn import server

    async with Client(server.mcp) as client:
        schemas = {t.name: t.outputSchema for t in await client.list_tools()}

    for name, schema in schemas.items():
        result = schema["properties"]["result"] if schema.get("x-fastmcp-wrap-result") else schema
        if name == "get_playbook":
            assert result == {"type": "string"}
            continue
        shape = result["items"] if result["type"] == "array" else result
        shape = schema.get("$defs", {}).get(shape.get("$ref", "").rsplit("/", 1)[-1], shape)
        assert shape.get("properties"), f"{name} has an untyped result"
        assert set(shape["required"]) == set(shape["properties"]), name
    assert schemas["record_verdict"]["properties"]["verdict"]["anyOf"][0]["enum"] == [
        "supported", "partial", "unsupported"]

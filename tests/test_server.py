"""Tests for server.py — up-front input validation."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _mock_ctx() -> MagicMock:
    """Return a minimal async-compatible FastMCP Context mock."""
    ctx = MagicMock()
    ctx.info = AsyncMock()
    ctx.report_progress = AsyncMock()
    return ctx


# ── research_and_write parameter validation ───────────────────────────────────

@pytest.mark.asyncio
async def test_invalid_depth_raises_value_error():
    from server import research_and_write

    with pytest.raises(ValueError, match="depth"):
        await research_and_write(prompt="test", ctx=_mock_ctx(), depth="ultrafast")


@pytest.mark.asyncio
async def test_invalid_output_format_raises_value_error():
    from server import research_and_write

    with pytest.raises(ValueError, match="output_format"):
        await research_and_write(prompt="test", ctx=_mock_ctx(), output_format="excel")


@pytest.mark.asyncio
async def test_invalid_output_destination_raises_value_error():
    from server import research_and_write

    with pytest.raises(ValueError, match="output_destination"):
        await research_and_write(prompt="test", ctx=_mock_ctx(), output_destination="ftp")


@pytest.mark.asyncio
async def test_invalid_doc_type_raises_value_error():
    from server import research_and_write

    with pytest.raises(ValueError, match="doc_type"):
        await research_and_write(prompt="test", ctx=_mock_ctx(), doc_type="memo")


@pytest.mark.asyncio
async def test_none_doc_type_is_accepted():
    """doc_type=None should not raise — it means 'infer from topic'."""
    mock_bundle = {
        "web_results": [], "deep_reads": [], "sources": [],
        "loops_run": 1, "inferred_doc_type": "research",
        "video_summaries": [], "model_knowledge": "",
        "unresolved_gaps": [],
        "warnings": [],
    }
    mock_output = {
        "summary": "test", "sources": [], "diagram_needed": False,
        "diagram_path": None, "diagram_type": None,
    }

    with (
        patch("server.executor.run_async", new=AsyncMock(return_value=mock_bundle)),
        patch("server.synthesize", return_value=mock_output),
        patch("server.write_document_async", new=AsyncMock(return_value=("/tmp/out.docx", []))),
    ):
        from server import research_and_write
        result = await research_and_write(prompt="test topic", ctx=_mock_ctx(), doc_type=None)

    assert "output_path" in result


@pytest.mark.asyncio
async def test_all_valid_params_accepted():
    """All combinations of valid enum values must not raise validation errors."""
    mock_bundle = {
        "web_results": [], "deep_reads": [], "sources": [],
        "loops_run": 1, "inferred_doc_type": "research",
        "video_summaries": [], "model_knowledge": "",
        "unresolved_gaps": [],
        "warnings": [],
    }
    mock_output = {
        "summary": "ok", "sources": [], "diagram_needed": False,
        "diagram_path": None, "diagram_type": None,
    }

    with (
        patch("server.executor.run_async", new=AsyncMock(return_value=mock_bundle)),
        patch("server.synthesize", return_value=mock_output),
        patch("server.write_document_async", new=AsyncMock(return_value=("/tmp/out.docx", []))),
    ):
        from server import research_and_write
        result = await research_and_write(
            prompt="test",
            ctx=_mock_ctx(),
            depth="quick",
            doc_type="architecture",
            output_format="md",
            output_destination="file",
        )

    assert result["warnings"] == []


# ── warnings passed through to response ──────────────────────────────────────

@pytest.mark.asyncio
async def test_document_warnings_included_in_response():
    mock_bundle = {
        "web_results": [], "deep_reads": [], "sources": [],
        "loops_run": 1, "inferred_doc_type": "research",
        "video_summaries": [], "model_knowledge": "",
        "unresolved_gaps": [],
        "warnings": [],
    }
    mock_output = {
        "summary": "ok", "sources": [], "diagram_needed": False,
        "diagram_path": None, "diagram_type": None,
    }

    with (
        patch("server.executor.run_async", new=AsyncMock(return_value=mock_bundle)),
        patch("server.synthesize", return_value=mock_output),
        patch("server.write_document_async", new=AsyncMock(
            return_value=("/tmp/out.docx", ["PDF failed, used docx"])
        )),
    ):
        from server import research_and_write
        result = await research_and_write(prompt="test", ctx=_mock_ctx())

    assert result["warnings"] == ["PDF failed, used docx"]

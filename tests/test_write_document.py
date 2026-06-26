"""Tests for tools/write_document.py — output safety and fallback behavior."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

_MINIMAL_OUTPUT = {
    "summary": "Test summary",
    "problem_statement": "Test problem",
    "target_users": ["developer"],
    "existing_solutions": [],
    "technical_approach": "Build it",
    "key_components": ["component-a"],
    "external_dependencies": ["dep-a"],
    "open_questions": [],
    "model_knowledge": "",
    "visual_insights": [],
    "diagram_needed": False,
    "diagram_type": None,
    "diagram_path": None,
    "sources": ["http://example.com"],
    "citations": [],
}


# ── section failure surfaced as warning ───────────────────────────────────────

@pytest.mark.asyncio
async def test_section_failure_collected_as_warning(tmp_path):
    """A failed section must appear in warnings, not silently become only placeholder text."""
    call_count = 0

    def _synthesize(instruction, context, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise RuntimeError("LLM quota exceeded")
        return "Section content"

    mock_smart = MagicMock()
    mock_smart.synthesize.side_effect = _synthesize

    sections = [
        {"name": "Intro", "instruction": "Write intro", "fields": ["summary"]},
        {"name": "Details", "instruction": "Write details", "fields": ["technical_approach"]},
    ]

    with patch("tools.write_document.config") as mock_config:
        mock_config.get_smart_provider.return_value = mock_smart
        mock_config.DEFAULT_DOC_TYPE = "research"
        from tools.write_document import _generate_all_sections
        contents, warnings = await _generate_all_sections(sections, _MINIMAL_OUTPUT, "")

    assert len(warnings) == 1
    assert "Intro" in warnings[0]
    assert contents[0]["content"] == "[Section generation failed]"
    assert contents[1]["content"] == "Section content"


# ── PDF fallback ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_pdf_failure_falls_back_to_docx_with_warning(tmp_path):
    """When PDF conversion fails, the function writes a docx and surfaces a warning."""
    mock_smart = MagicMock()
    mock_smart.synthesize.return_value = "section content"

    sections = [{"name": "Overview", "instruction": "Write overview", "fields": ["summary"]}]

    with (
        patch("tools.write_document.config") as mock_config,
        patch("tools.write_document._get_sections", return_value=sections),
        patch("tools.write_document._write_pdf", side_effect=RuntimeError("LibreOffice not installed")),
        patch("tools.write_document._write_docx"),
        patch("tools.write_document.asyncio.to_thread", side_effect=lambda fn, *a, **k: asyncio.coroutine(lambda: fn(*a, **k))()),
    ):
        mock_config.get_smart_provider.return_value = mock_smart
        mock_config.DEFAULT_DOC_TYPE = "research"
        mock_config.DEFAULT_OUTPUT_FORMAT = "pdf"
        mock_config.DEFAULT_OUTPUT_DESTINATION = "file"
        mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)

        from tools.write_document import write_document_async
        with patch("tools.write_document._generate_all_sections",
                   new=AsyncMock(return_value=(
                       [{"name": "Overview", "content": "content"}], []
                   ))):
            with patch("tools.write_document.asyncio.to_thread", new=AsyncMock(return_value="")):
                path, warnings = await write_document_async(
                    _MINIMAL_OUTPUT, "test topic",
                    doc_type="research",
                    output_format="pdf",
                    output_destination="file",
                )

    assert path.endswith(".docx")
    assert any("PDF" in w or "docx" in w for w in warnings)


# ── Notion partial success ────────────────────────────────────────────────────

def test_notion_partial_append_returns_warning():
    """If page creates but a later append batch fails, returns (url, warnings) not exception."""
    from tools.write_document import _write_notion

    mock_notion = MagicMock()
    mock_notion.pages.create.return_value = {"id": "page-id-1234"}
    mock_notion.blocks.children.append.side_effect = RuntimeError("Notion API overloaded")

    # Need > 100 blocks total: each section = 1 heading + 1 content = 2 blocks, so 51 sections = 102
    sections = [{"name": f"Section {i}", "content": "short content"} for i in range(51)]

    with (
        patch("tools.write_document.config") as mock_config,
        patch("notion_client.Client", return_value=mock_notion),
    ):
        mock_config.NOTION_API_KEY = "fake-key"
        # Must be a valid Notion ID format (32-char hex or hyphenated UUID).
        url, warnings = _write_notion(sections, "test topic", "0123456789abcdef0123456789abcdef")

    assert "notion.so" in url
    assert len(warnings) >= 1
    assert any("append" in w.lower() or "partial" in w.lower() for w in warnings)


def test_notion_raises_if_no_api_key():
    from tools.write_document import _write_notion

    with patch("tools.write_document.config") as mock_config:
        mock_config.NOTION_API_KEY = ""
        with pytest.raises(ValueError, match="NOTION_API_KEY"):
            _write_notion([], "topic", "parent")


def test_notion_rejects_invalid_parent_id():
    """A malformed parent ID must be rejected before any API call."""
    from tools.write_document import _write_notion

    with patch("tools.write_document.config") as mock_config:
        mock_config.NOTION_API_KEY = "fake-key"
        with pytest.raises(ValueError, match="Invalid notion_parent_id"):
            _write_notion([], "topic", "not-a-valid-id")


def test_notion_accepts_hyphenated_uuid_parent_id():
    """A hyphenated UUID parent ID is a valid Notion ID format."""
    from tools.write_document import _write_notion

    mock_notion = MagicMock()
    mock_notion.pages.create.return_value = {"id": "abc"}

    with (
        patch("tools.write_document.config") as mock_config,
        patch("notion_client.Client", return_value=mock_notion),
    ):
        mock_config.NOTION_API_KEY = "fake-key"
        url, warnings = _write_notion(
            [{"name": "S", "content": "c"}], "topic",
            "01234567-89ab-cdef-0123-456789abcdef",
        )
    assert "notion.so" in url


# ── _write_md / _write_docx smoke tests ──────────────────────────────────────

def test_write_md_creates_file(tmp_path):
    from tools.write_document import _write_md

    path = str(tmp_path / "out.md")
    _write_md([{"name": "Sec1", "content": "hello"}], path)
    content = open(path).read()
    assert "## Sec1" in content
    assert "hello" in content


def test_write_md_multiple_sections(tmp_path):
    from tools.write_document import _write_md

    path = str(tmp_path / "out.md")
    sections = [
        {"name": "First", "content": "content1"},
        {"name": "Second", "content": "content2"},
    ]
    _write_md(sections, path)
    content = open(path).read()
    assert "## First" in content
    assert "## Second" in content

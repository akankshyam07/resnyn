"""Tests for tools/write_document.py — rendering, input validation and fallback behavior."""

from unittest.mock import MagicMock, patch

import pytest

_SECTIONS = [{"name": "Overview", "content": "Host-written content."}]


# ── section validation ────────────────────────────────────────────────────────

@pytest.mark.parametrize("sections", [
    [],
    ["not a dict"],
    [{"name": "", "content": "x"}],
    [{"name": "Intro"}],
    [{"name": "Intro", "content": None}],
])
def test_validate_sections_rejects_malformed_input(sections):
    from resnyn.tools.write_document import _validate_sections

    with pytest.raises(ValueError, match="sections"):
        _validate_sections(sections)


@pytest.mark.asyncio
async def test_renders_given_sections_and_citations_verbatim(tmp_path):
    """Sections are written as given, in order, with a deterministic Citations section."""
    with patch("resnyn.tools.write_document.config") as mock_config:
        mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)
        from resnyn.tools.write_document import write_document_async
        path, warnings = await write_document_async(
            [{"name": "Intro", "content": "First."}, {"name": "Findings", "content": "Second."}],
            "test topic",
            doc_type="research",
            output_format="md",
            output_destination="file",
            citations=[{
                "claim": "Claim A",
                "source_url": "https://example.com/a",
                "source_title": "Page A",
            }],
        )

    assert path.endswith("test_topic_research.md")
    assert warnings == []
    content = open(path).read()
    assert content.index("## Intro") < content.index("## Findings") < content.index("## Citations")
    assert "First." in content and "Second." in content
    assert "- Claim A [Page A](https://example.com/a)" in content


# ── PDF fallback ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_pdf_failure_falls_back_to_docx_with_warning(tmp_path):
    """When PDF conversion fails, the function writes a docx and surfaces a warning."""
    with (
        patch("resnyn.tools.write_document.config") as mock_config,
        patch("resnyn.tools.write_document._write_pdf", side_effect=RuntimeError("LibreOffice not installed")),
        patch("resnyn.tools.write_document._write_docx"),
    ):
        mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)

        from resnyn.tools.write_document import write_document_async
        path, warnings = await write_document_async(
            _SECTIONS, "test topic",
            doc_type="research",
            output_format="pdf",
            output_destination="file",
        )

    assert path.endswith(".docx")
    assert any("PDF" in w or "docx" in w for w in warnings)


# ── Notion partial success ────────────────────────────────────────────────────

def test_notion_partial_append_returns_warning():
    """If page creates but a later append batch fails, returns (url, warnings) not exception."""
    from resnyn.tools.write_document import _write_notion

    mock_notion = MagicMock()
    mock_notion.pages.create.return_value = {"id": "page-id-1234"}
    mock_notion.blocks.children.append.side_effect = RuntimeError("Notion API overloaded")

    # Need > 100 blocks total: each section = 1 heading + 1 content = 2 blocks, so 51 sections = 102
    sections = [{"name": f"Section {i}", "content": "short content"} for i in range(51)]

    with (
        patch("resnyn.tools.write_document.config") as mock_config,
        patch("notion_client.Client", return_value=mock_notion),
    ):
        mock_config.NOTION_API_KEY = "fake-key"
        # Must be a valid Notion ID format (32-char hex or hyphenated UUID).
        url, warnings = _write_notion(sections, "test topic", "0123456789abcdef0123456789abcdef")

    assert "notion.so" in url
    assert len(warnings) >= 1
    assert any("append" in w.lower() or "partial" in w.lower() for w in warnings)


def test_notion_raises_if_no_api_key():
    from resnyn.tools.write_document import _write_notion

    with patch("resnyn.tools.write_document.config") as mock_config:
        mock_config.NOTION_API_KEY = ""
        with pytest.raises(ValueError, match="NOTION_API_KEY"):
            _write_notion([], "topic", "parent")


def test_notion_rejects_invalid_parent_id():
    """A malformed parent ID must be rejected before any API call."""
    from resnyn.tools.write_document import _write_notion

    with patch("resnyn.tools.write_document.config") as mock_config:
        mock_config.NOTION_API_KEY = "fake-key"
        with pytest.raises(ValueError, match="Invalid notion_parent_id"):
            _write_notion([], "topic", "not-a-valid-id")


def test_notion_accepts_hyphenated_uuid_parent_id():
    """A hyphenated UUID parent ID is a valid Notion ID format."""
    from resnyn.tools.write_document import _write_notion

    mock_notion = MagicMock()
    mock_notion.pages.create.return_value = {"id": "abc"}

    with (
        patch("resnyn.tools.write_document.config") as mock_config,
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
    from resnyn.tools.write_document import _write_md

    path = str(tmp_path / "out.md")
    _write_md([{"name": "Sec1", "content": "hello"}], path)
    content = open(path).read()
    assert "## Sec1" in content
    assert "hello" in content


def test_write_md_multiple_sections(tmp_path):
    from resnyn.tools.write_document import _write_md

    path = str(tmp_path / "out.md")
    sections = [
        {"name": "First", "content": "content1"},
        {"name": "Second", "content": "content2"},
    ]
    _write_md(sections, path)
    content = open(path).read()
    assert "## First" in content
    assert "## Second" in content

"""Document renderer — writes host-written sections to docx / md / pdf / Notion. No model calls."""

import asyncio
import logging
import os
import re
import subprocess
import time

import config
from agent.schemas import Citation, Section

logger = logging.getLogger(__name__)

# ── helpers ───────────────────────────────────────────────────────────────────

def _topic_slug(topic: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", topic.lower())
    return slug[:40].strip("_")


# Notion page IDs are 32 hex chars, optionally hyphenated into UUID form.
_NOTION_ID_RE = re.compile(
    r"^[0-9a-fA-F]{32}$|^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _validate_sections(sections: list[Section]) -> list[Section]:
    """Reject anything that isn't a non-empty list of {name, content} string pairs."""
    if not sections:
        raise ValueError("sections must be a non-empty list of {name, content} objects")
    clean: list[Section] = []
    for i, s in enumerate(sections):
        if not isinstance(s, dict):
            raise ValueError(f"sections[{i}] must be an object with 'name' and 'content'")
        name, content = s.get("name"), s.get("content")
        if not isinstance(name, str) or not name.strip() or not isinstance(content, str):
            raise ValueError(f"sections[{i}] needs a non-empty string 'name' and a string 'content'")
        clean.append({"name": name.strip(), "content": content})
    return clean


# ── format writers ────────────────────────────────────────────────────────────

def _write_md(sections_content: list[dict], output_path: str) -> None:
    sections: list[str] = []
    for s in sections_content:
        sections.append(f"## {s['name']}\n\n{s['content'].strip()}")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write("\n\n".join(sections) + "\n")


def _write_docx(sections_content: list[dict], output_path: str, diagram_path: str) -> None:
    from docx import Document
    from docx.shared import Inches

    doc = Document()
    for s in sections_content:
        doc.add_heading(s["name"], level=2)
        if diagram_path and s == sections_content[0] and os.path.exists(diagram_path):
            try:
                doc.add_picture(diagram_path, width=Inches(6))
            except Exception as exc:
                logger.warning("write_document: failed to embed diagram: %s", exc)
        doc.add_paragraph(s["content"])

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)


def _write_pdf(sections_content: list[dict], output_path: str, diagram_path: str) -> str:
    """Write docx first, convert to PDF via LibreOffice. Returns final path."""
    docx_path = output_path.replace(".pdf", ".docx")
    _write_docx(sections_content, docx_path, diagram_path)

    output_dir = os.path.dirname(output_path)
    try:
        result = subprocess.run(
            ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", output_dir, docx_path],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr[:300])
        pdf_path = docx_path.replace(".docx", ".pdf")
        if os.path.exists(pdf_path):
            return pdf_path
        raise RuntimeError(f"LibreOffice ran but PDF not found at {pdf_path}")
    except FileNotFoundError:
        raise RuntimeError(
            "LibreOffice is required for PDF export. "
            "Install it with: brew install --cask libreoffice (macOS) "
            "or apt install libreoffice (Linux)"
        )


def _write_notion(
    sections_content: list[dict],
    topic: str,
    notion_parent_id: str,
) -> tuple[str, list[str]]:
    """Create a Notion page with sections as heading+paragraph blocks.

    Returns (page_url, warnings). If page creation succeeds but some append batches
    fail, warnings will contain the partial-failure details and the URL is still returned.
    """
    if not config.NOTION_API_KEY:
        raise ValueError(
            "NOTION_API_KEY is not set. Add it to your .env file to use Notion output."
        )
    if not _NOTION_ID_RE.match(notion_parent_id.strip()):
        raise ValueError(
            "Invalid notion_parent_id: expected a 32-character hex ID or a hyphenated "
            "UUID. Check the parent page ID copied from Notion."
        )
    from notion_client import Client

    notion = Client(auth=config.NOTION_API_KEY)
    warnings: list[str] = []

    children: list[dict] = []
    for s in sections_content:
        children.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": s["name"][:2000]}}]
            },
        })
        text = s["content"]
        for chunk_start in range(0, len(text), 2000):
            children.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": text[chunk_start:chunk_start + 2000]}}]
                },
            })

    response = notion.pages.create(
        parent={"page_id": notion_parent_id},
        properties={"title": {"title": [{"type": "text", "text": {"content": topic}}]}},
        children=children[:100],
    )
    page_id = response["id"]
    page_url = f"https://www.notion.so/{page_id.replace('-', '')}"

    _MAX_NOTION_BATCHES = 500  # 50,000 blocks — a hard guardrail against runaway API calls
    remaining = children[100:]
    batch_num = 1
    block_cursor = 100
    while remaining:
        if batch_num > _MAX_NOTION_BATCHES:
            blocks_lost = len(remaining)
            msg = (
                f"Notion document hit the {_MAX_NOTION_BATCHES}-batch safety cap; "
                f"{blocks_lost} block(s) from position {block_cursor} were not written"
            )
            logger.warning("write_document: %s", msg)
            warnings.append(msg)
            break
        chunk, remaining = remaining[:100], remaining[100:]
        last_exc: Exception | None = None
        for delay in (0.0, 1.0, 4.0):
            if delay:
                time.sleep(delay)
            try:
                notion.blocks.children.append(block_id=page_id, children=chunk)
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
        if last_exc is not None:
            blocks_lost = len(chunk) + len(remaining)
            msg = (
                f"Notion append batch {batch_num} failed after retries "
                f"(blocks {block_cursor}–{block_cursor + blocks_lost} not written): {last_exc}"
            )
            logger.error("write_document: %s", msg)
            warnings.append(msg)
            break
        block_cursor += len(chunk)
        batch_num += 1

    return page_url, warnings


# ── public interface ──────────────────────────────────────────────────────────

async def write_document_async(
    sections: list[Section],
    topic: str,
    doc_type: str | None = None,
    output_format: str | None = None,
    output_destination: str | None = None,
    notion_parent_id: str | None = None,
    citations: list[Citation] | None = None,
    diagram_path: str = "",
) -> tuple[str, list[str]]:
    """
    Async entry point — use from FastMCP or any async context.

    Renders the given sections in order; nothing is generated. doc_type only labels the
    output filename. citations, if given, become a final deterministic "Citations"
    section. diagram_path, if it exists, is embedded in the first docx/pdf section.

    Returns (output_path_or_url, warnings).
    warnings is a list of non-fatal issues (PDF-to-docx fallback, partial Notion writes).
    """
    sections_content = _validate_sections(sections)
    doc_type = doc_type or config.DEFAULT_DOC_TYPE
    output_format = output_format or config.DEFAULT_OUTPUT_FORMAT
    output_destination = output_destination or config.DEFAULT_OUTPUT_DESTINATION
    warnings: list[str] = []

    logger.info(
        "write_document: topic=%r doc_type=%s format=%s destination=%s sections=%d",
        topic[:60], doc_type, output_format, output_destination, len(sections_content),
    )

    if citations:
        citation_lines = "\n".join(
            f"- {c['claim']} [{c.get('source_title') or c['source_url']}]({c['source_url']})"
            for c in citations
        )
        sections_content.append({"name": "Citations", "content": citation_lines})

    slug = _topic_slug(topic)
    output_dir = os.path.abspath(config.DEFAULT_OUTPUT_DIR)
    os.makedirs(output_dir, exist_ok=True)

    if output_destination == "notion":
        parent_id = notion_parent_id or os.getenv("NOTION_PARENT_ID", "")
        if not parent_id:
            raise ValueError(
                "Notion destination requires notion_parent_id parameter or NOTION_PARENT_ID env var"
            )
        url, notion_warnings = await asyncio.to_thread(
            _write_notion, sections_content, topic, parent_id
        )
        warnings.extend(notion_warnings)
        logger.info("write_document: written to Notion: %s", url)
        return url, warnings

    if output_format == "md":
        path = os.path.join(output_dir, f"{slug}_{doc_type}.md")
        _write_md(sections_content, path)
    elif output_format == "pdf":
        path = os.path.join(output_dir, f"{slug}_{doc_type}.pdf")
        try:
            path = _write_pdf(sections_content, path, diagram_path)
        except RuntimeError as exc:
            fallback_path = os.path.join(output_dir, f"{slug}_{doc_type}.docx")
            logger.warning("write_document: PDF failed (%s), falling back to docx", exc)
            warnings.append(f"PDF export failed ({exc}); document written as .docx instead")
            _write_docx(sections_content, fallback_path, diagram_path)
            path = fallback_path
    else:
        path = os.path.join(output_dir, f"{slug}_{doc_type}.docx")
        _write_docx(sections_content, path, diagram_path)

    logger.info("write_document: written to %s", path)
    return path, warnings


def write_document(
    sections: list[Section],
    topic: str,
    doc_type: str | None = None,
    output_format: str | None = None,
    output_destination: str | None = None,
    notion_parent_id: str | None = None,
    citations: list[Citation] | None = None,
    diagram_path: str = "",
) -> tuple[str, list[str]]:
    """
    Sync entry point for scripts.
    Safe to call from both sync and async contexts via nest_asyncio.
    Returns (output_path_or_url, warnings).
    """
    try:
        asyncio.get_running_loop()
        import nest_asyncio
        nest_asyncio.apply()
    except RuntimeError:
        pass

    return asyncio.run(write_document_async(
        sections, topic, doc_type, output_format, output_destination, notion_parent_id,
        citations, diagram_path,
    ))

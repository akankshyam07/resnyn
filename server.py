"""FastMCP server — exposes research_and_write() and get_research_history() as MCP tools."""

import asyncio
import logging
from typing import Any

from fastmcp import FastMCP

import config
from agent import executor
from agent.synthesizer import synthesize
from memory.store import ResearchMemory
from tools.write_document import write_document_async

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

mcp = FastMCP("research-mcp")

_VALID_DEPTHS = {"quick", "deep", "exhaustive"}
_VALID_FORMATS = {"md", "docx", "pdf"}
_VALID_DESTINATIONS = {"file", "notion"}
_VALID_DOC_TYPES = {
    "research", "prd", "architecture", "security", "frontend_spec", "feature_ticket",
}


@mcp.tool()
async def research_and_write(
    prompt: str,
    depth: str = config.DEFAULT_DEPTH,
    doc_type: str | None = None,
    output_format: str = config.DEFAULT_OUTPUT_FORMAT,
    output_destination: str = config.DEFAULT_OUTPUT_DESTINATION,
    notion_parent_id: str | None = None,
) -> dict[str, Any]:
    """
    Research a topic and produce a structured document.

    Runs the full pipeline autonomously:
    memory search → query planning → iterative web/knowledge/video research →
    synthesis → diagram generation → document writing.

    Args:
        prompt: The research topic or question.
        depth: Research depth — "quick" (1 loop, ~$0.08), "deep" (3 loops, ~$0.15),
               or "exhaustive" (5 loops, ~$0.25). Defaults to config DEFAULT_DEPTH.
        doc_type: Output template — "research" | "prd" | "architecture" | "security" |
                  "frontend_spec" | "feature_ticket". Inferred from topic if omitted.
        output_format: "md" | "docx" | "pdf". Defaults to config DEFAULT_OUTPUT_FORMAT.
        output_destination: "file" | "notion". Defaults to config DEFAULT_OUTPUT_DESTINATION.
        notion_parent_id: Notion parent page ID. Required only when output_destination="notion".

    Returns:
        {
            "output_path": str,     # absolute file path, or Notion page URL
            "summary": str,         # 2-3 sentence TL;DR of the research
            "sources_count": int,   # number of sources consulted
            "diagram_path": str,    # absolute PNG path, or "" if no diagram generated
        }
    """
    # Validate all enum-style parameters up front so callers get a clear error immediately.
    if depth not in _VALID_DEPTHS:
        raise ValueError(
            f"Invalid depth {depth!r}. Must be one of: {', '.join(sorted(_VALID_DEPTHS))}"
        )
    if output_format not in _VALID_FORMATS:
        raise ValueError(
            f"Invalid output_format {output_format!r}. Must be one of: {', '.join(sorted(_VALID_FORMATS))}"
        )
    if output_destination not in _VALID_DESTINATIONS:
        raise ValueError(
            f"Invalid output_destination {output_destination!r}. Must be one of: {', '.join(sorted(_VALID_DESTINATIONS))}"
        )
    if doc_type is not None and doc_type not in _VALID_DOC_TYPES:
        raise ValueError(
            f"Invalid doc_type {doc_type!r}. Must be one of: {', '.join(sorted(_VALID_DOC_TYPES))}"
        )

    # Keep the prompt body out of INFO logs (it may contain sensitive research topics);
    # log only non-sensitive parameters at INFO and the prompt itself at DEBUG.
    logger.info("research_and_write: depth=%s doc_type=%s format=%s", depth, doc_type, output_format)
    logger.debug("research_and_write: prompt=%r", prompt[:200])

    # 1. Research loop — executor handles: memory search, planner, iterative web/knowledge/video
    bundle = await executor.run_async(prompt, depth)
    logger.info(
        "research_and_write: bundle collected — web=%d deep=%d sources=%d",
        len(bundle.get("web_results", [])),
        len(bundle.get("deep_reads", [])),
        len(bundle.get("sources", [])),
    )

    # 2. Synthesize raw bundle → ResearchOutput (sync LLM call → run in thread)
    #    synthesize() auto-saves the output to ChromaDB memory before returning
    output = await asyncio.to_thread(synthesize, bundle, prompt)
    logger.info(
        "research_and_write: synthesized — diagram_needed=%s doc_type_inferred=%s",
        output.get("diagram_needed"),
        output.get("doc_type", "n/a"),
    )

    # 3. Generate diagram + write document (fully async)
    # Resolve doc_type: caller's explicit choice > planner's inference > config default
    resolved_doc_type = doc_type or bundle.get("inferred_doc_type") or config.DEFAULT_DOC_TYPE
    path, doc_warnings = await write_document_async(
        output,
        topic=prompt,
        doc_type=resolved_doc_type,
        output_format=output_format,
        output_destination=output_destination,
        notion_parent_id=notion_parent_id,
    )
    logger.info("research_and_write: document written to %s", path)
    all_warnings = bundle.get("warnings", []) + doc_warnings
    if all_warnings:
        logger.warning("research_and_write: %d warning(s): %s", len(all_warnings), all_warnings)

    return {
        "output_path": path,
        "summary": output.get("summary", ""),
        "sources_count": len(output.get("sources", [])),
        "diagram_path": output.get("diagram_path") or "",
        "loops_run": bundle.get("loops_run", 0),
        "warnings": all_warnings,
    }


@mcp.tool()
def get_research_history(n: int = 10) -> list[dict[str, Any]]:
    """
    Return the n most recent past research topics from memory.

    Useful for reviewing what has already been researched before starting a new run,
    or for finding a prior result to build on.

    Args:
        n: How many entries to return (default 10, max meaningful value ~100).

    Returns:
        List of {"topic": str, "timestamp": str, "summary": str} dicts, newest first.
        Returns an empty list if memory is empty.
    """
    memory = ResearchMemory()
    return memory.list_recent(n)


if __name__ == "__main__":
    mcp.run()

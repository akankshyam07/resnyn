"""ChromaDB wrapper — save and semantically search past research outputs."""

import json
import logging
import os
import uuid
from datetime import datetime, timezone

from resnyn import config
from resnyn.agent.schemas import ResearchOutput
from resnyn.tools.url_safety import safe_source_url

logger = logging.getLogger(__name__)

_LIST_FIELDS = {
    "target_users", "existing_solutions", "key_components",
    "external_dependencies", "open_questions", "visual_insights", "sources", "citations",
}
_STR_FIELDS = {"summary", "problem_statement", "technical_approach", "model_knowledge"}

_VALID_DIAGRAM_TYPES = {"architecture", "flow", "component_tree", "concept_map", "sequence"}


def _validate_output(data: dict) -> ResearchOutput:
    """Check required keys; coerce bad shapes to safe defaults rather than crashing."""
    required = _LIST_FIELDS | _STR_FIELDS | {"diagram_needed", "diagram_type", "diagram_path"}
    # citations was added later — tolerate older sidecars without it
    missing = (required - {"citations"}) - data.keys()
    if missing:
        raise ValueError(f"ResearchOutput missing keys: {missing}")
    if "citations" not in data:
        data["citations"] = []

    # Coerce null list/str fields
    for field in _LIST_FIELDS:
        if data[field] is None:
            data[field] = []
    for field in _STR_FIELDS:
        if data[field] is None:
            data[field] = ""

    # diagram_type: must be one of the allowed values or None
    if data["diagram_type"] is not None and data["diagram_type"] not in _VALID_DIAGRAM_TYPES:
        logger.warning(
            "ResearchMemory: unknown diagram_type %r, disabling diagram", data["diagram_type"]
        )
        data["diagram_type"] = None
        data["diagram_needed"] = False

    # existing_solutions: each item must be a dict with the expected string keys
    coerced: list[dict] = []
    for item in data["existing_solutions"]:
        if isinstance(item, dict):
            coerced.append({
                "name": str(item.get("name", "")),
                "what_it_does": str(item.get("what_it_does", "")),
                "gaps": str(item.get("gaps", "")),
            })
        else:
            logger.warning("ResearchMemory: skipping malformed existing_solutions item: %r", item)
    data["existing_solutions"] = coerced

    # sources: must be a list of non-empty strings
    data["sources"] = [safe_source_url(str(s)) for s in data["sources"] if s]

    # citations: each item must have claim, source_url, source_title as strings.
    # Drop any citation whose source_url is not in the validated sources list.
    valid_sources: set[str] = set(data["sources"])
    clean_citations: list[dict] = []
    for item in data.get("citations", []):
        if not isinstance(item, dict):
            logger.warning("ResearchMemory: skipping malformed citation: %r", item)
            continue
        url = safe_source_url(str(item.get("source_url", "")).strip())
        claim = str(item.get("claim", "")).strip()
        title = str(item.get("source_title", "")).strip()
        if not claim or not url:
            continue
        if url not in valid_sources:
            logger.warning("ResearchMemory: citation URL not in sources, dropping: %r", url)
            continue
        clean_citations.append({"claim": claim, "source_url": url, "source_title": title})
    data["citations"] = clean_citations

    return data


class ResearchMemory:
    """Persistent semantic store for research outputs using ChromaDB."""

    def __init__(self) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("Research memory needs: pip install 'resnyn[memory]'") from exc
        os.makedirs(config.MEMORY_DIR, exist_ok=True)
        # Memory holds research content in plaintext on disk — restrict to the owner.
        try:
            os.chmod(config.MEMORY_DIR, 0o700)
        except OSError as exc:
            logger.debug("ResearchMemory: could not chmod %s: %s", config.MEMORY_DIR, exc)
        self._client = chromadb.PersistentClient(path=config.MEMORY_DIR)
        self._collection = self._client.get_or_create_collection(
            name="research_outputs",
            metadata={"hnsw:space": "cosine"},
        )
        logger.debug("ResearchMemory initialised at %s", config.MEMORY_DIR)

    # ── public API ────────────────────────────────────────────────────────────

    def save(self, output: ResearchOutput, topic: str) -> None:
        """Embed and persist a ResearchOutput so future runs can recall it."""
        timestamp = datetime.now(timezone.utc).isoformat()
        doc_id = uuid.uuid4().hex

        # ChromaDB embeds this text for semantic similarity search
        searchable_text = self._build_searchable_text(topic, output)

        # ChromaDB metadata values must be primitive types — store lists as JSON strings
        self._collection.add(
            documents=[searchable_text],
            metadatas=[{
                "topic": topic,
                "timestamp": timestamp,
                "sources": json.dumps(output.get("sources", [])),
                "key_components": json.dumps(output.get("key_components", [])),
            }],
            ids=[doc_id],
        )

        # Full ResearchOutput can exceed ChromaDB metadata size limits — sidecar file
        sidecar_path = os.path.join(config.MEMORY_DIR, f"{doc_id}.json")
        with open(sidecar_path, "w", encoding="utf-8") as fh:
            json.dump(
                {"output": output, "topic": topic, "timestamp": timestamp},
                fh,
                indent=2,
                ensure_ascii=False,
            )
        try:
            os.chmod(sidecar_path, 0o600)
        except OSError as exc:
            logger.debug("ResearchMemory: could not chmod %s: %s", sidecar_path, exc)

        logger.info("ResearchMemory.save topic=%r id=%s", topic, doc_id)

    def search(self, query: str, n: int = 3) -> list[ResearchOutput]:
        """Return up to n past ResearchOutputs most semantically similar to query.

        Returns [] on any error — memory is optional context and must never abort a research run.
        """
        logger.debug("ResearchMemory.search query=%r n=%d", query, n)
        try:
            count = self._collection.count()
            if count == 0:
                logger.debug("ResearchMemory.search: collection is empty")
                return []

            results = self._collection.query(
                query_texts=[query],
                n_results=min(n, count),
            )

            # Re-validate each sidecar before trusting it. A malformed or tampered file on
            # disk must not hand a bad-shaped output to the caller.
            outputs: list[ResearchOutput] = []
            for doc_id in results["ids"][0]:
                sidecar_path = os.path.join(config.MEMORY_DIR, f"{doc_id}.json")
                if os.path.exists(sidecar_path):
                    with open(sidecar_path, encoding="utf-8") as fh:
                        data = json.load(fh)
                    try:
                        outputs.append(_validate_output(data["output"]))
                    except (ValueError, KeyError, TypeError) as exc:
                        logger.warning(
                            "ResearchMemory: skipping invalid sidecar id=%s: %s", doc_id, exc
                        )
                else:
                    logger.warning("ResearchMemory: sidecar missing for id=%s", doc_id)

            logger.debug("ResearchMemory.search returning %d results", len(outputs))
            return outputs
        except Exception as exc:
            logger.error(
                "ResearchMemory.search error (continuing without past context): %s", exc
            )
            return []

    def count(self) -> int:
        """Return total number of stored research outputs."""
        return self._collection.count()

    def list_recent(self, n: int = 20) -> list[dict]:
        """Return up to n most recent research topics, newest first."""
        n = min(max(n, 1), 200)
        try:
            if self._collection.count() == 0:
                return []
            result = self._collection.get(include=["metadatas"])
            entries = []
            for doc_id, meta in zip(result["ids"], result["metadatas"]):
                summary = ""
                sidecar_path = os.path.join(config.MEMORY_DIR, f"{doc_id}.json")
                if os.path.exists(sidecar_path):
                    try:
                        with open(sidecar_path, encoding="utf-8") as fh:
                            data = json.load(fh)
                        summary = data.get("output", {}).get("summary", "")[:200]
                    except Exception:
                        pass
                entries.append({
                    "topic": meta.get("topic", ""),
                    "timestamp": meta.get("timestamp", ""),
                    "summary": summary,
                })
            entries.sort(key=lambda e: e["timestamp"], reverse=True)
            return entries[:n]
        except Exception as exc:
            logger.warning("ResearchMemory.list_recent error: %s", exc)
            return []

    # ── internals ─────────────────────────────────────────────────────────────

    @staticmethod
    def _build_searchable_text(topic: str, output: ResearchOutput) -> str:
        """Combine topic + key fields into the text ChromaDB will embed."""
        parts = [topic]
        if summary := output.get("summary"):
            parts.append(summary)
        if problem := output.get("problem_statement"):
            parts.append(problem)
        if components := output.get("key_components"):
            parts.append(" ".join(components))
        return "\n".join(parts)

"""Tests for memory/store.py — ChromaDB failure handling."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

if TYPE_CHECKING:
    from resnyn.memory.store import ResearchMemory


def _make_memory(mock_collection: MagicMock) -> ResearchMemory:
    """Build a ResearchMemory with a mocked ChromaDB collection."""
    from resnyn.memory.store import ResearchMemory

    m = ResearchMemory.__new__(ResearchMemory)
    m._collection = mock_collection
    return m


# ── search() returns [] on failure ────────────────────────────────────────────

def test_search_returns_empty_on_chromadb_error():
    col = MagicMock()
    col.count.return_value = 5
    col.query.side_effect = RuntimeError("ChromaDB is unavailable")

    m = _make_memory(col)
    result = m.search("some query")

    assert result == [], "search() must return [] instead of raising on ChromaDB error"


def test_search_returns_empty_when_collection_is_empty():
    col = MagicMock()
    col.count.return_value = 0

    m = _make_memory(col)
    result = m.search("anything")

    assert result == []
    col.query.assert_not_called()


def test_search_returns_empty_on_count_error():
    col = MagicMock()
    col.count.side_effect = RuntimeError("cannot connect")

    m = _make_memory(col)
    result = m.search("query")

    assert result == []


def test_search_skips_missing_sidecar(tmp_path):
    """IDs returned by ChromaDB but with no sidecar file are silently skipped."""
    col = MagicMock()
    col.count.return_value = 1
    col.query.return_value = {"ids": [["abc123"]]}

    from resnyn.memory.store import ResearchMemory
    m = ResearchMemory.__new__(ResearchMemory)
    m._collection = col

    from resnyn import config
    with patch.object(config, "MEMORY_DIR", str(tmp_path)):
        result = m.search("query")

    assert result == []


# ── list_recent() is tolerant ─────────────────────────────────────────────────

def test_list_recent_returns_empty_on_error():
    col = MagicMock()
    col.count.return_value = 3
    col.get.side_effect = RuntimeError("broken")

    m = _make_memory(col)
    result = m.list_recent(5)

    assert result == []


def test_list_recent_empty_collection():
    col = MagicMock()
    col.count.return_value = 0

    m = _make_memory(col)
    result = m.list_recent()

    assert result == []


# ── save() still works ────────────────────────────────────────────────────────

def test_save_calls_collection_add(tmp_path):
    col = MagicMock()

    from resnyn.memory.store import ResearchMemory
    m = ResearchMemory.__new__(ResearchMemory)
    m._collection = col

    from resnyn import config
    with patch.object(config, "MEMORY_DIR", str(tmp_path)):
        m.save(
            {"summary": "test summary", "sources": ["http://example.com"], "key_components": []},
            topic="test topic",
        )

    col.add.assert_called_once()
    call_kwargs = col.add.call_args.kwargs
    assert len(call_kwargs["documents"]) == 1
    assert "test topic" in call_kwargs["documents"][0]

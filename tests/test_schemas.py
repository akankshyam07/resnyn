"""Tests for agent/schemas.py TypedDicts and memory sidecar citation validation."""


# ── TypedDict shapes ──────────────────────────────────────────────────────────

def test_citation_fields():
    from resnyn.agent.schemas import Citation
    c: Citation = {
        "claim": "Some factual statement",
        "source_url": "https://example.com",
        "source_title": "Example Page",
    }
    assert c["claim"] == "Some factual statement"
    assert c["source_url"] == "https://example.com"


def test_research_output_has_citations_field():
    from resnyn.agent.schemas import ResearchOutput
    output: ResearchOutput = {
        "summary": "s",
        "problem_statement": "p",
        "target_users": [],
        "existing_solutions": [],
        "technical_approach": "t",
        "key_components": [],
        "external_dependencies": [],
        "open_questions": [],
        "model_knowledge": "",
        "visual_insights": [],
        "diagram_needed": False,
        "diagram_type": None,
        "diagram_path": None,
        "sources": [],
        "citations": [],
    }
    assert "citations" in output
    assert output["citations"] == []


def test_section_fields():
    from resnyn.agent.schemas import Section
    s: Section = {"name": "Overview", "content": "Host-written prose."}
    assert s["name"] == "Overview"


def test_write_result_fields():
    from resnyn.agent.schemas import WriteResult
    r: WriteResult = {"path": "/tmp/out.md", "warnings": []}
    assert r["path"] == "/tmp/out.md"


# ── citation validation on memory sidecars ───────────────────────────────────

def _minimal_data(**overrides) -> dict:
    """Return a minimal valid ResearchOutput dict for _validate_output testing."""
    base = {
        "summary": "summary",
        "problem_statement": "problem",
        "target_users": [],
        "existing_solutions": [],
        "technical_approach": "approach",
        "key_components": [],
        "external_dependencies": [],
        "open_questions": [],
        "model_knowledge": "",
        "visual_insights": [],
        "diagram_needed": False,
        "diagram_type": None,
        "diagram_path": None,
        "sources": ["https://example.com/a", "https://example.com/b"],
        "citations": [],
    }
    base.update(overrides)
    return base


def test_validate_output_accepts_valid_citations():
    from resnyn.memory.store import _validate_output
    data = _minimal_data(citations=[
        {"claim": "Fact A", "source_url": "https://example.com/a", "source_title": "Page A"},
    ])
    result = _validate_output(data)
    assert len(result["citations"]) == 1
    assert result["citations"][0]["claim"] == "Fact A"


def test_validate_output_strips_secret_url_parts_from_sources_and_citations():
    from resnyn.memory.store import _validate_output

    data = _minimal_data(
        sources=["https://user:pass@example.com/a?token=secret#frag"],
        citations=[
            {
                "claim": "Fact A",
                "source_url": "https://example.com/a?token=secret#frag",
                "source_title": "Page A",
            },
        ],
    )

    result = _validate_output(data)

    assert result["sources"] == ["https://example.com/a"]
    assert result["citations"][0]["source_url"] == "https://example.com/a"


def test_validate_output_drops_citation_with_unknown_url():
    """A citation whose source_url is not in sources must be silently dropped."""
    from resnyn.memory.store import _validate_output
    data = _minimal_data(citations=[
        {"claim": "Valid", "source_url": "https://example.com/a", "source_title": "A"},
        {"claim": "Hallucinated", "source_url": "https://hallucinated.com/x", "source_title": "X"},
    ])
    result = _validate_output(data)
    assert len(result["citations"]) == 1
    assert result["citations"][0]["source_url"] == "https://example.com/a"


def test_validate_output_drops_citation_with_empty_claim():
    from resnyn.memory.store import _validate_output
    data = _minimal_data(citations=[
        {"claim": "", "source_url": "https://example.com/a", "source_title": "A"},
        {"claim": "Real claim", "source_url": "https://example.com/b", "source_title": "B"},
    ])
    result = _validate_output(data)
    assert len(result["citations"]) == 1
    assert result["citations"][0]["claim"] == "Real claim"


def test_validate_output_drops_malformed_citation():
    """A non-dict citation entry must be silently dropped."""
    from resnyn.memory.store import _validate_output
    data = _minimal_data(citations=["not a dict", 42])
    result = _validate_output(data)
    assert result["citations"] == []


def test_validate_output_tolerates_missing_citations_field():
    """citations is new — old responses that omit it must not raise."""
    from resnyn.memory.store import _validate_output
    data = _minimal_data()
    del data["citations"]
    result = _validate_output(data)
    assert result["citations"] == []


def test_validate_output_coerces_null_citations_to_empty_list():
    from resnyn.memory.store import _validate_output
    data = _minimal_data(citations=None)
    result = _validate_output(data)
    assert result["citations"] == []

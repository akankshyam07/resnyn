"""Tests for agent/schemas.py TypedDicts and synthesizer citation validation."""



# ── TypedDict shapes ──────────────────────────────────────────────────────────

def test_research_plan_fields():
    from agent.schemas import ResearchPlan
    plan: ResearchPlan = {
        "initial_queries": ["q1"],
        "doc_type": "research",
        "video_needed": False,
        "video_queries": [],
        "model_knowledge_topics": [],
        "focus_areas": [],
    }
    assert plan["doc_type"] == "research"
    assert plan["video_needed"] is False


def test_gap_analysis_fields():
    from agent.schemas import GapAnalysis
    gap: GapAnalysis = {
        "gaps_found": ["gap1"],
        "follow_up_queries": ["q1"],
        "satisfied": True,
    }
    assert gap["satisfied"] is True


def test_raw_bundle_fields():
    from agent.schemas import RawBundle
    bundle: RawBundle = {
        "web_results": [],
        "deep_reads": [],
        "model_knowledge": "",
        "video_summaries": [],
        "sources": [],
        "loops_run": 1,
        "inferred_doc_type": "research",
        "warnings": [],
    }
    assert bundle["loops_run"] == 1
    assert bundle["warnings"] == []


def test_citation_fields():
    from agent.schemas import Citation
    c: Citation = {
        "claim": "Some factual statement",
        "source_url": "https://example.com",
        "source_title": "Example Page",
    }
    assert c["claim"] == "Some factual statement"
    assert c["source_url"] == "https://example.com"


def test_research_output_has_citations_field():
    from agent.schemas import ResearchOutput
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


def test_write_result_fields():
    from agent.schemas import WriteResult
    r: WriteResult = {"path": "/tmp/out.md", "warnings": []}
    assert r["path"] == "/tmp/out.md"


# ── citation validation in synthesizer ───────────────────────────────────────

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
    from agent.synthesizer import _validate_output
    data = _minimal_data(citations=[
        {"claim": "Fact A", "source_url": "https://example.com/a", "source_title": "Page A"},
    ])
    result = _validate_output(data)
    assert len(result["citations"]) == 1
    assert result["citations"][0]["claim"] == "Fact A"


def test_validate_output_drops_citation_with_unknown_url():
    """A citation whose source_url is not in sources must be silently dropped."""
    from agent.synthesizer import _validate_output
    data = _minimal_data(citations=[
        {"claim": "Valid", "source_url": "https://example.com/a", "source_title": "A"},
        {"claim": "Hallucinated", "source_url": "https://hallucinated.com/x", "source_title": "X"},
    ])
    result = _validate_output(data)
    assert len(result["citations"]) == 1
    assert result["citations"][0]["source_url"] == "https://example.com/a"


def test_validate_output_drops_citation_with_empty_claim():
    from agent.synthesizer import _validate_output
    data = _minimal_data(citations=[
        {"claim": "", "source_url": "https://example.com/a", "source_title": "A"},
        {"claim": "Real claim", "source_url": "https://example.com/b", "source_title": "B"},
    ])
    result = _validate_output(data)
    assert len(result["citations"]) == 1
    assert result["citations"][0]["claim"] == "Real claim"


def test_validate_output_drops_malformed_citation():
    """A non-dict citation entry must be silently dropped."""
    from agent.synthesizer import _validate_output
    data = _minimal_data(citations=["not a dict", 42])
    result = _validate_output(data)
    assert result["citations"] == []


def test_validate_output_tolerates_missing_citations_field():
    """citations is new — old responses that omit it must not raise."""
    from agent.synthesizer import _validate_output
    data = _minimal_data()
    del data["citations"]
    result = _validate_output(data)
    assert result["citations"] == []


def test_validate_output_coerces_null_citations_to_empty_list():
    from agent.synthesizer import _validate_output
    data = _minimal_data(citations=None)
    result = _validate_output(data)
    assert result["citations"] == []

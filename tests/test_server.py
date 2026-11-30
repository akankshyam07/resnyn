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
                                     "runs_dir", "fetch_cache", "skill"}
    assert set(result["extras"]) == {"search", "video", "docx", "notion", "diagrams", "memory",
                                  "pdf", "extract"}
    assert result["checks"]["tavily"].startswith("skipped")
    assert result["checks"]["memory"] == "ok — 2 past runs found"
    assert result["checks"]["runs_dir"].endswith("(0 runs)")
    assert result["checks"]["skill"] == server._SKILL_CHECKS[server.SKILL_SERVING]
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
    from tests.conftest import _output_schema

    async with Client(server.mcp) as client:
        schemas = {t.name: _output_schema(t) for t in await client.list_tools()}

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


HOST_GUIDES = ("src/resnyn/skills/resnyn-research/SKILL.md", "src/resnyn/skills/codex-AGENTS.md")


async def test_host_guides_name_only_real_tools_and_every_playbook():
    """The Claude Code skill and the Codex snippet can't drift from the tool surface."""
    import re
    from pathlib import Path

    from fastmcp import Client

    from resnyn import server
    from resnyn.runs.playbooks import PLAYBOOKS
    from resnyn.runs.profiles import PROFILES

    async with Client(server.mcp) as client:
        tools = {t.name for t in await client.list_tools()}
        prompts = {p.name for p in await client.list_prompts()}
    assert prompts == set(PLAYBOOKS)

    allowed = (tools | set(PLAYBOOKS) | set(PROFILES)
               | {"resnyn", "run_id", "constraints", "resnyn_mcp", "profile", "none"})
    for guide in HOST_GUIDES:
        text = Path(guide).read_text(encoding="utf-8")
        named = {n.replace("-", "_") for n in re.findall(r"`([a-z][a-z_-]+)`", text)}
        assert named <= allowed, f"{guide} names unknown tools: {named - allowed}"
        assert set(PLAYBOOKS) <= named, guide
        assert {"start_run", "add_claim", "record_verdict", "finish_run"} <= named, guide


def test_skill_frontmatter_is_loadable():
    """Claude Code needs a name matching the folder and a description to trigger on."""
    from pathlib import Path

    head = Path(HOST_GUIDES[0]).read_text(encoding="utf-8").split("---")[1]
    fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
    assert fields["name"] == "resnyn-research"
    assert 50 < len(fields["description"]) <= 1024


async def test_skill_is_served_over_mcp():
    """A host that reads skills from MCP servers gets the installed skill, byte for byte."""
    from pathlib import Path

    from fastmcp import Client

    from resnyn import server

    assert server.SKILL_SERVING in ("extension", "resources")
    async with Client(server.mcp) as client:
        listed = {str(r.uri) for r in await client.list_resources()}
        contents = await client.read_resource("skill://resnyn-research/SKILL.md")
    assert "skill://resnyn-research/SKILL.md" in listed
    assert contents[0].text == Path(HOST_GUIDES[0]).read_text(encoding="utf-8")


async def test_survey_playbook_is_served_with_the_protocol(tmp_path):
    from fastmcp import Client

    from resnyn import server
    from tests.conftest import call

    async with Client(server.mcp) as client:
        started = await call(client, "start_run", {"question": "What vector DBs exist?",
                                                   "playbook": "survey"})
        prompt = await client.get_prompt("survey", {"question": "What vector DBs exist?"})
    assert "breadth-first survey" in started["playbook"]
    assert "check_sufficiency" in started["playbook"]
    assert 'playbook="survey"' in prompt.messages[0].content.text


def test_doctor_skill_check_covers_every_serving_mode(tmp_path):
    """Each way _serve_skill can end has a doctor line, and none of them blocks ready."""
    from resnyn import server

    for mode in ("extension", "resources", "none"):
        with (
            patch.object(server, "SKILL_SERVING", mode),
            patch.object(server, "config") as mock_config,
        ):
            mock_config.TAVILY_API_KEY = ""
            mock_config.FIRECRAWL_API_KEY = ""
            mock_config.YOUTUBE_API_KEY = ""
            mock_config.DEFAULT_OUTPUT_DIR = str(tmp_path)
            result = server.doctor()
        assert result["checks"]["skill"] == server._SKILL_CHECKS[mode]
        assert result["ready"] is True

"""Shared fixtures."""

import pytest


@pytest.fixture(autouse=True)
def isolated_fetch_cache(tmp_path, monkeypatch):
    """Keep every test out of the user's real fetch cache and runs, and online by default."""
    from resnyn import config

    monkeypatch.setattr(config, "CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(config, "RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setattr(config, "CACHE_MAX_AGE_HOURS", 24.0)
    monkeypatch.setattr(config, "OFFLINE", False)
    return tmp_path / "cache"


def _output_schema(tool) -> dict:
    """A listed tool's output schema; MCP SDK 2 (fastmcp 4) renamed outputSchema to output_schema."""
    return getattr(tool, "output_schema", None) or tool.outputSchema


async def call(client, name: str, args: dict):
    """Call a tool through an MCP client, check the result against its outputSchema, return it."""
    import jsonschema

    schema = next(_output_schema(t) for t in await client.list_tools() if t.name == name)
    content = (await client.call_tool(name, args)).structured_content
    jsonschema.validate(content, schema)
    return content["result"] if schema.get("x-fastmcp-wrap-result") else content

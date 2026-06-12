"""Tests for agent/json_utils.py — JSON parsing and retry logic."""

import pytest

from agent.json_utils import ParseError, parse_json, parse_json_with_retry

# ── parse_json ────────────────────────────────────────────────────────────────

def test_parse_json_valid():
    result = parse_json('{"key": "value", "num": 42}')
    assert result == {"key": "value", "num": 42}


def test_parse_json_strips_json_fence():
    raw = "```json\n{\"key\": \"value\"}\n```"
    result = parse_json(raw)
    assert result == {"key": "value"}


def test_parse_json_strips_plain_fence():
    raw = "```\n{\"key\": \"value\"}\n```"
    result = parse_json(raw)
    assert result == {"key": "value"}


def test_parse_json_strips_whitespace():
    raw = "  \n  {\"key\": \"value\"}  \n  "
    result = parse_json(raw)
    assert result == {"key": "value"}


def test_parse_json_invalid_raises_parse_error():
    with pytest.raises(ParseError, match="Invalid JSON"):
        parse_json("this is not json")


def test_parse_json_non_dict_raises_parse_error():
    with pytest.raises(ParseError, match="Expected a JSON object"):
        parse_json('["a", "b", "c"]')


def test_parse_json_context_in_error():
    with pytest.raises(ParseError, match="my_context"):
        parse_json("bad json", context="my_context")


def test_parse_json_nested_object():
    raw = '{"outer": {"inner": [1, 2, 3]}}'
    result = parse_json(raw)
    assert result["outer"]["inner"] == [1, 2, 3]


# ── parse_json_with_retry ─────────────────────────────────────────────────────

def test_parse_json_with_retry_succeeds_on_first():
    calls = []

    def retry_fn():
        calls.append(1)
        return '{"retry": true}'

    result = parse_json_with_retry('{"first": true}', retry_fn=retry_fn)
    assert result == {"first": True}
    assert calls == [], "retry_fn should not be called if first attempt succeeds"


def test_parse_json_with_retry_calls_retry_on_first_failure():
    def retry_fn() -> str:
        return '{"from_retry": true}'

    result = parse_json_with_retry("not json", retry_fn=retry_fn)
    assert result == {"from_retry": True}


def test_parse_json_with_retry_raises_when_both_fail():
    with pytest.raises(ParseError, match="JSON parse failed after retry"):
        parse_json_with_retry(
            "bad",
            retry_fn=lambda: "also bad",
            context="test_ctx",
        )


def test_parse_json_with_retry_fence_stripped_on_first():
    result = parse_json_with_retry(
        "```json\n{\"fenced\": true}\n```",
        retry_fn=lambda: "{}",
    )
    assert result == {"fenced": True}

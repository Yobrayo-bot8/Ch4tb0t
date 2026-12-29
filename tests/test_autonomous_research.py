import pytest

from autonomous_research import _json_object, TOOLS


def test_agent_json_parser_accepts_plain_json():
    assert _json_object('{"done": true, "tool_calls": []}')["done"] is True


def test_agent_json_parser_accepts_markdown_fence():
    result = _json_object('```json\n{"done": false, "tool_calls": []}\n```')
    assert result["done"] is False


def test_agent_json_parser_rejects_non_object():
    with pytest.raises(ValueError):
        _json_object('["not", "an", "object"]')


def test_dynamic_toolbelt_has_public_discovery_and_retrieval():
    assert {"search_web", "search_academic", "search_video", "open_url", "follow_links"} <= set(TOOLS)

import pytest

from autonomous_research import _json_object, _search_query, TOOLS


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


def test_search_query_accepts_common_argument_aliases():
    assert _search_query({"query": "Python Django"}) == "Python Django"
    assert _search_query({"search_query": "Python Flask"}) == "Python Flask"
    assert _search_query({"q": "Python FastAPI"}) == "Python FastAPI"


def test_search_query_rejects_missing_query():
    with pytest.raises(ValueError, match="query is mandatory"):
        _search_query({})

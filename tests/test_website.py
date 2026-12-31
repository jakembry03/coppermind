import httpx
import pytest

from coppermind.tools import website
from coppermind.tools.base import ToolError


def fake_get_returning(status_code, body, captured=None):
    """Build a stand-in for httpx.get that returns a canned response."""

    def fake_get(url, headers, timeout):
        if captured is not None:
            captured.update(url=url, headers=headers)
        request = httpx.Request("GET", url)
        return httpx.Response(status_code, json=body, request=request)

    return fake_get


def test_get_thoughts_returns_the_response_text(monkeypatch):
    body = {"count": 1, "results": [{"id": 7, "type": "review", "title": "Spider-Man"}]}
    captured = {}
    monkeypatch.setattr(website.httpx, "get", fake_get_returning(200, body, captured))

    result = website.get_thoughts()

    assert isinstance(result, str)
    assert "Spider-Man" in result
    assert captured["headers"] == {"Accept": "application/json"}
    assert captured["url"].endswith("/thoughts/")


@pytest.mark.parametrize(
    ("arguments", "ending"),
    [
        ({"kind": "posts"}, "/thoughts/posts/"),
        ({"kind": "reviews", "id": 7}, "/thoughts/reviews/7/"),
    ],
)
def test_get_thoughts_builds_the_url_with_a_trailing_slash(monkeypatch, arguments, ending):
    captured = {}
    monkeypatch.setattr(website.httpx, "get", fake_get_returning(200, {}, captured))

    website.get_thoughts(**arguments)

    assert captured["url"].endswith(ending)


def test_get_thoughts_refuses_an_id_without_a_kind():
    with pytest.raises(ToolError):
        website.get_thoughts(id=7)


def test_get_thoughts_schema_tells_the_model_about_kind_and_id():
    tool = next(t for t in website.website_tools() if t.name == "get_thoughts")

    assert set(tool.parameters["properties"]) == {"kind", "id"}

import httpx

from coppermind.tools import website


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
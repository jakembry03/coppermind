import json
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

from coppermind import llm
from coppermind.config import Settings
from coppermind.llm import ChatReply
from coppermind.usage import Usage

TEST_SETTINGS = Settings(
    base_url="http://localhost:11434/v1", 
    model="qwen3:4b-instruct", 
    timeout=5.0,
    notes_dir=Path("sandbox/notes"),
    context_window=4096,
)
USER_MESSAGE = [{"role": "user", "content": "What is the capital of Spain?"}]


def fake_post_returning(status_code, body, captured=None):
    """Build a stand-in for httpx.post that returns a canned response."""

    def fake_post(url, json, timeout):
        if captured is not None:
            captured.update(url=url, json=json)
        request = httpx.Request("POST", url)
        return httpx.Response(status_code, json=body, request=request)

    return fake_post


def test_chat_returns_assistant_message(monkeypatch):
    body = {"choices": [{"message": {"role": "assistant", "content": "Madrid."}}]}
    monkeypatch.setattr(llm.httpx, "post", fake_post_returning(200, body))

    reply = llm.chat(USER_MESSAGE, settings=TEST_SETTINGS)

    assert reply == ChatReply(message={'role': 'assistant', 'content': 'Madrid.'}, usage=None)


def test_chat_sends_model_and_messages_to_the_right_url(monkeypatch):
    captured = {}
    body = {"choices": [{"message": {"role": "assistant", "content": "Madrid."}}]}
    monkeypatch.setattr(llm.httpx, "post", fake_post_returning(200, body, captured))

    llm.chat(USER_MESSAGE, settings=TEST_SETTINGS)

    assert captured["url"] == "http://localhost:11434/v1/chat/completions"
    assert captured["json"] == {"model": "qwen3:4b-instruct", "messages": USER_MESSAGE}


def test_chat_explains_when_server_is_down(monkeypatch):
    def fake_post(url, json, timeout):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(llm.httpx, "post", fake_post)

    with pytest.raises(llm.LLMError, match="Is Ollama running"):
        llm.chat(USER_MESSAGE, settings=TEST_SETTINGS)


def test_chat_reports_http_errors(monkeypatch):
    monkeypatch.setattr(llm.httpx, "post", fake_post_returning(404, {"error": "model not found"}))

    with pytest.raises(llm.LLMError, match="HTTP 404"):
        llm.chat(USER_MESSAGE, settings=TEST_SETTINGS)


def test_chat_rejects_unexpected_response_shape(monkeypatch):
    monkeypatch.setattr(llm.httpx, "post", fake_post_returning(200, {"unexpected": True}))

    with pytest.raises(llm.LLMError, match="couldn't read"):
        llm.chat(USER_MESSAGE, settings=TEST_SETTINGS)


def fake_stream_returning(chunks, status_code=200, done=True, captured=None):
    """Build a stand-in for httpx.stream that sends each chunk as a `data:` line."""
    lines = [f"data: {json.dumps(chunk)}" for chunk in chunks]
    if done:
        lines.append("data: [DONE]")

    @contextmanager
    def fake_stream(method, url, json, timeout):
        if captured is not None:
            captured.update(json)
        request = httpx.Request(method, url)
        yield httpx.Response(status_code, text="\n\n".join(lines), request=request)

    return fake_stream


def delta(**fields):
    return {"choices": [{"delta": fields}]}


def call_part(arguments, id=None, name=None):
    return {"index": 0, "id": id, "function": {"name": name, "arguments": arguments}}


def test_streaming_joins_the_text_and_reads_usage(monkeypatch):
    captured = {}
    chunks = [
        delta(role="assistant", content=""),
        delta(content="Mad"),
        delta(content="rid."),
        {"choices": [], "usage": {"prompt_tokens": 20, "completion_tokens": 3}},
    ]
    monkeypatch.setattr(llm.httpx, "stream", fake_stream_returning(chunks, captured=captured))
    ticks = []

    reply = llm.chat(USER_MESSAGE, settings=TEST_SETTINGS, on_token=lambda: ticks.append(1))

    assert reply == ChatReply({"role": "assistant", "content": "Madrid."}, Usage(20, 3))
    assert len(ticks) == 2
    assert captured["stream"] is True
    assert captured["stream_options"] == {"include_usage": True}


def test_streaming_joins_tool_calls_even_when_they_share_an_index(monkeypatch):
    chunks = [
        delta(tool_calls=[call_part("", id="a", name="read_file")]),
        delta(tool_calls=[call_part('{"path": ')]),
        delta(tool_calls=[call_part('"x.md"}')]),
        delta(tool_calls=[call_part("{}", id="b", name="list_files")]),
    ]
    monkeypatch.setattr(llm.httpx, "stream", fake_stream_returning(chunks))

    reply = llm.chat(USER_MESSAGE, settings=TEST_SETTINGS, on_token=lambda: None)

    calls = [(c["id"], c["function"]) for c in reply.message["tool_calls"]]
    assert calls == [
        ("a", {"name": "read_file", "arguments": '{"path": "x.md"}'}),
        ("b", {"name": "list_files", "arguments": "{}"}),
    ]


@pytest.mark.parametrize(
    ("fake", "message"),
    [
        (fake_stream_returning([], status_code=404), "HTTP 404"),
        (fake_stream_returning([{"error": "out of memory"}]), "out of memory"),
        (fake_stream_returning([delta(content="Mad")], done=False), "cut off"),
    ],
)
def test_streaming_failures_become_llm_errors(monkeypatch, fake, message):
    monkeypatch.setattr(llm.httpx, "stream", fake)

    with pytest.raises(llm.LLMError, match=message):
        llm.chat(USER_MESSAGE, settings=TEST_SETTINGS, on_token=lambda: None)

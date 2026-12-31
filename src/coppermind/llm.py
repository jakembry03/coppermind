"""
Client for the model server.

This is the only module that knows how to talk to the model. It speaks the OpenAI-Compatible
chat completions API, which Ollama, llama.cpp's server, and LM Studio all support, so changing
backends is a config change, not a rewrite.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from coppermind.config import Settings, load_settings
from coppermind.usage import Usage

Message = dict[str, Any]


class LLMError(Exception):
    """The model server couldn't be reached or returned something unusable."""


@dataclass(frozen=True)
class ChatReply:
    message: Message
    usage: Usage | None


def chat(
    messages: list[Message],
    tools: list[dict[str, Any]] | None = None,
    settings: Settings | None = None,
    on_token: Callable[[], None] | None = None,
) -> ChatReply:
    """
    Send a conversation to the model and return a ChatReply.

    Callers append reply.message to the conversation.

    The reply has the same shape as the messages sent in, e.g.
    {"role": "assistant", "content": "..."}, so callers can append it
    straight to the conversation.

    Pass on_token to stream the reply: it's called once for each piece that arrives
    (about one token each), so a caller can show progress. The return value is the same.
    """
    settings = settings or load_settings()

    payload: dict[str, Any] = {"model": settings.model, "messages": messages}
    if tools:
        payload["tools"] = tools

    url = f"{settings.base_url}/chat/completions"

    try:
        if on_token is None:
            response = httpx.post(url, json=payload, timeout=settings.timeout)
            response.raise_for_status()
            body = response.json()
            message = body["choices"][0]["message"]
            raw_usage = body.get("usage")
        else:
            message, raw_usage = _stream_chat(url, payload, settings.timeout, on_token)
    except httpx.ConnectError as exc:
        raise LLMError(
            f"Can't reach the model server at {settings.base_url}. Is Ollama running?"
        ) from exc
    except httpx.TimeoutException as exc:
        raise LLMError(
            f"The model server didn't respond within {settings.timeout:.0f} seconds."
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise LLMError(
            f"The model server returned HTTP {exc.response.status_code}: {exc.response.text[:200]}"
        ) from exc
    except httpx.TransportError as exc:
        raise LLMError(f"Lost the connection to the model server: {exc}") from exc
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LLMError("The model server returned a response Copper couldn't read.") from exc

    return ChatReply(message=message, usage=_read_usage(raw_usage))


def _read_usage(raw_usage: dict[str, Any] | None) -> Usage | None:
    """Turn the server's token counts into a Usage, or None if it didn't send them."""
    raw_usage = raw_usage or {}
    prompt_tokens = raw_usage.get("prompt_tokens")
    completion_tokens = raw_usage.get("completion_tokens")
    if prompt_tokens is None or completion_tokens is None:
        return None
    return Usage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens)


def _stream_chat(
    url: str, payload: dict[str, Any], timeout: float, on_token: Callable[[], None]
) -> tuple[Message, dict[str, Any] | None]:
    """
    Send a streaming request and join the pieces back into one message.

    The server sends lines like `data: {...}`, each holding a "delta" with the next bit of
    the message, and ends with `data: [DONE]`. include_usage asks it to send the exact token
    counts in a final chunk.
    """
    payload = {**payload, "stream": True, "stream_options": {"include_usage": True}}
    message: Message = {"role": "assistant", "content": ""}
    raw_usage = None
    finished = False

    with httpx.stream("POST", url, json=payload, timeout=timeout) as response:
        if response.is_error:
            response.read()  # a streamed body isn't loaded until asked for
        response.raise_for_status()

        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line.removeprefix("data:").strip()
            if data == "[DONE]":
                finished = True
                break

            chunk = json.loads(data)
            if "error" in chunk:
                raise LLMError(f"The model server reported an error: {chunk['error']}")
            raw_usage = chunk.get("usage") or raw_usage
            for choice in chunk.get("choices") or []:
                if _add_delta(message, choice.get("delta") or {}):
                    on_token()
                if choice.get("finish_reason"):
                    finished = True

    if not finished:
        raise LLMError("The model server's reply was cut off before it finished.")
    return message, raw_usage


def _add_delta(message: Message, delta: dict[str, Any]) -> bool:
    """Add one streamed piece to the message. Returns True if it held any new output."""
    added = False
    for key, value in delta.items():
        if key == "tool_calls":
            for part in value or []:
                _add_tool_call_part(message.setdefault("tool_calls", []), part)
                added = True
        elif key != "role" and isinstance(value, str) and value:
            # Usually "content", but thinking models also stream a "reasoning" field.
            message[key] = message.get(key, "") + value
            added = True
    return added


def _add_tool_call_part(calls: list[dict[str, Any]], part: dict[str, Any]) -> None:
    """
    Add a piece of a tool call, either starting a new call or extending the latest one.

    Ollama sends each call whole. Other servers send the id and name first, then the
    arguments a few characters at a time. A new id is what marks a new call, because some
    Ollama versions give every call the same index.
    """
    function = part.get("function") or {}
    call_id = part.get("id")
    if not calls or (call_id and call_id != calls[-1]["id"]):
        calls.append({
            "id": call_id or "",
            "type": "function",
            "function": {"name": function.get("name") or "", "arguments": ""},
        })
    calls[-1]["function"]["arguments"] += function.get("arguments") or ""

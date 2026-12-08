"""
Saves finished conversation turns as JSONL, to use later as training data.

Each line is one complete example in the chat format most fine-tuning tools read:
{"messages": [...], "tools": [...]} plus a few metadata fields. A line is written
after every turn that finishes, and it holds the *whole* conversation so far, so
every line can stand alone as a training example. To get one example per
conversation instead, keep only the last line for each "conversation_id".

Turns that fail are rolled back by the agent and never reach this file, so the
data never holds a half-finished exchange.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from coppermind import config
from coppermind.llm import Message


def transcript_file(now: datetime) -> Path:
    """One file per day, so old data is easy to find, check, or delete."""
    return config.TRANSCRIPTS_DIR / f"{now:%Y-%m-%d}.jsonl"


def append_turn(
    conversation_id: str,
    turn: int,
    model: str | None,
    messages: list[Message],
    tools: list[dict[str, Any]],
) -> None:
    """Append one line with the full conversation up to the latest reply."""
    now = datetime.now().astimezone()
    record = {
        "conversation_id": conversation_id,
        "turn": turn,
        "timestamp": now.isoformat(timespec="seconds"),
        "model": model,
        "messages": messages,
        "tools": tools,
    }
    path = transcript_file(now)
    path.parent.mkdir(parents=True, exist_ok=True)
    # ensure_ascii=False keeps non-English text readable in the file.
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")

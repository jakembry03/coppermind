"""
The agent loop: Copper calls the model, runs any tools it asks for, and repeats.

The model decides when it's finished by answering with text instead of tool
calls. Every tool request and result is a message in the history, so the model
sees what its tool returned on the next call.
"""

import inspect
import json
import logging
import uuid
from collections.abc import Callable

from coppermind import llm, transcripts
from coppermind.config import Settings
from coppermind.conversation import load_system_prompt
from coppermind.llm import ChatReply, Message
from coppermind.tools import tool_schemas
from coppermind.tools.base import Tool, ToolError
from coppermind.tools.core import load_memory
from coppermind.usage import ZERO, Usage

MAX_ITERATIONS = 10

# With no logging configured, Python still prints ERROR messages (and their
# tracebacks) to stderr, so a crashing tool is visible in the terminal.
logger = logging.getLogger(__name__)


def build_system_prompt() -> str:
    """The system prompt plus everything saved in long-term memory."""
    return load_system_prompt() + "\n## What you know about Jake:\n" + load_memory()


class AgentError(Exception):
    """The loop gave up: e.g. the model never stopped asking for tools"""

class Agent:

    def __init__(self, registry: dict[str, Tool], settings: Settings | None = None, system_prompt: str | None = None):
        self.settings = settings
        self.registry = registry
        self.active_groups: set[str] = {"core", "files", "website"}
        self.schemas = tool_schemas(registry, self.active_groups)
        # A fixed prompt (used by tests) is kept as-is. Otherwise the prompt is rebuilt
        # before every message, so facts saved with save_memory show up straight away.
        self.fixed_system_prompt = system_prompt
        self.messages: list[Message] = []
        # Every token used since Copper started. /clear doesn't reset it.
        self.session_usage = ZERO
        self.clear()

    def current_system_prompt(self) -> str:
        if self.fixed_system_prompt is not None:
            return self.fixed_system_prompt
        return build_system_prompt()

    def clear(self):
        """Forget the conversation, keeping only the system prompt"""
        self.messages = [{"role": "system", "content": self.current_system_prompt()}]
        # A fresh id per conversation, so its lines in the transcript can be grouped.
        self.conversation_id = uuid.uuid4().hex
        self.turn = 0
        # The latest turn, added up over all its model calls.
        self.last_usage: Usage | None = None
        # How much of the context window the conversation fills. This comes from the latest
        # call alone: each call resends the whole history, so adding calls would count it twice.
        self.context_used: int | None = None

    def send(self, message: str, on_progress: Callable[[int], None] | None = None) -> str:
        """Run one turn and return the reply.

        on_progress is called with the number of tokens the model has written so far this
        turn, each time that number changes.
        """
        # Re-read memory so anything saved earlier in the conversation is included.
        self.messages[0] = {"role": "system", "content": self.current_system_prompt()}
        start = len(self.messages)
        turn_usage = ZERO
        context_used = None
        try:
            self.messages.append({"role": "user", "content": message})

            for _ in range(MAX_ITERATIONS):
                reply = self.call_model(turn_usage.completion_tokens, on_progress)
                if reply.usage is not None:
                    turn_usage += reply.usage
                    self.session_usage += reply.usage
                    context_used = reply.usage.total
                assistant_message = reply.message
                self.messages.append(assistant_message)

                calls = assistant_message.get("tool_calls")
                if not calls:
                    self.turn += 1
                    # Only set once the turn finishes, because a failed turn is rolled back.
                    self.last_usage = turn_usage if turn_usage.total else None
                    self.context_used = context_used
                    self.save_transcript()
                    return assistant_message.get("content") or ""

                for call in calls:
                    result = self.run_tool_call(call)
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "content": result,
                    })

            raise AgentError(f"Copper gave up after {MAX_ITERATIONS} tool steps")
        except BaseException:
            del self.messages[start:]
            raise

    def call_model(
        self, tokens_so_far: int, on_progress: Callable[[int], None] | None
    ) -> ChatReply:
        """Call the model once, streaming the reply only if someone is watching progress."""
        if on_progress is None:
            return llm.chat(self.messages, tools=self.schemas, settings=self.settings)

        count = tokens_so_far

        def on_token():
            nonlocal count
            count += 1
            on_progress(count)

        reply = llm.chat(
            self.messages, tools=self.schemas, settings=self.settings, on_token=on_token
        )
        if reply.usage is not None:
            # Streamed pieces are only roughly one token each, so correct to the exact count.
            on_progress(tokens_so_far + reply.usage.completion_tokens)
        return reply

    def save_transcript(self):
        """Write the finished turn to the training-data log.

        A failed write only logs a warning: losing one line of training data
        must never cost the user their reply.
        """
        try:
            transcripts.append_turn(
                conversation_id=self.conversation_id,
                turn=self.turn,
                model=self.settings.model if self.settings else None,
                messages=self.messages,
                tools=self.schemas,
            )
        except (OSError, TypeError, ValueError) as error:
            logger.warning("Couldn't save the transcript: %s", error)

    def run_tool_call(self, call) -> str:
        name = call.get("function").get("name")
        raw_arguments = call.get("function").get("arguments")

        tool = self.registry.get(name)
        if tool is None:
            return f"Error: Unknown tool: {name}"

        if tool.group not in self.active_groups:
            return f"Error: {name} is in the '{tool.group}' group, which isn't loaded."

        if isinstance(raw_arguments, str):
            try:
                arguments = json.loads(raw_arguments)
            except json.JSONDecodeError:
                return "Error: tool arguments were not valid JSON"
        else:
            arguments = raw_arguments

        if not isinstance(arguments, dict):
            return "Error: tool arguments must be a JSON object."

        # Check the arguments before running, so a TypeError *inside* a tool
        # isn't mistaken for "the model sent the wrong arguments".
        try:
            inspect.signature(tool.function).bind(**arguments)
        except TypeError:
            return f"Error: wrong arguments for {name}"

        try:
            return tool.function(**arguments)
        except ToolError as error:
            return f"Error: {error}"
        except OSError as error:
            return f"Error: {error}"
        except Exception as error:
            # A bug or something no one planned for. The model gets a short message
            # so the conversation carries on; the full traceback goes to stderr for you.
            # Exception (not BaseException) lets Ctrl+C still interrupt a slow tool.
            logger.exception("Tool %s crashed", name)
            return f"Error: {name} failed unexpectedly ({type(error).__name__}: {error})"


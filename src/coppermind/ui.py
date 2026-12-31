"""How Copper looks in the terminal.

This module only draws things and reads keystrokes. It never decides what
happens next: cli.py owns the loop, the commands, and error handling.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.cursor_shapes import CursorShape
from prompt_toolkit.formatted_text import HTML
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from coppermind.usage import Usage

COPPER = "#b87333"
PATINA = "#4a9e8e"  # verdigris, the green copper turns as it ages

PROMPT = HTML(f'<style fg="{COPPER}"><b>&gt;</b></style> ')
TOOLBAR = " /clear • /quit"

# Created once so they last for the whole session. Rich looks up
# sys.stdout / sys.stderr each time it prints, so pytest's capsys still
# captures the output.
console = Console()
error_console = Console(stderr=True)

# Made on first use, not at import: building a PromptSession needs a real
# terminal, which tests and piped runs don't have. Reusing one session
# keeps the up-arrow history.
_session: PromptSession | None = None


def bracer() -> Text:
    """The logo: a copper bracer seen from slightly above, studded with patina."""
    art = Text(style=COPPER)
    art.append(" ▄▄▀▀▀▀▀▀▄▄\n")
    art.append("█▄        ▄█\n")
    art.append("█ ▀▀▀▀▀▀▀▀ █\n")
    art.append("█  ")
    art.append("◆ ◆ ◆ ◆", style=PATINA)
    art.append(" █\n")
    art.append(" ▀▀▄▄▄▄▄▄▀▀")
    return art


def short_path(path: Path) -> str:
    """Shorten a path inside the home folder to start with ~. Others are unchanged."""
    home = Path.home()
    if path == home:
        return "~"
    if path.is_relative_to(home):
        return f"~/{path.relative_to(home).as_posix()}"
    return str(path)


def usage_line(
    last: Usage | None, context_used: int | None, context_window: int, session: Usage
) -> str:
    """Describe token usage in one line, leaving out any part that isn't known yet.

    `last` is the latest turn, `context_used` is how many tokens the conversation
    fills now, and `session` is the running total since Copper started.
    """
    parts = []
    if last is not None:
        parts.append(f"last {last.prompt_tokens:,} in · {last.completion_tokens:,} out")
    if context_used is not None:
        percent = context_used / context_window
        parts.append(f"context {context_used:,}/{context_window:,} ({percent:.0%})")
    if session.total > 0:
        parts.append(f"session {session.total:,}")
    return " │ ".join(parts) or "no token usage yet"


def show_banner(model: str, version: str, folder: Path, greeting: str = "") -> None:
    """Print the logo panel once at startup. Everything else scrolls below it."""
    info = Text()
    info.append("Copper\n", style=f"bold {COPPER}")
    info.append(f"v{version}\n", style="dim")
    info.append(f"{model}\n", style="dim")
    info.append(short_path(folder), style="dim")
    if greeting:
        info.append(f"\n\n{greeting}")

    grid = Table.grid(padding=(0, 2))
    grid.add_row(bracer(), info)
    console.print(Panel(grid, box=box.ROUNDED, border_style=COPPER))


def read_input(usage: str = "") -> str:
    """Read one line from the user, with whitespace trimmed.

    `usage` is a usage_line() to show in the toolbar below the input.

    Ctrl+C raises KeyboardInterrupt and Ctrl+D raises EOFError. They are
    left for the caller to handle, because quitting is the caller's decision.
    """
    global _session
    if _session is None:
        # A blinking line ("beam") cursor instead of the terminal's default block.
        _session = PromptSession(cursor=CursorShape.BLINKING_BEAM)
    toolbar = f"{TOOLBAR} │ {usage}" if usage else TOOLBAR
    return _session.prompt(PROMPT, bottom_toolbar=toolbar).strip()


class Progress:
    """The text beside the spinner: "Copper is thinking... (12s · ↓ 85 tokens)".

    Rich calls __rich__ on every animation frame, so the seconds keep ticking even
    while no tokens are arriving.
    """

    def __init__(self) -> None:
        self.started = time.monotonic()
        self.tokens = 0

    def update(self, tokens: int) -> None:
        self.tokens = tokens

    def __rich__(self) -> Text:
        details = [f"{time.monotonic() - self.started:.0f}s"]
        if self.tokens:
            details.append(f"↓ {self.tokens:,} tokens")
        details.append("ctrl+c to interrupt")
        return Text.assemble("Copper is thinking... ", (f"({' · '.join(details)})", "dim"))


@contextmanager
def thinking() -> Iterator[Progress]:
    """A live spinner to use as `with ui.thinking() as progress: ...` while Copper works."""
    progress = Progress()
    with console.status(progress, spinner="dots"):
        yield progress


def show_reply(text: str) -> None:
    """Print Copper's reply after a copper bullet."""
    # Build a Text instead of using markup, so square brackets in the
    # model's reply (like "[1]" or "[link]") aren't read as Rich styles.
    console.print(Text.assemble(("● ", COPPER), text))


def show_error(message: str) -> None:
    """Print an error to stderr."""
    error_console.print(Text.assemble(("● ", "bold red"), f"Error: {message}"))


def show_info(message: str) -> None:
    """Print a dim status line, e.g. after /clear."""
    console.print(Text(message, style="dim"))

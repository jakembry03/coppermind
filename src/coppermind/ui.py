"""How Copper looks in the terminal.

This module only draws things and reads keystrokes. It never decides what
happens next: cli.py owns the loop, the commands, and error handling.
"""

from prompt_toolkit import PromptSession
from prompt_toolkit.cursor_shapes import CursorShape
from prompt_toolkit.formatted_text import HTML
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.status import Status
from rich.table import Table
from rich.text import Text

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


def show_header(version: str, model: str, greeting: str) -> None:
    """Print the logo panel once at startup. Everything else scrolls below it."""
    info = Text()
    info.append("Copper\n", style=f"bold {COPPER}")
    info.append(f"v{version}\n", style="dim")
    info.append(f"{model}\n\n", style="dim")
    info.append(greeting)

    grid = Table.grid(padding=(0, 2))
    grid.add_row(bracer(), info)
    console.print(Panel(grid, box=box.ROUNDED, border_style=COPPER))


def read_input() -> str:
    """Read one line from the user, with whitespace trimmed.

    Ctrl+C raises KeyboardInterrupt and Ctrl+D raises EOFError. They are
    left for the caller to handle, because quitting is the caller's decision.
    """
    global _session
    if _session is None:
        # A blinking line ("beam") cursor instead of the terminal's default block.
        _session = PromptSession(cursor=CursorShape.BLINKING_BEAM)
    return _session.prompt(PROMPT, bottom_toolbar=TOOLBAR).strip()


def thinking() -> Status:
    """A spinner to use as `with ui.thinking(): ...` while Copper works."""
    return console.status("Copper is thinking...", spinner="dots")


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

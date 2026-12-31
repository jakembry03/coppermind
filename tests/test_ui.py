from pathlib import Path

from rich.console import Console

from coppermind import ui
from coppermind.usage import ZERO, Usage


def test_usage_line_before_any_usage():
    assert ui.usage_line(None, None, 4096, ZERO) == "no token usage yet"


def test_usage_line_shows_last_turn_context_and_session():
    line = ui.usage_line(Usage(1210, 110), 1320, 4096, Usage(3000, 402))

    assert line == "last 1,210 in · 110 out │ context 1,320/4,096 (32%) │ session 3,402"


def test_usage_line_after_clear_keeps_the_session_total():
    assert ui.usage_line(None, None, 4096, Usage(100, 10)) == "session 110"


def test_short_path_uses_tilde_for_home():
    home = Path.home()
    assert ui.short_path(home) == "~"
    assert ui.short_path(home / "Code" / "copper") == "~/Code/copper"


def test_short_path_leaves_other_paths_alone():
    outside = Path("/opt/somewhere")
    assert ui.short_path(outside) == str(outside)


def test_banner_shows_name_version_model_and_folder(monkeypatch):
    recorder = Console(record=True, width=80)
    monkeypatch.setattr(ui, "console", recorder)

    ui.show_banner("qwen3:4b-instruct", "0.1.0", Path.home() / "projects")

    text = recorder.export_text()
    assert "Copper" in text
    assert "v0.1.0" in text
    assert "qwen3:4b-instruct" in text
    assert "~/projects" in text


def test_messages_with_brackets_print_as_typed(monkeypatch):
    recorder = Console(record=True, width=80)
    monkeypatch.setattr(ui, "console", recorder)

    ui.show_reply("see [bold] and [/path]")

    assert "see [bold] and [/path]" in recorder.export_text()


def test_progress_shows_tokens_once_some_arrive():
    progress = ui.Progress()
    assert progress.__rich__().plain == "Copper is thinking... (0s · ctrl+c to interrupt)"

    progress.update(1250)

    assert "↓ 1,250 tokens" in progress.__rich__().plain

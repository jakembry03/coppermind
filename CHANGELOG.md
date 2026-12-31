# Changelog

All notable changes to Copper are recorded here, newest first.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Everything up to
2026-12-31 was reconstructed from the git history. Dates are when each change was committed.

## [Unreleased]

## [0.2.0] - 2026-12-31

Copper becomes an agent: it can use tools, remember facts, and has a proper terminal interface.

### Added

- This changelog. (2026-12-31)
- Live token usage in the chat: the spinner shows elapsed time and tokens written so far, and the
  bar under the prompt shows the last message, how full the context window is, and the session
  total. Replies are now streamed from the model server to make this possible. (2026-12-31)
- The startup header shows the notes folder. (2026-12-31)
- Transcripts: every finished turn is saved to `~/.copper/transcripts/` as JSONL, to use later as
  training data. (2026-12-07)
- A terminal interface for the chat, with a logo header, a spinner, colored replies, and input
  history. (2026-12-06)
- `get_projects` tool, which fetches all projects from krushcomics.com or a single one by id.
  (2026-12-06)
- `get_thoughts` tool, which fetches posts and reviews from krushcomics.com. Written 2026-11-20 and
  made available to the model 2026-12-05. It gained `kind` and `id` filters on 2026-12-08.
- `COPPER_CONTEXT_WINDOW` setting, and token counts read from the model server's replies.
  (2026-11-24)
- `list_files` and `list_folders` can list any folder on the computer when given an absolute path,
  and stop after 500 entries. (2026-11-24)
- `copy_folders` and `move_folder` tools. (2026-11-05)
- `create_folder` tool. (2026-11-01)
- `save_memory` tool and long-term memory, which is included in the system prompt. (2026-11-01)
- `copy_file` and `move_file` tools. (2026-10-29)
- `create_file`, `delete_file`, and `list_folders` tools. (2026-10-28)
- `write_to_file` and `append_to_file` tools. (2026-10-27)
- `get_current_datetime` tool. (2026-10-25)
- The agent loop: Copper calls the model, runs the tools it asks for, and repeats until it answers
  in text, up to 10 rounds. (2026-10-23)
- `list_files` and `read_file` tools, limited to the notes folder. (2026-10-23)

### Changed

- In the chat, `COPPER_TIMEOUT` limits the wait between pieces of a reply, not the whole reply.
  (2026-12-31)
- Copper is now built with Claude Code, and the README and `CLAUDE.md` say so. (2026-12-31)
- The default model is `qwen3.5:9b`, replacing `qwen3:4b-instruct`. (2026-12-08)
- Copy and move tools follow `cp`/`mv` rules, never overwrite anything, and refuse to put a folder
  inside itself. (2026-11-24)
- Memory moved out of the repo to `~/.copper/memory.md`, and is re-read before every message so new
  facts are used right away. (2026-11-24)
- File tools report paths the way they were given, and write tools report a character count
  instead of repeating the content. (2026-11-24)
- Tools are split into groups under `tools/`, replacing the single `tools.py`. (2026-11-01)
- `copper` and `copper -p` use the agent with tools instead of the chat-only `Conversation`.
  (2026-10-25)

### Removed

- The `COPPER_NOTES_DIR` setting. The notes folder is always `sandbox/notes` in the repo.
  (2026-11-24)
- `PLAN.md`, the original milestone plan. (2026-10-28)

### Fixed

- Fetching a single thought by id failed because the URL was missing its trailing slash.
  (2026-12-31)
- `pytest` stopped before running any tests because of missing token-usage helpers. (2026-12-31)
- Dropped connections to the model server are reported as errors instead of crashing the chat.
  (2026-12-31)
- An unexpected error inside a tool is reported to the model instead of crashing the chat, and is
  no longer mistaken for wrong arguments. (2026-11-24)
- `move_folder` failed unless the destination folder already existed. (2026-11-24)
- File errors from the operating system during a tool call no longer crash the chat. (2026-11-04)
- `copy_file` and `move_file` check that the source is a real file, and, like `append_to_file`,
  create missing parent folders. (2026-11-04)
- A typo in `pyproject.toml` meant the Python 3.11 minimum wasn't declared. (2026-10-22)

## [0.1.0] - 2026-10-22

The first tagged version: a chat with a local model, with no tools yet.

### Added

- The `copper` command, installable with `pip`.
- A client for OpenAI-compatible model servers, using Ollama by default, with readable errors when
  the server is down, slow, or returns something unexpected.
- `COPPER_BASE_URL`, `COPPER_MODEL`, and `COPPER_TIMEOUT` settings.
- Interactive chat with conversation history, a system prompt, and the `/clear`, `/quit`, and
  `/exit` commands.
- One-shot mode (`copper -p "..."`), `--version`, and exit codes for errors and interruptions.

[Unreleased]: https://github.com/jakembry03/coppermind/compare/v0.2.0...main
[0.2.0]: https://github.com/jakembry03/coppermind/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jakembry03/coppermind/releases/tag/v0.1.0

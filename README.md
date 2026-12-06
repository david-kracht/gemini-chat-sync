# gemini-chat-sync

Dual-use incremental backup, overview indexing, and bidirectional sync tool for **Google Gemini Web** (`gemini.google.com`) — packaged as a `uv` Python CLI with a built-in multi-framework **Agent Skill** installer (modeled after `browser-use`).

## Installation

```bash
# Install globally as a uv tool (brings browser-use along automatically)
uv tool install gemini-chat-sync

# Install the Agent Skill into all detected agent frameworks
# (~/.agents, Antigravity, Claude Code, Codex, Copilot, Cursor, Gemini CLI, OpenCode, OpenClaw)
gemini-chat-sync skill install
```

Install into a specific framework or project directory:

```bash
gemini-chat-sync skill install --target antigravity
gemini-chat-sync skill install --target claude
gemini-chat-sync skill install --path ./.agents/skills/gemini-chat-sync
```

## CLI Quickstart

```bash
# 1. Preflight check (browser-use binary, CDP connectivity, backup directory)
gemini-chat-sync --out-dir ~/gemini-backup --doctor

# 2. Fast sidebar overview (indexes all chats into sessions.md without opening them)
gemini-chat-sync --out-dir ~/gemini-backup --mode overview

# 3. Selectively export specific chats (Markdown, KaTeX, Canvas .md/.txt/.html, attachments)
gemini-chat-sync --out-dir ~/gemini-backup --mode full --cid <cid1>,<cid2>

# 4. Incremental backward-delta sync across all live chats
gemini-chat-sync --out-dir ~/gemini-backup --mode sync

# 5. Preview / apply deletions marked `Löschen: [x]` (or `Delete: [x]`) in sessions.md
gemini-chat-sync --out-dir ~/gemini-backup --dry-run
gemini-chat-sync --out-dir ~/gemini-backup --apply-deletes
```

## Features

- **Fine-grained modes:** `overview` (sidebar-only index), `sync` (backward-delta with bottom-peek hash + Canvas fingerprint), `full`, `--cid` filtering, `--no-canvas`, `--no-attachments`, `--rebuild-only`, `--dry-run`, `--doctor`.
- **Clean Artifact Export:**
  - `chat.md` with KaTeX math (`$...$` / `$$...$$`) and inline links to Canvas & attachment files.
  - Latest Canvas documents (`.md`, `.txt`) and unmodified pre-execution HTML/WebGL demos (`.html` via *Export → Download code*).
  - Uploaded text/code files and generated/embedded images under `attachments/`.
- **Safe Bidirectional Deletion:** Marks in `sessions.md` are previewed by default; `--apply-deletes` deletes in Gemini Web while keeping local archives (`deleted_in_web: true`) unless `--purge-local` is passed.
- **Robustness:** Hard single-tab navigation (`CDP Page.navigate`) prevents Angular SPA cross-chat DOM bleed; automatic sidebar expansion; atomic writes (`.tmp` → `os.replace`); `.sync.lock`; 1× retry with `failed` reporting.

## Development

```bash
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv build
```

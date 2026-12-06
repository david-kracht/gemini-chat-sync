# gemini-chat-sync

Dual-use backup, indexing, and incremental sync tool for **Google Gemini Web** chats (`gemini.google.com`).

- **CLI Usage:** Run directly from your terminal or via a thin wrapper script in your private backup repository.
- **Agent Skill Usage:** Drop into `~/.gemini/config/skills/gemini-chat-sync` (or `.agents/skills/gemini-chat-sync`) for Antigravity, Claude Code, Codex, or OpenClaw.

## Features

- **Fine-grained modes:**
  - `--mode overview` — instant sidebar inventory (`sessions.md` + `sync_state.json`) without opening individual chats.
  - `--mode sync` — backward-delta sync with bottom-peek turn hash & Canvas fingerprint (skips unchanged chats).
  - `--mode full` — full export with Angular upward-scroll lazy-load nudge.
  - `--cid <id1>,<id2>` — selectively export or sync specific conversations.
  - `--no-canvas`, `--no-attachments`, `--dry-run`, `--rebuild-only`, `--doctor`.
- **Clean Artifact Export:**
  - Markdown transcripts (`chat.md`) with KaTeX math (`$...$` / `$$...$$`) and inline Canvas/attachment links.
  - Canvas documents (`.md`, `.txt`) and clean pre-execution HTML/WebGL demos (`.html` via Gemini's native *Export → Download code*).
  - Uploaded text/code files and generated/embedded images (`attachments/`).
- **Safe Bidirectional Deletion:**
  - Mark `Löschen: [x]` (or `Delete: [x]`) in `sessions.md`, preview with `--dry-run`, and execute explicitly with `--apply-deletes` (local archive preserved by default; optional `--purge-local`).
- **Robustness:**
  - Hard single-tab navigation (`Page.navigate`) eliminates Angular SPA cross-chat DOM bleed.
  - Automatic sidebar expansion when collapsed, atomic writes (`.tmp` → `os.replace`), lockfile (`.sync.lock`), and 1× retry with explicit `failed` reporting.

## Quickstart

```bash
# 1. Install prerequisite
uv tool install browser-use

# 2. Preflight check
python3 scripts/sync_cli.py --out-dir ~/gemini-backup --doctor

# 3. Fast sidebar overview
python3 scripts/sync_cli.py --out-dir ~/gemini-backup --mode overview

# 4. Selectively export specific chats
python3 scripts/sync_cli.py --out-dir ~/gemini-backup --mode full --cid <cid1>,<cid2>

# 5. Full incremental sync
python3 scripts/sync_cli.py --out-dir ~/gemini-backup --mode sync
```

## Installing as an Agent Skill

```bash
ln -s /path/to/gemini-chat-sync ~/.gemini/config/skills/gemini-chat-sync
```

For Windows Chrome + WSL2 setups, see [references/wsl2-cdp-setup.md](./references/wsl2-cdp-setup.md).

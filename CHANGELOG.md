# Changelog

All notable changes to **gemini-chat-sync** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-06

Initial stable release of **gemini-chat-sync** — a dual-use CLI and multi-framework Agent Skill for incremental backup, overview indexing, and bidirectional sync of Google Gemini Web (`gemini.google.com`) conversations over Chrome DevTools Protocol (CDP) via `browser-use`.

### Highlights & Key Facts

- **Dual-Use CLI & Multi-Framework Agent Skill**
  - Distributed as a `uv` Python package (`gemini-chat-sync`) bundling `browser-use` automatically.
  - Built-in skill installer (`gemini-chat-sync skill install` / `skill show`) supporting `~/.agents`, Antigravity, Claude Code, Codex, Copilot, Cursor, Gemini CLI, OpenCode, and OpenClaw, plus `--target` and `--path` overrides.
- **Fine-Grained Sync Modes**
  - `overview`: Fast sidebar-only indexing into `sessions.md` and `sync_state.json` without opening individual chats.
  - `sync`: Incremental backward-delta sync using bottom-peek turn hashing and Canvas fingerprinting to skip unchanged chats and append only new turns.
  - `full`: Complete re-export with selective `--cid` filtering and optional `--no-canvas` / `--no-attachments` speed toggles.
  - Offline `--rebuild-only` dashboard regeneration and `--doctor` preflight diagnostics.
- **High-Fidelity Local Archive (`chats/<cid>/`)**
  - Markdown transcripts (`chat.md`) preserving KaTeX math (`$...$` / `$$...$$`), code blocks, tables, and inline links to local artifacts.
  - Latest Canvas exports (`.md`, `.txt`) and unmodified standalone HTML/WebGL demos (`.html` via *Export → Download code*, without injected client scripts).
  - Uploaded text/code files and generated/embedded images archived under `attachments/`.
  - Structured `meta.json` per chat and `sessions.md` dashboard with pinned/other/archived sections.
- **Safe Bidirectional Deletion**
  - Checkbox-based deletion (`Löschen: [x]` / `Delete: [x]` in `sessions.md`) with dry-run preview (`--dry-run`) and explicit `--apply-deletes` opt-in.
  - Local archives are preserved by default (`deleted_in_web: true`) unless `--purge-local` is also specified.
- **Reliability & Cross-Platform CDP Ergonomics**
  - Works with local desktop Chrome (`chrome://inspect/#remote-debugging`), dedicated Chrome profiles (`--remote-debugging-port` + `--user-data-dir`), and remote/WSL2 CDP endpoints (`--cdp-url` / `BU_CDP_URL`, `--daemon` / `BU_NAME`).
  - Automatic loopback CDP discovery on ports `9222`/`9223` (with isolated port-scoped daemon naming) plus fail-fast local browser preflight checks (`--doctor` and sync runs) so missing local Chrome never triggers broken fallback browser launches.
  - Automatic proxy environment variable stripping for local CDP connections, single-tab hard navigation (`CDP Page.navigate`) to prevent SPA cross-chat DOM bleed, atomic file writes, `.sync.lock` concurrency guard, and 1× retry with `SYNC_REPORT` JSON output.

[1.0.0]: https://github.com/david-kracht/gemini-chat-sync/releases/tag/v1.0.0

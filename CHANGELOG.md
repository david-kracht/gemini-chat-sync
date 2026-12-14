# Changelog

All notable changes to **gemini-chat-sync** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.3] - 2026-12-14

### Changed

- **Expose `browser-use` CLI & Companion Skill in Quickstart:**
  - Updated `README.md` and `skills/gemini-chat-sync/SKILL.md` to install with `uv tool install --with-executables-from browser-use gemini-chat-sync`, exposing both `gemini-chat-sync` and `browser-use` on `PATH` from a single `uv` tool environment.
  - Documented companion skill installation via `browser-use skill install` and `npx skills add browser-use/browser-use`.

### Security

- **Hardened Skill CDP & Content Boundaries (Snyk `E004` / `W011`):**
  - Prioritized Chrome's built-in `chrome://inspect/#remote-debugging` (explicit per-session user consent) as the default least-privilege connection in `skills/gemini-chat-sync/SKILL.md`.
  - Restricted the optional WSL2 CDP guide (`skills/gemini-chat-sync/references/wsl2-cdp-setup.md`) to loopback-only binding (`--remote-debugging-address=127.0.0.1`), isolated profiles, and immediate session teardown after export completes.
  - Added an explicit untrusted-content boundary in `SKILL.md` so exported chat transcripts and Canvas artifacts are treated strictly as passive data.

## [1.1.2] - 2026-12-06

### Security

- **Loopback-Scoped `NO_PROXY` Instead of Global Proxy Stripping:**
  - Replaced global removal of `http_proxy` / `https_proxy` / `all_proxy` in `clean_env()` with loopback-only `NO_PROXY` / `no_proxy` (`127.0.0.1`, `localhost`, `::1`), preserving all user proxy settings for external traffic (resolves Snyk skill audit finding `E004`).
  - Scoped `check_cdp_reachable()` proxy bypass strictly to loopback CDP URLs (`127.0.0.1`, `localhost`, `::1`).
  - Updated `skills/gemini-chat-sync/SKILL.md`, `wsl2-cdp-setup.md`, and `README.md` to document loopback-scoped `NO_PROXY` behavior.

## [1.1.1] - 2026-12-06

### Changed

- **README & PyPI Visibility Refresh:**
  - Added animated showcase GIF (`docs/assets/demo.gif`), PyPI/CI/ecosystem badges, comparison table, and explicit ecosystem documentation for Google Gemini Web, `browser-use` / `browser-harness`, and Antigravity + multi-framework Agent Skills.
  - Switched all `README.md` links to PyPI-safe absolute GitHub URLs.
  - Expanded PyPI package keywords, classifiers, and project URLs (`Documentation`) for improved discoverability.

## [1.1.0] - 2026-12-06

### Added

- **Internationalization (i18n) with `--lang` & `GEMINI_SYNC_LANG`:**
  - Switched default generated output language for `sessions.md` and `chat.md` metadata/labels to **English (`en`)**, with **German (`de`)** available via `--lang de` or `GEMINI_SYNC_LANG=de` (with automatic BCP-47 / POSIX normalization such as `de_DE.UTF-8` → `de`).
  - Introduced zero-dependency JSON message catalogs under `src/gemini_chat_sync/locales/` (`en.json`, `de.json`) loaded via `importlib.resources` with automatic runtime locale discovery and per-key English fallback.
  - Cross-locale deletion marker parsing (`parse_marked_deletions`) automatically recognizes delete labels across all bundled locales (`Delete: [x]`, `Löschen: [x]`, `Loeschen: [x]`, and any future locale), preserving delete selections and custom `## 🌿` branch blocks when switching languages.
  - Added automated locale parity tests (`tests/test_i18n.py`) verifying exact key and `{placeholder}` parity across all catalogs, plus a concise i18n contributor guide in `README.md`.

### Fixed

- Cleaned up duplicated Quickstart/Reference blocks in `README.md`.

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
  - Automatic proxy environment variable stripping for local CDP connections, single-tab hard navigation (`CDP Page.navigate`) to prevent SPA cross-chat DOM bleed, atomic file writes, cross-platform `.sync.lock` concurrency guard, and 1× retry with `SYNC_REPORT` JSON output.

[1.1.2]: https://github.com/david-kracht/gemini-chat-sync/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/david-kracht/gemini-chat-sync/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/david-kracht/gemini-chat-sync/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/david-kracht/gemini-chat-sync/releases/tag/v1.0.0

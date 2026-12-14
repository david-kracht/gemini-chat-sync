<div align="center">

# gemini-chat-sync

**Incremental Markdown, KaTeX, Canvas & HTML/WebGL backup, overview indexing, and bidirectional sync for Google Gemini Web — built as a `uv` CLI & multi-framework Agent Skill powered by [`browser-use`](https://github.com/browser-use/browser-use).**

[![PyPI version](https://img.shields.io/pypi/v/gemini-chat-sync.svg?color=38bdf8)](https://pypi.org/project/gemini-chat-sync/)
[![PyPI Downloads](https://img.shields.io/pypi/dm/gemini-chat-sync.svg?color=34d399)](https://pypi.org/project/gemini-chat-sync/)
[![Python](https://img.shields.io/pypi/pyversions/gemini-chat-sync.svg)](https://pypi.org/project/gemini-chat-sync/)
[![CI/CD](https://github.com/david-kracht/gemini-chat-sync/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/david-kracht/gemini-chat-sync/actions/workflows/ci-cd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/david-kracht/gemini-chat-sync/blob/main/LICENSE)
[![Powered by browser-use](https://img.shields.io/badge/Powered%20by-browser--use-a78bfa)](https://github.com/browser-use/browser-use)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-Antigravity%20%7C%20Claude%20%7C%20Codex%20%7C%20Cursor-60a5fa)](#built-for-the-agentic-ecosystem)

[Why This Exists](#why-this-exists) · [Quickstart](#quickstart) · [Ecosystem](#built-for-the-agentic-ecosystem) · [Features](#key-features) · [i18n](#internationalization-i18n) · [Troubleshooting](#troubleshooting) · [Changelog](https://github.com/david-kracht/gemini-chat-sync/blob/main/CHANGELOG.md)

<br />

<img src="https://raw.githubusercontent.com/david-kracht/gemini-chat-sync/main/docs/assets/demo.gif" alt="gemini-chat-sync CLI and Agent Skill showcase demo" width="900" />

</div>

---

## Why This Exists

Some of my best engineering ideas refuse to wait until I am sitting at my desk. They ambush me on trains, in airport lounges, or halfway through a walk — and naturally end up in **[Google Gemini](https://gemini.google.com/app)** on my phone or in a browser tab. By the time I am back in my actual development environment, those fleeting sparks have usually evolved into concrete concepts, trade-off analyses, and implementation proposals… neatly trapped behind a web UI, completely decoupled from my workspace and the **Antigravity** framework.

Nothing kills momentum faster than manual copy-paste archaeology across a dozen browser tabs just to give your coding agent context you *already* worked out yesterday. The missing bridge between Gemini Web conversations and a holistic, local agentic dev workflow felt like an unnecessary hurdle — so I built the bridge myself.

`gemini-chat-sync` is the pragmatic cure: a lightweight CLI and Agent Skill built on [`browser-use`](https://github.com/browser-use/browser-use) that pulls your Gemini Web chats, KaTeX math, Canvas documents, standalone HTML/WebGL demos, and attachments straight into a clean, versionable local folder structure. Think of it as booking your on-the-go brainstorming a direct flight into your repo — no manual exports, no lost context, and ready for **Antigravity** (or any other coding agent) to pick up right where your trip left off.

### How It Compares

| Capability | Manual Copy-Paste | Google Takeout | `gemini-chat-sync` |
| :--- | :---: | :---: | :---: |
| Fast sidebar overview without opening chats | ❌ | ❌ | ✅ (`--mode overview`) |
| Incremental backward-delta sync (append only new turns) | ❌ | ❌ | ✅ (`--mode sync`) |
| Clean KaTeX math (`$...$` / `$$...$$`) & inline file links | ⚠️ Manual | ❌ Raw HTML | ✅ Automatic |
| Unmodified standalone Canvas `.html` / WebGL demos | ❌ | ❌ | ✅ (*Download code* hook) |
| Safe bidirectional deletion (`Delete: [x]` + `--dry-run`) | ❌ | ❌ | ✅ With local archive |
| Native Agent Skill (`SKILL.md`) for Antigravity & coding agents | ❌ | ❌ | ✅ One-command install |

---

## Built for the Agentic Ecosystem

`gemini-chat-sync` connects three ecosystems into one seamless local workflow:

- **[Google Gemini Web](https://gemini.google.com/app)** — Captures your real conversations, Canvas docs (`.md`, `.txt`, `.html`), uploaded source files, and generated images into stable, Git-friendly folders (`chats/<cid>/`).
- **[`browser-use`](https://github.com/browser-use/browser-use) & [`browser-harness`](https://github.com/browser-use/browser-harness)** — Built directly on the `browser-use` 1.0 CLI over Chrome DevTools Protocol (CDP), inheriting resilient single-tab navigation, proxy-safe local CDP, and the multi-framework `skill install` workflow.
- **Google Antigravity & Multi-Framework Agent Skills (`SKILL.md`)** — Ships with a built-in installer (`gemini-chat-sync skill install`) targeting **Antigravity** (`~/.gemini/config/skills/`), **Claude Code**, **OpenAI Codex**, **GitHub Copilot**, **Cursor**, **Gemini CLI**, **OpenCode**, **OpenClaw**, and universal `~/.agents/skills/`.

---

## Prerequisites

- **[`uv`](https://docs.astral.sh/uv/)** (Python `>= 3.11`)
- **Google Chrome** (or Chromium) signed in to [gemini.google.com/app](https://gemini.google.com/app)

> [`browser-use`](https://pypi.org/project/browser-use/) is installed automatically alongside `gemini-chat-sync` — no separate browser driver setup is required.
> [`browser-use`](https://pypi.org/project/browser-use/) is bundled as a dependency of `gemini-chat-sync` — installing with `--with-executables-from browser-use` also exposes the `browser-use` CLI directly on your `PATH` (for `browser-use --doctor`, `browser-use skill install`, etc.) with no separate browser driver setup required.

---

## Quickstart

### 1. Install CLI & Agent Skill

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
# Install the CLI globally as a uv tool (brings browser-use along automatically)
uv tool install gemini-chat-sync
# Install the CLI globally as a uv tool and expose the bundled `browser-use` CLI on PATH
uv tool install --with-executables-from browser-use gemini-chat-sync

# Install the Agent Skill into all detected agent frameworks
# (~/.agents, Antigravity, Claude Code, Codex, Copilot, Cursor, Gemini CLI, OpenCode, OpenClaw)
gemini-chat-sync skill install

# Or install the skill via skills.sh (requires Node >= 22; install the CLI with `uv tool install gemini-chat-sync`)
# Optional: also install the companion browser-use Agent Skill
browser-use skill install

# Or install the skills via skills.sh (requires Node >= 22; still install the CLI via uv above)
npx skills add david-kracht/gemini-chat-sync
npx skills add browser-use/browser-use
```

Need a specific agent framework or project-local skill directory?

```bash
gemini-chat-sync skill install --target antigravity
gemini-chat-sync skill install --target claude
gemini-chat-sync skill install --path ./.agents/skills/gemini-chat-sync
```

### 2. Connect Chrome (CDP)

Pick **one** of the two connection modes below:

#### Option A — Attach to your existing local Chrome (fastest)

1. Open Chrome and enable remote debugging once at:
   ```text
   chrome://inspect/#remote-debugging
   ```
2. Sign in to [https://gemini.google.com/app](https://gemini.google.com/app).
3. Verify connectivity:
   ```bash
   gemini-chat-sync --out-dir ~/gemini-backup --doctor
   ```
   *(On macOS, approve Chrome's "Allow remote debugging?" dialog — or run `browser-use mac-approve` if prompted.)*

#### Option B — Launch Chrome with a dedicated profile & CDP port (recommended for isolation)

> **Important (Chrome 136+):** Chrome ignores `--remote-debugging-port` on its default profile directory. Always pass a dedicated `--user-data-dir` when launching Chrome with a debugging port.

Start Chrome once with an isolated agent profile:

- **Linux:**
  ```bash
  google-chrome \
    --remote-debugging-port=9222 \
    --user-data-dir="$HOME/.config/chrome-agent-profile"
  ```
- **macOS:**
  ```bash
  open -na "Google Chrome" --args \
    --remote-debugging-port=9222 \
    --user-data-dir="$HOME/Library/Application Support/ChromeAgentProfile"
  ```
- **Windows (PowerShell):**
  ```powershell
  & "C:\Program Files\Google\Chrome\Application\chrome.exe" `
    --remote-debugging-port=9222 `
    --user-data-dir="$env:LOCALAPPDATA\ChromeAgentProfile"
  ```

Then:
1. Sign in to [https://gemini.google.com/app](https://gemini.google.com/app) **once** in that browser window (your session stays persisted in the profile).
1. Sign in to [https://gemini.google.com/app](https://gemini.google.com/app) **once** in that isolated browser window.
2. Verify connectivity — `gemini-chat-sync` **auto-detects** Chrome CDP on `127.0.0.1:9222` and `127.0.0.1:9223` automatically:
   ```bash
   gemini-chat-sync --out-dir ~/gemini-backup --doctor
   ```
   *(For any other port or host, pass `--cdp-url http://127.0.0.1:<port> --daemon <name>` or set `BU_CDP_URL` / `BU_NAME`.)*
3. **Session hygiene:** Close this temporary debugging window once your sync/export finishes so the local CDP port does not remain open persistently.

> **Tip:** Export `GEMINI_SYNC_DIR` (and optionally `GEMINI_SYNC_LANG`, `BU_CDP_URL`, `BU_NAME`) in your shell profile (`~/.bashrc`, `~/.zshrc`, etc.) so neither you nor your AI agent need to repeat these flags:
> ```bash
> export GEMINI_SYNC_DIR="$HOME/gemini-backup"
> export GEMINI_SYNC_LANG="en"   # or "de"
> ```
> Running inside **WSL2 with Windows Chrome**? Start Windows Chrome on port `9222` or `9223` and it is auto-detected immediately — see [WSL2 CDP Setup](https://github.com/david-kracht/gemini-chat-sync/blob/main/skills/gemini-chat-sync/references/wsl2-cdp-setup.md).

### 3. Use via Agent Skill or CLI

#### Using the Agent Skill (Antigravity, Claude Code, Codex, Cursor, Gemini CLI, OpenClaw)

Once installed (`gemini-chat-sync skill install`), reload your coding agent if needed and invoke `/gemini-chat-sync` (or describe the task in plain language):

- **Fast sidebar overview (no chats opened):**
  > *"Use `/gemini-chat-sync` to create an overview of my Gemini chats in `~/gemini-backup`."*
- **Targeted export of selected chats:**
  > *"Use `/gemini-chat-sync` to fully export chats `eea5bbd08e2efde6` and `184dac9174db230a` to `~/gemini-backup`."*
- **Incremental sync of all chats:**
  > *"Sync all new Gemini chat turns and Canvas artifacts into `~/gemini-backup`."*
- **German output or custom CDP port:**
  > *"Use `/gemini-chat-sync` with `--lang de` and CDP `127.0.0.1:9222` to build a chat overview in `~/gemini-backup`."*
- **Safe deletion workflow:**
  Mark unwanted chats in `sessions.md` by changing `Delete: [ ]` (or `Löschen: [ ]`) to `[x]`, then ask your agent to preview deletions (`--dry-run`). The skill enforces explicit user confirmation before ever running `--apply-deletes`.

#### Using the CLI Directly

```bash
# 1. Preflight check (browser-use binary, CDP reachability, backup folder, delete markers)
gemini-chat-sync --out-dir ~/gemini-backup --doctor

# 2. Fast sidebar overview (writes sessions.md + sync_state.json without opening any chat)
gemini-chat-sync --out-dir ~/gemini-backup --mode overview

# 3. Export specific chats only (Markdown, KaTeX, Canvas .md/.txt/.html, attachments)
gemini-chat-sync --out-dir ~/gemini-backup --mode full --cid <cid1>,<cid2>

# 4. Incremental backward-delta sync across all live chats
gemini-chat-sync --out-dir ~/gemini-backup --mode sync

# 5. Offline rebuild of sessions.md (e.g. switch dashboard language to German)
gemini-chat-sync --out-dir ~/gemini-backup --rebuild-only --lang de

# 6. Preview and apply deletions marked `[x]` in sessions.md
gemini-chat-sync --out-dir ~/gemini-backup --dry-run
gemini-chat-sync --out-dir ~/gemini-backup --apply-deletes
```

*(Ports `127.0.0.1:9222` and `9223` are auto-detected. Append `--cdp-url <url> --daemon <name>` only if using a custom port or host.)*

---

## Backup Directory Layout

```text
<out-dir>/
├── sessions.md              # Overview dashboard (pinned/other/archived chats + delete checkboxes)
├── sync_state.json          # Incremental sync cursors, turn hashes, and Canvas fingerprints
└── chats/
    └── <cid>/
        ├── chat.md          # Full Markdown transcript (KaTeX math + links to Canvas & attachments)
        ├── meta.json        # Chat metadata (title, pin status, turn count, artifacts, summary)
        ├── canvas/          # Latest Canvas docs (.md, .txt) and standalone HTML/WebGL demos (.html)
        └── attachments/     # Uploaded text/code files and generated/embedded images
```

---

## Key Features

- **Fine-grained modes:** `overview` (zero-open sidebar index), `sync` (backward-delta via bottom-peek turn hash + Canvas fingerprint), `full` (complete re-export), `--cid` filtering, `--no-canvas`, `--no-attachments`, `--rebuild-only`, `--dry-run`, `--doctor`.
- **High-fidelity artifact export:**
  - `chat.md` with preserved KaTeX math (`$...$` / `$$...$$`), code fences, tables, and inline links to local artifacts.
  - Latest Canvas documents (`.md`, `.txt`) and clean pre-execution HTML/WebGL demos (`.html` exported via *Export → Download code*, free of injected client scripts).
  - Uploaded text/code attachments and generated/embedded images saved under `attachments/`.
- **Safe bidirectional deletion:** Delete checkboxes in `sessions.md` (`Delete: [x]` / `Löschen: [x]`) are previewed by default (`--dry-run`); `--apply-deletes` removes chats in Gemini Web while keeping local archives (`deleted_in_web: true`) unless `--purge-local` is explicitly passed.
- **Internationalization (`--lang`):** English (`en`) default with German (`de`) included and a zero-dependency JSON catalog architecture for adding further languages.
- **Built-in resilience:** Automatic CDP discovery on `127.0.0.1:9222`/`9223`; single-tab hard navigation (`CDP Page.navigate`) preventing Angular SPA cross-chat DOM bleed; automatic sidebar expansion; atomic writes (`.tmp` → `os.replace`); cross-platform `.sync.lock` concurrency guard; loopback-scoped `NO_PROXY` (`127.0.0.1`, `localhost`, `::1`) preserving user proxy settings; 1× retry with structured `SYNC_REPORT` JSON output.

---

## Configuration Reference

| Flag | Env Variable | Default | Description |
| :--- | :--- | :--- | :--- |
| `--out-dir <DIR>` | `GEMINI_SYNC_DIR` | Current directory | Root directory for `sessions.md`, `sync_state.json`, and `chats/` |
| `--lang <CODE>` | `GEMINI_SYNC_LANG` | `en` | Output language for `sessions.md` & `chat.md` (`en`, `de`; accepts BCP-47/POSIX like `de_DE.UTF-8`) |
| `--cdp-url <URL>` | `BU_CDP_URL` | Auto (`9222`/`9223` → local Chrome) | Remote/dedicated Chrome DevTools HTTP endpoint (e.g. `http://127.0.0.1:9222`) |
| `--daemon <NAME>` | `BU_NAME` | Default / `gemini-cdp-<port>` | Isolated `browser-use` daemon name |
| `--mode <MODE>` | — | `sync` | `overview` (sidebar only), `sync` (incremental delta), or `full` |
| `--cid <ID,...>` | — | All live chats | Target specific chat ID(s); repeatable or comma-separated |
| `--no-canvas` / `--no-attachments` | — | Enabled | Skip exporting Canvas artifacts or uploaded/generated attachments |
| `--apply-deletes` / `--purge-local` | — | Off (`--dry-run` safe) | Delete `[x]`-marked chats in Gemini Web (optionally also delete local folder) |

---

## Internationalization (i18n)

Generated Markdown artifacts (`sessions.md` and `chat.md` metadata/labels) default to **English (`en`)**, with **German (`de`)** bundled as a built-in alternative:

```bash
gemini-chat-sync --out-dir ~/gemini-backup --mode overview --lang de
# or persist via environment variable (BCP-47 / POSIX tags like de_DE.UTF-8 are normalized automatically):
export GEMINI_SYNC_LANG=de
```

**Architecture & Adding a New Language:**
Translations live as zero-dependency, flat JSON catalogs in [`src/gemini_chat_sync/locales/`](https://github.com/david-kracht/gemini-chat-sync/tree/main/src/gemini_chat_sync/locales) (`en.json` is the canonical source of truth and automatic per-key fallback). Locales are auto-discovered at runtime — including their localized deletion checkbox labels (`Delete: [x]`, `Löschen: [x]`, etc.), so switching languages never loses existing delete marks.

To contribute a new language (e.g. French `fr`):
1. Copy [`src/gemini_chat_sync/locales/en.json`](https://github.com/david-kracht/gemini-chat-sync/blob/main/src/gemini_chat_sync/locales/en.json) to `src/gemini_chat_sync/locales/fr.json`.
2. Translate the string values while keeping all `{placeholder}` tokens intact (no Python code changes required).
3. Run `uv run pytest` — `tests/test_i18n.py` automatically validates key completeness and `{placeholder}` parity across every bundled locale.

---

## Troubleshooting

- **No local Chrome/Chromium found (e.g., WSL2 / container / headless Linux):** Start Chrome on your host with `--remote-debugging-port=9222` (or `9223`) and a dedicated `--user-data-dir` (auto-detected automatically), pass `--cdp-url`, or install Chromium locally (`browser-use install` / `BH_CHROME_PATH`).
- **Chrome ignores `--remote-debugging-port`:** Chrome 136+ blocks remote debugging on the default user-data directory. Start Chrome with a separate `--user-data-dir` (see [Option B](#option-b--launch-chrome-with-a-dedicated-profile--cdp-port-recommended-for-isolation)) or enable `chrome://inspect/#remote-debugging` (Option A).
- **Empty sidebar or login screen:** Make sure you are signed in to [https://gemini.google.com/app](https://gemini.google.com/app) inside the **same** Chrome profile that `gemini-chat-sync` connects to.
- **`CDP endpoint unreachable`:** Verify the port is listening (`gemini-chat-sync --cdp-url http://127.0.0.1:9222 --doctor`). `gemini-chat-sync` preserves your proxy variables and adds loopback hosts (`127.0.0.1`, `localhost`, `::1`) to `NO_PROXY` so local CDP traffic stays direct.
- **Wrong browser or stale session attached:** If an existing `browser-use` daemon is attached to another Chrome instance, pass a fresh `--daemon <name>` (e.g. `--daemon gemini`).
- **`Another sync is already running` (`.sync.lock`):** Wait for the active sync on that `--out-dir` to finish before starting another run.
- **Diagnostics:** Run `gemini-chat-sync --doctor` and (for deeper browser-level diagnostics) `browser-use --doctor`.

---

## Development & Contributing

```bash
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv build
```

Contributions — including new `locales/<lang>.json` translations, bug reports, and ideas — are welcome via [GitHub Issues](https://github.com/david-kracht/gemini-chat-sync/issues) and PRs. See [CHANGELOG.md](https://github.com/david-kracht/gemini-chat-sync/blob/main/CHANGELOG.md) for all releases.

---

## License

MIT — see [LICENSE](https://github.com/david-kracht/gemini-chat-sync/blob/main/LICENSE).

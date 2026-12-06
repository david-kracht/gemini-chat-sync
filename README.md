# gemini-chat-sync (agent skill)

Incremental backup, overview indexing, and bidirectional sync for **Google Gemini Web** (`gemini.google.com`) over Chrome DevTools Protocol (CDP) via [`browser-use`](https://github.com/browser-use/browser-use) — packaged as a `uv` Python CLI with a built-in multi-framework **Agent Skill**.

See [CHANGELOG.md](./CHANGELOG.md) for release history and `1.0.0` highlights.

---

## Why This Exists

Some of my best engineering ideas refuse to wait until I am sitting at my desk. They ambush me on trains, waiting somewhere in doctor's waiting rooms, or halfway through a walk — and naturally end up in **Google Gemini** on my phone or in a browser tab. By the time I am back in my actual development environment, those fleeting sparks have usually evolved into concrete concepts, trade-off analyses, and implementation proposals… neatly trapped behind a web UI, completely decoupled from my workspace and the **Antigravity** framework.

Nothing kills momentum faster than manual copy-paste archaeology across a dozen browser tabs just to give your coding agent context you *already* worked out yesterday. The missing bridge between Gemini Web conversations and a holistic, local agentic dev workflow felt like an unnecessary hurdle — so I built the bridge myself.

`gemini-chat-sync` is the pragmatic cure: a lightweight CLI and Agent Skill that pulls your Gemini Web chats, KaTeX math, Canvas documents, standalone HTML demos, and attachments straight into a clean, versionable local folder structure. Think of it as booking your on-the-go brainstorming a direct flight into your repo — no manual exports, no lost context, and ready for Antigravity (or any other coding agent) to pick up right where your trip left off.

---

## Prerequisites

- **[`uv`](https://docs.astral.sh/uv/)** (Python `>= 3.11`)
- **Google Chrome** (or Chromium) signed in to [gemini.google.com/app](https://gemini.google.com/app)

> `browser-use` is installed automatically alongside `gemini-chat-sync` — no separate browser driver setup is required.

---

## Quickstart

### 1. Install CLI & Agent Skill

```bash
# Install the CLI globally as a uv tool (includes browser-use)
uv tool install gemini-chat-sync

# Install the Agent Skill into all detected agent frameworks
# (~/.agents, Antigravity, Claude Code, Codex, Copilot, Cursor, Gemini CLI, OpenCode, OpenClaw)
gemini-chat-sync skill install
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
2. Verify connectivity — `gemini-chat-sync` **auto-detects** Chrome CDP on `127.0.0.1:9222` and `127.0.0.1:9223` automatically:
   ```bash
   gemini-chat-sync --out-dir ~/gemini-backup --doctor
   ```
   *(For any other port or host, pass `--cdp-url http://127.0.0.1:<port> --daemon <name>` or set `BU_CDP_URL` / `BU_NAME`.)*

> **Tip:** Export `GEMINI_SYNC_DIR` (and optionally `BU_CDP_URL` / `BU_NAME` if using a custom port) in your shell profile (`~/.bashrc`, `~/.zshrc`, etc.) so neither you nor your AI agent need to repeat these flags:
> ```bash
> export GEMINI_SYNC_DIR="$HOME/gemini-backup"
> export BU_CDP_URL="http://127.0.0.1:9222"
> export BU_NAME="gemini"
> ```
> Running inside **WSL2 with Windows Chrome**? Start Windows Chrome on port `9222` or `9223` and it is auto-detected immediately — see [WSL2 CDP Setup](./src/gemini_chat_sync/skills/gemini-chat-sync/references/wsl2-cdp-setup.md) for the one-liner.

### 3. Use via Agent Skill or CLI

#### Using the Agent Skill

Once installed (`gemini-chat-sync skill install`), restart or reload your coding agent if needed and invoke `/gemini-chat-sync` (or describe the task in plain language):

- **Fast sidebar overview (no chats opened):**
  > *"Use `/gemini-chat-sync` to create an overview of my Gemini chats in `~/gemini-backup`."*
- **Targeted export of selected chats:**
  > *"Use `/gemini-chat-sync` to fully export chats `eea5bbd08e2efde6` and `184dac9174db230a` to `~/gemini-backup`."*
- **Incremental sync of all chats:**
  > *"Sync all new Gemini chat turns and Canvas artifacts into `~/gemini-backup`."*
- **Using a custom CDP port/daemon without env vars:**
  > *"Use `/gemini-chat-sync` with CDP `127.0.0.1:9222` and daemon `gemini` to build a chat overview in `~/gemini-backup`."*
- **Safe deletion workflow:**
  Mark unwanted chats in `sessions.md` by changing `Löschen: [ ]` (or `Delete: [ ]`) to `[x]`, then ask your agent to preview deletions (`--dry-run`). The skill enforces explicit user confirmation before ever running `--apply-deletes`.

#### Using the CLI Directly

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
2. Verify connectivity — `gemini-chat-sync` **auto-detects** Chrome CDP on `127.0.0.1:9222` and `127.0.0.1:9223` automatically:
   ```bash
   gemini-chat-sync --out-dir ~/gemini-backup --doctor
   ```
   *(For any other port or host, pass `--cdp-url http://127.0.0.1:<port> --daemon <name>` or set `BU_CDP_URL` / `BU_NAME`.)*

> **Tip:** Export `GEMINI_SYNC_DIR` (and optionally `BU_CDP_URL` / `BU_NAME` if using a custom port) in your shell profile (`~/.bashrc`, `~/.zshrc`, etc.) so neither you nor your AI agent need to repeat these flags:
> ```bash
> export GEMINI_SYNC_DIR="$HOME/gemini-backup"
> export BU_CDP_URL="http://127.0.0.1:9222"
> export BU_NAME="gemini"
> ```
> Running inside **WSL2 with Windows Chrome**? Start Windows Chrome on port `9222` or `9223` and it is auto-detected immediately — see [WSL2 CDP Setup](./src/gemini_chat_sync/skills/gemini-chat-sync/references/wsl2-cdp-setup.md) for the one-liner.

### 3. Use via Agent Skill or CLI

#### Using the Agent Skill

Once installed (`gemini-chat-sync skill install`), restart or reload your coding agent if needed and invoke `/gemini-chat-sync` (or describe the task in plain language):

- **Fast sidebar overview (no chats opened):**
  > *"Use `/gemini-chat-sync` to create an overview of my Gemini chats in `~/gemini-backup`."*
- **Targeted export of selected chats:**
  > *"Use `/gemini-chat-sync` to fully export chats `eea5bbd08e2efde6` and `184dac9174db230a` to `~/gemini-backup`."*
- **Incremental sync of all chats:**
  > *"Sync all new Gemini chat turns and Canvas artifacts into `~/gemini-backup`."*
- **Using a custom CDP port/daemon without env vars:**
  > *"Use `/gemini-chat-sync` with CDP `127.0.0.1:9222` and daemon `gemini` to build a chat overview in `~/gemini-backup`."*
- **Safe deletion workflow:**
  Mark unwanted chats in `sessions.md` by changing `Löschen: [ ]` (or `Delete: [ ]`) to `[x]`, then ask your agent to preview deletions (`--dry-run`). The skill enforces explicit user confirmation before ever running `--apply-deletes`.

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

# 5. Offline rebuild of sessions.md from local metadata (no browser needed)
gemini-chat-sync --out-dir ~/gemini-backup --rebuild-only

# 6. Preview and apply deletions marked `[x]` in sessions.md
gemini-chat-sync --out-dir ~/gemini-backup --dry-run
gemini-chat-sync --out-dir ~/gemini-backup --apply-deletes
```

*(Append `--cdp-url http://127.0.0.1:9222 --daemon gemini` if using Option B without environment variables.)*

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
- **Safe bidirectional deletion:** Delete checkboxes in `sessions.md` are previewed by default (`--dry-run`); `--apply-deletes` removes chats in Gemini Web while keeping local archives (`deleted_in_web: true`) unless `--purge-local` is explicitly passed.
- **Built-in resilience:** Single-tab hard navigation (`CDP Page.navigate`) prevents Angular SPA cross-chat DOM bleed; automatic sidebar expansion; atomic writes (`.tmp` → `os.replace`); `.sync.lock` concurrency guard; automatic proxy-variable stripping for local CDP; 1× retry with structured `SYNC_REPORT` JSON output.

---

## Configuration Reference

| Flag | Env Variable | Default | Description |
| :--- | :--- | :--- | :--- |
| `--out-dir <DIR>` | `GEMINI_SYNC_DIR` | Current directory | Root directory for `sessions.md`, `sync_state.json`, and `chats/` |
| `--cdp-url <URL>` | `BU_CDP_URL` | Auto (`9222`/`9223` → local Chrome) | Remote/dedicated Chrome DevTools HTTP endpoint (e.g. `http://127.0.0.1:9222`) |
| `--daemon <NAME>` | `BU_NAME` | Default daemon | Isolated `browser-use` daemon name (recommended when using `--cdp-url`) |
| `--mode <MODE>` | — | `sync` | `overview` (sidebar only), `sync` (incremental delta), or `full` |
| `--cid <ID,...>` | — | All live chats | Target specific chat ID(s); repeatable or comma-separated |
| `--no-canvas` / `--no-attachments` | — | Enabled | Skip exporting Canvas artifacts or uploaded/generated attachments |
| `--apply-deletes` / `--purge-local` | — | Off (`--dry-run` safe) | Delete `[x]`-marked chats in Gemini Web (optionally also delete local folder) |

---

## Troubleshooting

- **No local Chrome/Chromium found (e.g., WSL2 / container / headless Linux):** Start Chrome on your host with `--remote-debugging-port=9222` (or `9223`) and a dedicated `--user-data-dir` (auto-detected automatically), pass `--cdp-url`, or install Chromium locally (`browser-use install` / `BH_CHROME_PATH`).
- **Chrome ignores `--remote-debugging-port`:** Chrome 136+ blocks remote debugging on the default user-data directory. Start Chrome with a separate `--user-data-dir` (see [Option B](#option-b--launch-chrome-with-a-dedicated-profile--cdp-port-recommended-for-isolation)) or enable `chrome://inspect/#remote-debugging` (Option A).
- **Empty sidebar or login screen:** Make sure you are signed in to [https://gemini.google.com/app](https://gemini.google.com/app) inside the **same** Chrome profile that `gemini-chat-sync` connects to.
- **`CDP endpoint unreachable`:** Verify the port is listening (`gemini-chat-sync --cdp-url http://127.0.0.1:9222 --doctor`). Corporate/IDE proxy variables (`http_proxy`, `https_proxy`, `all_proxy`) are stripped automatically by `gemini-chat-sync`.
- **Wrong browser or stale session attached:** If an existing `browser-use` daemon is attached to another Chrome instance, pass a fresh `--daemon <name>` (e.g. `--daemon gemini`).
- **`Another sync is already running` (`.sync.lock`):** Wait for the active sync on that `--out-dir` to finish before starting another run.
- **Diagnostics:** Run `gemini-chat-sync --doctor` and (for deeper browser-level diagnostics) `browser-use --doctor`.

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
- **Safe bidirectional deletion:** Delete checkboxes in `sessions.md` are previewed by default (`--dry-run`); `--apply-deletes` removes chats in Gemini Web while keeping local archives (`deleted_in_web: true`) unless `--purge-local` is explicitly passed.
- **Built-in resilience:** Single-tab hard navigation (`CDP Page.navigate`) prevents Angular SPA cross-chat DOM bleed; automatic sidebar expansion; atomic writes (`.tmp` → `os.replace`); `.sync.lock` concurrency guard; automatic proxy-variable stripping for local CDP; 1× retry with structured `SYNC_REPORT` JSON output.

---

## Configuration Reference

| Flag | Env Variable | Default | Description |
| :--- | :--- | :--- | :--- |
| `--out-dir <DIR>` | `GEMINI_SYNC_DIR` | Current directory | Root directory for `sessions.md`, `sync_state.json`, and `chats/` |
| `--cdp-url <URL>` | `BU_CDP_URL` | Auto (`9222`/`9223` → local Chrome) | Remote/dedicated Chrome DevTools HTTP endpoint (e.g. `http://127.0.0.1:9222`) |
| `--daemon <NAME>` | `BU_NAME` | Default daemon | Isolated `browser-use` daemon name (recommended when using `--cdp-url`) |
| `--mode <MODE>` | — | `sync` | `overview` (sidebar only), `sync` (incremental delta), or `full` |
| `--cid <ID,...>` | — | All live chats | Target specific chat ID(s); repeatable or comma-separated |
| `--no-canvas` / `--no-attachments` | — | Enabled | Skip exporting Canvas artifacts or uploaded/generated attachments |
| `--apply-deletes` / `--purge-local` | — | Off (`--dry-run` safe) | Delete `[x]`-marked chats in Gemini Web (optionally also delete local folder) |

---

## Troubleshooting

- **No local Chrome/Chromium found (e.g., WSL2 / container / headless Linux):** Start Chrome on your host with `--remote-debugging-port=9222` (or `9223`) and a dedicated `--user-data-dir` (auto-detected automatically), pass `--cdp-url`, or install Chromium locally (`browser-use install` / `BH_CHROME_PATH`).
- **Chrome ignores `--remote-debugging-port`:** Chrome 136+ blocks remote debugging on the default user-data directory. Start Chrome with a separate `--user-data-dir` (see [Option B](#option-b--launch-chrome-with-a-dedicated-profile--cdp-port-recommended-for-isolation)) or enable `chrome://inspect/#remote-debugging` (Option A).
- **Empty sidebar or login screen:** Make sure you are signed in to [https://gemini.google.com/app](https://gemini.google.com/app) inside the **same** Chrome profile that `gemini-chat-sync` connects to.
- **`CDP endpoint unreachable`:** Verify the port is listening (`gemini-chat-sync --cdp-url http://127.0.0.1:9222 --doctor`). Corporate/IDE proxy variables (`http_proxy`, `https_proxy`, `all_proxy`) are stripped automatically by `gemini-chat-sync`.
- **Wrong browser or stale session attached:** If an existing `browser-use` daemon is attached to another Chrome instance, pass a fresh `--daemon <name>` (e.g. `--daemon gemini`).
- **`Another sync is already running` (`.sync.lock`):** Wait for the active sync on that `--out-dir` to finish before starting another run.
- **Diagnostics:** Run `gemini-chat-sync --doctor` and (for deeper browser-level diagnostics) `browser-use --doctor`.

---

## Development

```bash
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv build
```

See [CHANGELOG.md](./CHANGELOG.md) for all releases.

# SYNC.md — Data Model & Sync Protocol Reference

This specification describes the storage layout, backward-delta sync algorithm, and `sessions.md` conventions used by `gemini-chat-sync`.

---

## 1. Storage Layout

```text
<out_dir>/
├── sessions.md              # Human dashboard (sidebar order, checkboxes, file links)
├── sync_state.json          # Global snapshot (last_sync, total_live, cid -> compact status)
├── branches.md              # Optional user-maintained cluster/branch notes preserved in sessions.md
└── chats/
    └── <cid>/               # Immutable chat ID from /app/<cid> (stable across rename/pin/delete)
        ├── meta.json        # Structured metadata, anchor hashes, canvas fingerprint, scope/summary
        ├── chat.md          # Full Markdown transcript (KaTeX, inline Canvas & attachment links)
        ├── canvas/          # Latest versions of Canvas artifacts (.md, .txt, .html)
        └── attachments/     # Exported text/code uploads and generated/embedded images
```

### `meta.json` Fields
- `cid`, `title`, `pinned`, `sidebar_index`, `url`, `deleted_in_web`, `last_synced`
- `turns_count` (`int` or `null` when only indexed in `overview` mode)
- `last_turn_hash` (16-char SHA-256 prefix over last user + model turn)
- `last_canvas_fp` (16-char SHA-256 prefix over Canvas chip titles/timestamps in the last turn)
- `turn_hashes` (rolling window of last 20 turn hashes for backward anchor matching)
- `canvas_files` (relative paths under `canvas/`), `attachment_files` (relative paths under `attachments/`)
- `scope_baseline`, `summary`, `scope_drift`

---

## 2. Sync Modes & Backward-Delta Algorithm

1. **Sidebar Expansion & Load:** Automatically expands a collapsed Gemini sidebar (`Seitenleiste öffnen` / `Open sidebar`), scrolls `infinite-scroller` to the bottom, and asserts non-empty titles before modifying any state.
2. **Overview Mode (`--mode overview`):** Indexes sidebar metadata into `chats/<cid>/meta.json`, `sync_state.json`, and `sessions.md` without opening individual chats.
3. **Hard Single-Tab Navigation:** Opens each target chat via CDP `Page.navigate` in a single tab (zero tab open/close churn, zero Angular SPA cross-chat DOM bleed).
4. **Fast Bottom-Peek (`--mode sync`):** Compares `(last_turn_hash, last_canvas_fp)` against `meta.json`. Unchanged chats are skipped with zero scrolling and zero artifact re-exports.
5. **Backward Anchor Search:** When changed, searches backward from the newest turn using Angular upward-scroll nudges (`scrollTop = 200 -> 0` + `scroll` event) until a known turn hash matches. Appends only new turns, updates the `- **Turns:** N` header, and exports only new/updated Canvas artifacts and attachments.
6. **Clean HTML Canvas Export:** Prefers Gemini's native `Exportieren / Export` → `Code herunterladen / Download code` (via `URL.createObjectURL` hook scoped to `web-preview` / `inline-preview`) for unmodified pre-execution HTML, falling back to the newly spawned `scf.usercontent.goog` iframe DOM with `[data-bard-client-injected="true"]` stripped.
7. **Atomic Writes & Error Tracking:** All writes use `.tmp` + `os.replace()`. Failed chats retry once and are recorded in `report["failed"]` rather than silently marked unchanged.

---

## 3. `sessions.md` Conventions

- Ordered identically to the Gemini sidebar: pinned chats first, then unpinned chats, followed by locally archived (`deleted_in_web: true`) chats.
- Exactly one Canvas indicator per entry: `[x] Canvas (N)` or `[ ] Canvas`.
- All exported files (`canvas/` + `attachments/`) are linked inline without truncation.
- Each live entry ends with `Delete: [ ]` (default `--lang en`) or `Löschen: [ ]` (`--lang de`). Setting `[x]` flags the chat for `--dry-run` preview and explicit `--apply-deletes` execution across all supported locales.

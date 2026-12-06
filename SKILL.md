---
name: gemini-chat-sync
description: >-
  Incremental backup, overview indexing, and bidirectional sync for Google Gemini Web chats,
  including Canvas documents (.md/.txt), self-contained HTML/WebGL demos (.html), uploaded files,
  and generated images via browser-use. Use when the user asks to back up, archive, index, sync,
  export, or selectively delete Google Gemini Web conversations locally.
metadata:
  {
    "openclaw":
      {
        "requires": { "bins": ["browser-use", "python3"] },
        "install":
          [
            {
              "id": "uv",
              "kind": "uv",
              "package": "browser-use",
              "bins": ["browser-use"],
              "label": "Install Browser Use CLI (uv)",
            },
          ],
      },
  }
---

# Gemini Chat Sync

Dual-use backup & sync framework for **Google Gemini Web** (`gemini.google.com`) using `browser-use` over CDP. Exports stable per-chat folders (`chats/<cid>/`) with Markdown transcripts (including KaTeX math and inline links), latest Canvas artifacts (`.md`, `.txt`, standalone `.html`), uploaded attachments, generated images, and a human-friendly `sessions.md` dashboard.

## Prerequisites & Preflight

Always run the preflight check first to verify `browser-use`, Chrome CDP connectivity, and the target directory:

```bash
python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --doctor
```

- For local desktop Chrome, omit `--cdp-url` and `--daemon`.
- For WSL2 / remote Chrome CDP (e.g. Windows Chrome on port `9223`), pass `--cdp-url http://127.0.0.1:9223 --daemon win-dev` (or export `BU_CDP_URL` / `BU_NAME`). Proxy environment variables are stripped automatically. See [WSL2 CDP Setup](./references/wsl2-cdp-setup.md) if connection fails.

## Fine-Grained Sync Modes

Choose the lightest mode that satisfies the user's request:

1. **Fast Overview (Sidebar Index Only — zero chats opened):**
   Builds/updates `sync_state.json` and `sessions.md` with all titles, pin status, and sidebar order so the user can inspect and pick chats before doing full exports.
   ```bash
   python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --mode overview
   ```

2. **Targeted Export / Sync (Single or Multiple Specific Chats):**
   Export or incrementally update only selected chat IDs (`--cid` repeatable or comma-separated).
   ```bash
   python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --mode full --cid <cid1>,<cid2>
   ```
   Optional speed toggles: `--no-canvas`, `--no-attachments`.

3. **Incremental Backward-Delta Sync (Default Full Account Sync):**
   Skips unchanged chats via bottom-peek hash + Canvas fingerprint; appends only new turns and exports only updated Canvas/attachment artifacts.
   ```bash
   python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --mode sync
   ```

4. **Offline Dashboard Rebuild (No Browser):**
   Regenerates `sessions.md` from existing local `chats/*/meta.json` and `sync_state.json`.
   ```bash
   python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --rebuild-only
   ```

## Bidirectional Deletion (`Löschen: [x]` / `Delete: [x]`)

**CRITICAL SAFETY RULE:** Never pass `--apply-deletes` without explicit user confirmation!

1. First run a preview to list chats marked `[x]` in `sessions.md`:
   ```bash
   python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --dry-run
   ```
2. Show the marked chat IDs and titles to the user and ask for explicit confirmation.
3. Only after confirmation, execute deletion in Gemini Web (local files stay archived with `deleted_in_web: true` unless the user also requests `--purge-local`):
   ```bash
   python3 ./scripts/sync_cli.py --out-dir <BACKUP_DIR> --apply-deletes
   ```

## Validation After Sync

Check the printed `SYNC_REPORT` JSON:
- Verify `"failed": []`.
- Confirm `sessions_rebuilt` counts match expectations.
- For exported `.html` Canvas demos, verify the file starts with `<!DOCTYPE html>` and contains no `data-bard-client-injected` scripts.

## Detailed Reference

Read [SYNC.md](./references/SYNC.md) only when modifying the storage schema, hash/anchor logic, or `sessions.md` format.

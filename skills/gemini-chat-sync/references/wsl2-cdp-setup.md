# WSL2 + Windows Chrome CDP Setup (Optional)

> **Security & Scope:** On native Linux, macOS, or Windows, prefer Chrome's built-in `chrome://inspect/#remote-debugging` (explicit per-session user consent) instead of a CLI debugging port. Use the steps below **only** when running `gemini-chat-sync` inside WSL2 while Chrome runs on the Windows host, bind strictly to `127.0.0.1`, use a dedicated isolated profile (never your primary browser profile), and **close the debugging Chrome window immediately after the export/sync finishes** so the port is not left open persistently.

1. **Start a temporary, loopback-only Windows Chrome session with a dedicated profile:**
   ```bat
   start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" ^
     --remote-debugging-address=127.0.0.1 ^
     --remote-debugging-port=9222 ^
     --user-data-dir="%LOCALAPPDATA%\ChromeAgentProfile" ^
     --disable-background-timer-throttling ^
     --disable-renderer-backgrounding
   ```
   Sign in to `https://gemini.google.com/app` in that isolated profile for the duration of the backup.

2. **Connect from WSL2:**
   WSL2 mirrored networking exposes `127.0.0.1:9222` and `127.0.0.1:9223` on loopback only, and `gemini-chat-sync` **auto-detects** both ports out of the box:
   ```bash
   gemini-chat-sync --out-dir /path/to/backup --doctor
   ```
   To target a different loopback port or explicit daemon name, pass `--cdp-url` and `--daemon` (or export `BU_CDP_URL` / `BU_NAME`):
   ```bash
   gemini-chat-sync \
     --out-dir /path/to/backup \
     --cdp-url http://127.0.0.1:9223 \
     --daemon win-dev \
     --doctor
   ```
   `gemini-chat-sync` preserves your configured proxy environment variables and only adds loopback hosts (`127.0.0.1`, `localhost`, `::1`) to `NO_PROXY` so local CDP traffic stays direct without bypassing proxies for external traffic.

3. **Close the debugging session after backup:**
   Once your sync/export completes, close that Windows Chrome debugging window immediately so the local CDP endpoint is torn down.

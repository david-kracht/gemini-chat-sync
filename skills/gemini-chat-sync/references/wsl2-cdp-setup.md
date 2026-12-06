# WSL2 + Windows Chrome CDP Setup (Optional)

When running `gemini-chat-sync` inside WSL2 while Chrome runs on Windows:

1. **Start Windows Chrome with a dedicated debug profile and port (e.g. `9223`):**
   ```bat
   start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" ^
     --remote-debugging-port=9223 ^
     --user-data-dir="%LOCALAPPDATA%\ChromeAgentProfile" ^
     --disable-background-timer-throttling ^
     --disable-renderer-backgrounding
   ```
   Sign in to `https://gemini.google.com/app` once in that profile.

2. **Connect from WSL2:**
   WSL2 mirrored networking exposes `127.0.0.1:9222` and `127.0.0.1:9223` directly, and `gemini-chat-sync` **auto-detects** both ports out of the box:
   ```bash
   gemini-chat-sync --out-dir /path/to/backup --doctor
   ```
   To target a different port or explicit daemon name, pass `--cdp-url` and `--daemon` (or export `BU_CDP_URL` / `BU_NAME`):
   ```bash
   gemini-chat-sync \
     --out-dir /path/to/backup \
     --cdp-url http://127.0.0.1:9223 \
     --daemon win-dev \
     --doctor
   ```
   `gemini-chat-sync` preserves your configured proxy environment variables and only adds loopback hosts (`127.0.0.1`, `localhost`, `::1`) to `NO_PROXY` so local CDP traffic stays direct without bypassing proxies for external traffic.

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
   WSL2 mirrored networking exposes `127.0.0.1:9223` directly. Pass `--cdp-url` and `--daemon` (or set `BU_CDP_URL` and `BU_NAME`):
   ```bash
   python3 scripts/sync_cli.py \
     --out-dir /path/to/backup \
     --cdp-url http://127.0.0.1:9223 \
     --daemon win-dev \
     --doctor
   ```
   `sync_cli.py` automatically strips `http_proxy` / `https_proxy` / `all_proxy` environment variables so local CDP traffic is never routed through a corporate or IDE proxy.

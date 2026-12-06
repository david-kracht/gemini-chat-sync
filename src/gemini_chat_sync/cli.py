"""Dual-use CLI for gemini-chat-sync (sync/export + multi-agent skill installer)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from gemini_chat_sync import __version__
from gemini_chat_sync.i18n import DEFAULT_LANG, available_languages, normalize_lang, resolve_lang
from gemini_chat_sync.sessions import parse_marked_deletions, rebuild_sessions

LOOPBACK_NO_PROXY_HOSTS = ('127.0.0.1', 'localhost', '::1')
AUTO_CDP_PORTS = (9222, 9223)
LOCAL_BROWSER_COMMANDS = (
	'google-chrome-stable',
	'google-chrome',
	'chromium',
	'chromium-browser',
	'microsoft-edge-stable',
	'microsoft-edge',
	'brave-browser',
	'chrome',
)


@dataclass(frozen=True)
class BrowserTarget:
	mode: str  # 'cdp_explicit' | 'cdp_ws' | 'cdp_auto' | 'local' | 'missing'
	cdp_url: str | None
	daemon: str | None
	detail: str
	ok: bool


@contextmanager
def _acquire_sync_lock(lock_path: Path) -> Iterator[None]:
	"""Acquire a non-blocking exclusive lockfile on POSIX (fcntl) and Windows (msvcrt)."""
	lock_path.parent.mkdir(parents=True, exist_ok=True)
	with lock_path.open('a+b') as lock_f:
		if os.name == 'nt':
			import msvcrt

			lock_f.seek(0)
			if lock_f.tell() == 0 and lock_path.stat().st_size == 0:
				lock_f.write(b'\0')
				lock_f.flush()
			lock_f.seek(0)
			try:
				msvcrt.locking(lock_f.fileno(), msvcrt.LK_NBLCK, 1)
			except OSError as exc:
				raise BlockingIOError(str(exc)) from exc
			try:
				yield
			finally:
				lock_f.seek(0)
				msvcrt.locking(lock_f.fileno(), msvcrt.LK_UNLCK, 1)
		else:
			import fcntl

			fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
			try:
				yield
			finally:
				fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)


def find_browser_use_binary() -> str | None:
	"""Prefer browser-use installed alongside this Python/uv tool, then fall back to PATH."""
	sibling = Path(sys.executable).resolve().parent / ('browser-use.exe' if os.name == 'nt' else 'browser-use')
	if sibling.is_file() and os.access(sibling, os.X_OK):
		return str(sibling)
	return shutil.which('browser-use')


def _is_loopback_url(url: str) -> bool:
	host = (urllib.parse.urlparse(url).hostname or '').lower()
	return host in LOOPBACK_NO_PROXY_HOSTS


def _merge_loopback_no_proxy(existing: str | None) -> str:
	entries = [item.strip() for item in (existing or '').split(',') if item.strip()]
	seen = {item.lower() for item in entries}
	for host in LOOPBACK_NO_PROXY_HOSTS:
		if host not in seen:
			entries.append(host)
			seen.add(host)
	return ','.join(entries)


def clean_env(cdp_url: str | None, daemon: str | None) -> dict[str, str]:
	"""Prepare subprocess env while preserving all user proxy settings.

	Adds loopback hosts (`127.0.0.1`, `localhost`, `::1`) to `NO_PROXY` / `no_proxy`
	so local Chrome CDP connections stay direct without bypassing proxies for external traffic.
	"""
	env = dict(os.environ)
	merged_no_proxy = _merge_loopback_no_proxy(env.get('NO_PROXY') or env.get('no_proxy'))
	env['NO_PROXY'] = merged_no_proxy
	env['no_proxy'] = merged_no_proxy
	if cdp_url:
		env['BU_CDP_URL'] = cdp_url
	if daemon:
		env['BU_NAME'] = daemon
	return env


def check_cdp_reachable(cdp_url: str, timeout: float = 3.0) -> tuple[bool, str]:
	url = cdp_url.rstrip('/') + '/json/version'
	opener = (
		urllib.request.build_opener(urllib.request.ProxyHandler({})) if _is_loopback_url(url) else urllib.request.build_opener()
	)
	try:
		with opener.open(url, timeout=timeout) as resp:
			data = json.loads(resp.read().decode('utf-8'))
			ws_url = data.get('webSocketDebuggerUrl') if isinstance(data, dict) else None
			if not isinstance(ws_url, str) or not ws_url:
				return False, f'{url}: response is not a Chrome DevTools endpoint (missing webSocketDebuggerUrl)'
			return True, f'{data.get("Browser", "Chrome")} ({url})'
	except urllib.error.HTTPError as e:
		if e.code == 403:
			return False, f'{url}: HTTP 403 (accept Chrome\'s "Allow remote debugging" prompt)'
		return False, f'{url}: {e}'
	except Exception as e:
		return False, f'{url}: {e}'


def discover_local_cdp(ports: tuple[int, ...] = AUTO_CDP_PORTS, timeout: float = 0.5) -> tuple[str, int, str] | None:
	"""Probe standard loopback CDP ports (9222, 9223) without proxies."""
	for port in ports:
		url = f'http://127.0.0.1:{port}'
		ok, detail = check_cdp_reachable(url, timeout=timeout)
		if ok:
			return url, port, detail
	return None


def find_local_browser() -> str | None:
	"""Return path to an installed local Chromium-family browser if available."""
	for key in ('BH_CHROME_PATH', 'CHROME_PATH'):
		raw = (os.environ.get(key) or '').strip()
		if raw:
			p = Path(raw).expanduser()
			if p.is_file():
				return str(p)

	for cmd in LOCAL_BROWSER_COMMANDS:
		found = shutil.which(cmd)
		if found:
			return found

	if sys.platform == 'darwin':
		app_names = (
			'Google Chrome.app/Contents/MacOS/Google Chrome',
			'Chromium.app/Contents/MacOS/Chromium',
			'Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
			'Brave Browser.app/Contents/MacOS/Brave Browser',
		)
		for root in (Path('/Applications'), Path.home() / 'Applications'):
			for rel in app_names:
				candidate = root / rel
				if candidate.is_file():
					return str(candidate)
	elif os.name == 'nt':
		win_roots = [os.environ.get(k) for k in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA')]
		win_rels = (
			Path('Google/Chrome/Application/chrome.exe'),
			Path('Microsoft/Edge/Application/msedge.exe'),
			Path('BraveSoftware/Brave-Browser/Application/brave.exe'),
		)
		for root_str in win_roots:
			if not root_str:
				continue
			for rel in win_rels:
				candidate = Path(root_str) / rel
				if candidate.is_file():
					return str(candidate)

	# Playwright Chromium installed via `browser-use install`
	pw_roots: list[Path] = []
	if os.environ.get('PLAYWRIGHT_BROWSERS_PATH'):
		pw_roots.append(Path(os.environ['PLAYWRIGHT_BROWSERS_PATH']).expanduser())
	else:
		pw_roots.extend(
			[
				Path.home() / '.cache' / 'ms-playwright',
				Path.home() / 'Library' / 'Caches' / 'ms-playwright',
			]
		)
		if os.environ.get('LOCALAPPDATA'):
			pw_roots.append(Path(os.environ['LOCALAPPDATA']) / 'ms-playwright')

	for pw_root in pw_roots:
		if not pw_root.is_dir():
			continue
		for pattern in (
			'chromium-*/chrome-linux/chrome',
			'chromium-*/chrome-linux64/chrome',
			'chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium',
			'chromium-*/chrome-win*/chrome.exe',
		):
			matches = sorted(pw_root.glob(pattern))
			for match in matches:
				if match.is_file():
					return str(match)

	return None


def resolve_browser_target(cdp_url: str | None, daemon: str | None) -> BrowserTarget:
	"""Resolve Chrome/CDP target: explicit URL/WS -> auto-detected 9222/9223 -> local browser."""
	if cdp_url:
		cdp_ok, detail = check_cdp_reachable(cdp_url)
		return BrowserTarget('cdp_explicit', cdp_url, daemon, detail, cdp_ok)

	cdp_ws = (os.environ.get('BU_CDP_WS') or '').strip()
	if cdp_ws:
		return BrowserTarget('cdp_ws', None, daemon, f'BU_CDP_WS={cdp_ws}', True)

	discovered = discover_local_cdp()
	if discovered:
		url, port, detail = discovered
		resolved_daemon = daemon or f'gemini-cdp-{port}'
		return BrowserTarget('cdp_auto', url, resolved_daemon, detail, True)

	local_browser = find_local_browser()
	if local_browser:
		return BrowserTarget('local', None, daemon, local_browser, True)

	return BrowserTarget(
		'missing',
		None,
		daemon,
		'No running Chrome CDP on 127.0.0.1:9222/9223 and no local Chrome/Chromium/Edge binary found',
		False,
	)


def _missing_browser_hint() -> str:
	return (
		'ERROR: No usable Chrome/Chromium browser or CDP endpoint found.\n'
		'Fix using one of these options:\n'
		'  1. Start Chrome with remote debugging & a dedicated profile (ports 9222/9223 are auto-detected):\n'
		'     chrome --remote-debugging-port=9222 --user-data-dir=<profile-dir>\n'
		'     (or point to a custom port with --cdp-url http://127.0.0.1:<port> / export BU_CDP_URL=...)\n'
		'  2. Or install Chrome/Chromium locally (or run `browser-use install` / set `BH_CHROME_PATH`).\n'
		'Run `gemini-chat-sync --doctor` to verify connectivity.'
	)


def run_doctor(out_dir: Path, cdp_url: str | None, daemon: str | None, lang: str = DEFAULT_LANG) -> int:
	ok = True
	bu_bin = find_browser_use_binary()
	print(f'[{"OK" if bu_bin else "FAIL"}] browser-use binary: {bu_bin or "not found in PATH or tool venv"}')
	if not bu_bin:
		ok = False

	target = resolve_browser_target(cdp_url, daemon)
	if target.mode == 'cdp_explicit':
		print(f'[{"OK" if target.ok else "FAIL"}] CDP endpoint: {target.detail}')
	elif target.mode == 'cdp_ws':
		print(f'[OK] CDP WebSocket: {target.detail}')
	elif target.mode == 'cdp_auto':
		print(f'[OK] CDP endpoint (auto-detected): {target.detail}')
	elif target.mode == 'local':
		print(f'[OK] Local browser: {target.detail} (enable chrome://inspect/#remote-debugging if not connected)')
	else:
		print(f'[FAIL] Browser / CDP: {target.detail}')
		print('       Start Chrome with `--remote-debugging-port=9222 --user-data-dir=<dir>` (auto-detected on 9222/9223),')
		print('       pass `--cdp-url http://127.0.0.1:<port>`, or install Chrome/Chromium locally (`browser-use install`).')
	if not target.ok:
		ok = False

	daemon_label = target.daemon or '(default)'
	if target.mode == 'cdp_auto' and not daemon and target.daemon:
		daemon_label = f'{target.daemon} (auto)'
	print(f'[INFO] Daemon name (BU_NAME): {daemon_label}')
	print(f'[INFO] Output language (GEMINI_SYNC_LANG): {lang} (available: {", ".join(available_languages())})')
	print(f'[{"OK" if out_dir.exists() else "WARN"}] Output directory: {out_dir}')

	marked = parse_marked_deletions(out_dir / 'sessions.md')
	print(f'[INFO] Marked for deletion in sessions.md: {len(marked)} {marked if marked else ""}'.strip())
	return 0 if ok else 1


def parse_cids(raw_cids: list[str] | None) -> list[str]:
	if not raw_cids:
		return []
	out: list[str] = []
	for item in raw_cids:
		for part in item.split(','):
			p = part.strip()
			if p and p not in out:
				out.append(p)
	return out


def _build_sync_parser() -> argparse.ArgumentParser:
	default_out = Path(os.environ.get('GEMINI_SYNC_DIR') or Path.cwd())
	parser = argparse.ArgumentParser(
		prog='gemini-chat-sync',
		description='Incremental backup, overview indexing, and bidirectional sync for Google Gemini Web chats. Run `gemini-chat-sync skill install` to install the Agent Skill.',
	)
	parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
	parser.add_argument(
		'--out-dir',
		type=Path,
		default=default_out,
		help='Backup root directory (default: $GEMINI_SYNC_DIR or current working directory)',
	)
	parser.add_argument(
		'--mode',
		choices=['overview', 'sync', 'full'],
		default='sync',
		help='overview=sidebar index only, sync=backward-delta (default), full=full re-export',
	)
	parser.add_argument('--cid', action='append', help='Target specific chat ID(s); repeatable or comma-separated')
	parser.add_argument('--no-canvas', action='store_true', help='Skip exporting Canvas documents and HTML demos')
	parser.add_argument('--no-attachments', action='store_true', help='Skip exporting attachments and images')
	parser.add_argument('--dry-run', action='store_true', help='Inspect changes and marked deletions without writing or deleting')
	parser.add_argument(
		'--apply-deletes',
		action='store_true',
		help='Execute deletions for chats marked `Delete: [x]` / `Löschen: [x]` in sessions.md',
	)
	parser.add_argument(
		'--purge-local', action='store_true', help='With --apply-deletes: also remove local chat folder instead of archiving'
	)
	parser.add_argument('--rebuild-only', action='store_true', help='Only rebuild sessions.md from local metadata (no browser)')
	parser.add_argument('--doctor', action='store_true', help='Run preflight checks (browser-use, CDP endpoint, out-dir)')
	parser.add_argument(
		'--lang',
		type=normalize_lang,
		choices=available_languages(),
		default=None,
		help=f'Output language for sessions.md & chat.md (default: $GEMINI_SYNC_LANG or {DEFAULT_LANG}; available: {", ".join(available_languages())})',
	)
	parser.add_argument(
		'--cdp-url', default=os.environ.get('BU_CDP_URL'), help='Remote CDP URL (auto-detects 127.0.0.1:9222/9223 if omitted)'
	)
	parser.add_argument('--daemon', default=os.environ.get('BU_NAME'), help='browser-use daemon name (e.g. gemini)')
	return parser


def main(argv: list[str] | None = None) -> int:
	args_list = list(sys.argv[1:] if argv is None else argv)

	# Delegate `gemini-chat-sync skill ...` just like `browser-use skill ...`
	if args_list and args_list[0] == 'skill':
		from gemini_chat_sync.skills.install import handle

		return handle(args_list[1:])

	parser = _build_sync_parser()
	args = parser.parse_args(args_list)
	out_dir = args.out_dir.resolve()
	lang = resolve_lang(args.lang)

	if args.doctor:
		return run_doctor(out_dir, args.cdp_url, args.daemon, lang=lang)

	if args.rebuild_only:
		stats = rebuild_sessions(out_dir, lang=lang)
		print(json.dumps({'rebuilt': stats}, ensure_ascii=False, indent=2))
		return 0

	bu_bin = find_browser_use_binary()
	if not bu_bin:
		print(
			'ERROR: `browser-use` not found. Install via `uv tool install gemini-chat-sync` or `uv tool install browser-use`.',
			file=sys.stderr,
		)
		return 1

	target = resolve_browser_target(args.cdp_url, args.daemon)
	if not target.ok:
		if target.mode == 'cdp_explicit':
			print(
				f'ERROR: CDP endpoint unreachable ({target.detail}). Start Chrome with remote debugging first.', file=sys.stderr
			)
		else:
			print(_missing_browser_hint(), file=sys.stderr)
		return 1

	if target.mode == 'cdp_auto':
		print(
			f'[INFO] Auto-detected Chrome CDP: {target.detail} (daemon: {target.daemon})',
			file=sys.stderr,
		)

	out_dir.mkdir(parents=True, exist_ok=True)
	lock_path = out_dir / '.sync.lock'
	try:
		with _acquire_sync_lock(lock_path):
			marked_deletes = parse_marked_deletions(out_dir / 'sessions.md')
			pkg_src_dir = Path(__file__).resolve().parent.parent
			cfg = {
				'out_dir': str(out_dir),
				'mode': args.mode,
				'cids': parse_cids(args.cid),
				'export_canvas': not args.no_canvas,
				'export_attachments': not args.no_attachments,
				'dry_run': args.dry_run,
				'apply_deletes': args.apply_deletes,
				'purge_local': args.purge_local,
				'marked_deletes': marked_deletes,
				'lang': lang,
				'pkg_src_dir': str(pkg_src_dir),
			}

			env = clean_env(target.cdp_url, target.daemon)
			env['GEMINI_SYNC_CONFIG_JSON'] = json.dumps(cfg, ensure_ascii=False)

			engine_path = Path(__file__).resolve().parent / 'engine.py'
			with engine_path.open('rb') as script_fh:
				proc = subprocess.run([bu_bin], stdin=script_fh, env=env)
			return proc.returncode
	except BlockingIOError:
		print(f'ERROR: Another sync is already running (lock held: {lock_path}).', file=sys.stderr)
		return 1


if __name__ == '__main__':
	raise SystemExit(main())

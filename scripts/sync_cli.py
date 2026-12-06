#!/usr/bin/env python3
"""Dual-Use CLI wrapper for Gemini Web Chat Sync (Features 1-4, 7, 8).

Features:
- Automatic proxy env stripping for local CDP endpoints
- Preflight check (--doctor): browser-use binary, CDP reachability, lockfile, out-dir status
- Exclusive lockfile (.sync.lock) to prevent overlapping sync runs
- Fine-grained modes: overview | sync | full, --cid filtering, --no-canvas, --no-attachments
- Safe bidirectional deletion from sessions.md (--dry-run default, --apply-deletes to confirm)
- Standalone --rebuild-only to regenerate sessions.md without opening Chrome
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

PROXY_VARS = ('http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'all_proxy', 'ALL_PROXY')


def clean_env(cdp_url: str | None, daemon: str | None) -> dict[str, str]:
	env = {k: v for k, v in os.environ.items() if k not in PROXY_VARS}
	if cdp_url:
		env['BU_CDP_URL'] = cdp_url
	if daemon:
		env['BU_NAME'] = daemon
	return env


def check_cdp_reachable(cdp_url: str) -> tuple[bool, str]:
	url = cdp_url.rstrip('/') + '/json/version'
	opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
	try:
		with opener.open(url, timeout=3.0) as resp:
			data = json.loads(resp.read().decode('utf-8'))
			return True, f"{data.get('Browser', 'Chrome')} ({url})"
	except Exception as e:
		return False, f'{url}: {e}'


def run_doctor(out_dir: Path, cdp_url: str | None, daemon: str | None) -> int:
	ok = True
	bu_bin = shutil.which('browser-use')
	print(f"[{'OK' if bu_bin else 'FAIL'}] browser-use binary: {bu_bin or 'not found in PATH'}")
	if not bu_bin:
		ok = False

	if cdp_url:
		cdp_ok, detail = check_cdp_reachable(cdp_url)
		print(f"[{'OK' if cdp_ok else 'FAIL'}] CDP endpoint: {detail}")
		if not cdp_ok:
			ok = False
	else:
		print('[INFO] CDP endpoint: local default Chrome (no --cdp-url / BU_CDP_URL set)')

	print(f"[INFO] Daemon name (BU_NAME): {daemon or '(default)'}")
	print(f"[{'OK' if out_dir.exists() else 'WARN'}] Output directory: {out_dir}")

	sys.path.insert(0, str(Path(__file__).resolve().parent))
	from rebuild_sessions import parse_marked_deletions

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


def main() -> int:
	default_out = Path(os.environ.get('GEMINI_SYNC_DIR') or Path(__file__).resolve().parent)
	parser = argparse.ArgumentParser(
		prog='sync_cli.py',
		description='Incremental backup & sync CLI for Google Gemini Web chats.',
	)
	parser.add_argument('--out-dir', type=Path, default=default_out, help='Backup root directory (default: $GEMINI_SYNC_DIR or script dir)')
	parser.add_argument('--mode', choices=['overview', 'sync', 'full'], default='sync', help='overview=sidebar index only, sync=backward-delta (default), full=full re-export')
	parser.add_argument('--cid', action='append', help='Target specific chat ID(s); repeatable or comma-separated')
	parser.add_argument('--no-canvas', action='store_true', help='Skip exporting Canvas documents/HTML demos')
	parser.add_argument('--no-attachments', action='store_true', help='Skip exporting attachments and images')
	parser.add_argument('--dry-run', action='store_true', help='Inspect changes and marked deletions without writing or deleting')
	parser.add_argument('--apply-deletes', action='store_true', help='Execute deletions for chats marked `Löschen: [x]` in sessions.md')
	parser.add_argument('--purge-local', action='store_true', help='With --apply-deletes: also remove local chat folder instead of archiving')
	parser.add_argument('--rebuild-only', action='store_true', help='Only rebuild sessions.md from local metadata (no browser)')
	parser.add_argument('--doctor', action='store_true', help='Run preflight checks (browser-use, CDP endpoint, out-dir)')
	parser.add_argument('--cdp-url', default=os.environ.get('BU_CDP_URL'), help='Remote CDP URL (e.g. http://127.0.0.1:9223 for WSL2)')
	parser.add_argument('--daemon', default=os.environ.get('BU_NAME'), help='browser-use daemon name (e.g. win-dev)')
	args = parser.parse_args()

	out_dir = args.out_dir.resolve()
	scripts_dir = Path(__file__).resolve().parent

	if args.doctor:
		return run_doctor(out_dir, args.cdp_url, args.daemon)

	sys.path.insert(0, str(scripts_dir))
	from rebuild_sessions import parse_marked_deletions, rebuild_sessions

	if args.rebuild_only:
		stats = rebuild_sessions(out_dir)
		print(json.dumps({'rebuilt': stats}, ensure_ascii=False, indent=2))
		return 0

	if not shutil.which('browser-use'):
		print('ERROR: `browser-use` not found in PATH. Install via `uv tool install browser-use`.', file=sys.stderr)
		return 1

	if args.cdp_url:
		cdp_ok, detail = check_cdp_reachable(args.cdp_url)
		if not cdp_ok:
			print(f'ERROR: CDP endpoint unreachable ({detail}). Start Chrome with remote debugging first.', file=sys.stderr)
			return 1

	out_dir.mkdir(parents=True, exist_ok=True)
	lock_path = out_dir / '.sync.lock'
	with lock_path.open('w', encoding='utf-8') as lock_f:
		try:
			fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
		except BlockingIOError:
			print(f'ERROR: Another sync is already running (lock held: {lock_path}).', file=sys.stderr)
			return 1

		marked_deletes = parse_marked_deletions(out_dir / 'sessions.md')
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
			'scripts_dir': str(scripts_dir),
		}

		env = clean_env(args.cdp_url, args.daemon)
		env['GEMINI_SYNC_CONFIG_JSON'] = json.dumps(cfg, ensure_ascii=False)

		sync_script = scripts_dir / 'sync_gemini.py'
		with sync_script.open('rb') as script_fh:
			proc = subprocess.run(['browser-use'], stdin=script_fh, env=env)
		return proc.returncode


if __name__ == '__main__':
	raise SystemExit(main())

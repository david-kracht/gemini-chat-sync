from __future__ import annotations

import json
import os
from pathlib import Path

from gemini_chat_sync import cli
from gemini_chat_sync.cli import BrowserTarget, _is_loopback_url, clean_env, main, parse_cids


def test_parse_cids_deduplicates_and_splits() -> None:
	assert parse_cids(['aaa,bbb', 'bbb', 'ccc , ddd']) == ['aaa', 'bbb', 'ccc', 'ddd']
	assert parse_cids(None) == []


def test_clean_env_preserves_proxies_and_scopes_no_proxy_to_loopback(monkeypatch) -> None:
	proxy_vars = ('http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'all_proxy', 'ALL_PROXY')
	for k in proxy_vars:
		monkeypatch.setenv(k, 'http://proxy.corp.local:8080')
	monkeypatch.setenv('NO_PROXY', 'corp.internal')
	monkeypatch.delenv('no_proxy', raising=False)

	env = clean_env('http://127.0.0.1:9223', 'win-dev')
	for k in proxy_vars:
		assert env[k] == 'http://proxy.corp.local:8080'
	assert env['NO_PROXY'] == 'corp.internal,127.0.0.1,localhost,::1'
	assert env['no_proxy'] == 'corp.internal,127.0.0.1,localhost,::1'
	assert env['BU_CDP_URL'] == 'http://127.0.0.1:9223'
	assert env['BU_NAME'] == 'win-dev'
	assert os.environ['http_proxy'] == 'http://proxy.corp.local:8080'


def test_is_loopback_url() -> None:
	assert _is_loopback_url('http://127.0.0.1:9222/json/version')
	assert _is_loopback_url('http://localhost:9223/json/version')
	assert _is_loopback_url('http://[::1]:9222/json/version')
	assert not _is_loopback_url('http://10.0.0.5:9222/json/version')


def test_cli_rebuild_only(tmp_path: Path, monkeypatch, capsys) -> None:
	monkeypatch.delenv('GEMINI_SYNC_LANG', raising=False)
	rc = main(['--out-dir', str(tmp_path), '--rebuild-only'])
	assert rc == 0
	out = json.loads(capsys.readouterr().out)
	assert out['rebuilt']['live'] == 0
	assert out['rebuilt']['lang'] == 'en'
	assert 'Incremental Sync & Review' in (tmp_path / 'sessions.md').read_text(encoding='utf-8')

	rc_de = main(['--out-dir', str(tmp_path), '--rebuild-only', '--lang', 'de-DE'])
	assert rc_de == 0
	out_de = json.loads(capsys.readouterr().out)
	assert out_de['rebuilt']['lang'] == 'de'
	assert 'Inkrementeller Sync & Review' in (tmp_path / 'sessions.md').read_text(encoding='utf-8')


def test_cli_respects_gemini_sync_lang_env(tmp_path: Path, monkeypatch, capsys) -> None:
	monkeypatch.setenv('GEMINI_SYNC_LANG', 'de_DE.UTF-8')
	rc = main(['--out-dir', str(tmp_path), '--rebuild-only'])
	assert rc == 0
	out = json.loads(capsys.readouterr().out)
	assert out['rebuilt']['lang'] == 'de'


def test_resolve_browser_target_auto_detects_cdp(monkeypatch) -> None:
	monkeypatch.delenv('BU_CDP_WS', raising=False)
	monkeypatch.setattr(
		cli,
		'discover_local_cdp',
		lambda: ('http://127.0.0.1:9223', 9223, 'Chrome/158 (http://127.0.0.1:9223/json/version)'),
	)
	monkeypatch.setattr(cli, 'find_local_browser', lambda: None)

	target = cli.resolve_browser_target(None, None)
	assert target == BrowserTarget(
		mode='cdp_auto',
		cdp_url='http://127.0.0.1:9223',
		daemon='gemini-cdp-9223',
		detail='Chrome/158 (http://127.0.0.1:9223/json/version)',
		ok=True,
	)

	target_named = cli.resolve_browser_target(None, 'win-dev')
	assert target_named.daemon == 'win-dev'


def test_resolve_browser_target_missing_fails_fast_without_spawning_browser_use(tmp_path: Path, monkeypatch, capsys) -> None:
	monkeypatch.delenv('BU_CDP_URL', raising=False)
	monkeypatch.delenv('BU_CDP_WS', raising=False)
	monkeypatch.delenv('BU_NAME', raising=False)
	monkeypatch.setattr(cli, 'find_browser_use_binary', lambda: '/usr/local/bin/browser-use')
	monkeypatch.setattr(cli, 'discover_local_cdp', lambda: None)
	monkeypatch.setattr(cli, 'find_local_browser', lambda: None)

	called = False

	def _fail_if_called(*args, **kwargs):
		nonlocal called
		called = True
		raise AssertionError('browser-use should not be invoked when no browser/CDP exists')

	monkeypatch.setattr(cli.subprocess, 'run', _fail_if_called)

	rc = main(['--out-dir', str(tmp_path), '--mode', 'overview'])
	assert rc == 1
	assert not called
	err = capsys.readouterr().err
	assert 'No usable Chrome/Chromium browser or CDP endpoint found' in err

	doc_rc = main(['--out-dir', str(tmp_path), '--doctor'])
	assert doc_rc == 1
	doc_out = capsys.readouterr().out
	assert '[FAIL] Browser / CDP:' in doc_out


def test_main_passes_auto_detected_cdp_env_to_browser_use(tmp_path: Path, monkeypatch) -> None:
	monkeypatch.delenv('BU_CDP_URL', raising=False)
	monkeypatch.delenv('BU_CDP_WS', raising=False)
	monkeypatch.delenv('BU_NAME', raising=False)
	monkeypatch.setattr(cli, 'find_browser_use_binary', lambda: '/usr/local/bin/browser-use')
	monkeypatch.setattr(
		cli,
		'discover_local_cdp',
		lambda: ('http://127.0.0.1:9223', 9223, 'Chrome/158 (http://127.0.0.1:9223/json/version)'),
	)

	captured_env: dict[str, str] = {}

	class _DummyProc:
		returncode = 0

	def _fake_run(cmd, stdin=None, env=None):
		captured_env.update(env or {})
		return _DummyProc()

	monkeypatch.setattr(cli.subprocess, 'run', _fake_run)

	rc = main(['--out-dir', str(tmp_path), '--mode', 'overview'])
	assert rc == 0
	assert captured_env['BU_CDP_URL'] == 'http://127.0.0.1:9223'
	assert captured_env['BU_NAME'] == 'gemini-cdp-9223'


def test_find_local_browser_honors_env_override(tmp_path: Path, monkeypatch) -> None:
	fake_chrome = tmp_path / 'chrome'
	fake_chrome.write_text('#!/bin/sh\n', encoding='utf-8')
	monkeypatch.setenv('BH_CHROME_PATH', str(fake_chrome))
	assert cli.find_local_browser() == str(fake_chrome)


def test_check_cdp_reachable_rejects_non_chrome_json(monkeypatch) -> None:
	class _Resp:
		def __enter__(self):
			return self

		def __exit__(self, *args):
			return False

		def read(self):
			return b'{"status": "ok"}'

	class _Opener:
		def open(self, url, timeout=3.0):
			return _Resp()

	monkeypatch.setattr(cli.urllib.request, 'build_opener', lambda *a, **kw: _Opener())
	ok, detail = cli.check_cdp_reachable('http://127.0.0.1:9222')
	assert not ok
	assert 'missing webSocketDebuggerUrl' in detail


def test_sync_lock_blocks_concurrent_acquisition_and_releases(tmp_path: Path) -> None:
	import pytest

	lock_path = tmp_path / '.sync.lock'
	with cli._acquire_sync_lock(lock_path):
		with pytest.raises(BlockingIOError):
			with cli._acquire_sync_lock(lock_path):
				pass

	# Re-acquiring after release must succeed
	with cli._acquire_sync_lock(lock_path):
		assert lock_path.exists()

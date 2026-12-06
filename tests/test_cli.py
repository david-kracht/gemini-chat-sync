from __future__ import annotations

import json
import os
from pathlib import Path

from gemini_chat_sync.cli import PROXY_VARS, clean_env, main, parse_cids


def test_parse_cids_deduplicates_and_splits() -> None:
	assert parse_cids(['aaa,bbb', 'bbb', 'ccc , ddd']) == ['aaa', 'bbb', 'ccc', 'ddd']
	assert parse_cids(None) == []


def test_clean_env_strips_proxies_and_sets_cdp(monkeypatch) -> None:
	for k in PROXY_VARS:
		monkeypatch.setenv(k, 'http://127.0.0.1:9999')
	env = clean_env('http://127.0.0.1:9223', 'win-dev')
	for k in PROXY_VARS:
		assert k not in env
	assert env['BU_CDP_URL'] == 'http://127.0.0.1:9223'
	assert env['BU_NAME'] == 'win-dev'
	assert os.environ['http_proxy'] == 'http://127.0.0.1:9999'


def test_cli_rebuild_only(tmp_path: Path, capsys) -> None:
	rc = main(['--out-dir', str(tmp_path), '--rebuild-only'])
	assert rc == 0
	out = json.loads(capsys.readouterr().out)
	assert out['rebuilt']['live'] == 0
	assert (tmp_path / 'sessions.md').exists()

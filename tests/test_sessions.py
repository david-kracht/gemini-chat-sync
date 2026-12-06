from __future__ import annotations

import json
from pathlib import Path

from gemini_chat_sync.sessions import parse_marked_deletions, rebuild_sessions


def _seed_sample_backup(tmp_path: Path) -> None:
	(tmp_path / 'sync_state.json').write_text(
		json.dumps({'last_sync': '2026-12-06T12:00:00+01:00', 'chats': {}}),
		encoding='utf-8',
	)
	(tmp_path / 'branches.md').write_text('## 🌿 Custom Branches\n- Cluster A\n', encoding='utf-8')

	chats = tmp_path / 'chats'
	for meta in [
		{
			'cid': '1111222233334444',
			'title': 'Pinned Demo',
			'pinned': True,
			'sidebar_index': 1,
			'turns_count': 3,
			'canvas_files': ['canvas/demo.html'],
			'attachment_files': ['attachments/cli.py'],
			'summary': 'Demo summary.',
			'deleted_in_web': False,
		},
		{
			'cid': '5555666677778888',
			'title': 'Overview Only',
			'pinned': False,
			'sidebar_index': 2,
			'turns_count': None,
			'canvas_files': [],
			'attachment_files': [],
			'summary': '',
			'deleted_in_web': False,
		},
		{
			'cid': '99990000aaaabbbb',
			'title': 'Archived Chat',
			'pinned': False,
			'sidebar_index': 9,
			'turns_count': 4,
			'canvas_files': [],
			'attachment_files': [],
			'summary': 'Archived summary.',
			'deleted_in_web': True,
		},
	]:
		cdir = chats / meta['cid']
		cdir.mkdir(parents=True)
		(cdir / 'meta.json').write_text(json.dumps(meta), encoding='utf-8')


def test_parse_marked_deletions_de_and_en(tmp_path: Path) -> None:
	sessions = tmp_path / 'sessions.md'
	sessions.write_text(
		'\n'.join(
			[
				'- **#1** 📌 **[Chat A](./chats/aaaa1111bbbb2222/chat.md)** (`aaaa1111bbbb2222`) — Löschen: [x]',
				'- **#2** **[Chat B](./chats/cccc3333dddd4444/chat.md)** (`cccc3333dddd4444`) — Löschen: [ ]',
				'- **#3** **[Chat C](./chats/eeee5555ffff6666/chat.md)** (`eeee5555ffff6666`) — Delete: [X]',
			]
		)
		+ '\n',
		encoding='utf-8',
	)
	assert parse_marked_deletions(sessions) == ['aaaa1111bbbb2222', 'eeee5555ffff6666']


def test_rebuild_sessions_defaults_to_english(tmp_path: Path) -> None:
	_seed_sample_backup(tmp_path)

	stats = rebuild_sessions(tmp_path)
	assert stats == {'live': 2, 'pinned': 1, 'archived': 1, 'marked_for_delete': [], 'lang': 'en'}

	content = (tmp_path / 'sessions.md').read_text(encoding='utf-8')
	assert '## 🌿 Custom Branches' in content
	assert '## 📌 Pinned Chats (`#1`–`#1`)' in content
	assert '## 💬 Other Chats (`#2`–`#2`)' in content
	assert '[x] Canvas (1)' in content
	assert '[`demo.html`](./chats/1111222233334444/canvas/demo.html)' in content
	assert '[`cli.py`](./chats/1111222233334444/attachments/cli.py)' in content
	assert '*(overview only)*' in content
	assert '[DEL] [Archived Chat]' in content
	assert 'Delete: [ ]' in content


def test_rebuild_sessions_german_and_cross_language_preservation(tmp_path: Path) -> None:
	_seed_sample_backup(tmp_path)

	stats_de = rebuild_sessions(tmp_path, lang='de')
	assert stats_de == {'live': 2, 'pinned': 1, 'archived': 1, 'marked_for_delete': [], 'lang': 'de'}

	content_de = (tmp_path / 'sessions.md').read_text(encoding='utf-8')
	assert '## 📌 Angepinnte Chats (`#1`–`#1`)' in content_de
	assert '*(nur Übersicht)*' in content_de
	assert 'Löschen: [ ]' in content_de

	# Mark a chat for deletion in German, then rebuild in English — mark must survive!
	(tmp_path / 'sessions.md').write_text(
		content_de.replace('— Löschen: [ ]', '— Löschen: [x]', 1),
		encoding='utf-8',
	)
	stats_en = rebuild_sessions(tmp_path, lang='en')
	assert stats_en['marked_for_delete'] == ['1111222233334444']
	assert 'Delete: [x]' in (tmp_path / 'sessions.md').read_text(encoding='utf-8')

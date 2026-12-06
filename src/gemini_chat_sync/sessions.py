"""Rebuild sessions.md from sync_state.json + chats/*/meta.json and parse deletion checkboxes."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from gemini_chat_sync.i18n import DEFAULT_LANG, all_delete_labels, normalize_lang, t

CID_IN_LINE_RE = re.compile(r'\./chats/([a-zA-Z0-9_-]+)/chat\.md|`([a-f0-9]{12,32})`')


def _delete_line_re() -> re.Pattern[str]:
	escaped = '|'.join(re.escape(label) for label in all_delete_labels())
	return re.compile(rf'(?:{escaped})\s*:\s*\[x\]', re.IGNORECASE)


def atomic_write_text(path: Path, content: str) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
	tmp.write_text(content, encoding='utf-8')
	os.replace(tmp, path)


def atomic_write_json(path: Path, data: dict) -> None:
	atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def parse_marked_deletions(sessions_md_path: Path) -> list[str]:
	"""Return unique chat IDs marked with `<DeleteLabel>: [x]` in sessions.md across all locales."""
	if not sessions_md_path.exists():
		return []
	delete_re = _delete_line_re()
	marked: list[str] = []
	seen: set[str] = set()
	for line in sessions_md_path.read_text(encoding='utf-8').splitlines():
		if not delete_re.search(line):
			continue
		m = CID_IN_LINE_RE.search(line)
		if not m:
			continue
		cid = m.group(1) or m.group(2)
		if cid and cid not in seen:
			seen.add(cid)
			marked.append(cid)
	return marked


def _extract_existing_branches_block(sessions_md_path: Path) -> str | None:
	"""Preserve optional user-maintained branches section from branches.md or existing sessions.md."""
	branches_file = sessions_md_path.parent / 'branches.md'
	if branches_file.exists():
		txt = branches_file.read_text(encoding='utf-8').strip()
		if txt:
			return txt
	if not sessions_md_path.exists():
		return None
	text = sessions_md_path.read_text(encoding='utf-8')
	m = re.search(
		r'(## 🌿 [^\n]+.*?)(?=\n---\n\n## 📌|\n---\n\n## 💬|\Z)',
		text,
		re.DOTALL,
	)
	return m.group(1).strip() if m else None


def _format_entry(idx: int, m: dict, marked_set: set[str], lang: str = DEFAULT_LANG) -> list[str]:
	cid = m['cid']
	title = (m.get('title') or t('sessions.untitled', lang)).replace('[', '\\[').replace(']', '\\]')
	pin_badge = ' 📌' if m.get('pinned') else ''
	turns = m.get('turns_count')
	turns_label = str(turns) if isinstance(turns, int) else t('sessions.turns_overview_only', lang)
	url = m.get('url') or f'https://gemini.google.com/app/{cid}'

	c_files = m.get('canvas_files') or []
	a_files = m.get('attachment_files') or []
	has_canvas = len(c_files) > 0
	canvas_box = f'[x] Canvas ({len(c_files)})' if has_canvas else '[ ] Canvas'

	all_files: list[str] = []
	for cf in c_files:
		all_files.append(f'[`{Path(cf).name}`](./chats/{cid}/{cf.replace(" ", "%20")})')
	for af in a_files:
		all_files.append(f'[`{Path(af).name}`](./chats/{cid}/{af.replace(" ", "%20")})')

	files_part = (t('sessions.files_prefix', lang) + ', '.join(all_files)) if all_files else ''
	del_box = '[x]' if cid in marked_set else '[ ]'
	delete_label = t('sessions.delete_label', lang)

	chat_md_rel = f'./chats/{cid}/chat.md'
	summary = (m.get('summary') or '').strip()
	if not summary:
		if turns is None:
			summary = t('sessions.summary_overview_only', lang)
		else:
			summary = t('sessions.summary_missing', lang)
	drift = m.get('scope_drift')

	out = [
		f'- **#{idx}**{pin_badge} **[{title}]({chat_md_rel})** (`{cid}` · [Gemini]({url})) — Turns: {turns_label} · {canvas_box}{files_part} — {delete_label}: {del_box}'
	]
	out.append(f'  > {summary}')
	if drift:
		out.append(f'  > **{t("sessions.scope_drift_label", lang)}:** {drift}')
	return out


def rebuild_sessions(base_dir: Path, preserve_marked: bool = True, lang: str = DEFAULT_LANG) -> dict:
	base_dir = Path(base_dir).resolve()
	lang = normalize_lang(lang)
	chats_dir = base_dir / 'chats'
	state_path = base_dir / 'sync_state.json'
	sessions_path = base_dir / 'sessions.md'

	state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {}
	marked_set = set(parse_marked_deletions(sessions_path)) if preserve_marked else set()
	branches_block = _extract_existing_branches_block(sessions_path)

	all_metas: list[dict] = []
	if chats_dir.exists():
		for d in chats_dir.iterdir():
			mp = d / 'meta.json'
			if mp.exists():
				all_metas.append(json.loads(mp.read_text(encoding='utf-8')))

	live_metas = sorted(
		[m for m in all_metas if not m.get('deleted_in_web')],
		key=lambda m: (0 if m.get('pinned') else 1, m.get('sidebar_index', 9999), m.get('cid', '')),
	)
	deleted_metas = sorted(
		[m for m in all_metas if m.get('deleted_in_web')],
		key=lambda m: (m.get('title') or '').lower(),
	)

	pinned_count = sum(1 for m in live_metas if m.get('pinned'))
	unpinned_count = len(live_metas) - pinned_count

	sync_doc_link = '[`SYNC.md`](./SYNC.md)' if (base_dir / 'SYNC.md').exists() else '`SYNC.md`'
	last_sync = state.get('last_sync', t('sessions.last_sync_unknown', lang))
	delete_label = t('sessions.delete_label', lang)

	lines = [
		t('sessions.title', lang),
		'',
		t('sessions.protocol_notice', lang, sync_doc_link=sync_doc_link),
		'',
		t('sessions.last_sync_line', lang, last_sync=last_sync),
		t(
			'sessions.counts_line',
			lang,
			live=len(live_metas),
			pinned=pinned_count,
			unpinned=unpinned_count,
			archived=len(deleted_metas),
		),
		t('sessions.storage_layout_line', lang),
		'',
		t('sessions.delete_heading', lang),
		t('sessions.delete_step1', lang, delete_label=delete_label),
		t('sessions.delete_step2', lang),
		'',
		'---',
		'',
	]

	if branches_block:
		lines.extend([branches_block, '', '---', ''])

	if pinned_count > 0:
		lines.extend([t('sessions.pinned_heading', lang, count=pinned_count), ''])

	switched = False
	for i, m in enumerate(live_metas, 1):
		if not m.get('pinned') and not switched:
			switched = True
			if pinned_count > 0:
				lines.extend(['', '---', ''])
			lines.extend([t('sessions.other_heading', lang, start=i, end=len(live_metas)), ''])
		lines.extend(_format_entry(i, m, marked_set, lang=lang))

	if deleted_metas:
		lines.extend(
			[
				'',
				'---',
				'',
				t('sessions.archived_heading', lang, count=len(deleted_metas)),
				'',
			]
		)
		for m in deleted_metas:
			cid = m['cid']
			title = (m.get('title') or t('sessions.untitled', lang)).replace('[', '\\[').replace(']', '\\]')
			lines.append(f'- **[DEL] [{title}](./chats/{cid}/chat.md)** (`{cid}`) — Turns: {m.get("turns_count", 0)}')
			if m.get('summary'):
				lines.append(f'  > {m["summary"]}')

	atomic_write_text(sessions_path, '\n'.join(lines) + '\n')
	return {
		'live': len(live_metas),
		'pinned': pinned_count,
		'archived': len(deleted_metas),
		'marked_for_delete': sorted(marked_set),
		'lang': lang,
	}

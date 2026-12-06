#!/usr/bin/env python3
"""Rebuild sessions.md from sync_state.json + chats/*/meta.json and parse deletion checkboxes.

Dual-use module:
- Imported by sync_gemini.py / sync_cli.py
- Run standalone: python3 rebuild_sessions.py --out-dir <path>
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

DELETE_LINE_RE = re.compile(
	r'(?:L(?:ö|oe)schen|Delete)\s*:\s*\[x\]',
	re.IGNORECASE,
)
CID_IN_LINE_RE = re.compile(r'\./chats/([a-zA-Z0-9_-]+)/chat\.md|`([a-f0-9]{12,32})`')


def atomic_write_text(path: Path, content: str) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
	tmp.write_text(content, encoding='utf-8')
	os.replace(tmp, path)


def parse_marked_deletions(sessions_md_path: Path) -> list[str]:
	"""Return unique chat IDs marked with `Löschen: [x]` or `Delete: [x]` in sessions.md."""
	if not sessions_md_path.exists():
		return []
	marked: list[str] = []
	seen: set[str] = set()
	for line in sessions_md_path.read_text(encoding='utf-8').splitlines():
		if not DELETE_LINE_RE.search(line):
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
		r'(## 🌿 Erkannte Chat-Branches.*?)(?=\n---\n\n## 📌|\n---\n\n## 💬|\Z)',
		text,
		re.DOTALL,
	)
	return m.group(1).strip() if m else None


def _format_entry(idx: int, m: dict, marked_set: set[str]) -> list[str]:
	cid = m['cid']
	title = (m.get('title') or '(Ohne Titel)').replace('[', '\\[').replace(']', '\\]')
	pin_badge = ' 📌' if m.get('pinned') else ''
	turns = m.get('turns_count')
	turns_label = str(turns) if isinstance(turns, int) else '*(nur Übersicht)*'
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

	files_part = (' · Dateien in diesem Chat: ' + ', '.join(all_files)) if all_files else ''
	del_box = '[x]' if cid in marked_set else '[ ]'

	chat_md_rel = f'./chats/{cid}/chat.md'
	summary = (m.get('summary') or '').strip()
	if not summary:
		if turns is None:
			summary = 'Nur im Overview-Modus erfasst (noch nicht vollständig exportiert).'
		else:
			summary = 'Keine Zusammenfassung vorhanden.'
	drift = m.get('scope_drift')

	out = [
		f'- **#{idx}**{pin_badge} **[{title}]({chat_md_rel})** (`{cid}` · [Gemini]({url})) — Turns: {turns_label} · {canvas_box}{files_part} — Löschen: {del_box}'
	]
	out.append(f'  > {summary}')
	if drift:
		out.append(f'  > **Scope-Drift:** {drift}')
	return out


def rebuild_sessions(base_dir: Path, preserve_marked: bool = True) -> dict:
	base_dir = Path(base_dir).resolve()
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
	lines = [
		'# Gemini Browser Sessions — Inkrementeller Sync & Review',
		'',
		f'> **Agent-Protokoll:** Verbindliche Sync-, Delta- und Format-Regeln stehen in {sync_doc_link}.',
		'',
		f'- **Letzter Sync:** `{state.get("last_sync", "unbekannt")}`',
		f'- **Live-Chats:** {len(live_metas)} (**{pinned_count}** 📌 Angepinnt · **{unpinned_count}** Weitere) | **Im Web gelöscht (lokal archiviert):** {len(deleted_metas)}',
		'- **Speicher-Layout:** Stabile Ordner nach Chat-ID (`chats/<cid>/chat.md`, `meta.json`, `canvas/`, `attachments/`)',
		'',
		'## So markierst du Chats zum Löschen',
		'1. Setze am **Zeilenende** des gewünschten Chats `Löschen: [ ]` auf `Löschen: [x]`.',
		'2. Führe danach `./sync.sh --dry-run` zur Vorschau und `./sync.sh --apply-deletes` zum Ausführen aus (oder weise den Agenten entsprechend an).',
		'',
		'---',
		'',
	]

	if branches_block:
		lines.extend([branches_block, '', '---', ''])

	if pinned_count > 0:
		lines.extend([f'## 📌 Angepinnte Chats (`#1`–`#{pinned_count}`)', ''])

	switched = False
	for i, m in enumerate(live_metas, 1):
		if not m.get('pinned') and not switched:
			switched = True
			if pinned_count > 0:
				lines.extend(['', '---', ''])
			lines.extend([f'## 💬 Weitere Chats (`#{i}`–`#{len(live_metas)}`)', ''])
		lines.extend(_format_entry(i, m, marked_set))

	if deleted_metas:
		lines.extend([
			'',
			'---',
			'',
			f'## 🗄️ Im Web gelöscht, lokal archiviert ({len(deleted_metas)})',
			'',
		])
		for m in deleted_metas:
			cid = m['cid']
			title = (m.get('title') or '(Ohne Titel)').replace('[', '\\[').replace(']', '\\]')
			lines.append(f'- **[DEL] [{title}](./chats/{cid}/chat.md)** (`{cid}`) — Turns: {m.get("turns_count", 0)}')
			if m.get('summary'):
				lines.append(f'  > {m["summary"]}')

	atomic_write_text(sessions_path, '\n'.join(lines) + '\n')
	return {
		'live': len(live_metas),
		'pinned': pinned_count,
		'archived': len(deleted_metas),
		'marked_for_delete': sorted(marked_set),
	}


def main() -> None:
	parser = argparse.ArgumentParser(description='Rebuild sessions.md from local Gemini chat metadata.')
	parser.add_argument('--out-dir', type=Path, default=Path(__file__).resolve().parent, help='Backup root directory')
	parser.add_argument('--list-deletes', action='store_true', help='Only print CIDs marked with Löschen: [x]')
	args = parser.parse_args()

	if args.list_deletes:
		marked = parse_marked_deletions(args.out_dir / 'sessions.md')
		print(json.dumps({'marked_for_delete': marked}, ensure_ascii=False))
		return

	stats = rebuild_sessions(args.out_dir)
	print(f"REBUILT: live={stats['live']} (pinned={stats['pinned']}), archived={stats['archived']}, marked_for_delete={len(stats['marked_for_delete'])}")


if __name__ == '__main__':
	main()

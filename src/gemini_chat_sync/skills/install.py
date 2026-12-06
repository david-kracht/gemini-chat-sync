"""Multi-framework Agent Skill installer (modeled after browser-use)."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from gemini_chat_sync.skills import SKILL_DIR, SKILL_NAME, skill_text

DEFAULT_TARGET = 'all'


def _xdg_config_home() -> Path:
	config_home = os.environ.get('XDG_CONFIG_HOME')
	if config_home:
		return Path(config_home).expanduser()
	return Path.home() / '.config'


def _home_skill_dir(assistant: str) -> Path:
	return Path.home() / f'.{assistant}' / 'skills' / SKILL_NAME


TARGET_DIR_BUILDERS = {
	'agents': lambda: _home_skill_dir('agents'),
	'antigravity': lambda: Path.home() / '.gemini' / 'config' / 'skills' / SKILL_NAME,
	'claude': lambda: _home_skill_dir('claude'),
	'codex': lambda: _home_skill_dir('codex'),
	'copilot': lambda: _home_skill_dir('copilot'),
	'cursor': lambda: _home_skill_dir('cursor'),
	'gemini': lambda: _home_skill_dir('gemini'),
	'openclaw': lambda: _home_skill_dir('openclaw'),
	'opencode': lambda: _xdg_config_home() / 'opencode' / 'skills' / SKILL_NAME,
}

TARGET_NAMES = tuple(TARGET_DIR_BUILDERS)


def _all_target_skill_dirs() -> list[Path]:
	dirs: list[Path] = []
	for name, builder in TARGET_DIR_BUILDERS.items():
		d = builder()
		if name == 'agents':
			dirs.append(d)
			continue
		# Only install into agent frameworks whose home config root exists
		root = d.parents[1] if name != 'antigravity' else (Path.home() / '.gemini' / 'config')
		if root.is_dir() and d not in dirs:
			dirs.append(d)
	return dirs


def _resolve_output_dirs(target: str, custom_path: Path | None) -> list[Path]:
	if custom_path is None:
		if target == 'all':
			return _all_target_skill_dirs()
		return [TARGET_DIR_BUILDERS[target]()]

	path = custom_path.expanduser()
	if path.suffix == '.md':
		return [path.parent]
	return [path]


def _copy_skill_bundle(target_dir: Path) -> None:
	# Replace symlinks with a clean standalone bundle copy so `uv` tool updates propagate safely
	if target_dir.is_symlink():
		target_dir.unlink()
	target_dir.mkdir(parents=True, exist_ok=True)
	for src in SKILL_DIR.rglob('*'):
		rel = src.relative_to(SKILL_DIR)
		dst = target_dir / rel
		if src.is_dir():
			dst.mkdir(parents=True, exist_ok=True)
		else:
			dst.parent.mkdir(parents=True, exist_ok=True)
			shutil.copy2(src, dst)


def _build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(
		prog='gemini-chat-sync skill',
		description='Print or install the gemini-chat-sync Agent Skill (SKILL.md + references).',
	)
	subparsers = parser.add_subparsers(dest='command')

	subparsers.add_parser('show', help='Print SKILL.md to stdout')

	install = subparsers.add_parser('install', help='Install SKILL.md + references into agent skill directories')
	install.add_argument(
		'--target',
		choices=sorted([*TARGET_NAMES, 'all']),
		default=DEFAULT_TARGET,
		help='Agent framework skill directory to install into (default: all detected + ~/.agents)',
	)
	install.add_argument(
		'--path',
		type=Path,
		help='Custom target directory (e.g. ./.agents/skills/gemini-chat-sync)',
	)
	return parser


def handle(argv: list[str]) -> int:
	parser = _build_parser()
	args = parser.parse_args(argv)
	command = args.command or 'show'

	if command == 'show':
		text = skill_text()
		sys.stdout.flush()
		sys.stdout.buffer.write(text.encode('utf-8'))
		sys.stdout.buffer.flush()
		return 0

	if command == 'install':
		output_dirs = _resolve_output_dirs(args.target, args.path)
		failed = False
		for target_dir in output_dirs:
			try:
				_copy_skill_bundle(target_dir)
			except OSError as exc:
				print(f'Error: cannot install to {target_dir}: {exc}', file=sys.stderr)
				failed = True
				continue
			print(f'Installed gemini-chat-sync skill to {target_dir}')
		return 1 if failed else 0

	parser.print_help()
	return 1

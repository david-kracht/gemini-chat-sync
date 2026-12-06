from __future__ import annotations

from pathlib import Path

from gemini_chat_sync.cli import main
from gemini_chat_sync.skills import skill_text


def test_skill_frontmatter_is_framework_neutral() -> None:
	text = skill_text()
	assert text.startswith('---\nname: gemini-chat-sync\n')
	assert 'openclaw' not in text.lower()
	assert 'gemini-chat-sync --out-dir' in text


def test_skill_show_prints_markdown(capsys) -> None:
	rc = main(['skill', 'show'])
	assert rc == 0
	captured = capsys.readouterr().out
	assert 'name: gemini-chat-sync' in captured


def test_skill_install_custom_path_copies_bundle(tmp_path: Path) -> None:
	dest = tmp_path / 'custom-skill'
	rc = main(['skill', 'install', '--path', str(dest)])
	assert rc == 0
	assert (dest / 'SKILL.md').is_file()
	assert (dest / 'references' / 'SYNC.md').is_file()
	assert (dest / 'references' / 'wsl2-cdp-setup.md').is_file()

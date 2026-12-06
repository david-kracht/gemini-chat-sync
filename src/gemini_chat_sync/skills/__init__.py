"""Bundled Agent Skill and multi-framework installer for gemini-chat-sync."""

from __future__ import annotations

from pathlib import Path

SKILL_NAME = 'gemini-chat-sync'


def _resolve_skill_dir() -> Path:
	"""Resolve skill bundle inside wheel install or editable source checkout."""
	packaged = Path(__file__).resolve().parent / SKILL_NAME
	if (packaged / 'SKILL.md').is_file():
		return packaged
	repo_fallback = Path(__file__).resolve().parents[3] / 'skills' / SKILL_NAME
	if (repo_fallback / 'SKILL.md').is_file():
		return repo_fallback
	return packaged


SKILL_DIR = _resolve_skill_dir()


def skill_text() -> str:
	return (SKILL_DIR / 'SKILL.md').read_text(encoding='utf-8')


__all__ = ['SKILL_DIR', 'SKILL_NAME', 'skill_text']

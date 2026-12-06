"""Bundled Agent Skill and multi-framework installer for gemini-chat-sync."""

from __future__ import annotations

from pathlib import Path

SKILL_NAME = 'gemini-chat-sync'
SKILL_DIR = Path(__file__).resolve().parent / SKILL_NAME


def skill_text() -> str:
	return (SKILL_DIR / 'SKILL.md').read_text(encoding='utf-8')


__all__ = ['SKILL_DIR', 'SKILL_NAME', 'skill_text']

"""Dual-use incremental backup and sync for Google Gemini Web chats."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
	__version__ = version('gemini-chat-sync')
except PackageNotFoundError:
	__version__ = '0.0.0-dev'

__all__ = ['__version__']

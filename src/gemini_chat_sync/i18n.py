"""Zero-dependency, JSON-catalog-based internationalization (i18n) for gemini-chat-sync.

Best-practice design:
- Canonical English catalog (`locales/en.json`) acts as source of truth and automatic key fallback.
- Adding a new language requires only dropping a new `<iso-code>.json` file into `locales/`.
- Supports BCP-47 / POSIX locale normalization (e.g. `de_DE.UTF-8`, `de-AT` -> `de`).
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from importlib import resources

DEFAULT_LANG = 'en'
_LOCALE_SPLIT_RE = re.compile(r'[-_.@]')


def normalize_lang(raw: str | None) -> str:
	"""Normalize a BCP-47 or POSIX locale tag to its lowercase base ISO 639-1 code."""
	if not raw:
		return DEFAULT_LANG
	cleaned = raw.strip().lower()
	if not cleaned:
		return DEFAULT_LANG
	return _LOCALE_SPLIT_RE.split(cleaned, maxsplit=1)[0] or DEFAULT_LANG


@lru_cache(maxsize=1)
def available_languages() -> tuple[str, ...]:
	"""Discover all bundled locale codes from `gemini_chat_sync/locales/*.json`."""
	pkg = resources.files('gemini_chat_sync.locales')
	codes = sorted(entry.name[:-5] for entry in pkg.iterdir() if entry.name.endswith('.json'))
	if DEFAULT_LANG in codes:
		codes.remove(DEFAULT_LANG)
		codes.insert(0, DEFAULT_LANG)
	return tuple(codes)


def resolve_lang(explicit: str | None = None) -> str:
	"""Resolve effective language: explicit `--lang` > `$GEMINI_SYNC_LANG` > `en`."""
	supported = available_languages()
	if explicit is not None:
		code = normalize_lang(explicit)
		if code not in supported:
			raise ValueError(f'Unsupported language {explicit!r}. Available: {", ".join(supported)}')
		return code

	env_raw = os.environ.get('GEMINI_SYNC_LANG')
	if env_raw:
		code = normalize_lang(env_raw)
		if code in supported:
			return code

	return DEFAULT_LANG


def _read_raw_catalog(code: str) -> dict[str, str]:
	data = json.loads(resources.files('gemini_chat_sync.locales').joinpath(f'{code}.json').read_text(encoding='utf-8'))
	return {str(k): str(v) for k, v in data.items()}


@lru_cache(maxsize=16)
def load_catalog(lang: str = DEFAULT_LANG) -> dict[str, str]:
	"""Load message catalog for `lang` with automatic per-key fallback to English."""
	base = _read_raw_catalog(DEFAULT_LANG)
	code = normalize_lang(lang)
	if code == DEFAULT_LANG or code not in available_languages():
		return base
	merged = dict(base)
	merged.update(_read_raw_catalog(code))
	return merged


@lru_cache(maxsize=1)
def all_delete_labels() -> tuple[str, ...]:
	"""Collect delete checkbox labels across all bundled locales (plus ASCII aliases)."""
	labels: list[str] = []
	for code in available_languages():
		label = _read_raw_catalog(code).get('sessions.delete_label', '').strip()
		if label and label not in labels:
			labels.append(label)
		ascii_alias = label.replace('ö', 'oe').replace('Ö', 'Oe').replace('ä', 'ae').replace('ü', 'ue')
		if ascii_alias and ascii_alias not in labels:
			labels.append(ascii_alias)
	return tuple(labels or ('Delete', 'Löschen', 'Loeschen'))


def t(key: str, lang: str = DEFAULT_LANG, **kwargs: object) -> str:
	"""Translate `key` for `lang`, applying `.format(**kwargs)` when placeholders are given."""
	catalog = load_catalog(lang)
	template = catalog.get(key)
	if template is None:
		raise KeyError(f'Unknown i18n key: {key!r}')
	return template.format(**kwargs) if kwargs else template

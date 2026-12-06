from __future__ import annotations

import string

import pytest

from gemini_chat_sync.i18n import (
	DEFAULT_LANG,
	_read_raw_catalog,
	all_delete_labels,
	available_languages,
	load_catalog,
	normalize_lang,
	resolve_lang,
	t,
)


def _placeholders(template: str) -> set[str]:
	return {field_name for _, field_name, _, _ in string.Formatter().parse(template) if field_name is not None}


def test_available_languages_contains_en_first_and_de() -> None:
	langs = available_languages()
	assert langs[0] == DEFAULT_LANG == 'en'
	assert 'de' in langs


def test_all_locales_match_english_keys_and_placeholders() -> None:
	en = _read_raw_catalog('en')
	assert en, 'English catalog must not be empty'

	for lang in available_languages():
		cat = _read_raw_catalog(lang)
		assert set(cat.keys()) == set(en.keys()), f'Locale {lang!r} key mismatch with en.json'
		for key, en_val in en.items():
			val = cat[key]
			assert isinstance(val, str) and val.strip(), f'Locale {lang!r} key {key!r} must be non-empty'
			assert _placeholders(val) == _placeholders(en_val), (
				f'Locale {lang!r} key {key!r} placeholder mismatch: {val!r} vs {en_val!r}'
			)


def test_normalize_lang_handles_bcp47_and_posix() -> None:
	assert normalize_lang(None) == 'en'
	assert normalize_lang('') == 'en'
	assert normalize_lang('EN') == 'en'
	assert normalize_lang('en-US') == 'en'
	assert normalize_lang('de_DE.UTF-8') == 'de'
	assert normalize_lang('de-AT@euro') == 'de'


def test_resolve_lang_precedence_and_validation(monkeypatch) -> None:
	monkeypatch.delenv('GEMINI_SYNC_LANG', raising=False)
	assert resolve_lang() == 'en'

	monkeypatch.setenv('GEMINI_SYNC_LANG', 'de_DE.UTF-8')
	assert resolve_lang() == 'de'
	assert resolve_lang('en') == 'en'

	monkeypatch.setenv('GEMINI_SYNC_LANG', 'xx_INVALID')
	assert resolve_lang() == 'en'

	with pytest.raises(ValueError, match='Unsupported language'):
		resolve_lang('zz')


def test_load_catalog_unknown_falls_back_to_english() -> None:
	assert load_catalog('zz') == load_catalog('en')
	assert t('sessions.delete_label', 'en') == 'Delete'
	assert t('sessions.delete_label', 'de') == 'Löschen'
	assert 'Delete' in all_delete_labels()
	assert 'Löschen' in all_delete_labels()
	assert 'Loeschen' in all_delete_labels()

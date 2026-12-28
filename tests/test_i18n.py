from string import Formatter

import pytest

from src.ui import i18n
from src.ui.i18n.fr import STRINGS as FR
from src.ui.i18n.ru import STRINGS as RU


def _fields(text: str) -> list[tuple]:
    return sorted(
        (field, spec, conversion)
        for _, field, spec, conversion in Formatter().parse(text)
        if field is not None
    )


@pytest.mark.parametrize("code", [code for code in i18n.LANGUAGES.values() if code != "fr"])
def test_catalog_preserves_keys_and_format_fields(code):
    strings = i18n._CATALOG[code]
    assert strings.keys() == FR.keys()
    for key, reference in FR.items():
        assert strings[key].strip(), key
        assert _fields(strings[key]) == _fields(reference), key


def test_russian_language_selection(monkeypatch):
    monkeypatch.setattr(i18n.st, "session_state", {"lang": i18n.LANGUAGES["Русский"]})
    assert i18n.get_t() is RU

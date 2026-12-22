from string import Formatter

from src.ui import i18n
from src.ui.i18n.fr import STRINGS as FR
from src.ui.i18n.ru import STRINGS as RU


def test_russian_catalog_preserves_keys_and_format_fields():
    assert RU.keys() == FR.keys()
    formatter = Formatter()
    for key, reference in FR.items():
        assert RU[key].strip(), key
        reference_fields = [
            (field, spec, conversion)
            for _, field, spec, conversion in formatter.parse(reference)
            if field is not None
        ]
        translated_fields = [
            (field, spec, conversion)
            for _, field, spec, conversion in formatter.parse(RU[key])
            if field is not None
        ]
        assert sorted(translated_fields) == sorted(reference_fields), key


def test_russian_language_selection(monkeypatch):
    monkeypatch.setattr(i18n.st, "session_state", {"lang": i18n.LANGUAGES["Русский"]})
    assert i18n.get_t() is RU

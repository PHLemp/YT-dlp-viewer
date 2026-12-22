"""Internationalisation helpers for YT-DLP GUI.

Adding a new language
---------------------
1. Create ``src/ui/i18n/<code>.py`` with a ``STRINGS: dict[str, str]`` dict,
   using ``fr.py`` as a template (it is the reference language).
2. Add an entry to ``LANGUAGES`` below: ``"Display name": "<code>"``.
3. Import the new module and register it in ``_CATALOG``.

That is all — the sidebar language picker and ``get_t()`` work automatically.
"""

import streamlit as st

from .en import STRINGS as _en
from .fr import STRINGS as _fr
from .es import STRINGS as _es
from .zh import STRINGS as _zh
from .de import STRINGS as _de
from .nl import STRINGS as _nl
from .ru import STRINGS as _ru

# Ordered dict — display order in the sidebar language selector
LANGUAGES: dict[str, str] = {
    "Français":   "fr",
    "English":    "en",
    "Español":    "es",
    "中文 (简体)": "zh",
    "Deutsch":    "de",
    "Nederlands": "nl",
    "Русский":    "ru",
}

DEFAULT_LANG: str = "fr"

_CATALOG: dict[str, dict[str, str]] = {
    "fr": _fr,
    "en": _en,
    "es": _es,
    "zh": _zh,
    "de": _de,
    "nl": _nl,
    "ru": _ru,
}


def get_t() -> dict[str, str]:
    """Return the translation dict for the current session language."""
    lang: str = st.session_state.get("lang", DEFAULT_LANG)
    return _CATALOG.get(lang, _fr)

"""Persistence of the user's preferences (sidebar and Download page format panel) (settings.json)."""

import json
import logging
import os
from pathlib import Path

from .constants import SETTINGS_FILE

log = logging.getLogger(__name__)


def load_settings(path: Path = SETTINGS_FILE) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        log.warning("Ignoring unreadable settings file %s", path)
        return {}


def save_settings(settings: dict, path: Path = SETTINGS_FILE) -> None:
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError:
        log.exception("Could not write settings file %s", path)

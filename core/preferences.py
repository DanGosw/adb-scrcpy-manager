#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Preferencias persistentes de la aplicacion."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from config.settings import CONFIG_DIR, PREFERENCES_FILE
from core.i18n import LANGUAGES

DEFAULTS = {
    "language": "es",
    "theme": "dark",
    "auto_scrcpy": True,
    "auto_refresh": True,
    "scan_timeout": 30,
    "scrcpy_args": "",
    "adb_path": "",
    "scrcpy_path": "",
    "window_geometry": "",
}

_BOOL_KEYS = {"auto_scrcpy", "auto_refresh"}


class Preferences:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or PREFERENCES_FILE)
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        self.data = dict(DEFAULTS)
        if not self.path.exists():
            return self.data
        try:
            with self.path.open("r", encoding="utf-8") as file:
                raw = json.load(file)
        except (OSError, json.JSONDecodeError):
            return self.data
        if not isinstance(raw, dict):
            return self.data
        for key, default in DEFAULTS.items():
            value = raw.get(key, default)
            if key in _BOOL_KEYS:
                self.data[key] = bool(value)
            elif key == "scan_timeout":
                try:
                    self.data[key] = max(5, min(300, int(value)))
                except (TypeError, ValueError):
                    self.data[key] = default
            elif key == "language":
                self.data[key] = value if value in LANGUAGES else "es"
            elif key == "theme":
                self.data[key] = value if value in {"dark", "light"} else "dark"
            elif isinstance(default, str):
                self.data[key] = str(value) if value is not None else default
            else:
                self.data[key] = value
        return self.data

    def get(self, key, default=None):
        return self.data.get(key, DEFAULTS.get(key, default))

    def set(self, key, value):
        self.data[key] = value

    def update(self, **values):
        self.data.update(values)

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=CONFIG_DIR,
                prefix=f"{self.path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as file:
                temp_path = file.name
                json.dump(self.data, file, indent=4, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self.path)
        except OSError:
            if temp_path:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
            raise
        return True

    def reset(self):
        self.data = dict(DEFAULTS)
        self.save()
        return self.data

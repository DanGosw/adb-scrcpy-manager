#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Configuracion central, multiplataforma y portable de ADB Wireless Manager.

La aplicacion solo necesita dos binarios externos: ``adb`` y ``scrcpy``.
Se buscan primero junto al ejecutable (carpeta ``tools``), despues en el
directorio de trabajo y finalmente en el ``PATH`` del sistema.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "ADB Wireless Manager"
APP_ID = "adb-wireless-manager"
APP_VERSION = "3.0.0"
APP_TAGLINE = "Android device control, without cables"

IS_WINDOWS = os.name == "nt"
IS_LINUX = sys.platform.startswith("linux")
IS_MACOS = sys.platform == "darwin"
IS_FROZEN = bool(getattr(sys, "frozen", False))


def _app_dir() -> Path:
    if IS_FROZEN:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


APP_DIR = _app_dir()

# ----------------------------------------------------------
# Datos del usuario
# ----------------------------------------------------------

if IS_WINDOWS:
    _base = (
        os.environ.get("ADBWM_CONFIG_DIR")
        or os.environ.get("APPDATA")
        or os.environ.get("LOCALAPPDATA")
        or str(Path.home())
    )
    CONFIG_DIR = Path(_base) / "ADBWirelessManager"
elif IS_MACOS:
    CONFIG_DIR = Path(
        os.environ.get("ADBWM_CONFIG_DIR")
        or Path.home() / "Library" / "Application Support" / "ADBWirelessManager"
    )
else:
    CONFIG_DIR = Path(
        os.environ.get("ADBWM_CONFIG_DIR")
        or Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        / "adb-wireless-manager"
    )

CONFIG_DIR.mkdir(parents=True, exist_ok=True)

DEVICES_FILE = CONFIG_DIR / "devices.json"
PREFERENCES_FILE = CONFIG_DIR / "preferences.json"
SCRCPY_LOG = CONFIG_DIR / "scrcpy.log"
APP_LOG = CONFIG_DIR / "app.log"

# ----------------------------------------------------------
# Herramientas portables
# ----------------------------------------------------------

TOOLS_DIR = Path(
    os.environ.get("ADBWM_TOOLS_DIR", APP_DIR / "tools")
).expanduser()

# Directorios adicionales donde puede vivir scrcpy en Linux cuando se
# distribuye como carpeta portable descargada.
SCRCPY_EXTRA_DIRS = [
    TOOLS_DIR,
    APP_DIR,
    Path.home() / "Documents" / "scrcpy-linux-x86_64-v5.0.1",
    Path.home() / "Descargas" / "scrcpy-linux-x86_64-v5.0.1",
    Path.home() / "Downloads" / "scrcpy-linux-x86_64-v5.0.1",
]

# PyInstaller (onefile) expone los recursos en sys._MEIPASS.
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))


def _candidate_names(name: str):
    if IS_WINDOWS:
        return (f"{name}.exe", name)
    return (name,)


def find_binary(name: str, alternatives=None, extra_dirs=None):
    """Busca un binario portable y, si no existe, en el PATH.

    Devuelve la ruta absoluta como cadena o ``None``.
    """

    candidates = []

    if alternatives:
        candidates.extend(Path(item).expanduser() for item in alternatives if item)

    directories = []
    if extra_dirs:
        directories.extend(Path(item).expanduser() for item in extra_dirs if item)
    directories.extend([TOOLS_DIR, APP_DIR, BUNDLE_DIR])

    for directory in directories:
        for filename in _candidate_names(name):
            candidates.append(directory / filename)

    # PATH al final: una distribucion portable siempre tiene prioridad.
    for filename in _candidate_names(name):
        found = shutil.which(filename)
        if found:
            candidates.append(Path(found))

    seen = set()
    for candidate in candidates:
        candidate = candidate.expanduser()
        key = str(candidate).casefold() if IS_WINDOWS else str(candidate)
        if key in seen:
            continue
        seen.add(key)
        try:
            if candidate.is_file() and (
                IS_WINDOWS or os.access(candidate, os.X_OK)
            ):
                return str(candidate.resolve())
        except OSError:
            continue
    return None


def get_adb_path(override: str | None = None):
    """Ruta de ADB (override del usuario > tools > PATH)."""
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())
    return find_binary("adb")


def get_scrcpy_path(override: str | None = None):
    """Ruta de scrcpy (override del usuario > tools > PORTABLE > PATH)."""
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())
    extra = SCRCPY_EXTRA_DIRS if IS_LINUX else [TOOLS_DIR]
    return find_binary("scrcpy", extra_dirs=extra)


def get_nmap_path():
    """Compatibilidad: Nmap ya no es una dependencia de la aplicacion."""
    return None


def open_in_file_manager(path: Path):
    """Abre una carpeta en el explorador del sistema sin dependencias."""
    path = Path(path)
    try:
        if IS_WINDOWS:
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif IS_MACOS:
            import subprocess

            subprocess.Popen(["open", str(path)])
        else:
            import subprocess

            subprocess.Popen(["xdg-open", str(path)])
        return True
    except (OSError, AttributeError):
        return False

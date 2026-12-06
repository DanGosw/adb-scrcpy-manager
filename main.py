#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Punto de entrada de ADB Wireless Manager."""

from __future__ import annotations

import os
import sys
import tkinter as tk
import traceback

from config.settings import APP_DIR, APP_LOG, APP_NAME, BUNDLE_DIR
from ui.main_window import ADBWirelessManager
from ui.widgets import ModalDialog


def enable_high_dpi():
    """Activa el escalado de Windows sin depender de paquetes externos."""
    if os.name != "nt":
        return
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def load_icon(root):
    """Carga el icono si esta disponible; nunca impide arrancar la app."""
    candidates = [
        APP_DIR / "tools" / "icon.png",
        BUNDLE_DIR / "tools" / "icon.png",
        APP_DIR / "icon.png",
        BUNDLE_DIR / "icon.png",
    ]
    for candidate in candidates:
        try:
            if candidate.is_file():
                image = tk.PhotoImage(file=str(candidate))
                root.iconphoto(True, image)
                return image
        except (tk.TclError, OSError):
            continue
    return None


def write_crash_log(error_text):
    try:
        with APP_LOG.open("a", encoding="utf-8", errors="replace") as file:
            file.write("\n" + error_text + "\n")
    except OSError:
        pass


def main():
    enable_high_dpi()
    try:
        root = tk.Tk()
    except tk.TclError as error:
        sys.stderr.write(f"No se pudo iniciar Tkinter: {error}\n")
        return 1

    root.withdraw()
    root.title(APP_NAME)
    icon = load_icon(root)

    app = None

    def handle_exception(exception, value, trace):
        error_text = "".join(
            traceback.format_exception(exception, value, trace)
        ).strip()
        write_crash_log(error_text)
        try:
            print(error_text, file=sys.stderr)
        except Exception:
            pass
        if app is not None:
            try:
                app.log(f"ERROR no controlado: {value}", "error")
                app.toast(
                    str(value)[:220],
                    "error",
                    title="Error inesperado",
                    duration=7000,
                )
                return
            except Exception:
                pass
        try:
            dialog = ModalDialog(
                root,
                APP_NAME,
                f"Se ha producido un error inesperado:\n\n{value}",
            )
            dialog.close_button.set_text("Aceptar")
            dialog.wait()
        except (tk.TclError, RuntimeError):
            pass

    root.report_callback_exception = handle_exception

    try:
        app = ADBWirelessManager(root)
        root.app = app
    except Exception as error:  # noqa: BLE001 - se informa al usuario
        error_text = traceback.format_exc()
        write_crash_log(error_text)
        try:
            dialog = ModalDialog(
                root,
                APP_NAME,
                f"No se pudo iniciar la aplicacion:\n\n{error}\n\n"
                f"Detalles guardados en:\n{APP_LOG}",
                width=540,
            )
            dialog.close_button.set_text("Aceptar")
            dialog.wait()
        except (tk.TclError, RuntimeError):
            pass
        try:
            root.destroy()
        except tk.TclError:
            pass
        return 1

    # Mantiene viva la referencia al icono.
    root._app_icon = icon  # type: ignore[attr-defined]
    root.deiconify()
    try:
        root.mainloop()
    finally:
        try:
            if app is not None and app.task_manager.busy_count:
                app.task_manager.closing = True
                app.task_manager.cancel_all()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

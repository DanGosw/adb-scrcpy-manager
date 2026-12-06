#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Registro de actividad con historial, niveles y exportacion."""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime

from config.settings import APP_LOG


class LogManager:
    _LEVELS = {"debug", "info", "success", "warning", "error"}

    def __init__(self, task_manager, log_file=APP_LOG):
        self.task_manager = task_manager
        self.log_file = log_file
        self.history = deque(maxlen=3000)
        self.widget = None
        self.autoscroll = True
        self._lock = threading.Lock()
        self._log_lock = threading.Lock()

    # ------------------------------------------------------
    # Widget
    # ------------------------------------------------------

    def attach(self, widget):
        self.widget = widget
        self.render()

    def detach(self):
        self.widget = None

    def set_autoscroll(self, enabled):
        self.autoscroll = bool(enabled)

    def _configure_tags(self):
        if self.widget is None:
            return
        try:
            self.widget.tag_configure("timestamp", foreground="#66708C")
            self.widget.tag_configure("info", foreground="#9AA3BE")
            self.widget.tag_configure("success", foreground="#4ADE9B")
            self.widget.tag_configure("warning", foreground="#FACC6B")
            self.widget.tag_configure("error", foreground="#FB7185")
            self.widget.tag_configure("debug", foreground="#66708C")
        except Exception:
            pass

    def render(self, levels=None, search=""):
        """Redibuja el historial (usado al cambiar filtros o de tema)."""
        if self.widget is None:
            return
        try:
            self._configure_tags()
            self.widget.configure(state="normal")
            self.widget.delete("1.0", "end")
            search = str(search or "").casefold()
            for timestamp, level, message in list(self.history):
                if levels and level not in levels:
                    continue
                if search and search not in message.casefold():
                    continue
                self.widget.insert("end", f"{timestamp}  ", "timestamp")
                self.widget.insert("end", f"{message}\n", level)
            self.widget.configure(state="disabled")
            if self.autoscroll:
                self.widget.see("end")
        except Exception:
            pass

    # ------------------------------------------------------
    # API
    # ------------------------------------------------------

    def log(self, message, level="info"):
        level = str(level or "info").lower()
        if level not in self._LEVELS:
            level = "info"
        message = str(message)
        if threading.current_thread() is not threading.main_thread():
            try:
                self.task_manager.post("log", None, (message, level))
            except Exception:
                pass
            return
        self.append(message, level)

    def append(self, message, level="info"):
        level = str(level or "info").lower()
        if level not in self._LEVELS:
            level = "info"
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = (timestamp, level, message)
        with self._lock:
            self.history.append(entry)
        self._write_file(entry)

        if self.widget is None:
            return
        try:
            self.widget.configure(state="normal")
            self.widget.insert("end", f"{timestamp}  ", "timestamp")
            self.widget.insert("end", f"{message}\n", level)
            self.widget.configure(state="disabled")
            if self.autoscroll:
                self.widget.see("end")
        except Exception:
            pass

    def _write_file(self, entry):
        timestamp, level, message = entry
        try:
            if self.log_file.exists() and self.log_file.stat().st_size > 1_000_000:
                backup = self.log_file.with_suffix(".old.log")
                try:
                    backup.unlink()
                except OSError:
                    pass
                self.log_file.replace(backup)
        except OSError:
            pass
        try:
            with self._log_lock, self.log_file.open(
                "a", encoding="utf-8", errors="replace"
            ) as file:
                file.write(
                    f"[{datetime.now().isoformat(timespec='seconds')}] [{level.upper()}] {message}\n"
                )
        except OSError:
            pass

    def clear(self):
        with self._lock:
            self.history.clear()
        self.render()

    def entries(self):
        with self._lock:
            return list(self.history)

    def export(self, path, levels=None):
        lines = []
        for timestamp, level, message in self.entries():
            if levels and level not in levels:
                continue
            lines.append(f"[{timestamp}] [{level.upper()}] {message}")
        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + ("\n" if lines else ""))
        return len(lines)

    def as_text(self, levels=None):
        lines = []
        for timestamp, level, message in self.entries():
            if levels and level not in levels:
                continue
            lines.append(f"[{timestamp}] [{level.upper()}] {message}")
        return "\n".join(lines)

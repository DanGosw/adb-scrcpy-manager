#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Pagina de registro de actividad con filtros y exportacion."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk

from config.settings import CONFIG_DIR
from core.i18n import t
from ui import theme
from ui.theme import COLORS
from ui.widgets import Card, Dropdown, RoundedButton, Switch


class LogsPage:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self._search_after = None
        self.level_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.build_ui()

    # ------------------------------------------------------
    # Construccion
    # ------------------------------------------------------
    def build_ui(self):
        page = self.parent
        app = self.app

        self.filter_labels = [
            t("Todo el registro"),
            t("Solo errores"),
            t("Solo avisos"),
            t("Actividad"),
            t("Depuracion"),
        ]
        self.filter_levels = [
            None,
            {"error"},
            {"warning"},
            {"info", "success", "warning", "error"},
            {"debug"},
        ]

        self.card = Card(
            page,
            title=t("Consola de actividad"),
            subtitle=t("Mensajes del sistema, conexiones y operaciones ADB."),
            icon="☰",
            accent=COLORS["accent"],
        )
        self.card.pack(fill="both", expand=True, pady=(0, 14))

        body = self.card.body

        # ----------------------------------------------
        # Barra de herramientas
        # ----------------------------------------------
        toolbar = tk.Frame(body, bg=COLORS["surface"])
        toolbar.pack(fill="x", pady=(0, 10))

        search_group = tk.Frame(toolbar, bg=COLORS["surface"])
        search_group.pack(side="left", fill="x", expand=True)

        tk.Label(
            search_group,
            text=t("Buscar en el registro"),
            font=theme.font(9, "bold"),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(0, 5))

        self.search_entry = ttk.Entry(
            search_group,
            textvariable=self.search_var,
            style="TEntry",
            font=theme.font(10),
        )
        self.search_entry.pack(fill="x")

        filter_group = tk.Frame(toolbar, bg=COLORS["surface"])
        filter_group.pack(side="left", padx=(12, 0))

        tk.Label(
            filter_group,
            text=t("Filtrar"),
            font=theme.font(9, "bold"),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(0, 5))

        self.level_combo = Dropdown(
            filter_group,
            textvariable=self.level_var,
            values=self.filter_labels,
            width=22,
        )
        self.level_combo.pack()
        self.level_combo.current(0)
        self.level_combo.bind("<<ComboboxSelected>>", lambda _event: self._apply_filters())

        self.autoscroll_switch = Switch(
            filter_group,
            value=bool(app.log_manager.autoscroll),
            command=self._toggle_autoscroll,
            bg=COLORS["surface"],
            width=44,
            height=24,
        )
        self.autoscroll_switch.pack(side="right", padx=(12, 0), pady=(20, 0))

        tk.Label(
            filter_group,
            text=t("Autoscroll"),
            font=theme.font(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
        ).pack(side="right", pady=(20, 0))

        # ----------------------------------------------
        # Consola
        # ----------------------------------------------
        console = tk.Frame(
            body,
            bg=COLORS["surface_alt"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        console.pack(fill="both", expand=True)

        self.text = tk.Text(
            console,
            height=18,
            wrap="word",
            state="disabled",
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            selectbackground=COLORS["selection"],
            selectforeground=COLORS["text"],
            relief="flat",
            borderwidth=0,
            padx=15,
            pady=13,
            font=theme.mono(9),
            spacing1=3,
            spacing3=3,
        )
        scrollbar = ttk.Scrollbar(
            console,
            orient="vertical",
            command=self.text.yview,
            style="App.Vertical.TScrollbar",
        )
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        app.log_manager.attach(self.text)
        self._style_tags()

        # ----------------------------------------------
        # Pie: estadisticas y acciones
        # ----------------------------------------------
        footer = tk.Frame(body, bg=COLORS["surface"])
        footer.pack(fill="x", pady=(12, 0))

        self.stats_label = tk.Label(
            footer,
            text="",
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.stats_label.pack(side="left", fill="x", expand=True)

        self.clear_button = RoundedButton(
            footer,
            text=t("Limpiar registro"),
            icon="⌫",
            command=self._clear,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.clear_button.pack(side="right")

        self.export_button = RoundedButton(
            footer,
            text=t("Exportar registro"),
            icon="⇩",
            command=self._export,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.export_button.pack(side="right", padx=(0, 6))

        self.copy_button = RoundedButton(
            footer,
            text=t("Copiar registro"),
            icon="⧉",
            command=self._copy,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.copy_button.pack(side="right", padx=(0, 6))

        self.search_var.trace_add("write", self._schedule_filter)
        self._update_stats()

    # ------------------------------------------------------
    # Filtros y estilos
    # ------------------------------------------------------
    def _style_tags(self):
        try:
            self.text.tag_configure("timestamp", foreground=COLORS["text_disabled"])
            self.text.tag_configure("info", foreground=COLORS["text_secondary"])
            self.text.tag_configure("success", foreground=COLORS["green"])
            self.text.tag_configure("warning", foreground=COLORS["yellow"])
            self.text.tag_configure("error", foreground=COLORS["red"])
            self.text.tag_configure("debug", foreground=COLORS["text_disabled"])
        except tk.TclError:
            pass

    def _schedule_filter(self, *_args):
        if self._search_after is not None:
            try:
                self.app.root.after_cancel(self._search_after)
            except tk.TclError:
                pass
        self._search_after = self.app.root.after(240, self._apply_filters)

    def _levels(self):
        try:
            index = self.level_combo.current()
        except tk.TclError:
            index = 0
        if 0 <= index < len(self.filter_levels):
            return self.filter_levels[index]
        return None

    def _apply_filters(self):
        self._search_after = None
        try:
            self.app.log_manager.render(
                levels=self._levels(),
                search=self.search_var.get().strip(),
            )
        finally:
            self._style_tags()
            self._update_stats()

    def _toggle_autoscroll(self, value):
        self.app.log_manager.set_autoscroll(bool(value))
        if value:
            try:
                self.text.see("end")
            except tk.TclError:
                pass

    # ------------------------------------------------------
    # Acciones
    # ------------------------------------------------------
    def _clear(self):
        self.app.log_manager.clear()
        self._style_tags()
        self._update_stats()
        self.app.toast(t("Registro limpiado."), "success")

    def _copy(self):
        try:
            content = self.text.get("1.0", "end-1c").strip()
        except tk.TclError:
            content = ""
        if not content:
            self.app.toast(t("No hay mensajes que mostrar"), "warning")
            return
        self.app.copy_to_clipboard(
            content,
            message=t("El registro se ha copiado al portapapeles."),
        )

    def _export(self):
        try:
            content = self.text.get("1.0", "end-1c").strip()
        except tk.TclError:
            content = ""
        if not content:
            self.app.toast(t("No hay mensajes que mostrar"), "warning")
            return
        default_name = f"adb-wireless-{datetime.now():%Y%m%d-%H%M}.log"
        try:
            path = filedialog.asksaveasfilename(
                parent=self.app.root,
                title=t("Exportar registro"),
                initialdir=str(CONFIG_DIR),
                initialfile=default_name,
                defaultextension=".log",
                filetypes=[
                    (t("Archivo de registro"), "*.log"),
                    (t("Archivo de texto"), "*.txt"),
                    (t("Todos los archivos"), "*.*"),
                ],
            )
        except tk.TclError:
            return
        if not path:
            return
        try:
            Path(path).write_text(content + "\n", encoding="utf-8")
        except OSError as error:
            self.app.toast(
                f"{t('No se pudo exportar el registro')}: {error}",
                "error",
            )
            return
        self.app.log(f"{t('Registro exportado en:')} {path}", "success")
        self.app.toast(
            f"{t('Registro exportado en:')}\n{path}",
            "success",
            duration=6000,
        )

    # ------------------------------------------------------
    # Datos
    # ------------------------------------------------------
    def _update_stats(self):
        if not hasattr(self, "stats_label"):
            return
        entries = self.app.log_manager.entries()
        counts = {"error": 0, "warning": 0, "success": 0, "info": 0, "debug": 0}
        for _timestamp, level, _message in entries:
            counts[level] = counts.get(level, 0) + 1
        self.stats_label.configure(
            text=(
                f"{t('Mensajes')}: {len(entries)}   ·   "
                f"{t('Errores')}: {counts['error']}   ·   "
                f"{t('Avisos')}: {counts['warning']}   ·   "
                f"{t('Correctos')}: {counts['success']}"
            )
        )

    def refresh_stats(self):
        self._update_stats()

    # ------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------
    def on_show(self):
        if self.app.log_manager.widget is not self.text:
            self.app.log_manager.attach(self.text)
            self._style_tags()
        self._update_stats()

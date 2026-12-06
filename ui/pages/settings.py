#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Pagina de ajustes: apariencia, comportamiento, herramientas y almacenamiento."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, ttk

from config.settings import (
    APP_NAME,
    APP_VERSION,
    CONFIG_DIR,
    DEVICES_FILE,
    PREFERENCES_FILE,
)
from core.i18n import LANGUAGES, get_language, t
from ui import theme
from ui.theme import COLORS
from ui.widgets import (
    Badge,
    Card,
    Dropdown,
    LabeledField,
    ModalDialog,
    RoundedButton,
    Switch,
)


class SettingsPage:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.language_display = {value: key for key, value in LANGUAGES.items()}
        self.theme_display = {t("Oscuro"): "dark", t("Claro"): "light"}
        self.language_var = tk.StringVar()
        self.theme_var = tk.StringVar()
        self.timeout_var = tk.StringVar()
        self.scrcpy_args_var = tk.StringVar()
        self.adb_path_var = tk.StringVar()
        self.scrcpy_path_var = tk.StringVar()
        self.build_ui()

    # ------------------------------------------------------
    # Helpers
    # ------------------------------------------------------
    def _section_label(self, parent, text):
        label = tk.Label(
            parent,
            text=text,
            font=theme.font(9, "bold"),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        )
        label.pack(fill="x", pady=(0, 6))
        return label

    def _switch_row(self, parent, title, subtitle, value, command):
        row = tk.Frame(parent, bg=COLORS["surface"])
        row.pack(fill="x", pady=(0, 10))
        switch = Switch(
            row,
            value=bool(value),
            command=command,
            bg=COLORS["surface"],
        )
        switch.pack(side="left", padx=(0, 11), anchor="n", pady=(2, 0))
        text_column = tk.Frame(row, bg=COLORS["surface"])
        text_column.pack(side="left", fill="x", expand=True)
        tk.Label(
            text_column,
            text=title,
            font=theme.font(10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            text_column,
            text=subtitle,
            font=theme.font(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=650,
        ).pack(fill="x", pady=(2, 0))
        return switch

    # ------------------------------------------------------
    # Construccion
    # ------------------------------------------------------
    def build_ui(self):
        page = self.parent
        app = self.app

        # ----------------------------------------------
        # Apariencia
        # ----------------------------------------------
        self.appearance_card = Card(
            page,
            title=t("Apariencia"),
            subtitle=t("Idioma y tema visual de la aplicacion."),
            icon="◐",
            accent=COLORS["accent"],
        )
        self.appearance_card.pack(fill="x", pady=(0, 14))

        appearance = self.appearance_card.body
        appearance_grid = tk.Frame(appearance, bg=COLORS["surface"])
        appearance_grid.pack(fill="x")
        appearance_grid.columnconfigure(0, weight=1)
        appearance_grid.columnconfigure(1, weight=1)

        language_group = tk.Frame(appearance_grid, bg=COLORS["surface"])
        language_group.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self._section_label(language_group, t("Idioma"))
        self.language_combo = Dropdown(
            language_group,
            textvariable=self.language_var,
            values=list(LANGUAGES.values()),
        )
        self.language_combo.pack(fill="x")
        current_language = LANGUAGES.get(get_language(), LANGUAGES["es"])
        self.language_var.set(current_language)
        self.language_combo.bind("<<ComboboxSelected>>", self._language_changed)

        theme_group = tk.Frame(appearance_grid, bg=COLORS["surface"])
        theme_group.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        self._section_label(theme_group, t("Tema"))
        self.theme_combo = Dropdown(
            theme_group,
            textvariable=self.theme_var,
            values=[t("Oscuro"), t("Claro")],
        )
        self.theme_combo.pack(fill="x")
        self.theme_var.set(t("Oscuro") if theme.get_theme() == "dark" else t("Claro"))
        self.theme_combo.bind("<<ComboboxSelected>>", self._theme_changed)

        tk.Label(
            appearance,
            text=t("Los cambios de idioma y tema se aplican al instante."),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(10, 0))

        # ----------------------------------------------
        # Comportamiento
        # ----------------------------------------------
        self.behavior_card = Card(
            page,
            title=t("Comportamiento"),
            subtitle=t("Preferencias de conexion y escaneo."),
            icon="⚙",
            accent=COLORS["green"],
        )
        self.behavior_card.pack(fill="x", pady=(0, 14))

        behavior = self.behavior_card.body
        self.auto_scrcpy_switch = self._switch_row(
            behavior,
            t("Abrir scrcpy al conectar"),
            t("Lanza la ventana del dispositivo automaticamente al conectar."),
            bool(app.preferences.get("auto_scrcpy")),
            self._toggle_auto_scrcpy,
        )
        self.auto_refresh_switch = self._switch_row(
            behavior,
            t("Actualizar estado automaticamente"),
            t("Comprueba las conexiones ADB cada pocos segundos."),
            bool(app.preferences.get("auto_refresh")),
            self._toggle_auto_refresh,
        )

        fields = tk.Frame(behavior, bg=COLORS["surface"])
        fields.pack(fill="x", pady=(4, 0))
        fields.columnconfigure(0, weight=1)
        fields.columnconfigure(1, weight=2)

        timeout_group = tk.Frame(fields, bg=COLORS["surface"])
        timeout_group.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self._section_label(timeout_group, t("Tiempo maximo de escaneo (s)"))
        self.timeout_spin = ttk.Spinbox(
            timeout_group,
            from_=5,
            to=300,
            increment=5,
            textvariable=self.timeout_var,
            style="TSpinbox",
            font=theme.font(10),
        )
        self.timeout_spin.pack(fill="x")
        self.timeout_var.set(str(app.preferences.get("scan_timeout")))

        args_group = tk.Frame(fields, bg=COLORS["surface"])
        args_group.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        self.scrcpy_args_field = LabeledField(
            args_group,
            t("Argumentos extra de scrcpy"),
            self.scrcpy_args_var,
            hint=t("Ejemplo: --max-size=1280 --stay-awake"),
            bg=COLORS["surface"],
        )
        self.scrcpy_args_field.pack(fill="x")
        self.scrcpy_args_var.set(app.preferences.get("scrcpy_args") or "")

        save_row = tk.Frame(behavior, bg=COLORS["surface"])
        save_row.pack(fill="x", pady=(14, 0))

        self.save_behavior_button = RoundedButton(
            save_row,
            text=t("Guardar preferencias"),
            icon="✓",
            command=self._save_behavior,
            variant="primary",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )
        self.save_behavior_button.pack(side="right")

        tk.Label(
            save_row,
            text=t("Los interruptores se guardan automaticamente."),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=(0, 12))

        # ----------------------------------------------
        # Herramientas
        # ----------------------------------------------
        self.tools_card = Card(
            page,
            title=t("Herramientas"),
            subtitle=t("Rutas de ADB y scrcpy usadas por la aplicacion."),
            icon="⌁",
            accent=COLORS["blue"],
        )
        self.tools_card.pack(fill="x", pady=(0, 14))

        tools = self.tools_card.body

        self.adb_row, self.adb_path_label, self.adb_badge = self._tool_row(
            tools, "ADB"
        )
        self.scrcpy_row, self.scrcpy_path_label, self.scrcpy_badge = self._tool_row(
            tools, "scrcpy"
        )

        tk.Label(
            tools,
            text=t(
                "ADB y scrcpy se detectan automaticamente. Puedes elegir otra ubicacion si lo necesitas."
            ),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=800,
        ).pack(fill="x", pady=(8, 0))

        tool_actions = tk.Frame(tools, bg=COLORS["surface"])
        tool_actions.pack(fill="x", pady=(14, 0))

        self.browse_adb_button = RoundedButton(
            tool_actions,
            text=t("Seleccionar ADB"),
            icon="…",
            command=self._browse_adb,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.browse_adb_button.pack(side="left")

        self.browse_scrcpy_button = RoundedButton(
            tool_actions,
            text=t("Seleccionar scrcpy"),
            icon="…",
            command=self._browse_scrcpy,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.browse_scrcpy_button.pack(side="left", padx=(8, 0))

        self.reset_tools_button = RoundedButton(
            tool_actions,
            text=t("Restablecer rutas"),
            icon="↺",
            command=self._reset_tools,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.reset_tools_button.pack(side="right")

        # ----------------------------------------------
        # Diagnostico
        # ----------------------------------------------
        self.diagnostics_card = Card(
            page,
            title=t("Diagnostico y mantenimiento"),
            subtitle=t("Comprueba el servidor y la deteccion de servicios."),
            icon="◎",
            accent=COLORS["yellow"],
        )
        self.diagnostics_card.pack(fill="x", pady=(0, 14))

        diagnostics = self.diagnostics_card.body
        diag_actions = tk.Frame(diagnostics, bg=COLORS["surface"])
        diag_actions.pack(fill="x")

        self.version_button = RoundedButton(
            diag_actions,
            text=t("Comprobar version de ADB"),
            icon="⌁",
            command=self._check_version,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.version_button.pack(side="left")

        self.mdns_button = RoundedButton(
            diag_actions,
            text=t("Comprobar mDNS"),
            icon="◎",
            command=self._check_mdns,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.mdns_button.pack(side="left", padx=(8, 0))

        self.restart_button = RoundedButton(
            diag_actions,
            text=t("Reiniciar servidor ADB"),
            icon="⏻",
            command=self._restart_adb,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.restart_button.pack(side="right")

        self.diagnostics_button = RoundedButton(
            diag_actions,
            text=t("Ejecutar diagnostico"),
            icon="▤",
            command=self._run_diagnostics,
            variant="primary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.diagnostics_button.pack(side="right", padx=(0, 8))

        # ----------------------------------------------
        # Almacenamiento
        # ----------------------------------------------
        self.storage_card = Card(
            page,
            title=t("Almacenamiento"),
            subtitle=t("Los codigos de emparejamiento nunca se almacenan."),
            icon="▣",
            accent=COLORS["cyan"],
        )
        self.storage_card.pack(fill="x", pady=(0, 14))

        storage = self.storage_card.body
        self._path_row(storage, t("Carpeta de configuracion"), str(CONFIG_DIR))
        self._path_row(storage, t("Archivo de dispositivos"), str(DEVICES_FILE))
        self._path_row(storage, t("Archivo de preferencias"), str(PREFERENCES_FILE))

        storage_actions = tk.Frame(storage, bg=COLORS["surface"])
        storage_actions.pack(fill="x", pady=(12, 0))

        self.open_folder_button = RoundedButton(
            storage_actions,
            text=t("Abrir carpeta"),
            icon="▣",
            command=app.open_config_folder,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.open_folder_button.pack(side="left")

        # ----------------------------------------------
        # Acerca de
        # ----------------------------------------------
        self.about_card = Card(
            page,
            title=t("Acerca de"),
            icon="ADB",
            accent=COLORS["accent"],
        )
        self.about_card.pack(fill="x", pady=(0, 6))

        about = self.about_card.body
        tk.Label(
            about,
            text=f"{APP_NAME} {APP_VERSION}",
            font=theme.font(12, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            about,
            text=t(
                "Gestor de dispositivos Android con ADB y scrcpy. Funciona en Windows y Linux."
            ),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=800,
        ).pack(fill="x", pady=(4, 0))
        tk.Label(
            about,
            text=t("Interfaz con Python y Tkinter, sin dependencias externas de red."),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=800,
        ).pack(fill="x", pady=(4, 0))

        self.refresh_tools()

    # ------------------------------------------------------
    # Filas auxiliares
    # ------------------------------------------------------
    def _tool_row(self, parent, name):
        row = tk.Frame(
            parent,
            bg=COLORS["surface_alt"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        row.pack(fill="x", pady=(0, 8))
        tk.Label(
            row,
            text=name,
            font=theme.font(10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface_alt"],
            width=9,
            anchor="w",
        ).pack(side="left", padx=(12, 0), pady=10)
        path_label = tk.Label(
            row,
            text="",
            font=theme.mono(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface_alt"],
            anchor="w",
            justify="left",
        )
        path_label.pack(side="left", fill="x", expand=True, padx=(0, 10))
        badge = Badge(
            row,
            text=t("No encontrado"),
            tone="red",
            bg=COLORS["surface_alt"],
        )
        badge.pack(side="right", padx=(0, 10))
        return row, path_label, badge

    def _path_row(self, parent, label, value):
        row = tk.Frame(parent, bg=COLORS["surface"])
        row.pack(fill="x", pady=(0, 7))
        tk.Label(
            row,
            text=label,
            font=theme.font(9, "bold"),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            width=23,
            anchor="w",
        ).pack(side="left")
        tk.Label(
            row,
            text=value,
            font=theme.mono(8),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
        ).pack(side="left", fill="x", expand=True)

    # ------------------------------------------------------
    # Apariencia
    # ------------------------------------------------------
    def _language_changed(self, _event=None):
        display = self.language_var.get()
        code = self.language_display.get(display, "es")
        if code != get_language():
            self.app.change_language(code)

    def _theme_changed(self, _event=None):
        display = self.theme_var.get()
        name = self.theme_display.get(display, "dark")
        if name != theme.get_theme():
            self.app.change_theme(name)

    # ------------------------------------------------------
    # Comportamiento
    # ------------------------------------------------------
    def _toggle_auto_scrcpy(self, value):
        self.app.save_preferences(auto_scrcpy=bool(value))

    def _toggle_auto_refresh(self, value):
        self.app.save_preferences(auto_refresh=bool(value))

    def _save_behavior(self):
        try:
            timeout = int(str(self.timeout_var.get()).strip())
        except ValueError:
            self.app.toast(t("Introduce un tiempo de escaneo valido."), "warning")
            return
        if not 5 <= timeout <= 300:
            self.app.toast(t("El tiempo debe estar entre 5 y 300 segundos."), "warning")
            return
        if self.app.save_preferences(
            scan_timeout=timeout,
            scrcpy_args=self.scrcpy_args_var.get().strip(),
            auto_scrcpy=bool(self.auto_scrcpy_switch.get()),
            auto_refresh=bool(self.auto_refresh_switch.get()),
        ):
            self.app.toast(t("Ajustes guardados"), "success")

    # ------------------------------------------------------
    # Herramientas
    # ------------------------------------------------------
    def _browse_adb(self):
        path = filedialog.askopenfilename(
            parent=self.app.root,
            title=t("Seleccionar ADB"),
            filetypes=[
                (t("Ejecutable"), "*.exe" if self.app.adb_path and self.app.adb_path.lower().endswith(".exe") else "*"),
                (t("Todos los archivos"), "*.*"),
            ],
        )
        if not path:
            return
        if self.app.save_preferences(adb_path=path):
            self.app.reload_tools()
            self.refresh_tools()
            self.app.toast(t("Ruta de ADB actualizada"), "success")

    def _browse_scrcpy(self):
        path = filedialog.askopenfilename(
            parent=self.app.root,
            title=t("Seleccionar scrcpy"),
            filetypes=[
                (t("Ejecutable"), "*.exe" if self.app.scrcpy_path and self.app.scrcpy_path.lower().endswith(".exe") else "*"),
                (t("Todos los archivos"), "*.*"),
            ],
        )
        if not path:
            return
        if self.app.save_preferences(scrcpy_path=path):
            self.app.reload_tools()
            self.refresh_tools()
            self.app.toast(t("Ruta de scrcpy actualizada"), "success")

    def _reset_tools(self):
        if self.app.save_preferences(adb_path="", scrcpy_path=""):
            self.app.reload_tools()
            self.refresh_tools()
            self.app.toast(t("Rutas restablecidas"), "success")

    def refresh_tools(self):
        adb_ok = bool(self.app.adb_path)
        scrcpy_ok = bool(self.app.scrcpy_path)
        self.adb_path_label.configure(
            text=self.app.adb_path or t("No encontrado"),
            fg=COLORS["text_secondary"] if adb_ok else COLORS["red"],
        )
        self.scrcpy_path_label.configure(
            text=self.app.scrcpy_path or t("No encontrado"),
            fg=COLORS["text_secondary"] if scrcpy_ok else COLORS["red"],
        )
        self.adb_badge.set(
            t("Disponible") if adb_ok else t("No encontrado"),
            "green" if adb_ok else "red",
        )
        self.scrcpy_badge.set(
            t("Disponible") if scrcpy_ok else t("No encontrado"),
            "green" if scrcpy_ok else "red",
        )

    # ------------------------------------------------------
    # Diagnostico
    # ------------------------------------------------------
    def _check_version(self):
        self.app.adb_version(
            buttons=[self.version_button],
            on_success=lambda _version: self.refresh_tools(),
        )

    def _check_mdns(self):
        self.app.check_mdns(
            buttons=[self.mdns_button],
            on_success=lambda _data: self.refresh_tools(),
        )

    def _restart_adb(self):
        self.app.restart_adb(
            buttons=[self.restart_button],
            on_success=lambda _version: self.refresh_tools(),
        )

    def _run_diagnostics(self):
        self.app.diagnose(
            buttons=[self.diagnostics_button],
            on_success=self._show_diagnostics,
        )

    def _show_diagnostics(self, report):
        dialog = ModalDialog(
            self.app.root,
            t("Diagnostico"),
            t("Resumen del entorno ADB y los servicios detectados."),
            width=660,
        )
        dialog.close_button.set_text(t("Cerrar"))

        holder = tk.Frame(
            dialog.body,
            bg=COLORS["surface_alt"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        holder.pack(fill="both", expand=True)

        text = tk.Text(
            holder,
            height=16,
            wrap="word",
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            selectbackground=COLORS["selection"],
            relief="flat",
            borderwidth=0,
            padx=13,
            pady=12,
            font=theme.mono(9),
            spacing1=2,
            spacing3=2,
        )
        scrollbar = ttk.Scrollbar(
            holder,
            orient="vertical",
            command=text.yview,
            style="App.Vertical.TScrollbar",
        )
        text.configure(yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        lines = [
            f"{t('Version de ADB')}: {report.get('version') or t('Desconocido')}",
            f"{t('Ruta de ADB')}: {report.get('adb_path') or t('No encontrado')}",
            f"mDNS: {report.get('mdns_text') or t('Desconocido')}",
            "",
            t("Dispositivos"),
        ]
        devices = report.get("devices") or []
        lines.extend(f"  {item}" for item in devices) if devices else lines.append(
            f"  {t('Ninguno')}"
        )
        lines.append("")
        lines.append(t("Servicios mDNS"))
        services = report.get("services") or []
        lines.extend(f"  {item}" for item in services) if services else lines.append(
            f"  {t('Ninguno')}"
        )
        if report.get("server"):
            lines.extend(["", f"{t('Servidor')}: {report['server']}"])
        text.insert("1.0", "\n".join(lines))
        text.configure(state="disabled")

        def copy_report():
            self.app.copy_to_clipboard(
                text.get("1.0", "end-1c"),
                message=t("Diagnostico copiado al portapapeles."),
            )

        dialog.add_button(t("Copiar"), copy_report, "primary")
        dialog.body.update_idletasks()
        dialog._center()
        dialog.wait()

    # ------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------
    def on_show(self):
        self.refresh_tools()

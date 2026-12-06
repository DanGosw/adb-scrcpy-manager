#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Pagina de escaneo, emparejamiento y conexion ADB."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core.i18n import t
from core.validators import valid_host, valid_port
from ui import theme
from ui.theme import COLORS
from ui.widgets import (
    Card,
    Dropdown,
    EmptyState,
    LabeledField,
    ProgressBar,
    RoundedButton,
    Switch,
    configure_tree_tags,
    tree_row_tag,
)

SOURCE_LABELS = {
    "mDNS": "mDNS",
    "TCP": "TCP",
    "ARP": "ARP",
    "Guardado": "Guardado",
}

STATE_LABELS = {
    "wireless": ("Depuracion inalambrica", "green"),
    "legacy": ("ADB TCP", "blue"),
    "pairing": ("Solo emparejamiento", "yellow"),
    "saved": ("Guardado", "blue"),
    "host": ("Red", "muted"),
}


class ScanPage:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.results = []
        self.scanning = False
        self._last_empty_key = None
        self.build_ui()

    # ------------------------------------------------------
    # Construccion
    # ------------------------------------------------------
    def build_ui(self):
        page = self.parent
        app = self.app

        # ----------------------------------------------
        # Red local
        # ----------------------------------------------
        self.network_card = Card(
            page,
            title=t("Red local"),
            subtitle=t("Selecciona la interfaz de red que se usara para descubrir dispositivos."),
            icon="⌁",
            accent=COLORS["blue"],
        )
        self.network_card.pack(fill="x", pady=(0, 14))

        body = self.network_card.body

        tk.Label(
            body,
            text=t("Interfaz de red"),
            font=theme.font(9, "bold"),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        self.interface_combo = Dropdown(
            body,
            textvariable=app.interface_var,
        )
        self.interface_combo.pack(fill="x")
        self.interface_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self.update_network_info()
        )

        self.network_info = tk.Label(
            body,
            text="",
            font=theme.mono(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.network_info.pack(fill="x", pady=(7, 0))

        controls = tk.Frame(body, bg=COLORS["surface"])
        controls.pack(fill="x", pady=(14, 0))

        self.scan_status = tk.Label(
            controls,
            text=t("Selecciona una interfaz para comenzar."),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=430,
        )
        self.scan_status.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.cancel_button = RoundedButton(
            controls,
            text=t("Detener"),
            icon="■",
            command=self._cancel_scan,
            variant="danger",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )

        self.scan_button = RoundedButton(
            controls,
            text=t("Escanear red"),
            icon="⌕",
            command=self._start_scan,
            variant="primary",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )
        self.scan_button.pack(side="right")

        self.refresh_interfaces_button = RoundedButton(
            controls,
            text=t("Actualizar"),
            icon="⟳",
            command=lambda: app.refresh_interfaces(
                buttons=[self.refresh_interfaces_button, self.scan_button],
                controls=[self.interface_combo],
            ),
            variant="secondary",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )
        self.refresh_interfaces_button.pack(side="right", padx=(0, 8))

        self.progress = ProgressBar(body, height=6, bg=COLORS["surface"])
        self.progress.pack(fill="x", pady=(14, 0))
        self.progress.set(0)

        # ----------------------------------------------
        # Resultados
        # ----------------------------------------------
        self.results_card = Card(
            page,
            title=t("Dispositivos encontrados"),
            subtitle=t("Haz doble clic en un resultado para rellenar los datos de conexion."),
            icon="▤",
            accent=COLORS["accent"],
        )
        self.results_card.pack(fill="both", expand=True, pady=(0, 14))

        results_body = self.results_card.body
        self.results_holder = tk.Frame(
            results_body,
            bg=COLORS["surface"],
            height=250,
        )
        self.results_holder.pack(fill="both", expand=True)
        self.results_holder.pack_propagate(False)

        self.tree_frame = tk.Frame(self.results_holder, bg=COLORS["surface"])
        columns = ("device", "ip", "port", "source", "state")
        self.scan_tree = ttk.Treeview(
            self.tree_frame,
            columns=columns,
            show="headings",
            height=8,
            style="App.Treeview",
            selectmode="browse",
        )
        headings = {
            "device": t("Dispositivo"),
            "ip": t("Direccion IP"),
            "port": t("Puerto"),
            "source": t("Origen"),
            "state": t("Estado"),
        }
        widths = {"device": 240, "ip": 140, "port": 90, "source": 100, "state": 170}
        for column in columns:
            self.scan_tree.heading(column, text=headings[column])
            self.scan_tree.column(
                column,
                width=widths[column],
                minwidth=70,
                anchor="w" if column in {"device", "ip", "source", "state"} else "center",
                stretch=True,
            )
        configure_tree_tags(self.scan_tree)

        scrollbar = ttk.Scrollbar(
            self.tree_frame,
            orient="vertical",
            command=self.scan_tree.yview,
            style="App.Vertical.TScrollbar",
        )
        self.scan_tree.configure(yscrollcommand=scrollbar.set)
        self.scan_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.scan_tree.bind("<<TreeviewSelect>>", self._selection_changed)
        self.scan_tree.bind("<Double-1>", self._use_selected)

        self.empty_frame = tk.Frame(self.results_holder, bg=COLORS["surface"])

        actions = tk.Frame(results_body, bg=COLORS["surface"])
        actions.pack(fill="x", pady=(12, 0))

        self.use_button = RoundedButton(
            actions,
            text=t("Usar seleccion"),
            icon="✓",
            command=self._use_selected,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.use_button.pack(side="right")

        self.connect_selected_button = RoundedButton(
            actions,
            text=t("Conectar seleccionado"),
            icon="⟶",
            command=self._connect_selected,
            variant="primary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.connect_selected_button.pack(side="right", padx=(0, 8))

        self.use_button.set_enabled(False)
        self.connect_selected_button.set_enabled(False)

        # ----------------------------------------------
        # Emparejamiento
        # ----------------------------------------------
        self.pair_card = Card(
            page,
            title=t("Emparejamiento ADB"),
            subtitle=t(
                "Introduce el codigo que muestra Android en Opciones de desarrollador > Depuracion inalambrica."
            ),
            icon="⌘",
            accent=COLORS["yellow"],
        )
        self.pair_card.pack(fill="x", pady=(0, 14))

        pair_body = self.pair_card.body
        pair_grid = tk.Frame(pair_body, bg=COLORS["surface"])
        pair_grid.pack(fill="x")
        pair_grid.columnconfigure(0, weight=1)
        pair_grid.columnconfigure(1, weight=1)

        self.pair_ip_field = LabeledField(
            pair_grid,
            t("Direccion IP"),
            app.ip_var,
            hint=t("La misma IP del movil en la red local."),
            bg=COLORS["surface"],
        )
        self.pair_ip_field.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.pair_port_field = LabeledField(
            pair_grid,
            t("Puerto de emparejamiento"),
            app.pair_port_var,
            hint=t("Aparece junto al codigo de 6 digitos."),
            bg=COLORS["surface"],
        )
        self.pair_port_field.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        self.pair_code_field = LabeledField(
            pair_body,
            t("Codigo de emparejamiento"),
            app.pair_code_var,
            hint=t("Solo se usa para emparejar; nunca se almacena."),
            show="•",
            bg=COLORS["surface"],
        )
        self.pair_code_field.pack(fill="x", pady=(12, 0))

        pair_actions = tk.Frame(pair_body, bg=COLORS["surface"])
        pair_actions.pack(fill="x", pady=(14, 0))

        pair_note = tk.Label(
            pair_actions,
            text=t(
                "Al emparejar, la app detecta el puerto de conexion y conecta automaticamente."
            ),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        )
        pair_note.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.pair_button = RoundedButton(
            pair_actions,
            text=t("Emparejar dispositivo"),
            icon="⌘",
            command=self._pair,
            variant="primary",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )
        self.pair_button.pack(side="right")

        # ----------------------------------------------
        # Conexion
        # ----------------------------------------------
        self.connect_card = Card(
            page,
            title=t("Conexion ADB"),
            subtitle=t(
                "Conecta con un dispositivo ya emparejado. El puerto se detecta automaticamente."
            ),
            icon="⟶",
            accent=COLORS["green"],
        )
        self.connect_card.pack(fill="x", pady=(0, 14))

        connect_body = self.connect_card.body
        connect_grid = tk.Frame(connect_body, bg=COLORS["surface"])
        connect_grid.pack(fill="x")
        connect_grid.columnconfigure(0, weight=1)
        connect_grid.columnconfigure(1, weight=1)

        self.connect_ip_field = LabeledField(
            connect_grid,
            t("Direccion IP"),
            app.ip_var,
            hint=t("Se rellena al elegir un resultado."),
            bg=COLORS["surface"],
        )
        self.connect_ip_field.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.connect_port_field = LabeledField(
            connect_grid,
            t("Puerto de conexion"),
            app.connect_port_var,
            hint=t("Vacio = deteccion automatica."),
            bg=COLORS["surface"],
        )
        self.connect_port_field.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        connect_actions = tk.Frame(connect_body, bg=COLORS["surface"])
        connect_actions.pack(fill="x", pady=(14, 0))

        self.detect_button = RoundedButton(
            connect_actions,
            text=t("Detectar automaticamente"),
            icon="◎",
            command=self._detect_port,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.detect_button.pack(side="left")

        self.disconnect_button = RoundedButton(
            connect_actions,
            text=t("Desconectar"),
            icon="✕",
            command=self._disconnect,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.disconnect_button.pack(side="right")

        initial_launch = bool(app.preferences.get("auto_scrcpy"))
        self.connect_button = RoundedButton(
            connect_actions,
            text=self._connect_label(initial_launch),
            icon="⟶",
            command=self._connect,
            variant="primary",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )
        self.connect_button.pack(side="right", padx=(0, 8))

        pref_row = tk.Frame(connect_body, bg=COLORS["surface"])
        pref_row.pack(fill="x", pady=(13, 0))
        self.scrcpy_switch = Switch(
            pref_row,
            value=initial_launch,
            command=self._toggle_scrcpy,
            bg=COLORS["surface"],
        )
        self.scrcpy_switch.pack(side="left")
        tk.Label(
            pref_row,
            text=t("Abrir scrcpy al conectar"),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
        ).pack(side="left", padx=(8, 0))

        # ----------------------------------------------
        # Guardar dispositivo
        # ----------------------------------------------
        self.save_card = Card(
            page,
            title=t("Guardar dispositivo"),
            subtitle=t("Almacena la IP y el puerto para reconectar mas tarde."),
            icon="＋",
            accent=COLORS["blue"],
        )
        self.save_card.pack(fill="x", pady=(0, 14))

        save_body = self.save_card.body
        self.name_field = LabeledField(
            save_body,
            t("Nombre del dispositivo"),
            app.device_name_var,
            hint=t("Si lo dejas vacio se usara la direccion IP."),
            bg=COLORS["surface"],
        )
        self.name_field.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.save_button = RoundedButton(
            save_body,
            text=t("Guardar dispositivo"),
            icon="＋",
            command=self._save,
            variant="secondary",
            height=40,
            radius=9,
            bg=COLORS["surface"],
        )
        self.save_button.pack(side="left", pady=(20, 0))

        tk.Label(
            save_body,
            text=t(
                "Se guarda la IP y el puerto. El codigo de emparejamiento nunca se almacena."
            ),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=780,
        ).pack(fill="x", pady=(10, 0))

        # ----------------------------------------------
        # Ayuda
        # ----------------------------------------------
        self.help_card = Card(
            page,
            title=t("Como conectar paso a paso"),
            subtitle=t("Android 11 o superior."),
            icon="?",
            accent=COLORS["cyan"],
        )
        self.help_card.pack(fill="x", pady=(0, 6))

        tk.Label(
            self.help_card.body,
            text=t(
                "1. En el movil: Ajustes > Opciones de desarrollador > Depuracion inalambrica.\n"
                "2. Pulsa 'Emparejar dispositivo con codigo' y copia la IP, el puerto y el codigo.\n"
                "3. Introduce esos datos arriba y pulsa Emparejar. La app detecta sola el puerto de conexion."
            ),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=820,
        ).pack(fill="x")

        tk.Label(
            self.help_card.body,
            text=t(
                "Si la conexion falla, reinicia el servidor ADB o comprueba que el movil y el PC esten en la misma red (sin VPN)."
            ),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=820,
        ).pack(fill="x", pady=(10, 0))

        self.update_network_info()
        self._show_empty(
            t("No se han encontrado dispositivos"),
            t("Inicia un escaneo o usa el emparejamiento manual."),
            "⌕",
            action_text=t("Escanear red"),
            action_command=self._start_scan,
        )

    # ------------------------------------------------------
    # Interfaz: red
    # ------------------------------------------------------
    def set_interfaces(self, interfaces, selected=None):
        values = [interface.name for interface in interfaces]
        try:
            self.interface_combo.configure(values=values)
            if selected and selected in values:
                self.app.interface_var.set(selected)
            elif values and self.app.interface_var.get() not in values:
                self.app.interface_var.set(values[0])
        except tk.TclError:
            pass
        self.update_network_info()

    def update_network_info(self):
        name = self.app.interface_var.get()
        interface = next(
            (item for item in self.app.interfaces if item.name == name),
            None,
        )
        if interface:
            self.network_info.configure(
                text=f"{interface.name}   ·   IP {interface.ip}   ·   {interface.address}"
            )
        else:
            self.network_info.configure(text="")

    # ------------------------------------------------------
    # Escaneo
    # ------------------------------------------------------
    def _start_scan(self):
        if self.scanning:
            return
        self.scanning = True
        self.progress.pack(fill="x", pady=(14, 0))
        self.progress.set(0)
        self.scan_status.configure(
            text=t("Escaneando red..."),
            fg=COLORS["text_secondary"],
        )
        self.cancel_button.pack(side="right", padx=(0, 8))
        self._show_empty(
            t("Escaneando red..."),
            t("Buscando servicios mDNS y dispositivos en la subred."),
            "◎",
        )
        started = self.app.scan_network(
            self.app.interface_var.get(),
            on_success=self._scan_done,
            on_progress=self._scan_progress,
            on_cancel=self._scan_cancelled,
            on_error=self._scan_error,
            buttons=[self.scan_button, self.refresh_interfaces_button],
            controls=[self.interface_combo],
        )
        if not started:
            self.scanning = False
            self.cancel_button.pack_forget()

    def _scan_progress(self, value, message=None):
        self.progress.set(value)
        if message:
            self.scan_status.configure(text=str(message))
        else:
            self.scan_status.configure(text=f"{int(value * 100)}%")

    def _scan_done(self, devices):
        self.scanning = False
        self.progress.set(1)
        try:
            self.cancel_button.pack_forget()
        except tk.TclError:
            pass
        self.results = list(devices)
        self._populate_results()
        self.scan_status.configure(
            text=f"{t('Busqueda completada')}: {len(devices)} "
            + (t("Dispositivos").lower() if len(devices) != 1 else t("Dispositivo").lower()),
            fg=COLORS["green"],
        )
        self.app.root.after(1400, self._hide_progress)

    def _scan_cancelled(self):
        self.scanning = False
        try:
            self.cancel_button.pack_forget()
        except tk.TclError:
            pass
        self.progress.pack_forget()
        self.scan_status.configure(
            text=t("Escaneo cancelado"),
            fg=COLORS["yellow"],
        )
        if not self.results:
            self._show_empty(
                t("No se han encontrado dispositivos"),
                t("Inicia un escaneo o usa el emparejamiento manual."),
                "⌕",
                action_text=t("Escanear red"),
                action_command=self._start_scan,
            )

    def _scan_error(self, message):
        self.scanning = False
        try:
            self.cancel_button.pack_forget()
        except tk.TclError:
            pass
        self.progress.pack_forget()
        first_lines = "\n".join(str(message).splitlines()[:3])
        self.scan_status.configure(text=first_lines, fg=COLORS["red"])
        if not self.results:
            self._show_empty(
                t("No se han encontrado dispositivos"),
                t("Inicia un escaneo o usa el emparejamiento manual."),
                "⌕",
            )

    def _hide_progress(self):
        if not self.scanning:
            try:
                self.progress.pack_forget()
            except tk.TclError:
                pass

    def _cancel_scan(self):
        if self.scanning:
            self.app.cancel_task("scan")
            self.scan_status.configure(text=t("Cancelando..."), fg=COLORS["yellow"])

    # ------------------------------------------------------
    # Resultados
    # ------------------------------------------------------
    def _populate_results(self):
        for item in self.scan_tree.get_children():
            self.scan_tree.delete(item)
        if not self.results:
            self._show_empty(
                t("No se han encontrado dispositivos"),
                t("Inicia un escaneo o usa el emparejamiento manual."),
                "⌕",
                action_text=t("Escanear red"),
                action_command=self._start_scan,
            )
            return

        self._toggle_table(True)
        for index, device in enumerate(self.results):
            state_label, _tone = STATE_LABELS.get(
                device.state, (device.state, "muted")
            )
            source = device.source
            for original, translated in SOURCE_LABELS.items():
                source = source.replace(original, t(translated))
            self.scan_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    device.name or t("Desconocido"),
                    device.ip,
                    device.port or device.pairing_port or "",
                    source,
                    t(state_label),
                ),
                tags=(tree_row_tag(index),),
            )
        self._selection_changed()

    def _show_empty(self, title, subtitle, icon="⌕", action_text=None, action_command=None):
        key = (title, subtitle, icon, action_text)
        if key == self._last_empty_key:
            self._toggle_table(False)
            return
        self._last_empty_key = key
        for child in self.empty_frame.winfo_children():
            child.destroy()
        EmptyState(
            self.empty_frame,
            title=title,
            subtitle=subtitle,
            icon=icon,
            action_text=action_text,
            action_command=action_command,
            bg=COLORS["surface"],
            compact=True,
        ).pack(fill="both", expand=True, pady=10)
        self._toggle_table(False)

    def _toggle_table(self, show_table):
        try:
            if show_table:
                self.empty_frame.pack_forget()
                if not self.tree_frame.winfo_manager():
                    self.tree_frame.pack(fill="both", expand=True)
            else:
                self.tree_frame.pack_forget()
                if not self.empty_frame.winfo_manager():
                    self.empty_frame.pack(fill="both", expand=True)
        except tk.TclError:
            pass

    def _selection_changed(self, _event=None):
        has_selection = bool(self.scan_tree.selection())
        self.use_button.set_enabled(has_selection)
        self.connect_selected_button.set_enabled(has_selection)

    def _selected_device(self):
        selection = self.scan_tree.selection()
        if not selection:
            return None
        try:
            return self.results[int(selection[0])]
        except (ValueError, IndexError):
            return None

    def _use_selected(self, _event=None):
        device = self._selected_device()
        if device is None:
            self.app.toast(t("Selecciona un resultado del escaneo."), "warning")
            return
        self.app.ip_var.set(device.ip)
        if device.port:
            self.app.connect_port_var.set(str(device.port))
        if device.pairing_port and not device.port:
            self.app.pair_port_var.set(str(device.pairing_port))
        if device.name:
            self.app.device_name_var.set(device.name)
        self.app.toast(
            f"{device.ip}"
            + (f":{device.port}" if device.port else ""),
            "info",
            title=t("Usar seleccion"),
        )

    def _connect_selected(self):
        device = self._selected_device()
        if device is None:
            self.app.toast(t("Selecciona un resultado del escaneo."), "warning")
            return
        self.app.ip_var.set(device.ip)
        if device.port:
            self.app.connect_port_var.set(str(device.port))
        self.app.connect_device(
            device.ip,
            device.port,
            launch_scrcpy=bool(self.app.preferences.get("auto_scrcpy")),
            buttons=[self.connect_selected_button],
            on_success=lambda _result: self._selection_changed(),
        )

    # ------------------------------------------------------
    # Emparejar / conectar
    # ------------------------------------------------------
    def _pair(self):
        ip = self.app.ip_var.get().strip()
        port = self.app.pair_port_var.get().strip()
        code = self.app.pair_code_var.get().strip()
        if not valid_host(ip):
            self.app.toast(t("Introduce una direccion IP valida."), "warning")
            return
        if not valid_port(port):
            self.app.toast(t("Introduce un puerto valido."), "warning")
            return
        if not code:
            self.app.toast(t("Introduce el codigo de emparejamiento."), "warning")
            return

        def done(data):
            self.app.pair_code_var.set("")
            if data.get("ports"):
                self.app.connect_port_var.set(str(data["ports"][0]))
            self._selection_changed()

        self.app.pair_device(
            ip,
            port,
            code,
            buttons=[self.pair_button],
            controls=[
                self.pair_ip_field.entry,
                self.pair_port_field.entry,
                self.pair_code_field.entry,
            ],
            on_success=done,
        )

    def _connect(self):
        ip = self.app.ip_var.get().strip()
        port_text = self.app.connect_port_var.get().strip()
        if not valid_host(ip):
            self.app.toast(t("Introduce una direccion IP valida."), "warning")
            return
        if port_text and not valid_port(port_text):
            self.app.toast(t("Introduce un puerto valido."), "warning")
            return
        self.app.connect_device(
            ip,
            int(port_text) if port_text else None,
            launch_scrcpy=bool(self.app.preferences.get("auto_scrcpy")),
            buttons=[self.connect_button, self.detect_button],
            controls=[
                self.connect_ip_field.entry,
                self.connect_port_field.entry,
            ],
        )

    def _detect_port(self):
        ip = self.app.ip_var.get().strip()
        self.app.detect_connect_port(
            ip,
            buttons=[self.detect_button],
            controls=[self.connect_port_field.entry],
        )

    def _disconnect(self):
        ip = self.app.ip_var.get().strip()
        port_text = self.app.connect_port_var.get().strip()
        if not valid_host(ip):
            self.app.toast(t("Introduce una direccion IP valida."), "warning")
            return
        self.app.disconnect_device(
            ip,
            int(port_text) if port_text and valid_port(port_text) else None,
            buttons=[self.disconnect_button],
        )

    def _connect_label(self, launch):
        return t("Conectar + scrcpy") if launch else t("Conectar")

    def _toggle_scrcpy(self, value):
        self.app.save_preferences(auto_scrcpy=bool(value))
        self.connect_button.set_text(self._connect_label(bool(value)))

    def _save(self):
        ip = self.app.ip_var.get().strip()
        port_text = self.app.connect_port_var.get().strip()
        name = self.app.device_name_var.get().strip()
        if not valid_host(ip):
            self.app.toast(t("Introduce una direccion IP valida."), "warning")
            return
        if not valid_port(port_text):
            self.app.toast(
                t("Introduce un puerto valido.") + " "
                + t("Habilita la depuracion inalambrica o introduce el puerto manualmente."),
                "warning",
            )
            return
        self.app.save_device(name, ip, int(port_text))

    # ------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------
    def on_show(self):
        self.update_network_info()

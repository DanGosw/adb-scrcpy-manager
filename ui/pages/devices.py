#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Pagina de dispositivos guardados y conexiones ADB activas."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core.i18n import t
from core.validators import valid_host, valid_port
from ui import theme
from ui.theme import COLORS
from ui.widgets import (
    Card,
    EmptyState,
    LabeledField,
    ModalDialog,
    RoundedButton,
    configure_tree_tags,
    tree_row_tag,
)

STATE_LABELS = {
    "device": ("Conectado", "green"),
    "offline": ("Sin conexion", "yellow"),
    "unauthorized": ("No autorizado", "red"),
    "authorizing": ("Autorizando", "yellow"),
    "no permissions": ("Sin permisos", "red"),
    "recovery": ("Recovery", "blue"),
    "bootloader": ("Bootloader", "blue"),
}


def _format_seen(value):
    if not value:
        return t("Nunca")
    text = str(value).replace("T", " ")
    if len(text) >= 16:
        return text[:16]
    return text


class AddDeviceDialog(ModalDialog):
    """Dialogo modal para anadir un dispositivo manualmente."""

    def __init__(self, app, parent):
        super().__init__(
            parent,
            t("Anadir dispositivo"),
            t("Introduce la IP y el puerto de un dispositivo ya emparejado."),
            width=470,
        )
        self.app = app
        self.name_var = tk.StringVar()
        self.ip_var = tk.StringVar(value=app.ip_var.get())
        self.port_var = tk.StringVar(value=app.connect_port_var.get() or "5555")
        self.close_button.set_text(t("Cancelar"))

        self.name_field = LabeledField(
            self.body,
            t("Nombre"),
            self.name_var,
            hint=t("Si lo dejas vacio se usara la direccion IP."),
            bg=COLORS["surface"],
        )
        self.name_field.pack(fill="x")

        row = tk.Frame(self.body, bg=COLORS["surface"])
        row.pack(fill="x", pady=(12, 0))
        row.columnconfigure(0, weight=3)
        row.columnconfigure(1, weight=1)

        self.ip_field = LabeledField(
            row,
            t("Direccion IP"),
            self.ip_var,
            hint=t("La misma IP del movil en la red local."),
            bg=COLORS["surface"],
        )
        self.ip_field.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.port_field = LabeledField(
            row,
            t("Puerto"),
            self.port_var,
            hint=t("Normalmente 5555 o el que detecte la app."),
            bg=COLORS["surface"],
        )
        self.port_field.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        self.save_button = self.add_button(
            t("Guardar"),
            self._accept,
            "primary",
        )
        self.bind("<Return>", lambda _event: self._accept())
        self.body.update_idletasks()
        self._center()

    def _accept(self):
        name = self.name_var.get().strip()
        ip = self.ip_var.get().strip()
        port = self.port_var.get().strip()
        if not valid_host(ip):
            self.app.toast(t("Introduce una direccion IP valida."), "warning")
            return
        if not valid_port(port):
            self.app.toast(t("Introduce un puerto valido."), "warning")
            return
        index = self.app.save_device(name, ip, int(port))
        if isinstance(index, int):
            self.close(True)


class DevicesPage:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.live_devices = []
        self._saved_ready = False
        self._live_ready = False
        self.build_ui()

    # ------------------------------------------------------
    # Construccion
    # ------------------------------------------------------
    def build_ui(self):
        page = self.parent
        app = self.app

        # ----------------------------------------------
        # Guardados
        # ----------------------------------------------
        self.saved_card = Card(
            page,
            title=t("Dispositivos guardados"),
            subtitle=t("Selecciona un dispositivo para administrar su conexion."),
            icon="▤",
            accent=COLORS["blue"],
        )
        self.saved_card.pack(fill="x", pady=(0, 14))

        saved_body = self.saved_card.body
        saved_header = tk.Frame(saved_body, bg=COLORS["surface"])
        saved_header.pack(fill="x", pady=(0, 10))

        self.saved_summary = tk.Label(
            saved_header,
            text="",
            font=theme.font(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.saved_summary.pack(side="left", fill="x", expand=True)

        self.add_button = RoundedButton(
            saved_header,
            text=t("Anadir manualmente"),
            icon="＋",
            command=self._add_manual,
            variant="secondary",
            height=32,
            radius=8,
            padding=13,
            font_spec=theme.font(9, "bold"),
            bg=COLORS["surface"],
        )
        self.add_button.pack(side="right")

        self.refresh_saved_button = RoundedButton(
            saved_header,
            text="",
            icon="⟳",
            width=32,
            height=32,
            radius=8,
            padding=6,
            command=self.refresh_saved,
            variant="ghost",
            bg=COLORS["surface"],
            tooltip=t("Actualizar"),
        )
        self.refresh_saved_button.pack(side="right", padx=(0, 7))

        self.saved_holder = tk.Frame(
            saved_body,
            bg=COLORS["surface"],
            height=218,
        )
        self.saved_holder.pack(fill="x")
        self.saved_holder.pack_propagate(False)

        self.saved_table = tk.Frame(self.saved_holder, bg=COLORS["surface"])
        columns = ("name", "ip", "port", "last_seen")
        self.saved_tree = ttk.Treeview(
            self.saved_table,
            columns=columns,
            show="headings",
            height=5,
            style="App.Treeview",
            selectmode="browse",
        )
        headings = {
            "name": t("Dispositivo"),
            "ip": t("Direccion IP"),
            "port": t("Puerto"),
            "last_seen": t("Ultima vez"),
        }
        widths = {"name": 270, "ip": 190, "port": 100, "last_seen": 200}
        for column in columns:
            self.saved_tree.heading(column, text=headings[column])
            self.saved_tree.column(
                column,
                width=widths[column],
                minwidth=70,
                anchor="center" if column == "port" else "w",
                stretch=True,
            )
        configure_tree_tags(self.saved_tree)
        scrollbar = ttk.Scrollbar(
            self.saved_table,
            orient="vertical",
            command=self.saved_tree.yview,
            style="App.Vertical.TScrollbar",
        )
        self.saved_tree.configure(yscrollcommand=scrollbar.set)
        self.saved_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.saved_tree.bind("<<TreeviewSelect>>", self._saved_selection_changed)
        self.saved_tree.bind("<Double-1>", self._reconnect_saved)

        self.saved_empty = tk.Frame(self.saved_holder, bg=COLORS["surface"])
        self._render_saved_empty()

        actions = tk.Frame(saved_body, bg=COLORS["surface"])
        actions.pack(fill="x", pady=(12, 0))

        self.saved_hint = tk.Label(
            actions,
            text=t("Selecciona una fila para usar las acciones."),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.saved_hint.pack(side="left", fill="x", expand=True)

        self.delete_button = RoundedButton(
            actions,
            text=t("Eliminar"),
            icon="✕",
            command=self._delete_saved,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.delete_button.pack(side="right")

        self.rename_button = RoundedButton(
            actions,
            text=t("Renombrar"),
            icon="✎",
            command=self._rename_saved,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.rename_button.pack(side="right", padx=(0, 6))

        self.reconnect_button = RoundedButton(
            actions,
            text=t("Reconectar"),
            icon="⟶",
            command=self._reconnect_saved,
            variant="primary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.reconnect_button.pack(side="right", padx=(0, 8))

        # ----------------------------------------------
        # Conexiones activas
        # ----------------------------------------------
        self.live_card = Card(
            page,
            title=t("Conexiones activas"),
            subtitle=t("Dispositivos detectados por el servidor ADB en este momento."),
            icon="●",
            accent=COLORS["green"],
        )
        self.live_card.pack(fill="x", pady=(0, 14))

        live_body = self.live_card.body
        live_header = tk.Frame(live_body, bg=COLORS["surface"])
        live_header.pack(fill="x", pady=(0, 10))

        self.live_summary = tk.Label(
            live_header,
            text="",
            font=theme.font(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.live_summary.pack(side="left", fill="x", expand=True)

        self.refresh_live_button = RoundedButton(
            live_header,
            text=t("Actualizar"),
            icon="⟳",
            command=self._refresh_live,
            variant="secondary",
            height=32,
            radius=8,
            padding=13,
            font_spec=theme.font(9, "bold"),
            bg=COLORS["surface"],
        )
        self.refresh_live_button.pack(side="right")

        self.live_holder = tk.Frame(
            live_body,
            bg=COLORS["surface"],
            height=218,
        )
        self.live_holder.pack(fill="x")
        self.live_holder.pack_propagate(False)

        self.live_table = tk.Frame(self.live_holder, bg=COLORS["surface"])
        live_columns = ("name", "serial", "state", "transport")
        self.live_tree = ttk.Treeview(
            self.live_table,
            columns=live_columns,
            show="headings",
            height=5,
            style="App.Treeview",
            selectmode="browse",
        )
        live_headings = {
            "name": t("Modelo"),
            "serial": t("Serie / Direccion"),
            "state": t("Estado"),
            "transport": t("Tipo"),
        }
        live_widths = {"name": 230, "serial": 270, "state": 160, "transport": 100}
        for column in live_columns:
            self.live_tree.heading(column, text=live_headings[column])
            self.live_tree.column(
                column,
                width=live_widths[column],
                minwidth=70,
                anchor="center" if column == "transport" else "w",
                stretch=True,
            )
        configure_tree_tags(self.live_tree)
        live_scroll = ttk.Scrollbar(
            self.live_table,
            orient="vertical",
            command=self.live_tree.yview,
            style="App.Vertical.TScrollbar",
        )
        self.live_tree.configure(yscrollcommand=live_scroll.set)
        self.live_tree.pack(side="left", fill="both", expand=True)
        live_scroll.pack(side="right", fill="y")
        self.live_tree.bind("<<TreeviewSelect>>", self._live_selection_changed)
        self.live_tree.bind("<Double-1>", self._live_double_click)

        self.live_empty = tk.Frame(self.live_holder, bg=COLORS["surface"])
        self._render_live_empty()

        live_actions = tk.Frame(live_body, bg=COLORS["surface"])
        live_actions.pack(fill="x", pady=(12, 0))

        self.live_hint = tk.Label(
            live_actions,
            text=t("Selecciona una conexion para usar las acciones."),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.live_hint.pack(side="left", fill="x", expand=True)

        self.live_disconnect_button = RoundedButton(
            live_actions,
            text=t("Desconectar"),
            icon="✕",
            command=self._disconnect_live,
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.live_disconnect_button.pack(side="right")

        self.wireless_button = RoundedButton(
            live_actions,
            text=t("Activar inalambrico"),
            icon="⌁",
            command=self._enable_wireless,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.wireless_button.pack(side="right", padx=(0, 6))

        self.live_scrcpy_button = RoundedButton(
            live_actions,
            text=t("Abrir scrcpy"),
            icon="◈",
            command=self._launch_live_scrcpy,
            variant="primary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.live_scrcpy_button.pack(side="right", padx=(0, 8))

        # ----------------------------------------------
        # Ayuda
        # ----------------------------------------------
        help_card = Card(
            page,
            title=t("Informacion"),
            subtitle=t(
                "Estas herramientas usan la IP y el puerto seleccionados. "
                "Tambien puedes reconectar un dispositivo guardado."
            ),
            icon="?",
            accent=COLORS["cyan"],
        )
        help_card.pack(fill="x", pady=(0, 6))

        tk.Label(
            help_card.body,
            text=t(
                "Los dispositivos guardados se reconectan con ADB y scrcpy. "
                "Si un puerto dejo de responder, vuelve a escanear la red o "
                "actualiza el puerto de conexion desde la pagina de escaneo."
            ),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=840,
        ).pack(fill="x")

        self._update_saved_buttons()
        self._update_live_buttons()
        self.refresh_saved()

    # ------------------------------------------------------
    # Estados vacios
    # ------------------------------------------------------
    def _render_saved_empty(self):
        for child in self.saved_empty.winfo_children():
            child.destroy()
        EmptyState(
            self.saved_empty,
            title=t("No hay dispositivos guardados"),
            subtitle=t("Guarda un dispositivo desde el escaneo para reutilizarlo."),
            icon="▤",
            action_text=t("Abrir escaneo"),
            action_command=lambda: self.app.show_page("scan"),
            bg=COLORS["surface"],
            compact=True,
        ).pack(fill="both", expand=True, pady=8)

    def _render_live_empty(self):
        for child in self.live_empty.winfo_children():
            child.destroy()
        EmptyState(
            self.live_empty,
            title=t("No hay dispositivos ADB detectados"),
            subtitle=t("Conecta un dispositivo por USB o inicia un escaneo de red."),
            icon="◎",
            action_text=t("Abrir escaneo"),
            action_command=lambda: self.app.show_page("scan"),
            bg=COLORS["surface"],
            compact=True,
        ).pack(fill="both", expand=True, pady=8)

    # ------------------------------------------------------
    # Guardados
    # ------------------------------------------------------
    def refresh_saved(self):
        try:
            selected = self.saved_tree.selection()
        except tk.TclError:
            return
        for item in self.saved_tree.get_children():
            self.saved_tree.delete(item)

        devices = list(self.app.store.devices)
        for index, device in enumerate(devices):
            self.saved_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    device.get("name") or device.get("ip", ""),
                    device.get("ip", ""),
                    device.get("port", ""),
                    _format_seen(device.get("last_seen")),
                ),
                tags=(tree_row_tag(index),),
            )

        self._saved_ready = bool(devices)
        if devices:
            self._show_saved_table(True)
            if selected and str(selected[0]) in self.saved_tree.get_children():
                try:
                    self.saved_tree.selection_set(selected[0])
                except tk.TclError:
                    pass
        else:
            self._show_saved_table(False)

        self.saved_summary.configure(
            text=f"{len(devices)} "
            + (t("Dispositivos").lower() if len(devices) != 1 else t("Dispositivo").lower())
        )
        self._update_saved_buttons()

    def _show_saved_table(self, show):
        try:
            if show:
                self.saved_empty.pack_forget()
                if not self.saved_table.winfo_manager():
                    self.saved_table.pack(fill="both", expand=True)
            else:
                self.saved_table.pack_forget()
                if not self.saved_empty.winfo_manager():
                    self.saved_empty.pack(fill="both", expand=True)
        except tk.TclError:
            pass

    def _selected_saved(self):
        try:
            selection = self.saved_tree.selection()
        except tk.TclError:
            return None, None
        if not selection:
            return None, None
        try:
            index = int(selection[0])
        except ValueError:
            return None, None
        device = self.app.store.get(index)
        return index, device

    def _saved_selection_changed(self, _event=None):
        self._update_saved_buttons()

    def _update_saved_buttons(self):
        has_selection = bool(self.saved_tree.selection()) if hasattr(self, "saved_tree") else False
        for button in (
            getattr(self, "reconnect_button", None),
            getattr(self, "rename_button", None),
            getattr(self, "delete_button", None),
        ):
            if button is not None:
                button.set_enabled(has_selection)

    def _reconnect_saved(self, _event=None):
        index, device = self._selected_saved()
        if device is None:
            self.app.toast(t("Selecciona un dispositivo guardado."), "warning")
            return
        self.app.ip_var.set(device["ip"])
        self.app.connect_port_var.set(str(device["port"]))
        self.app.connect_device(
            device["ip"],
            device["port"],
            buttons=[self.reconnect_button],
            on_success=lambda _result: self.app.root.after(
                400, self.refresh_saved
            ),
        )

    def _rename_saved(self):
        index, device = self._selected_saved()
        if device is None:
            self.app.toast(t("Selecciona un dispositivo guardado."), "warning")
            return
        name = self.app.ask_text(
            t("Renombrar dispositivo"),
            f"{device['name']}\n{device['ip']}:{device['port']}",
            initial=device["name"],
        )
        if not name:
            return
        if self.app.rename_device(index, name):
            self.refresh_saved()

    def _delete_saved(self):
        index, device = self._selected_saved()
        if device is None:
            self.app.toast(t("Selecciona un dispositivo guardado."), "warning")
            return
        if not self.app.confirm(
            t("Eliminar dispositivo"),
            t("¿Eliminar {name}?", name=device["name"]),
            confirm_text=t("Eliminar"),
            danger=True,
        ):
            return
        if self.app.delete_device(index):
            self.refresh_saved()

    def _add_manual(self):
        dialog = AddDeviceDialog(self.app, self.app.root)
        dialog.wait()

    # ------------------------------------------------------
    # Conexiones activas
    # ------------------------------------------------------
    def refresh_live(self, devices):
        self.live_devices = list(devices or [])
        try:
            selected_serial = None
            selection = self.live_tree.selection()
            if selection:
                values = self.live_tree.item(selection[0], "values")
                if len(values) > 1:
                    selected_serial = values[1]
        except tk.TclError:
            selected_serial = None

        for item in self.live_tree.get_children():
            self.live_tree.delete(item)

        for index, device in enumerate(self.live_devices):
            label, _tone = STATE_LABELS.get(device.state, (device.state, "muted"))
            self.live_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    device.display_name,
                    device.serial,
                    t(label),
                    "Wi-Fi" if device.is_tcp else "USB",
                ),
                tags=(tree_row_tag(index),),
            )
            if selected_serial and device.serial == selected_serial:
                try:
                    self.live_tree.selection_set(str(index))
                except tk.TclError:
                    pass

        connected = sum(1 for device in self.live_devices if device.connected)
        self.live_summary.configure(
            text=f"{connected} {t('Conectados ahora').lower()}  ·  "
            f"{len(self.live_devices)} {t('Dispositivos').lower()}"
        )
        self._show_live_table(bool(self.live_devices))
        self._update_live_buttons()

    def _show_live_table(self, show):
        try:
            if show:
                self.live_empty.pack_forget()
                if not self.live_table.winfo_manager():
                    self.live_table.pack(fill="both", expand=True)
            else:
                self.live_table.pack_forget()
                if not self.live_empty.winfo_manager():
                    self.live_empty.pack(fill="both", expand=True)
        except tk.TclError:
            pass

    def _selected_live(self):
        try:
            selection = self.live_tree.selection()
        except tk.TclError:
            return None
        if not selection:
            return None
        try:
            return self.live_devices[int(selection[0])]
        except (ValueError, IndexError):
            return None

    def _live_selection_changed(self, _event=None):
        self._update_live_buttons()

    def _update_live_buttons(self):
        device = self._selected_live() if hasattr(self, "live_tree") else None
        connected = device is not None and device.connected
        if hasattr(self, "live_scrcpy_button"):
            self.live_scrcpy_button.set_enabled(connected)
        if hasattr(self, "live_disconnect_button"):
            self.live_disconnect_button.set_enabled(device is not None)
        if hasattr(self, "wireless_button"):
            self.wireless_button.set_enabled(
                device is not None and not device.is_tcp
            )

    def _refresh_live(self):
        self.app.refresh_devices(
            buttons=[self.refresh_live_button],
            on_success=self.refresh_live,
        )

    def _launch_live_scrcpy(self):
        device = self._selected_live()
        if device is None:
            self.app.toast(t("Selecciona un dispositivo."), "warning")
            return
        self.app.launch_scrcpy(
            device.serial,
            buttons=[self.live_scrcpy_button],
        )

    def _disconnect_live(self):
        device = self._selected_live()
        if device is None:
            self.app.toast(t("Selecciona un dispositivo."), "warning")
            return
        self.app.disconnect_target(
            device.serial,
            buttons=[self.live_disconnect_button],
        )

    def _enable_wireless(self):
        device = self._selected_live()
        if device is None:
            self.app.toast(t("Selecciona un dispositivo."), "warning")
            return
        if device.is_tcp:
            self.app.toast(
                t("Selecciona un dispositivo conectado por USB."),
                "warning",
            )
            return
        self.app.enable_wireless(
            device.serial,
            buttons=[self.wireless_button],
        )

    def _live_double_click(self, _event=None):
        device = self._selected_live()
        if device is None:
            return
        if device.connected:
            self._launch_live_scrcpy()
        elif device.is_tcp:
            self.app.ip_var.set(device.ip)
            if device.port:
                self.app.connect_port_var.set(str(device.port))
            self.app.connect_device(
                device.ip,
                device.port,
                buttons=[self.live_scrcpy_button],
            )
        else:
            self.app.toast(t("El dispositivo no esta conectado."), "warning")

    # ------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------
    def on_show(self):
        self.refresh_saved()
        if not self.app.task_manager.is_busy("devices"):
            self.app.refresh_devices(silent=True)

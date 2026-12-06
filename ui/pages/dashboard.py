#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Pagina de resumen: estado, dispositivos conectados y accesos rapidos."""

from __future__ import annotations

import tkinter as tk

from core.i18n import t
from ui import theme
from ui.theme import COLORS
from ui.widgets import (
    Badge,
    Card,
    EmptyState,
    IconBadge,
    RoundedButton,
    make_label,
    rounded_rect,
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


class StatCard(tk.Frame):
    def __init__(self, parent, icon, label, accent):
        super().__init__(
            parent,
            bg=COLORS["background"],
            highlightthickness=0,
            bd=0,
        )
        self.accent = accent
        self.backplate = tk.Canvas(
            self, bg=COLORS["background"], bd=0, highlightthickness=0,
        )
        self.backplate.place(x=0, y=0, relwidth=1, relheight=1)
        self.backplate.tk.call("lower", self.backplate._w)
        self.bind("<Configure>", self._draw_backplate, add="+")
        top = tk.Frame(self, bg=COLORS["surface"])
        top.pack(fill="x", padx=15, pady=(14, 0))
        IconBadge(top, icon, color=accent, size=30).pack(side="left")
        tk.Label(
            top,
            text=label,
            font=theme.font(8, "bold"),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(side="left", padx=(9, 0))

        self.value_label = tk.Label(
            self,
            text="--",
            font=theme.font(18, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        )
        self.value_label.pack(fill="x", padx=15, pady=(9, 0))

        self.meta_label = tk.Label(
            self,
            text="",
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=190,
        )
        self.meta_label.pack(fill="x", padx=15, pady=(2, 13))

    def _draw_backplate(self, _event=None):
        try:
            width, height = self.winfo_width(), self.winfo_height()
            self.backplate.delete("all")
            if width > 2 and height > 2:
                rounded_rect(
                    self.backplate, 1, 1, width - 1, height - 1, 12,
                    fill=COLORS["surface"], outline=COLORS["border"], width=1,
                )
                self.backplate.create_line(
                    15, 15, 15, min(height - 15, 38),
                    fill=self.accent, width=2,
                )
        except tk.TclError:
            pass

    def set(self, value, meta="", tone="text", tone_bg=None):
        color = COLORS.get(tone, COLORS["text"])
        self.value_label.configure(text=str(value), fg=color)
        self.meta_label.configure(text=str(meta))


class DashboardPage:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self._stats_columns = None
        self._bottom_stacked = None
        self._last_width = 0
        self.connected_count = 0
        self.build_ui()

    # ------------------------------------------------------
    # Construccion
    # ------------------------------------------------------
    def build_ui(self):
        page = self.parent
        app = self.app

        # ----------------------------------------------
        # Hero
        # ----------------------------------------------
        self.hero = tk.Frame(
            page,
            bg=COLORS["background"],
            highlightthickness=0,
            bd=0,
        )
        self.hero_backplate = tk.Canvas(
            self.hero, bg=COLORS["background"], bd=0, highlightthickness=0,
        )
        self.hero_backplate.place(x=0, y=0, relwidth=1, relheight=1)
        self.hero_backplate.tk.call("lower", self.hero_backplate._w)
        self.hero.bind("<Configure>", self._draw_hero_backplate, add="+")
        self.hero.pack(fill="x", pady=(0, 16))

        hero_left = tk.Frame(self.hero, bg=COLORS["surface"])
        hero_left.pack(side="left", fill="both", expand=True, padx=24, pady=22)

        hero_top = tk.Frame(hero_left, bg=COLORS["surface"])
        hero_top.pack(fill="x")

        tk.Label(
            hero_top,
            text="Conexión ADB",
            font=theme.font(8, "bold"),
            fg=COLORS["accent"],
            bg=COLORS["surface"],
        ).pack(side="left")

        self.hero_status = Badge(
            hero_top,
            text=t("Preparado"),
            tone="green",
            bg=COLORS["surface"],
        )
        self.hero_status.pack(side="right")

        tk.Label(
            hero_left,
            text=t("Control total, sin cables"),
            font=theme.font(22, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(12, 3))

        tk.Label(
            hero_left,
            text=t("ADB inalambrico, scrcpy y diagnostico en un solo lugar."),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x")

        hero_actions = tk.Frame(hero_left, bg=COLORS["surface"])
        hero_actions.pack(fill="x", pady=(18, 0))

        RoundedButton(
            hero_actions,
            text=t("Abrir escaneo"),
            icon="⌕",
            command=lambda: app.show_page("scan"),
            variant="primary",
            height=40,
            radius=10,
            bg=COLORS["surface"],
        ).pack(side="left")

        RoundedButton(
            hero_actions,
            text=t("Ver dispositivos"),
            icon="▤",
            command=lambda: app.show_page("devices"),
            variant="secondary",
            height=40,
            radius=10,
            bg=COLORS["surface"],
        ).pack(side="left", padx=(10, 0))

        self.hero_art = tk.Canvas(
            self.hero,
            width=206,
            height=146,
            bg=COLORS["surface"],
            bd=0,
            highlightthickness=0,
        )
        self.hero_art.pack(side="right", padx=(0, 20), pady=18)
        self._draw_hero_art()

        # ----------------------------------------------
        # Estadisticas
        # ----------------------------------------------
        self.stats_grid = tk.Frame(page, bg=COLORS["background"])
        self.stats_grid.pack(fill="x", pady=(0, 16))

        self.card_adb = StatCard(
            self.stats_grid,
            "⌁",
            t("Android Debug Bridge"),
            COLORS["accent"],
        )
        self.card_scrcpy = StatCard(
            self.stats_grid,
            "◈",
            "scrcpy",
            COLORS["blue"],
        )
        self.card_saved = StatCard(
            self.stats_grid,
            "▤",
            t("Dispositivos guardados"),
            COLORS["green"],
        )
        self.card_connected = StatCard(
            self.stats_grid,
            "●",
            t("Conectados ahora"),
            COLORS["yellow"],
        )
        self.stat_cards = [
            self.card_adb,
            self.card_scrcpy,
            self.card_saved,
            self.card_connected,
        ]

        # ----------------------------------------------
        # Dos columnas
        # ----------------------------------------------
        self.bottom = tk.Frame(page, bg=COLORS["background"])
        self.bottom.pack(fill="both", expand=True)

        self.devices_card = Card(
            self.bottom,
            title=t("Dispositivos conectados"),
            subtitle=t("Conexiones ADB activas en este equipo."),
            icon="●",
            accent=COLORS["green"],
        )

        self.devices_container = tk.Frame(
            self.devices_card.body,
            bg=COLORS["surface"],
        )
        self.devices_container.pack(fill="both", expand=True)

        self.actions_card = Card(
            self.bottom,
            title=t("Acciones rapidas"),
            subtitle=t("Atajos a las operaciones mas frecuentes."),
            icon="⚡",
            accent=COLORS["yellow"],
        )

        actions = tk.Frame(self.actions_card.body, bg=COLORS["surface"])
        actions.pack(fill="x")

        self.refresh_action = RoundedButton(
            actions,
            text=t("Actualizar dispositivos"),
            icon="⟳",
            command=lambda: app.refresh_devices(buttons=[self.refresh_action]),
            variant="secondary",
            height=38,
            radius=9,
            bg=COLORS["surface"],
        )
        self.refresh_action.pack(fill="x")

        self.restart_action = RoundedButton(
            actions,
            text=t("Reiniciar servidor ADB"),
            icon="⏻",
            command=lambda: app.restart_adb(buttons=[self.restart_action]),
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.restart_action.pack(fill="x", pady=(8, 0))

        self.mdns_action = RoundedButton(
            actions,
            text=t("Comprobar mDNS"),
            icon="◎",
            command=lambda: app.check_mdns(buttons=[self.mdns_action]),
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.mdns_action.pack(fill="x", pady=(4, 0))

        self.logs_action = RoundedButton(
            actions,
            text=t("Ver registro"),
            icon="☰",
            command=lambda: app.show_page("logs"),
            variant="ghost",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.logs_action.pack(fill="x", pady=(4, 0))

        tk.Frame(
            self.actions_card.body,
            bg=COLORS["border"],
            height=1,
        ).pack(fill="x", pady=(14, 12))

        self.status_note = tk.Label(
            self.actions_card.body,
            text=t("Escanea o conecta un dispositivo para comenzar."),
            font=theme.font(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
            wraplength=250,
        )
        self.status_note.pack(fill="x")

        self._layout_stats(force=True)
        self._layout_bottom(force=True)
        page.bind("<Configure>", self._on_configure, add="+")
        self.refresh_devices([])
        self.refresh_stats()

    def _draw_hero_backplate(self, _event=None):
        try:
            width, height = self.hero.winfo_width(), self.hero.winfo_height()
            self.hero_backplate.delete("all")
            if width > 2 and height > 2:
                rounded_rect(
                    self.hero_backplate, 1, 1, width - 1, height - 1, 16,
                    fill=COLORS["surface"], outline=COLORS["border"], width=1,
                )
        except tk.TclError:
            pass

    # ------------------------------------------------------
    # Arte del hero
    # ------------------------------------------------------
    def _draw_hero_art(self):
        self.hero_art.delete("all")
        width, height = 206, 146
        cx, cy = width / 2, height / 2
        colors = [
            theme.mix(COLORS["accent"], COLORS["surface"], 0.86),
            theme.mix(COLORS["accent"], COLORS["surface"], 0.7),
            theme.mix(COLORS["blue"], COLORS["surface"], 0.55),
        ]
        for index, color in enumerate(colors):
            radius = 32 + index * 22
            self.hero_art.create_oval(
                cx - radius,
                cy - radius,
                cx + radius,
                cy + radius,
                outline=color,
                width=1,
            )
        self.hero_art.create_oval(
            cx - 30,
            cy - 30,
            cx + 30,
            cy + 30,
            fill=theme.mix(COLORS["accent"], COLORS["surface"], 0.78),
            outline="",
        )
        self.hero_count = self.hero_art.create_text(
            cx,
            cy - 5,
            text="0",
            fill=COLORS["text"],
            font=theme.font(21, "bold"),
        )
        self.hero_art.create_text(
            cx,
            cy + 17,
            text=t("Conectados ahora"),
            fill=COLORS["text_secondary"],
            font=theme.font(7, "bold"),
        )

    # ------------------------------------------------------
    # Layout responsive
    # ------------------------------------------------------
    def _on_configure(self, event):
        if event.widget is not self.parent:
            return
        if abs(event.width - self._last_width) < 24:
            return
        self._last_width = event.width
        self._layout_stats()
        self._layout_bottom()
        try:
            if event.width < 760:
                self.hero_art.pack_forget()
            elif not self.hero_art.winfo_manager():
                self.hero_art.pack(side="right", padx=(0, 20), pady=18)
        except tk.TclError:
            pass

    def _layout_stats(self, force=False):
        width = self.parent.winfo_width()
        columns = 4 if width >= 930 else 2
        if columns == self._stats_columns and not force:
            return
        self._stats_columns = columns
        for index, card in enumerate(self.stat_cards):
            card.grid_forget()
            row, column = divmod(index, columns)
            card.grid(
                row=row,
                column=column,
                sticky="nsew",
                padx=5,
                pady=5,
            )
        for column in range(4):
            self.stats_grid.columnconfigure(
                column,
                weight=1 if column < columns else 0,
                minsize=0,
            )
        for row in range(2):
            self.stats_grid.rowconfigure(row, weight=1)

    def _layout_bottom(self, force=False):
        width = self.parent.winfo_width()
        stacked = width < 850
        if stacked == self._bottom_stacked and not force:
            return
        self._bottom_stacked = stacked
        self.devices_card.grid_forget()
        self.actions_card.grid_forget()
        if stacked:
            self.devices_card.grid(
                row=0, column=0, sticky="nsew", padx=5, pady=5
            )
            self.actions_card.grid(
                row=1, column=0, sticky="ew", padx=5, pady=(10, 5)
            )
            self.bottom.columnconfigure(0, weight=1)
            self.bottom.columnconfigure(1, weight=0)
        else:
            self.devices_card.grid(
                row=0, column=0, sticky="nsew", padx=5, pady=5
            )
            self.actions_card.grid(
                row=0, column=1, sticky="nsew", padx=(10, 5), pady=5
            )
            self.bottom.columnconfigure(0, weight=3)
            self.bottom.columnconfigure(1, weight=2, minsize=280)
        self.bottom.rowconfigure(0, weight=1)

    # ------------------------------------------------------
    # Datos
    # ------------------------------------------------------
    def refresh_stats(self):
        app = self.app
        adb_available = bool(app.adb_path)
        scrcpy_available = bool(app.scrcpy_path)
        self.card_adb.set(
            t("Disponible") if adb_available else t("No encontrado"),
            app.adb_path or "--",
            "green" if adb_available else "red",
        )
        self.card_scrcpy.set(
            t("Disponible") if scrcpy_available else t("No encontrado"),
            app.scrcpy_path or "--",
            "green" if scrcpy_available else "red",
        )
        self.card_saved.set(
            str(len(app.store.devices)),
            t("Dispositivos guardados"),
            "accent",
        )
        connected = sum(1 for device in app.adb_devices if device.connected)
        self.connected_count = connected
        self.card_connected.set(
            str(connected),
            t("Conectados ahora"),
            "green" if connected else "text_secondary",
        )
        try:
            self.hero_art.itemconfigure(self.hero_count, text=str(connected))
        except tk.TclError:
            pass
        if connected:
            self.status_note.configure(
                text=t("Dispositivos conectados") + f": {connected}. "
                + t("Haz doble clic en una fila para conectar y abrir scrcpy.")
            )
        else:
            self.status_note.configure(
                text=t("Escanea o conecta un dispositivo para comenzar.")
            )

    def refresh_devices(self, devices):
        for child in self.devices_container.winfo_children():
            child.destroy()

        connected_devices = [device for device in devices if device.connected]
        if not connected_devices:
            EmptyState(
                self.devices_container,
                title=t("No hay dispositivos conectados"),
                subtitle=t("Conecta un dispositivo para verlo aqui, o inicia un escaneo de red."),
                icon="◎",
                action_text=t("Abrir escaneo"),
                action_command=lambda: self.app.show_page("scan"),
                bg=COLORS["surface"],
                compact=True,
            ).pack(fill="x", pady=12)
            self.connected_count = 0
            if hasattr(self, "hero_count"):
                try:
                    self.hero_art.itemconfigure(self.hero_count, text="0")
                except tk.TclError:
                    pass
            return

        for device in connected_devices:
            self._device_row(device)
        self.connected_count = len(connected_devices)
        if hasattr(self, "hero_count"):
            try:
                self.hero_art.itemconfigure(
                    self.hero_count, text=str(self.connected_count)
                )
            except tk.TclError:
                pass

    def _device_row(self, device):
        app = self.app
        row = tk.Frame(
            self.devices_container,
            bg=COLORS["surface_alt"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        row.pack(fill="x", pady=(0, 7))

        IconBadge(row, "▣", color=COLORS["green"], size=30).pack(
            side="left", padx=(11, 9), pady=10
        )

        info = tk.Frame(row, bg=COLORS["surface_alt"])
        info.pack(side="left", fill="x", expand=True, pady=9)
        tk.Label(
            info,
            text=device.display_name,
            font=theme.font(10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface_alt"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            info,
            text=device.serial,
            font=theme.mono(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["surface_alt"],
            anchor="w",
        ).pack(fill="x")

        label, tone = STATE_LABELS.get(device.state, (device.state, "muted"))
        Badge(row, text=t(label), tone=tone, bg=COLORS["surface_alt"]).pack(
            side="right", padx=(4, 10)
        )

        disconnect_button = RoundedButton(
            row,
            text="",
            icon="✕",
            variant="ghost",
            width=32,
            height=30,
            radius=8,
            padding=6,
            bg=COLORS["surface_alt"],
            tooltip=t("Desconectar"),
        )
        disconnect_button.command = lambda d=device, button=disconnect_button: app.disconnect_device(
            d.ip,
            d.port,
            buttons=[button],
        )
        disconnect_button.pack(side="right", padx=(0, 2))

        scrcpy_button = RoundedButton(
            row,
            text="scrcpy",
            variant="secondary",
            height=30,
            radius=8,
            padding=12,
            font_spec=theme.font(8, "bold"),
            bg=COLORS["surface_alt"],
            tooltip=t("Abrir scrcpy"),
        )
        scrcpy_button.command = lambda d=device, button=scrcpy_button: app.launch_scrcpy(
            d.serial,
            buttons=[button],
            on_success=lambda _result: self.refresh_stats(),
        )
        scrcpy_button.pack(side="right", padx=(0, 4))

    def set_status(self, text, tone="green"):
        try:
            self.hero_status.set(text, tone)
        except (tk.TclError, AttributeError):
            pass

    def on_show(self):
        self.refresh_stats()
        if not self.app.task_manager.is_busy("devices"):
            self.app.refresh_devices(silent=True)

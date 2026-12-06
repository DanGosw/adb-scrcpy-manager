#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Barra lateral de navegacion, adaptable y con modo compacto."""

from __future__ import annotations

import tkinter as tk

from core.i18n import t
from ui import theme
from ui.theme import COLORS
from ui.widgets import Tooltip, bind_recursive, rounded_rect

NAVIGATION = [
    ("dashboard", "▦", "Resumen"),
    ("scan", "⌕", "Escanear red"),
    ("devices", "▤", "Dispositivos"),
    ("logs", "☰", "Registro"),
]

CONFIGURATION = [
    ("settings", "⚙", "Ajustes"),
]


class NavItem(tk.Frame):
    def __init__(self, parent, sidebar, page_id, icon, label):
        self.sidebar = sidebar
        self.page_id = page_id
        self.icon = icon
        self.label = label
        self.active = False
        self.hover = False
        super().__init__(parent, bg=COLORS["sidebar"], cursor="hand2")
        self.pack(fill="x", padx=10, pady=2)

        self.indicator = tk.Frame(self, bg=COLORS["sidebar"], width=3)
        self.indicator.pack(side="left", fill="y", padx=(0, 6))
        self.indicator.pack_propagate(False)

        self.icon_label = tk.Label(
            self,
            text=icon,
            font=theme.font(13),
            fg=COLORS["text_secondary"],
            bg=COLORS["sidebar"],
            width=2,
            anchor="center",
        )
        self.icon_label.pack(side="left", pady=9)

        self.text_label = tk.Label(
            self,
            text=t(label),
            font=theme.font(10),
            fg=COLORS["text_secondary"],
            bg=COLORS["sidebar"],
            anchor="w",
        )
        self.text_label.pack(side="left", fill="x", expand=True, pady=9)

        bind_recursive(self, "<Button-1>", self._on_click)
        bind_recursive(self, "<Enter>", self._on_enter)
        bind_recursive(self, "<Leave>", self._on_leave)
        self.tooltip = Tooltip(self, t(label))

    def _on_click(self, _event=None):
        self.sidebar.navigate(self.page_id)

    def _on_enter(self, _event=None):
        if self.active:
            return
        self.hover = True
        self._paint()

    def _on_leave(self, event=None):
        if event is not None:
            x, y = event.x_root, event.y_root
            try:
                widget = self.winfo_containing(x, y)
            except tk.TclError:
                widget = None
            while widget is not None:
                if widget == self:
                    return
                widget = getattr(widget, "master", None)
        self.hover = False
        self._paint()

    def _paint(self):
        if self.active:
            background = COLORS["surface_active"]
            foreground = COLORS["accent"]
            weight = "bold"
            indicator = COLORS["accent"]
        elif self.hover:
            background = COLORS["surface_hover"]
            foreground = COLORS["text"]
            weight = "normal"
            indicator = COLORS["sidebar"]
        else:
            background = COLORS["sidebar"]
            foreground = COLORS["text_secondary"]
            weight = "normal"
            indicator = COLORS["sidebar"]
        try:
            self.configure(bg=background)
            self.indicator.configure(bg=indicator)
            self.icon_label.configure(bg=background, fg=foreground)
            self.text_label.configure(
                bg=background,
                fg=foreground,
                font=theme.font(10, weight),
            )
        except tk.TclError:
            pass

    def set_active(self, active):
        self.active = bool(active)
        self.hover = False
        self._paint()

    def set_compact(self, compact):
        if compact:
            self.text_label.pack_forget()
            self.configure(pady=2)
        else:
            if not self.text_label.winfo_manager():
                self.text_label.pack(side="left", fill="x", expand=True, pady=9)
        try:
            self.configure(padx=0)
        except tk.TclError:
            pass


class Sidebar(tk.Frame):
    def __init__(self, parent, on_navigate, compact=False):
        super().__init__(
            parent,
            bg=COLORS["sidebar"],
            width=252 if not compact else 76,
            highlightthickness=0,
        )
        self.pack_propagate(False)
        self.on_navigate = on_navigate
        self.active_page = None
        self.items = {}
        self.compact = compact
        self._status_color = COLORS["green"]
        self._build()
        self.set_compact(compact)

    # ------------------------------------------------------
    # Construccion
    # ------------------------------------------------------
    def _build(self):
        # Borde derecho sutil
        self.right_border = tk.Frame(self, bg=COLORS["border"], width=1)
        self.right_border.pack(side="right", fill="y")

        self.inner = tk.Frame(self, bg=COLORS["sidebar"])
        self.inner.pack(side="left", fill="both", expand=True)

        # Marca
        self.brand = tk.Frame(self.inner, bg=COLORS["sidebar"])
        self.brand.pack(fill="x", padx=18, pady=(26, 22))

        self.logo = tk.Canvas(
            self.brand,
            width=42,
            height=42,
            bg=COLORS["sidebar"],
            bd=0,
            highlightthickness=0,
        )
        self.logo.pack(side="left")
        rounded_rect(
            self.logo,
            1,
            1,
            41,
            41,
            12,
            fill=COLORS["accent"],
            outline=COLORS["accent"],
        )
        self.logo.create_text(
            21,
            21,
            text="ADB",
            fill=COLORS["accent_text"],
            font=theme.font(9, "bold"),
        )

        self.brand_text = tk.Frame(self.brand, bg=COLORS["sidebar"])
        self.brand_text.pack(side="left", padx=(11, 0))
        tk.Label(
            self.brand_text,
            text="Wireless",
            font=theme.font(12, "bold"),
            fg=COLORS["text"],
            bg=COLORS["sidebar"],
        ).pack(anchor="w")
        tk.Label(
            self.brand_text,
            text="Wireless manager",
            font=theme.font(8, "bold"),
            fg=COLORS["text_disabled"],
            bg=COLORS["sidebar"],
        ).pack(anchor="w")

        self.separator = tk.Frame(self.inner, bg=COLORS["border"], height=1)
        self.separator.pack(fill="x", padx=18, pady=(0, 20))

        # Navegacion
        self.workspace_label = tk.Label(
            self.inner,
            text=t("Espacio de trabajo"),
            font=theme.font(8, "bold"),
            fg=COLORS["text_disabled"],
            bg=COLORS["sidebar"],
            anchor="w",
        )
        self.workspace_label.pack(fill="x", padx=20, pady=(0, 8))

        for page_id, icon, label in NAVIGATION:
            item = NavItem(self.inner, self, page_id, icon, label)
            self.items[page_id] = item

        self.config_label = tk.Label(
            self.inner,
            text=t("Preferencias"),
            font=theme.font(8, "bold"),
            fg=COLORS["text_disabled"],
            bg=COLORS["sidebar"],
            anchor="w",
        )
        self.config_label.pack(fill="x", padx=20, pady=(24, 8))

        for page_id, icon, label in CONFIGURATION:
            item = NavItem(self.inner, self, page_id, icon, label)
            self.items[page_id] = item

        # Pie
        self.footer = tk.Frame(self.inner, bg=COLORS["sidebar"])
        self.footer.pack(side="bottom", fill="x", padx=18, pady=20)

        self.footer_separator = tk.Frame(self.footer, bg=COLORS["border"], height=1)
        self.footer_separator.pack(fill="x", pady=(0, 14))

        self.status_row = tk.Frame(self.footer, bg=COLORS["sidebar"])
        self.status_row.pack(fill="x")

        self.status_dot = tk.Canvas(
            self.status_row,
            width=12,
            height=12,
            bg=COLORS["sidebar"],
            bd=0,
            highlightthickness=0,
        )
        self.status_dot.pack(side="left", padx=(1, 8))
        self.status_dot.create_oval(
            2, 2, 10, 10, fill=self._status_color, outline=self._status_color
        )

        self.status_label = tk.Label(
            self.status_row,
            text=t("Sistema listo"),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["sidebar"],
            anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        self.version_label = tk.Label(
            self.footer,
            text=t("Version {version}", version="3.0"),
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["sidebar"],
            anchor="w",
        )
        self.version_label.pack(fill="x", padx=(21, 0), pady=(7, 0))

    # ------------------------------------------------------
    # Navegacion
    # ------------------------------------------------------
    def navigate(self, page_id):
        self.set_active(page_id)
        self.on_navigate(page_id)

    def set_active(self, page_id):
        self.active_page = page_id
        for key, item in self.items.items():
            item.set_active(key == page_id)

    # ------------------------------------------------------
    # Responsive
    # ------------------------------------------------------
    def set_compact(self, compact):
        self.compact = bool(compact)
        try:
            self.configure(width=76 if self.compact else 252)
        except tk.TclError:
            return

        if self.compact:
            self.brand_text.pack_forget()
            self.workspace_label.pack_forget()
            self.config_label.pack_forget()
            self.status_label.pack_forget()
            self.version_label.pack_forget()
            self.brand.pack_configure(padx=17, pady=(22, 20))
            self.separator.pack_configure(padx=16)
            self.footer.pack_configure(padx=18)
            self.status_row.pack_configure(anchor="center")
            self.status_dot.pack_configure(padx=0)
        else:
            if not self.brand_text.winfo_manager():
                self.brand_text.pack(side="left", padx=(11, 0))
            if not self.workspace_label.winfo_manager():
                self.workspace_label.pack(fill="x", padx=20, pady=(0, 8))
            if not self.config_label.winfo_manager():
                self.config_label.pack(fill="x", padx=20, pady=(24, 8))
            if not self.status_label.winfo_manager():
                self.status_label.pack(side="left", fill="x", expand=True)
            if not self.version_label.winfo_manager():
                self.version_label.pack(fill="x", padx=(21, 0), pady=(7, 0))
            self.brand.pack_configure(padx=18, pady=(26, 22))
            self.separator.pack_configure(padx=18)
            self.footer.pack_configure(padx=18)
            self.status_row.pack_configure(anchor="w")
            self.status_dot.pack_configure(padx=(1, 8))

        for item in self.items.values():
            item.set_compact(self.compact)

    def set_status(self, text, tone="green"):
        color = {
            "green": COLORS["green"],
            "yellow": COLORS["yellow"],
            "red": COLORS["red"],
            "blue": COLORS["blue"],
            "accent": COLORS["accent"],
            "muted": COLORS["text_disabled"],
        }.get(tone, COLORS["green"])
        self._status_color = color
        try:
            self.status_dot.delete("all")
            self.status_dot.create_oval(2, 2, 10, 10, fill=color, outline=color)
            if not self.compact:
                self.status_label.configure(text=text, fg=COLORS["text_secondary"])
        except tk.TclError:
            pass

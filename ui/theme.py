#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Sistema visual de ADB Wireless Manager.

Incluye dos temas (oscuro y claro), deteccion automatica de tipografias con
respaldo multiplataforma y estilos ttk coherentes con los widgets personalizados.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import customtkinter as ctk

DARK = {
    "background": "#0D171B",
    "background_alt": "#111F23",
    "sidebar": "#0A1418",
    "surface": "#152328",
    "surface_alt": "#1D3035",
    "surface_hover": "#294047",
    "surface_active": "#20383D",
    "border": "#2A4146",
    "border_light": "#3A5659",
    "accent": "#B5E65A",
    "accent_hover": "#C8F078",
    "accent_pressed": "#98C63D",
    "accent_soft": "#293D23",
    "accent_text": "#15200D",
    "text": "#ECF3EE",
    "text_secondary": "#A4B8B3",
    "text_disabled": "#718681",
    "green": "#63D6A3",
    "green_soft": "#163D31",
    "yellow": "#F2C766",
    "yellow_soft": "#3A321D",
    "red": "#F17D7D",
    "red_soft": "#401F24",
    "blue": "#78B7D1",
    "blue_soft": "#1B3543",
    "cyan": "#6AD3CC",
    "selection": "#324B3A",
    "scrollbar": "#375056",
    "scrollbar_hover": "#4B676C",
    "white": "#FFFFFF",
    "shadow": "#071013",
    "hero_start": "#1D3634",
    "hero_end": "#15272F",
    "hero_text": "#F1F7E8",
    "hero_muted": "#B2C8B6",
}

LIGHT = {
    "background": "#F0F5F2",
    "background_alt": "#E7EFEB",
    "sidebar": "#FFFFFF",
    "surface": "#FFFFFF",
    "surface_alt": "#EAF1ED",
    "surface_hover": "#E0EAE4",
    "surface_active": "#E0ECE5",
    "border": "#D2E0D9",
    "border_light": "#BDCEC5",
    "accent": "#466B21",
    "accent_hover": "#587E2D",
    "accent_pressed": "#385619",
    "accent_soft": "#E4EED7",
    "accent_text": "#FFFFFF",
    "text": "#17221E",
    "text_secondary": "#536760",
    "text_disabled": "#899991",
    "green": "#13875F",
    "green_soft": "#DBF0E7",
    "yellow": "#A87518",
    "yellow_soft": "#F7EFD9",
    "red": "#C34D58",
    "red_soft": "#F7E3E4",
    "blue": "#347B99",
    "blue_soft": "#E0EDF1",
    "cyan": "#16877F",
    "selection": "#DCE9D2",
    "scrollbar": "#CBD3E4",
    "scrollbar_hover": "#AAB7D2",
    "white": "#FFFFFF",
    "shadow": "#D7DEEB",
    "hero_start": "#385944",
    "hero_end": "#254754",
    "hero_text": "#FFFFFF",
    "hero_muted": "#D6E6D7",
}

THEMES = {"dark": DARK, "light": LIGHT}

COLORS = dict(DARK)
_current_theme = "dark"

FONT_UI = "Segoe UI"
FONT_DISPLAY = "Segoe UI"
FONT_MONO = "Consolas"

_UI_CANDIDATES = (
    "Segoe UI Variable Text",
    "Segoe UI",
    "Inter",
    "Noto Sans",
    "Ubuntu",
    "Cantarell",
    "DejaVu Sans",
    "Helvetica",
    "Arial",
)
_DISPLAY_CANDIDATES = (
    "Segoe UI Variable Display",
    "Segoe UI",
    "Inter",
    "Noto Sans Display",
    "Ubuntu",
    "DejaVu Sans",
    "Helvetica",
)
_MONO_CANDIDATES = (
    "Cascadia Code",
    "Cascadia Mono",
    "JetBrains Mono",
    "Consolas",
    "DejaVu Sans Mono",
    "Ubuntu Mono",
    "Courier New",
    "Courier",
)


def _pick_family(families, candidates, fallback):
    available = {name.casefold(): name for name in families}
    for candidate in candidates:
        match = available.get(candidate.casefold())
        if match:
            return match
    return fallback


def load_fonts(root):
    """Selecciona tipografias disponibles en el sistema."""
    global FONT_UI, FONT_DISPLAY, FONT_MONO
    try:
        families = list(tkfont.families(root))
    except tk.TclError:
        families = []
    FONT_UI = _pick_family(families, _UI_CANDIDATES, "TkDefaultFont")
    FONT_DISPLAY = _pick_family(families, _DISPLAY_CANDIDATES, FONT_UI)
    FONT_MONO = _pick_family(families, _MONO_CANDIDATES, "TkFixedFont")
    return FONT_UI, FONT_DISPLAY, FONT_MONO


def font(size=10, weight="normal", family=None, slant="roman"):
    """Devuelve una tupla de fuente compatible con Tk."""
    parts = [family or FONT_UI, int(size)]
    if weight and str(weight).lower() not in {"normal", "regular", "400"}:
        parts.append(str(weight))
    elif slant and str(slant).lower() not in {"roman", "normal"}:
        parts.append(str(slant))
    return tuple(parts)


def mono(size=9, weight="normal"):
    return font(size, weight, family=FONT_MONO)


def set_theme(name):
    global _current_theme
    name = str(name).lower()
    if name not in THEMES:
        name = "dark"
    _current_theme = name
    COLORS.clear()
    COLORS.update(THEMES[name])


def get_theme():
    return _current_theme


def hex_to_rgb(value):
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    return tuple(int(value[index : index + 2], 16) for index in (0, 2, 4))


def rgb_to_hex(red, green, blue):
    return f"#{max(0, min(255, int(red))):02x}{max(0, min(255, int(green))):02x}{max(0, min(255, int(blue))):02x}"


def mix(first, second, amount=0.5):
    """Mezcla dos colores hex. ``amount=0`` devuelve el primero."""
    amount = max(0.0, min(1.0, float(amount)))
    red1, green1, blue1 = hex_to_rgb(first)
    red2, green2, blue2 = hex_to_rgb(second)
    return rgb_to_hex(
        red1 + (red2 - red1) * amount,
        green1 + (green2 - green1) * amount,
        blue1 + (blue2 - blue1) * amount,
    )


def alpha(color, background, amount):
    return mix(background, color, amount)


def apply_theme(root):
    """Aplica el tema actual a la raiz y a los estilos ttk."""
    load_fonts(root)
    ctk.set_appearance_mode(_current_theme)
    raw_background = COLORS["background"]
    root.configure(bg=raw_background)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    # ------------------------------------------------------
    # Opciones globales (desplegables de combobox)
    # ------------------------------------------------------
    root.option_add("*TCombobox*Listbox.background", COLORS["surface_alt"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["selection"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["text"])
    root.option_add("*TCombobox*Listbox.font", font(10))
    root.option_add("*Font", font(10))
    root.option_add("*Menu.background", COLORS["surface"])
    root.option_add("*Menu.foreground", COLORS["text"])
    root.option_add("*Menu.activeBackground", COLORS["surface_hover"])
    root.option_add("*Menu.activeForeground", COLORS["text"])

    # ------------------------------------------------------
    # Frames y etiquetas
    # ------------------------------------------------------
    style.configure("TFrame", background=COLORS["background"])
    style.configure("Surface.TFrame", background=COLORS["surface"])
    style.configure("Card.TFrame", background=COLORS["surface"])
    style.configure("Sidebar.TFrame", background=COLORS["sidebar"])

    style.configure(
        "TLabel",
        background=COLORS["background"],
        foreground=COLORS["text"],
        font=font(10),
    )
    style.configure(
        "Dark.TLabel",
        background=COLORS["background"],
        foreground=COLORS["text"],
        font=font(10),
    )
    style.configure(
        "Muted.TLabel",
        background=COLORS["background"],
        foreground=COLORS["text_secondary"],
        font=font(9),
    )
    style.configure(
        "Surface.TLabel",
        background=COLORS["surface"],
        foreground=COLORS["text"],
        font=font(10),
    )
    style.configure(
        "SurfaceMuted.TLabel",
        background=COLORS["surface"],
        foreground=COLORS["text_secondary"],
        font=font(9),
    )

    # ------------------------------------------------------
    # Entradas
    # ------------------------------------------------------
    for style_name in ("TEntry", "Dark.TEntry"):
        style.configure(
            style_name,
            fieldbackground=COLORS["surface_alt"],
            foreground=COLORS["text"],
            insertcolor=COLORS["accent"],
            bordercolor=COLORS["border"],
            lightcolor=COLORS["border"],
            darkcolor=COLORS["border"],
            padding=(12, 9),
            relief="flat",
            borderwidth=1,
            font=font(10),
        )
        style.map(
            style_name,
            bordercolor=[
                ("focus", COLORS["accent"]),
                ("disabled", COLORS["border"]),
            ],
            lightcolor=[("focus", COLORS["accent"])],
            darkcolor=[("focus", COLORS["accent"])],
            fieldbackground=[
                ("disabled", COLORS["background_alt"]),
                ("readonly", COLORS["surface_alt"]),
            ],
            foreground=[
                ("disabled", COLORS["text_disabled"]),
                ("readonly", COLORS["text_secondary"]),
            ],
        )

    # ------------------------------------------------------
    # Combobox y spinbox
    # ------------------------------------------------------
    for style_name in ("TCombobox", "Dark.TCombobox"):
        style.configure(
            style_name,
            fieldbackground=COLORS["surface_alt"],
            background=COLORS["surface_alt"],
            foreground=COLORS["text"],
            arrowcolor=COLORS["accent"],
            bordercolor=COLORS["border"],
            lightcolor=COLORS["border"],
            darkcolor=COLORS["border"],
            padding=(12, 9),
            relief="flat",
            arrowsize=14,
            font=font(10),
        )
        style.map(
            style_name,
            fieldbackground=[
                ("readonly", COLORS["surface_alt"]),
                ("focus", COLORS["surface_alt"]),
                ("disabled", COLORS["background_alt"]),
            ],
            background=[
                ("readonly", COLORS["surface_alt"]),
                ("active", COLORS["surface_hover"]),
            ],
            foreground=[
                ("readonly", COLORS["text"]),
                ("disabled", COLORS["text_disabled"]),
            ],
            selectbackground=[("readonly", COLORS["selection"])],
            selectforeground=[("readonly", COLORS["text"])],
            bordercolor=[("focus", COLORS["accent"])],
            lightcolor=[("focus", COLORS["accent"])],
            darkcolor=[("focus", COLORS["accent"])],
        )

    style.configure(
        "TSpinbox",
        fieldbackground=COLORS["surface_alt"],
        background=COLORS["surface_alt"],
        foreground=COLORS["text"],
        arrowcolor=COLORS["accent"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=(10, 8),
        arrowsize=12,
        font=font(10),
    )
    style.map(
        "TSpinbox",
        fieldbackground=[("focus", COLORS["surface_alt"])],
        bordercolor=[("focus", COLORS["accent"])],
        foreground=[("disabled", COLORS["text_disabled"])],
    )

    # ------------------------------------------------------
    # Botones ttk (compatibilidad)
    # ------------------------------------------------------
    style.configure(
        "TButton",
        background=COLORS["surface_alt"],
        foreground=COLORS["text"],
        borderwidth=1,
        bordercolor=COLORS["border"],
        lightcolor=COLORS["surface_alt"],
        darkcolor=COLORS["surface_alt"],
        padding=(16, 10),
        font=font(10, "bold"),
        relief="flat",
        focusthickness=0,
    )
    style.map(
        "TButton",
        background=[
            ("disabled", COLORS["surface"]),
            ("pressed", COLORS["selection"]),
            ("active", COLORS["surface_hover"]),
        ],
        foreground=[
            ("disabled", COLORS["text_disabled"]),
            ("active", COLORS["text"]),
        ],
        bordercolor=[("active", COLORS["accent"])],
    )
    style.configure(
        "Accent.TButton",
        background=COLORS["accent"],
        foreground=COLORS["accent_text"],
        borderwidth=0,
        padding=(18, 10),
        font=font(10, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[
            ("disabled", COLORS["surface_alt"]),
            ("pressed", COLORS["accent_pressed"]),
            ("active", COLORS["accent_hover"]),
        ],
        foreground=[("disabled", COLORS["text_disabled"])],
    )
    style.configure(
        "Danger.TButton",
        background=COLORS["red"],
        foreground=COLORS["white"],
        borderwidth=0,
        padding=(16, 10),
        font=font(10, "bold"),
    )
    style.map(
        "Danger.TButton",
        background=[
            ("disabled", COLORS["surface_alt"]),
            ("active", mix(COLORS["red"], COLORS["white"], 0.18)),
            ("pressed", mix(COLORS["red"], "#000000", 0.18)),
        ],
        foreground=[("disabled", COLORS["text_disabled"])],
    )

    # ------------------------------------------------------
    # Treeview
    # ------------------------------------------------------
    style.configure(
        "Treeview",
        background=COLORS["surface"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["surface"],
        borderwidth=0,
        relief="flat",
        rowheight=46,
        font=font(10),
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["surface_alt"],
        foreground=COLORS["text_secondary"],
        relief="flat",
        borderwidth=0,
        font=font(9, "bold"),
        padding=(12, 11),
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["selection"])],
        foreground=[("selected", COLORS["text"])],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", COLORS["surface_hover"])],
        foreground=[("active", COLORS["text"])],
    )
    style.configure(
        "App.Treeview",
        background=COLORS["surface"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["surface"],
        borderwidth=0,
        relief="flat",
        rowheight=46,
        font=font(10),
    )
    style.configure(
        "App.Treeview.Heading",
        background=COLORS["surface_alt"],
        foreground=COLORS["text_secondary"],
        relief="flat",
        borderwidth=0,
        font=font(9, "bold"),
        padding=(12, 11),
    )
    style.map(
        "App.Treeview",
        background=[("selected", COLORS["selection"])],
        foreground=[("selected", COLORS["text"])],
    )
    style.map(
        "App.Treeview.Heading",
        background=[("active", COLORS["surface_hover"])],
        foreground=[("active", COLORS["text"])],
    )

    # ------------------------------------------------------
    # Scrollbar
    # ------------------------------------------------------
    for style_name in (
        "Vertical.TScrollbar",
        "App.Vertical.TScrollbar",
        "Dark.Vertical.TScrollbar",
    ):
        style.configure(
            style_name,
            background=COLORS["scrollbar"],
            troughcolor=COLORS["background"],
            bordercolor=COLORS["background"],
            lightcolor=COLORS["scrollbar"],
            darkcolor=COLORS["scrollbar"],
            arrowcolor=COLORS["text_secondary"],
            relief="flat",
            borderwidth=0,
            width=8,
        )
        style.map(
            style_name,
            background=[
                ("active", COLORS["scrollbar_hover"]),
                ("pressed", COLORS["accent"]),
            ],
            arrowcolor=[("active", COLORS["text"])],
        )

    # ------------------------------------------------------
    # Separadores
    # ------------------------------------------------------
    style.configure(
        "TSeparator",
        background=COLORS["border"],
    )

    return style

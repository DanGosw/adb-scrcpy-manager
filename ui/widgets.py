#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Componentes visuales reutilizables: botones redondeados con estado de carga,
tarjetas, badges, spinner, barra de progreso, toasts y campos de formulario.
Todo dibujado con Tkinter estandar (sin dependencias externas).
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import customtkinter as ctk

from core.i18n import t
from ui import theme
from ui.theme import COLORS


# ==========================================================
# Utilidades
# ==========================================================

def parent_bg(widget, fallback=None):
    try:
        value = widget.cget("background")
        if value:
            return value
    except (tk.TclError, AttributeError):
        pass
    try:
        value = widget.cget("bg")
        if value:
            return value
    except (tk.TclError, AttributeError):
        pass
    return fallback or COLORS["background"]


def luminance(color):
    red, green, blue = theme.hex_to_rgb(color)
    return (0.299 * red + 0.587 * green + 0.114 * blue) / 255


def contrast_text(color):
    return "#15200D" if luminance(color) > 0.62 else "#FFFFFF"


def rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    radius = max(0, min(float(radius), (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]
    return canvas.create_polygon(
        points,
        smooth=True,
        splinesteps=32,
        **kwargs,
    )


def make_label(
    parent,
    text="",
    size=10,
    weight="normal",
    color=None,
    bg=None,
    **kwargs,
):
    return tk.Label(
        parent,
        text=text,
        font=theme.font(size, weight),
        fg=color or COLORS["text"],
        bg=bg or parent_bg(parent),
        **kwargs,
    )


def bind_recursive(widget, sequence, callback):
    widget.bind(sequence, callback)
    for child in widget.winfo_children():
        bind_recursive(child, sequence, callback)


class _LegacyDropdown(tk.Frame):
    """Selector anterior; conservado solo para compatibilidad durante la migracion."""

    def __init__(self, parent, textvariable=None, values=(), width=None, **_options):
        self.variable = textvariable or tk.StringVar()
        self.values = list(values)
        self._state = "normal"
        self._handlers = []
        self._popup = None
        super().__init__(
            parent,
            bg=COLORS["surface_alt"],
            highlightbackground=COLORS["border_light"],
            highlightthickness=1,
            takefocus=1,
            cursor="hand2",
            width=(int(width) * 8 if width else 220),
        )
        self.pack_propagate(False)
        self.label = tk.Label(
            self, textvariable=self.variable, anchor="w",
            font=theme.font(10), fg=COLORS["text"], bg=COLORS["surface_alt"],
            padx=12, cursor="hand2",
        )
        self.label.pack(side="left", fill="both", expand=True)
        self.arrow = tk.Label(
            self, text="⌄", font=theme.font(14), fg=COLORS["accent"],
            bg=COLORS["surface_alt"], padx=12, cursor="hand2",
        )
        self.arrow.pack(side="right", fill="y")
        for widget in (self, self.label, self.arrow):
            widget.bind("<Button-1>", self._open)
            widget.bind("<Enter>", self._hover)
            widget.bind("<Leave>", self._unhover)
            widget.bind("<FocusIn>", self._focus)
            widget.bind("<FocusOut>", self._unfocus)
        self.bind("<Return>", self._open)
        self.bind("<space>", self._open)
        self.bind("<Escape>", self._close)
        self.bind("<Up>", lambda _event: self._step(-1))
        self.bind("<Down>", lambda _event: self._step(1))
        self.variable.trace_add("write", lambda *_args: self._paint())
        self.configure(height=42)
        self._paint()

    def _paint(self, bg=None, border=None):
        if not self.winfo_exists():
            return
        background = bg or COLORS["surface_alt"]
        foreground = COLORS["text"] if self._state != "disabled" else COLORS["text_disabled"]
        self.configure(bg=background, highlightbackground=border or COLORS["border_light"])
        self.label.configure(bg=background, fg=foreground)
        self.arrow.configure(bg=background, fg=COLORS["accent"] if self._state != "disabled" else COLORS["text_disabled"])

    def _hover(self, _event=None):
        if self._state != "disabled":
            self._paint(COLORS["surface_hover"], COLORS["accent"])

    def _unhover(self, _event=None):
        if self._state != "disabled" and self.focus_get() is not self:
            self._paint()

    def _focus(self, _event=None):
        self._paint(COLORS["surface_alt"], COLORS["accent"])

    def _unfocus(self, _event=None):
        self._paint()

    def _open(self, _event=None):
        if self._state == "disabled" or self._popup is not None or not self.values:
            return "break"
        popup = tk.Toplevel(self)
        self._popup = popup
        popup.wm_overrideredirect(True)
        popup.configure(bg=COLORS["border"])
        popup.transient(self.winfo_toplevel())
        rows = tk.Frame(popup, bg=COLORS["surface"], padx=4, pady=4)
        rows.pack(fill="both", expand=True, padx=1, pady=1)
        for value in self.values:
            selected = value == self.variable.get()
            row = tk.Label(
                rows, text=str(value), anchor="w", padx=10, pady=8,
                font=theme.font(10, "bold" if selected else "normal"),
                fg=COLORS["accent"] if selected else COLORS["text"],
                bg=COLORS["surface_active"] if selected else COLORS["surface"],
                cursor="hand2",
            )
            row.pack(fill="x")
            row.bind("<Enter>", lambda event: event.widget.configure(bg=COLORS["surface_hover"]))
            row.bind("<Leave>", lambda event, active=selected: event.widget.configure(bg=COLORS["surface_active"] if active else COLORS["surface"]))
            row.bind("<Button-1>", lambda _event, choice=value: self._choose(choice))
        popup.update_idletasks()
        x, y = self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 5
        screen_h = popup.winfo_screenheight()
        height = popup.winfo_reqheight()
        if y + height > screen_h:
            y = max(0, self.winfo_rooty() - height - 5)
        popup.geometry(f"{max(self.winfo_width(), 190)}x{height}+{x}+{y}")
        popup.bind("<Escape>", self._close)
        popup.bind("<FocusOut>", self._close)
        popup.focus_set()
        return "break"

    def _choose(self, value):
        self.variable.set(value)
        self._close()
        event = tk.Event()
        event.widget = self
        for callback in self._handlers:
            callback(event)

    def _step(self, direction):
        if self._state == "disabled" or not self.values:
            return "break"
        index = self.current()
        self._choose(self.values[(max(0, index) + direction) % len(self.values)])
        return "break"

    def _close(self, _event=None):
        if self._popup is not None:
            try:
                self._popup.destroy()
            except tk.TclError:
                pass
            self._popup = None
        self.focus_set()
        return "break"

    def configure(self, cnf=None, **kwargs):
        if "values" in kwargs:
            self.values = list(kwargs.pop("values"))
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
            self._paint()
        if "height" in kwargs and hasattr(self, "label"):
            super().configure(height=kwargs.pop("height"))
        if kwargs or cnf:
            return super().configure(cnf, **kwargs)
        return None

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        return super().cget(key)

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<<ComboboxSelected>>" and func is not None:
            self._handlers.append(func)
            return None
        return super().bind(sequence, func, add)

    def current(self, newindex=None):
        if newindex is None:
            try:
                return self.values.index(self.variable.get())
            except ValueError:
                return -1
        if 0 <= newindex < len(self.values):
            self.variable.set(self.values[newindex])

    def get(self):
        return self.variable.get()


class Dropdown(ctk.CTkOptionMenu):
    """Selector CustomTkinter con la misma API que las paginas existentes."""

    def __init__(self, parent, textvariable=None, values=(), width=None, **_options):
        self.variable = textvariable or tk.StringVar()
        self.values = list(values)
        self._selection_handlers = []
        char_width = int(width) * 8 if width else 220
        super().__init__(
            parent,
            variable=self.variable,
            values=self.values,
            width=char_width,
            height=42,
            corner_radius=11,
            fg_color=COLORS["surface_alt"],
            button_color=COLORS["surface_active"],
            button_hover_color=COLORS["surface_hover"],
            dropdown_fg_color=COLORS["surface"],
            dropdown_hover_color=COLORS["surface_hover"],
            dropdown_text_color=COLORS["text"],
            text_color=COLORS["text"],
            text_color_disabled=COLORS["text_disabled"],
            font=(theme.FONT_UI, 10),
            dropdown_font=(theme.FONT_UI, 10),
            anchor="w",
            command=self._selection_changed,
        )

    def _selection_changed(self, _value):
        event = tk.Event()
        event.widget = self
        for callback in tuple(self._selection_handlers):
            callback(event)

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<<ComboboxSelected>>" and func is not None:
            self._selection_handlers.append(func)
            return None
        return super().bind(sequence, func, add)

    def configure(self, cnf=None, **kwargs):
        if "values" in kwargs:
            self.values = list(kwargs["values"])
        try:
            return super().configure(**kwargs)
        except TypeError:
            if cnf is not None:
                return super().configure(cnf, **kwargs)
            raise

    config = configure

    def current(self, newindex=None):
        if newindex is None:
            try:
                return self.values.index(self.get())
            except ValueError:
                return -1
        if 0 <= newindex < len(self.values):
            self.set(self.values[newindex])


# ==========================================================
# Tooltip
# ==========================================================

class Tooltip:
    def __init__(self, widget, text, delay=450):
        self.widget = widget
        self.text = text
        self.delay = delay
        self._after_id = None
        self._window = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def _schedule(self, _event=None):
        self.cancel()
        self._after_id = self.widget.after(self.delay, self.show)

    def cancel(self):
        if self._after_id:
            try:
                self.widget.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def show(self):
        if self._window is not None or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
        except tk.TclError:
            return
        window = tk.Toplevel(self.widget)
        window.wm_overrideredirect(True)
        window.configure(bg=COLORS["border"])
        frame = tk.Frame(window, bg=COLORS["surface"], padx=10, pady=6)
        frame.pack(padx=1, pady=1)
        tk.Label(
            frame,
            text=self.text,
            font=theme.font(9),
            bg=COLORS["surface"],
            fg=COLORS["text"],
            justify="left",
        ).pack()
        window.update_idletasks()
        width = window.winfo_reqwidth()
        try:
            window.geometry(f"+{x - width // 2}+{y}")
            window.attributes("-topmost", True)
        except tk.TclError:
            pass
        self._window = window

    def hide(self, _event=None):
        self.cancel()
        if self._window is not None:
            try:
                self._window.destroy()
            except tk.TclError:
                pass
            self._window = None


# ==========================================================
# Spinner
# ==========================================================

class Spinner(tk.Canvas):
    def __init__(self, parent, size=18, color=None, bg=None, width=2, speed=55):
        self.size = max(12, int(size))
        self.color = color or COLORS["accent"]
        self.bg = bg or parent_bg(parent)
        super().__init__(
            parent,
            width=self.size,
            height=self.size,
            bg=self.bg,
            bd=0,
            highlightthickness=0,
        )
        self._angle = 0
        self._after_id = None
        self._speed = speed
        self._thickness = width
        self._draw()

    def _draw(self):
        self.delete("all")
        pad = self._thickness
        self.create_arc(
            pad,
            pad,
            self.size - pad,
            self.size - pad,
            start=self._angle,
            extent=250,
            style="arc",
            outline=self.color,
            width=self._thickness,
        )
        low = theme.mix(self.color, self.bg, 0.72)
        self.create_arc(
            pad,
            pad,
            self.size - pad,
            self.size - pad,
            start=self._angle + 250,
            extent=90,
            style="arc",
            outline=low,
            width=self._thickness,
        )

    def start(self):
        if self._after_id is None:
            self._tick()

    def _tick(self):
        try:
            self._angle = (self._angle + 30) % 360
            self._draw()
            self._after_id = self.after(self._speed, self._tick)
        except tk.TclError:
            self._after_id = None

    def stop(self):
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def set_color(self, color):
        self.color = color
        self._draw()

    def destroy(self):
        self.stop()
        super().destroy()


# ==========================================================
# Boton redondeado
# ==========================================================

class RoundedButton(tk.Canvas):
    _VARIANTS = ("primary", "secondary", "ghost", "danger", "success", "warning")

    def __init__(
        self,
        parent,
        text="",
        command=None,
        variant="primary",
        icon="",
        width=None,
        height=40,
        radius=10,
        padding=18,
        font_spec=None,
        bg=None,
        tooltip=None,
        enabled=True,
        loading_text=None,
    ):
        self.text = str(text)
        self.command = command
        self.variant = variant if variant in self._VARIANTS else "secondary"
        self.icon = str(icon or "")
        self.radius = radius
        self.padding = padding
        self.font_spec = font_spec or theme.font(10, "bold")
        self.parent_bg = bg or parent_bg(parent)
        self.loading_text = loading_text
        self._normal_text = self.text
        self._enabled = bool(enabled)
        self._loading = False
        self._angle = 0
        self._after_id = None
        self._hover = False
        self._pressed = False
        self._auto_width = width is None
        self._measure_font = tkfont.Font(font=self.font_spec)
        computed = self._compute_width()
        super().__init__(
            parent,
            width=width or computed,
            height=height,
            bg=self.parent_bg,
            bd=0,
            highlightthickness=0,
            takefocus=1,
            cursor="hand2" if enabled else "arrow",
        )
        self._text_width = self._measure_font.measure(self.text)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<FocusIn>", lambda _event: self._draw())
        self.bind("<FocusOut>", lambda _event: self._draw())
        self.bind("<Return>", lambda _event: self.invoke())
        self.bind("<space>", lambda _event: self.invoke())
        if tooltip:
            Tooltip(self, tooltip)
        self._draw()

    # ------------------------------------------------------
    # Paleta y medida
    # ------------------------------------------------------
    def _palette(self):
        variant = self.variant
        if not self._enabled:
            return (
                theme.mix(COLORS["surface_alt"], COLORS["background"], 0.35),
                theme.mix(COLORS["surface_alt"], COLORS["background"], 0.35),
                theme.mix(COLORS["surface_alt"], COLORS["background"], 0.35),
                COLORS["text_disabled"],
                COLORS["border"],
            )
        if variant == "primary":
            fill, hover, pressed = (
                COLORS["accent"],
                COLORS["accent_hover"],
                COLORS["accent_pressed"],
            )
            foreground = COLORS["accent_text"]
            border = ""
        elif variant == "danger":
            fill = COLORS["red"]
            hover = theme.mix(COLORS["red"], "#FFFFFF", 0.18)
            pressed = theme.mix(COLORS["red"], "#000000", 0.16)
            foreground = contrast_text(fill)
            border = ""
        elif variant == "success":
            fill = COLORS["green"]
            hover = theme.mix(COLORS["green"], "#FFFFFF", 0.18)
            pressed = theme.mix(COLORS["green"], "#000000", 0.14)
            foreground = contrast_text(fill)
            border = ""
        elif variant == "warning":
            fill = COLORS["yellow"]
            hover = theme.mix(COLORS["yellow"], "#FFFFFF", 0.2)
            pressed = theme.mix(COLORS["yellow"], "#000000", 0.12)
            foreground = contrast_text(fill)
            border = ""
        elif variant == "ghost":
            fill = self.parent_bg
            hover = COLORS["surface_hover"]
            pressed = COLORS["surface_active"]
            foreground = COLORS["text_secondary"]
            border = ""
        else:  # secondary
            fill = COLORS["surface_alt"]
            hover = COLORS["surface_hover"]
            pressed = COLORS["surface_active"]
            foreground = COLORS["text"]
            border = COLORS["border"]
        if self._hover and self._enabled and not self._loading:
            fill = hover
        if self._pressed and self._enabled and not self._loading:
            fill = pressed
        if self._loading:
            foreground = COLORS["text_disabled"]
        return fill, hover, pressed, foreground, border

    def _compute_width(self):
        current = self.text
        if self._loading and self.loading_text:
            current = self.loading_text
        text_width = self._measure_font.measure(current)
        extra = 0
        if self.icon or self._loading:
            extra = 24
        return max(70, int(text_width + self.padding * 2 + extra))

    def _draw(self):
        try:
            width = int(float(self.cget("width")))
            height = int(float(self.cget("height")))
        except (tk.TclError, ValueError):
            return
        fill, _hover, _pressed, foreground, border = self._palette()
        self.delete("all")
        rounded_rect(
            self,
            1,
            1,
            width - 1,
            height - 1,
            self.radius,
            fill=fill,
            outline=border or fill,
            width=1,
        )
        if self.focus_get() == self and self._enabled:
            rounded_rect(
                self,
                3,
                3,
                width - 3,
                height - 3,
                max(2, self.radius - 2),
                fill="",
                outline=theme.mix(COLORS["border_light"], COLORS["white"], 0.25),
                width=1,
            )

        display_text = self.text
        if self._loading and self.loading_text:
            display_text = self.loading_text
        text_width = self._measure_font.measure(display_text)
        show_indicator = bool(self.icon) or self._loading
        gap = 8 if show_indicator else 0
        indicator_width = 16 if show_indicator else 0
        content_width = text_width + indicator_width + gap
        start_x = (width - content_width) / 2
        center_y = height / 2

        if self._loading:
            pad = 5
            self.create_arc(
                start_x,
                center_y - 7,
                start_x + 14,
                center_y + 7,
                start=self._angle,
                extent=260,
                style="arc",
                outline=foreground,
                width=2,
            )
            self._angle = (self._angle + 30) % 360
            if self._after_id is None:
                self._after_id = self.after(60, self._animate)
        elif self.icon:
            self.create_text(
                start_x,
                center_y,
                text=self.icon,
                anchor="w",
                fill=foreground,
                font=theme.font(11),
            )

        self.create_text(
            start_x + indicator_width + gap,
            center_y,
            text=display_text,
            anchor="w",
            fill=foreground,
            font=self.font_spec,
        )

    def _animate(self):
        self._after_id = None
        if not self._loading:
            return
        try:
            self._draw()
        except tk.TclError:
            self._after_id = None

    # ------------------------------------------------------
    # Interaccion
    # ------------------------------------------------------
    def _inside(self, event):
        return 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()

    def _on_enter(self, _event=None):
        if not self._enabled:
            return
        self._hover = True
        self._draw()

    def _on_leave(self, _event=None):
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, event):
        if not self._enabled or self._loading:
            return
        self.focus_set()
        self._pressed = True
        self._draw()

    def _on_release(self, event):
        if not self._enabled or self._loading:
            return
        was_pressed = self._pressed
        self._pressed = False
        self._draw()
        if was_pressed and self._inside(event):
            self.invoke()

    def invoke(self):
        if self._enabled and not self._loading and self.command is not None:
            self.command()

    # ------------------------------------------------------
    # API publica
    # ------------------------------------------------------
    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        try:
            self.configure(cursor="hand2" if enabled else "arrow")
        except tk.TclError:
            pass
        if not enabled:
            self._hover = self._pressed = False
        self._draw()

    def set_loading(self, loading, text=None):
        loading = bool(loading)
        if loading == self._loading:
            return
        self._loading = loading
        if loading:
            self._normal_text = self.text
            if text and not self.loading_text:
                self.loading_text = text
            self._enabled_before = self._enabled
            self._enabled = False
        else:
            if self.loading_text and self.text == self.loading_text:
                self.text = self._normal_text
            self._enabled = getattr(self, "_enabled_before", True)
            self._after_id = None
        if self._auto_width:
            try:
                self.configure(width=self._compute_width())
            except tk.TclError:
                pass
        self._draw()
        if not loading and self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def set_text(self, text):
        self.text = str(text)
        self._normal_text = self.text
        self._measure_font = tkfont.Font(font=self.font_spec)
        if self._auto_width:
            try:
                self.configure(width=self._compute_width())
            except tk.TclError:
                pass
        self._draw()

    def set_variant(self, variant):
        self.variant = variant if variant in self._VARIANTS else "secondary"
        self._draw()

    def destroy(self):
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        super().destroy()


# ==========================================================
# Badge / pildora de estado
# ==========================================================

class Badge(tk.Canvas):
    _TONES = {
        "accent": ("accent", "accent_soft"),
        "green": ("green", "green_soft"),
        "red": ("red", "red_soft"),
        "yellow": ("yellow", "yellow_soft"),
        "blue": ("blue", "blue_soft"),
        "muted": ("text_secondary", "surface_alt"),
        "white": ("white", "accent"),
    }

    def __init__(self, parent, text="", tone="muted", font_spec=None, bg=None):
        self.text = str(text)
        self.tone = tone if tone in self._TONES else "muted"
        self.font_spec = font_spec or theme.font(9, "bold")
        self.bg = bg or parent_bg(parent)
        self._font = tkfont.Font(font=self.font_spec)
        width = self._font.measure(self.text) + 22
        super().__init__(
            parent,
            width=max(30, width),
            height=24,
            bg=self.bg,
            bd=0,
            highlightthickness=0,
        )
        self._draw()

    def _draw(self):
        try:
            width = int(float(self.cget("width")))
        except (tk.TclError, ValueError):
            return
        self.delete("all")
        color_key, soft_key = self._TONES[self.tone]
        foreground = COLORS[color_key]
        background = COLORS[soft_key]
        rounded_rect(
            self,
            0,
            0,
            width - 1,
            23,
            11,
            fill=background,
            outline=background,
        )
        self.create_text(
            width / 2,
            12,
            text=self.text,
            fill=foreground,
            font=self.font_spec,
        )

    def set(self, text, tone=None):
        self.text = str(text)
        if tone is not None:
            self.tone = tone if tone in self._TONES else "muted"
        self._font = tkfont.Font(font=self.font_spec)
        try:
            self.configure(width=max(30, self._font.measure(self.text) + 22))
        except tk.TclError:
            pass
        self._draw()


# ==========================================================
# Tarjeta
# ==========================================================

class Card(tk.Frame):
    def __init__(
        self,
        parent,
        title=None,
        subtitle=None,
        icon=None,
        accent=None,
        padx=20,
        pady=18,
        **kwargs,
    ):
        self.card_bg = COLORS["surface"]
        self._outside_bg = parent_bg(parent)
        super().__init__(
            parent,
            bg=self._outside_bg,
            bd=0,
            highlightthickness=0,
            **kwargs,
        )
        self._backplate = tk.Canvas(self, bg=self._outside_bg, bd=0, highlightthickness=0)
        self._backplate.place(x=0, y=0, relwidth=1, relheight=1)
        self._backplate.tk.call("lower", self._backplate._w)
        self.bind("<Configure>", self._draw_backplate, add="+")
        self._padx = padx
        self._pady = pady
        self.accent = accent or COLORS["accent"]
        self.header = None
        self.header_actions = None

        if title:
            self.header = tk.Frame(self, bg=self.card_bg)
            self.header.pack(fill="x", padx=padx, pady=(pady, 0))
            self.header_actions = tk.Frame(self.header, bg=self.card_bg)
            self.header_actions.pack(side="right", anchor="n")

            left = tk.Frame(self.header, bg=self.card_bg)
            left.pack(side="left", fill="x", expand=True)

            if icon:
                IconBadge(left, icon, color=accent or COLORS["accent"]).pack(
                    side="left", padx=(0, 12), anchor="n"
                )

            title_column = tk.Frame(left, bg=self.card_bg)
            title_column.pack(side="left", fill="x", expand=True)

            tk.Label(
                title_column,
                text=title,
                font=theme.font(12, "bold"),
                fg=COLORS["text"],
                bg=self.card_bg,
                anchor="w",
                justify="left",
            ).pack(fill="x")

            if subtitle:
                tk.Label(
                    title_column,
                    text=subtitle,
                    font=theme.font(9),
                    fg=COLORS["text_secondary"],
                    bg=self.card_bg,
                    anchor="w",
                    justify="left",
                    wraplength=720,
                ).pack(fill="x", pady=(3, 0))

            self.body = tk.Frame(self, bg=self.card_bg)
            self.body.pack(
                fill="both",
                expand=True,
                padx=padx,
                pady=(14, pady),
            )
        else:
            self.body = tk.Frame(self, bg=self.card_bg)
            self.body.pack(fill="both", expand=True, padx=padx, pady=pady)

    def set_border(self, color):
        try:
            self._outline = color
            self._draw_backplate()
        except tk.TclError:
            pass

    def _draw_backplate(self, _event=None):
        try:
            width, height = self.winfo_width(), self.winfo_height()
            self._backplate.delete("all")
            if width > 2 and height > 2:
                rounded_rect(
                    self._backplate, 1, 1, width - 1, height - 1, 13,
                    fill=self.card_bg,
                    outline=getattr(self, "_outline", COLORS["border"]),
                    width=1,
                )
        except tk.TclError:
            pass


class IconBadge(tk.Canvas):
    def __init__(self, parent, glyph, color=None, size=34, bg=None):
        self.size = size
        self.color = color or COLORS["accent"]
        self.bg = bg or parent_bg(parent)
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=self.bg,
            bd=0,
            highlightthickness=0,
        )
        rounded_rect(
            self,
            0,
            0,
            size - 1,
            size - 1,
            max(8, size // 3),
            fill=theme.mix(self.color, self.bg, 0.82),
            outline=theme.mix(self.color, self.bg, 0.82),
        )
        self.create_text(
            size / 2,
            size / 2,
            text=glyph,
            fill=self.color,
            font=theme.font(max(11, int(size * 0.42)), "bold"),
        )


# ==========================================================
# Barra de progreso
# ==========================================================

class ProgressBar(tk.Canvas):
    def __init__(self, parent, height=8, bg=None, color=None, track=None):
        self.bg = bg or parent_bg(parent)
        self.color = color or COLORS["accent"]
        self.track = track or COLORS["surface_alt"]
        super().__init__(
            parent,
            height=height,
            bg=self.bg,
            bd=0,
            highlightthickness=0,
        )
        self._value = 0.0
        self.bind("<Configure>", lambda _event: self._draw())

    def set(self, value):
        self._value = max(0.0, min(1.0, float(value)))
        self._draw()

    def get(self):
        return self._value

    def _draw(self):
        try:
            width = self.winfo_width()
            height = self.winfo_height()
        except tk.TclError:
            return
        if width <= 1:
            return
        self.delete("all")
        rounded_rect(
            self,
            0,
            1,
            width - 1,
            height - 1,
            height / 2,
            fill=self.track,
            outline=self.track,
        )
        fill_width = int((width - 2) * self._value)
        if fill_width > 1:
            rounded_rect(
                self,
                1,
                1,
                1 + fill_width,
                height - 1,
                max(1, (height - 2) / 2),
                fill=self.color,
                outline=self.color,
            )


# ==========================================================
# Interruptor
# ==========================================================

class Switch(tk.Canvas):
    def __init__(self, parent, value=False, command=None, bg=None, width=48, height=26):
        self.bg = bg or parent_bg(parent)
        self._value = bool(value)
        self.command = command
        self._enabled = True
        self._width = width
        self._height = height
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=self.bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=1,
        )
        self.bind("<Button-1>", self._toggle)
        self.bind("<Return>", self._toggle)
        self.bind("<space>", self._toggle)
        self._draw()

    def _draw(self):
        self.delete("all")
        track = COLORS["accent"] if self._value else COLORS["border_light"]
        if not self._enabled:
            track = COLORS["surface_alt"]
        rounded_rect(
            self,
            1,
            2,
            self._width - 1,
            self._height - 2,
            (self._height - 4) / 2,
            fill=track,
            outline=track,
        )
        radius = (self._height - 8) / 2
        if self._value:
            center_x = self._width - radius - 3
        else:
            center_x = radius + 3
        center_y = self._height / 2
        self.create_oval(
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius,
            fill=COLORS["white"],
            outline=COLORS["white"],
        )

    def _toggle(self, _event=None):
        if not self._enabled:
            return
        self._value = not self._value
        self._draw()
        if self.command:
            self.command(self._value)

    def get(self):
        return self._value

    def set(self, value, notify=False):
        value = bool(value)
        if value == self._value:
            return
        self._value = value
        self._draw()
        if notify and self.command:
            self.command(self._value)

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        try:
            self.configure(cursor="hand2" if enabled else "arrow")
        except tk.TclError:
            pass
        self._draw()


# ==========================================================
# Estado vacio
# ==========================================================

class EmptyState(tk.Frame):
    def __init__(
        self,
        parent,
        title,
        subtitle="",
        icon="◌",
        action_text=None,
        action_command=None,
        bg=None,
        compact=False,
    ):
        background = bg or parent_bg(parent)
        super().__init__(parent, bg=background)
        self._background = background
        tk.Label(
            self,
            text=icon,
            font=theme.font(26 if not compact else 20),
            fg=COLORS["text_disabled"],
            bg=background,
        ).pack(pady=(10 if not compact else 4, 4))
        tk.Label(
            self,
            text=title,
            font=theme.font(11 if not compact else 10, "bold"),
            fg=COLORS["text"],
            bg=background,
        ).pack()
        if subtitle:
            tk.Label(
                self,
                text=subtitle,
                font=theme.font(9),
                fg=COLORS["text_secondary"],
                bg=background,
                wraplength=380,
                justify="center",
            ).pack(pady=(4, 6))
        if action_text and action_command:
            RoundedButton(
                self,
                text=action_text,
                command=action_command,
                variant="secondary",
                height=34,
                radius=9,
                bg=background,
            ).pack(pady=(6, 8))


# ==========================================================
# Campo de formulario
# ==========================================================

class LabeledField(tk.Frame):
    def __init__(
        self,
        parent,
        label,
        variable,
        hint=None,
        show=None,
        width=None,
        bg=None,
    ):
        background = bg or parent_bg(parent)
        super().__init__(parent, bg=background)
        self._background = background
        self.variable = variable
        self.label_widget = tk.Label(
            self,
            text=label,
            font=theme.font(9, "bold"),
            fg=COLORS["text_secondary"],
            bg=background,
            anchor="w",
        )
        self.label_widget.pack(fill="x", pady=(0, 6))
        self.entry = ttk.Entry(
            self,
            textvariable=variable,
            show=show,
            width=width,
            style="TEntry",
            font=theme.font(10),
        )
        self.entry.pack(fill="x")
        self.hint_widget = None
        if hint:
            self.hint_widget = tk.Label(
                self,
                text=hint,
                font=theme.font(8),
                fg=COLORS["text_disabled"],
                bg=background,
                anchor="w",
                justify="left",
                wraplength=420,
            )
            self.hint_widget.pack(fill="x", pady=(5, 0))

    def focus(self):
        self.entry.focus_set()

    def set_enabled(self, enabled):
        try:
            self.entry.configure(state="normal" if enabled else "disabled")
        except tk.TclError:
            pass


# ==========================================================
# Toasts
# ==========================================================

class ToastManager:
    _TONE_COLORS = {
        "info": "accent",
        "success": "green",
        "warning": "yellow",
        "error": "red",
    }

    def __init__(self, root):
        self.root = root
        self.toasts = []

    def show(self, message, tone="info", duration=3800, title=None):
        tone = tone if tone in self._TONE_COLORS else "info"
        color = COLORS[self._TONE_COLORS[tone]]
        try:
            toast = tk.Frame(
                self.root,
                bg=COLORS["surface"],
                highlightbackground=COLORS["border_light"],
                highlightthickness=1,
                bd=0,
            )
            accent = tk.Frame(toast, bg=color, width=4)
            accent.pack(side="left", fill="y")
            content = tk.Frame(toast, bg=COLORS["surface"])
            content.pack(side="left", fill="both", expand=True, padx=(12, 10), pady=10)
            if title:
                tk.Label(
                    content,
                    text=title,
                    font=theme.font(10, "bold"),
                    fg=COLORS["text"],
                    bg=COLORS["surface"],
                    anchor="w",
                ).pack(fill="x")
            tk.Label(
                content,
                text=message,
                font=theme.font(9),
                fg=COLORS["text_secondary"] if title else COLORS["text"],
                bg=COLORS["surface"],
                anchor="w",
                justify="left",
                wraplength=320,
            ).pack(fill="x", pady=(2 if title else 0, 0))
            close = tk.Label(
                toast,
                text="✕",
                font=theme.font(10, "bold"),
                fg=COLORS["text_disabled"],
                bg=COLORS["surface"],
                cursor="hand2",
                padx=10,
            )
            close.pack(side="right", fill="y")
            close.bind("<Button-1>", lambda _event, item=toast: self._dismiss(item))
            toast.bind("<Button-1>", lambda _event, item=toast: self._dismiss(item))
            self.toasts.append(toast)
            self._reposition()
            toast.lift()
            self.root.after(duration, lambda item=toast: self._dismiss(item))
        except tk.TclError:
            return None
        return toast

    def _dismiss(self, toast):
        if toast not in self.toasts:
            return
        try:
            self.toasts.remove(toast)
        except ValueError:
            return
        try:
            toast.destroy()
        except tk.TclError:
            pass
        self._reposition()

    def clear(self):
        for toast in list(self.toasts):
            try:
                toast.destroy()
            except tk.TclError:
                pass
        self.toasts.clear()

    def _reposition(self):
        y = -58
        for toast in reversed(self.toasts):
            try:
                toast.update_idletasks()
                height = toast.winfo_reqheight()
                toast.place(relx=1.0, rely=1.0, x=-24, y=y, anchor="se")
                y -= height + 10
                toast.lift()
            except tk.TclError:
                continue


# ==========================================================
# Arbol con filas alternas
# ==========================================================

def configure_tree_tags(tree):
    try:
        tree.tag_configure("odd", background=COLORS["surface"])
        tree.tag_configure("even", background=theme.mix(COLORS["surface"], COLORS["surface_alt"], 0.45))
        tree.tag_configure("muted", foreground=COLORS["text_secondary"])
    except tk.TclError:
        pass


def tree_row_tag(index):
    return "even" if index % 2 else "odd"


# ==========================================================
# Dialogo modal
# ==========================================================

class _LegacyModalDialog(tk.Toplevel):
    def __init__(self, parent, title, message="", width=460):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.configure(bg=COLORS["background"])
        self.resizable(False, False)
        self._result = None
        self._parent = parent.winfo_toplevel()
        try:
            self.transient(self._parent)
        except tk.TclError:
            pass

        outer = tk.Frame(self, bg=COLORS["background"], padx=1, pady=1)
        outer.pack(fill="both", expand=True)
        card = tk.Frame(
            outer,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        card.pack(fill="both", expand=True)
        card.configure(width=width)
        card.pack_propagate(True)

        header = tk.Frame(card, bg=COLORS["surface"])
        header.pack(fill="x", padx=22, pady=(20, 0))
        tk.Label(
            header,
            text=title,
            font=theme.font(13, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
            justify="left",
        ).pack(side="left", fill="x", expand=True)

        if message:
            tk.Label(
                card,
                text=message,
                font=theme.font(9),
                fg=COLORS["text_secondary"],
                bg=COLORS["surface"],
                anchor="w",
                justify="left",
                wraplength=width - 44,
            ).pack(fill="x", padx=22, pady=(7, 0))

        self.body = tk.Frame(card, bg=COLORS["surface"])
        self.body.pack(fill="both", expand=True, padx=22, pady=(16, 0))

        self.footer = tk.Frame(card, bg=COLORS["surface"])
        self.footer.pack(fill="x", padx=22, pady=(20, 20))

        self.close_button = RoundedButton(
            self.footer,
            text=t("Cancelar"),
            command=self.cancel,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.close_button.pack(side="right")

        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _event: self.cancel())
        self.update_idletasks()
        self._center()

    def _center(self):
        try:
            width = max(320, self.winfo_reqwidth())
            height = max(140, self.winfo_reqheight())
            parent = self._parent
            x = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
            y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
            self.geometry(f"{width}x{height}+{x}+{y}")
        except tk.TclError:
            pass

    def add_button(self, text, command, variant="primary", side="right", padx=(8, 0)):
        button = RoundedButton(
            self.footer,
            text=text,
            command=command,
            variant=variant,
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        button.pack(side=side, padx=padx)
        self.update_idletasks()
        self._center()
        return button

    def show(self):
        self.deiconify()
        try:
            self.update_idletasks()
            self._center()
            self.grab_set()
            self.focus_set()
            self.lift()
        except tk.TclError:
            pass

    def close(self, result=None):
        self._result = result
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass

    def cancel(self):
        self.close(None)

    def wait(self):
        self.show()
        try:
            self.wait_window()
        except tk.TclError:
            pass
        return self._result


class ModalDialog(ctk.CTkToplevel):
    """Ventana modal con superficie y esquinas dibujadas por CustomTkinter."""

    def __init__(self, parent, title, message="", width=460):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.configure(fg_color=COLORS["background"])
        self.resizable(False, False)
        self._result = None
        self._parent = parent.winfo_toplevel()
        try:
            self.transient(self._parent)
        except tk.TclError:
            pass

        card = ctk.CTkFrame(
            self,
            width=width,
            fg_color=COLORS["surface"],
            border_color=COLORS["border"],
            border_width=1,
            corner_radius=18,
        )
        card.pack(fill="both", expand=True, padx=1, pady=1)
        card.pack_propagate(True)

        header = ctk.CTkFrame(card, fg_color="transparent", corner_radius=0)
        header.pack(fill="x", padx=22, pady=(20, 0))
        ctk.CTkLabel(
            header,
            text=title,
            font=ctk.CTkFont(family=theme.FONT_UI, size=13, weight="bold"),
            text_color=COLORS["text"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        if message:
            ctk.CTkLabel(
                card,
                text=message,
                font=ctk.CTkFont(family=theme.FONT_UI, size=9),
                text_color=COLORS["text_secondary"],
                anchor="w",
                justify="left",
                wraplength=width - 44,
            ).pack(fill="x", padx=22, pady=(7, 0))

        self.body = tk.Frame(card, bg=COLORS["surface"])
        self.body.pack(fill="both", expand=True, padx=22, pady=(16, 0))

        self.footer = ctk.CTkFrame(card, fg_color="transparent", corner_radius=0)
        self.footer.pack(fill="x", padx=22, pady=(20, 20))

        self.close_button = RoundedButton(
            self.footer,
            text=t("Cancelar"),
            command=self.cancel,
            variant="secondary",
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        self.close_button.pack(side="right")

        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _event: self.cancel())
        self.update_idletasks()
        self._center()

    def _center(self):
        try:
            width = max(320, self.winfo_reqwidth())
            height = max(140, self.winfo_reqheight())
            parent = self._parent
            x = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
            y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
            self.geometry(f"{width}x{height}+{x}+{y}")
        except tk.TclError:
            pass

    def add_button(self, text, command, variant="primary", side="right", padx=(8, 0)):
        button = RoundedButton(
            self.footer,
            text=text,
            command=command,
            variant=variant,
            height=36,
            radius=9,
            bg=COLORS["surface"],
        )
        button.pack(side=side, padx=padx)
        self.update_idletasks()
        self._center()
        return button

    def show(self):
        self.deiconify()
        try:
            self.update_idletasks()
            self._center()
            self.grab_set()
            self.focus_set()
            self.lift()
        except tk.TclError:
            pass

    def close(self, result=None):
        self._result = result
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass

    def cancel(self):
        self.close(None)

    def wait(self):
        self.show()
        try:
            self.wait_window()
        except tk.TclError:
            pass
        return self._result

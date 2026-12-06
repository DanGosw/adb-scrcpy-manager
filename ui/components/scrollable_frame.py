#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Contenedor desplazable con rueda multiplataforma y scrollbar automatica."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ui.theme import COLORS


class ScrollableFrame(tk.Frame):
    _active_canvas = None
    _mousewheel_installed = False
    _PASSTHROUGH = {"Treeview", "Text", "Listbox", "TCombobox", "TSpinbox"}

    def __init__(self, parent, root=None, bg=None):
        self.bg = bg or COLORS["background"]
        super().__init__(
            parent,
            bg=self.bg,
            bd=0,
            relief="flat",
            highlightthickness=0,
        )

        self.root = root or self.winfo_toplevel()

        self.canvas = tk.Canvas(
            self,
            bg=self.bg,
            bd=0,
            relief="flat",
            highlightthickness=0,
            takefocus=0,
        )

        self.scrollbar = ttk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            style="App.Vertical.TScrollbar",
        )

        self.content = tk.Frame(
            self.canvas,
            bg=self.bg,
            bd=0,
            highlightthickness=0,
        )

        self.window_id = self.canvas.create_window(
            (0, 0),
            window=self.content,
            anchor="nw",
        )

        self.canvas.configure(yscrollcommand=self._on_scrollbar)

        self.content.bind("<Configure>", self._update_scrollregion)
        self.canvas.bind("<Configure>", self._resize_content)

        self.canvas.bind("<Enter>", self._activate)
        self.canvas.bind("<Leave>", self._deactivate)
        self.content.bind("<Enter>", self._activate)
        self.content.bind("<Leave>", self._deactivate)

        self.canvas.pack(side="left", fill="both", expand=True)

        self.install_mousewheel_support(self.root)

    # ------------------------------------------------------
    # Rueda y visibilidad
    # ------------------------------------------------------
    @classmethod
    def install_mousewheel_support(cls, root):
        if cls._mousewheel_installed:
            return
        root.bind_all("<MouseWheel>", cls._on_mousewheel, add="+")
        root.bind_all("<Button-4>", cls._on_mousewheel, add="+")
        root.bind_all("<Button-5>", cls._on_mousewheel, add="+")
        cls._mousewheel_installed = True

    def _activate(self, _event=None):
        ScrollableFrame._active_canvas = self.canvas

    def _deactivate(self, event=None):
        if event is None:
            return
        widget = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            if widget == self:
                return
            widget = getattr(widget, "master", None)
        if ScrollableFrame._active_canvas == self.canvas:
            ScrollableFrame._active_canvas = None

    @classmethod
    def _on_mousewheel(cls, event):
        canvas = cls._active_canvas
        if canvas is None:
            return
        try:
            widget_class = event.widget.winfo_class()
            if widget_class in cls._PASSTHROUGH:
                return
        except (tk.TclError, AttributeError):
            pass

        try:
            if getattr(event, "num", None) == 4:
                delta = -3
            elif getattr(event, "num", None) == 5:
                delta = 3
            else:
                raw = getattr(event, "delta", 0)
                if not raw:
                    return
                steps = max(1, abs(int(raw)) // 120)
                delta = -3 * steps if raw > 0 else 3 * steps
            first, last = canvas.yview()
            if first <= 0.0 and last >= 1.0:
                return
            canvas.yview_scroll(delta, "units")
            return "break"
        except tk.TclError:
            cls._active_canvas = None

    def _on_scrollbar(self, first, last):
        try:
            first = float(first)
            last = float(last)
        except (TypeError, ValueError):
            return
        self.scrollbar.set(first, last)
        self._update_scrollbar_visibility(first, last)

    def _update_scrollregion(self, _event=None):
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.after_idle(self._update_scrollbar_visibility)
        except tk.TclError:
            pass

    def _resize_content(self, event):
        try:
            self.canvas.itemconfigure(self.window_id, width=event.width)
            self.after_idle(self._update_scrollbar_visibility)
        except tk.TclError:
            pass

    def _update_scrollbar_visibility(self, first=None, last=None):
        try:
            if first is None or last is None:
                first, last = self.canvas.yview()
            first = float(first)
            last = float(last)
            needs_scroll = not (first <= 0.0 and last >= 1.0)
            if needs_scroll:
                if not self.scrollbar.winfo_manager():
                    self.scrollbar.pack(side="right", fill="y")
            else:
                if self.scrollbar.winfo_manager():
                    self.scrollbar.pack_forget()
                self.canvas.yview_moveto(0)
        except tk.TclError:
            pass

    def scroll_to_top(self):
        try:
            self.canvas.yview_moveto(0)
        except tk.TclError:
            pass

    def set_bg(self, color):
        self.bg = color
        try:
            self.configure(bg=color)
            self.canvas.configure(bg=color)
            self.content.configure(bg=color)
        except tk.TclError:
            pass

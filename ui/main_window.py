#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Ventana principal de ADB Wireless Manager.

Coordina tareas en segundo plano, navegacion, preferencias y las acciones ADB
compartidas por todas las paginas.
"""

from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from config.settings import (
    APP_NAME,
    APP_VERSION,
    CONFIG_DIR,
    DEVICES_FILE,
    PREFERENCES_FILE,
    SCRCPY_LOG,
    get_adb_path,
    get_scrcpy_path,
    open_in_file_manager,
)
from core.adb_manager import ADBError, ADBManager
from core.device_store import DeviceStore
from core.i18n import get_language, set_language, t
from core.log_manager import LogManager
from core.network import get_default_interface, get_interfaces, port_open
from core.preferences import Preferences
from core.scanner import discover
from core.scrcpy_manager import ScrcpyError, ScrcpyManager
from core.task_manager import TaskManager
from core.validators import normalize_endpoint, split_endpoint, valid_host, valid_port
from ui import theme
from ui.components.scrollable_frame import ScrollableFrame
from ui.pages.dashboard import DashboardPage
from ui.pages.devices import DevicesPage
from ui.pages.logs import LogsPage
from ui.pages.scan import ScanPage
from ui.pages.settings import SettingsPage
from ui.sidebar import Sidebar
from ui.theme import COLORS
from ui.widgets import Badge, ModalDialog, RoundedButton, Spinner, ToastManager

PAGE_TITLES = {
    "dashboard": ("Resumen", "Estado general del sistema"),
    "scan": (
        "Escanear red",
        "Descubre dispositivos Android en tu red local y conectalos en segundos.",
    ),
    "devices": (
        "Dispositivos",
        "Administra tus dispositivos guardados y las conexiones ADB activas.",
    ),
    "logs": ("Registro", "Historial de operaciones y diagnostico."),
    "settings": ("Ajustes", "Configuracion y herramientas del sistema."),
}


class ADBWirelessManager:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.preferences = Preferences()
        set_language(self.preferences.get("language"))
        theme.set_theme(self.preferences.get("theme"))

        self._closing = False
        self._built_once = False
        self._active = {}
        self._current_page = "dashboard"
        self._resize_after = None
        self._geometry_after = None
        self._compact_sidebar = False
        self.status_text = t("Preparado")
        self.status_tone = "green"

        self.interfaces = []
        self.adb_devices = []

        self.interface_var = tk.StringVar()
        self.ip_var = tk.StringVar()
        self.pair_port_var = tk.StringVar()
        self.pair_code_var = tk.StringVar()
        self.connect_port_var = tk.StringVar()
        self.device_name_var = tk.StringVar()
        self.search_var = tk.StringVar()

        self.store = DeviceStore()
        self.task_manager = TaskManager()
        self.log_manager = LogManager(self.task_manager)

        self.adb_path = get_adb_path(self.preferences.get("adb_path"))
        self.scrcpy_path = get_scrcpy_path(self.preferences.get("scrcpy_path"))
        self.adb = ADBManager(self.adb_path)
        self.scrcpy = ScrcpyManager(self.scrcpy_path, SCRCPY_LOG, self.adb_path)

        self.toasts = None
        self.shell = None
        self.sidebar = None
        self.pages = {}
        self.page_widgets = {}

        self.root.title(APP_NAME)
        self.root.minsize(980, 660)
        self.root.configure(bg=COLORS["background"])

        self.build_ui()
        self.adb.set_logger(lambda message: self.log(message, "debug"))

        self._restore_geometry()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Configure>", self._on_root_configure, add="+")

        self.log_manager.log(
            f"{APP_NAME} {APP_VERSION} - {t('Preparado')}",
            "info",
        )
        self.set_status(self.status_text, self.status_tone)

        self.root.after(100, self.poll_events)
        self.root.after(250, self._startup)
        self.root.after(9000, self._auto_refresh)

    # ======================================================
    # Construccion de la interfaz
    # ======================================================

    def build_ui(self):
        if self.shell is not None:
            try:
                self.shell.destroy()
            except tk.TclError:
                pass

        theme.apply_theme(self.root)
        self.root.configure(bg=COLORS["background"])

        self.shell = tk.Frame(self.root, bg=COLORS["background"])
        self.shell.pack(fill="both", expand=True)

        self.sidebar = Sidebar(self.shell, self.show_page, compact=self._compact_sidebar)
        self.sidebar.pack(side="left", fill="y")

        workspace = tk.Frame(self.shell, bg=COLORS["background"])
        workspace.pack(side="left", fill="both", expand=True)

        # ----------------------------------------------
        # Encabezado
        # ----------------------------------------------
        header = tk.Frame(workspace, bg=COLORS["background"])
        header.pack(side="top", fill="x")

        header_inner = tk.Frame(header, bg=COLORS["background"])
        header_inner.pack(fill="x", padx=26, pady=(20, 16))

        title_column = tk.Frame(header_inner, bg=COLORS["background"])
        title_column.pack(side="left", fill="x", expand=True)

        self.page_title = tk.Label(
            title_column,
            text=t("Resumen"),
            font=theme.font(21, "bold"),
            fg=COLORS["text"],
            bg=COLORS["background"],
            anchor="w",
        )
        self.page_title.pack(fill="x")

        self.page_subtitle = tk.Label(
            title_column,
            text=t("Estado general del sistema"),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["background"],
            anchor="w",
        )
        self.page_subtitle.pack(fill="x", pady=(3, 0))

        header_right = tk.Frame(header_inner, bg=COLORS["background"])
        header_right.pack(side="right")

        self.activity_frame = tk.Frame(header_right, bg=COLORS["background"])
        self.activity_spinner = Spinner(
            self.activity_frame, size=16, bg=COLORS["background"]
        )
        self.activity_spinner.pack(side="left", padx=(0, 7))
        self.activity_label = tk.Label(
            self.activity_frame,
            text=t("Procesando..."),
            font=theme.font(9),
            fg=COLORS["text_secondary"],
            bg=COLORS["background"],
        )
        self.activity_label.pack(side="left")

        self.header_badge = Badge(
            header_right,
            text=t("Preparado"),
            tone="green",
            bg=COLORS["background"],
        )
        self.header_badge.pack(side="right", padx=(12, 0))

        self.refresh_button = RoundedButton(
            header_right,
            text="",
            icon="⟳",
            command=lambda: self.refresh_devices(),
            variant="ghost",
            width=38,
            height=34,
            radius=9,
            padding=8,
            bg=COLORS["background"],
            tooltip=t("Actualizar dispositivos"),
        )
        self.refresh_button.pack(side="right", padx=(10, 4))

        tk.Frame(header, bg=COLORS["border"], height=1).pack(fill="x")

        # ----------------------------------------------
        # Barra de estado inferior
        # ----------------------------------------------
        statusbar = tk.Frame(workspace, bg=COLORS["background_alt"])
        statusbar.pack(side="bottom", fill="x")
        tk.Frame(statusbar, bg=COLORS["border"], height=1).pack(side="top", fill="x")

        status_inner = tk.Frame(statusbar, bg=COLORS["background_alt"])
        status_inner.pack(fill="x", padx=24, pady=7)

        self.footer_dot = tk.Canvas(
            status_inner,
            width=10,
            height=10,
            bg=COLORS["background_alt"],
            bd=0,
            highlightthickness=0,
        )
        self.footer_dot.pack(side="left", padx=(0, 7))
        self.footer_dot.create_oval(
            1, 1, 9, 9, fill=COLORS["green"], outline=COLORS["green"]
        )

        self.footer_status = tk.Label(
            status_inner,
            text=self.status_text,
            font=theme.font(8),
            fg=COLORS["text_secondary"],
            bg=COLORS["background_alt"],
            anchor="w",
        )
        self.footer_status.pack(side="left")

        self.footer_tools = tk.Label(
            status_inner,
            text="",
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["background_alt"],
            anchor="e",
        )
        self.footer_tools.pack(side="right")
        self._update_footer_tools()

        version_label = tk.Label(
            status_inner,
            text=f"v{APP_VERSION}",
            font=theme.font(8),
            fg=COLORS["text_disabled"],
            bg=COLORS["background_alt"],
        )
        version_label.pack(side="right", padx=(0, 16))

        # ----------------------------------------------
        # Paginas
        # ----------------------------------------------
        self.page_host = tk.Frame(workspace, bg=COLORS["background"])
        self.page_host.pack(fill="both", expand=True, padx=22, pady=(16, 10))

        self.pages = {}
        self.page_widgets = {}

        self.dashboard_page = DashboardPage(
            self.create_scrollable_page("dashboard"), self
        )
        self.scan_page = ScanPage(self.create_scrollable_page("scan"), self)
        self.devices_page = DevicesPage(self.create_scrollable_page("devices"), self)
        self.logs_page = LogsPage(self.create_scrollable_page("logs"), self)
        self.settings_page = SettingsPage(
            self.create_scrollable_page("settings"), self
        )

        self.page_widgets = {
            "dashboard": self.dashboard_page,
            "scan": self.scan_page,
            "devices": self.devices_page,
            "logs": self.logs_page,
            "settings": self.settings_page,
        }

        if self.toasts is not None:
            self.toasts.clear()
        self.toasts = ToastManager(self.root)

        self.show_page(self._current_page)

        # Datos ya cargados
        self.dashboard_page.refresh_devices(self.adb_devices)
        self.dashboard_page.refresh_stats()
        self.devices_page.refresh_saved()
        self.devices_page.refresh_live(self.adb_devices)
        if self.interfaces:
            self.scan_page.set_interfaces(self.interfaces, self.interface_var.get())

        self._update_activity()
        self._built_once = True

    def create_scrollable_page(self, page_id):
        container = ScrollableFrame(self.page_host, root=self.root)
        self.pages[page_id] = container
        return container.content

    def show_page(self, page_id):
        if page_id not in self.pages:
            return
        self._current_page = page_id
        for page in self.pages.values():
            page.pack_forget()
        self.pages[page_id].pack(fill="both", expand=True)
        self.pages[page_id].scroll_to_top()

        title_key, subtitle_key = PAGE_TITLES[page_id]
        self.page_title.configure(text=t(title_key))
        self.page_subtitle.configure(text=t(subtitle_key))
        self.sidebar.set_active(page_id)

        widget = self.page_widgets.get(page_id)
        if widget is not None and hasattr(widget, "on_show"):
            try:
                widget.on_show()
            except Exception as error:
                self.log(f"Error al mostrar {page_id}: {error}", "error")

    def rebuild_ui(self):
        if self.task_manager.busy_count:
            self.toast(t("Espera a que termine la operacion actual."), "warning")
            return False
        self.log_manager.detach()
        self.pages = {}
        self.page_widgets = {}
        self._active.clear()
        self.build_ui()
        self.set_status(self.status_text, self.status_tone)
        return True

    # ======================================================
    # Estado visual
    # ======================================================

    TONE_COLORS = {
        "green": "green",
        "red": "red",
        "yellow": "yellow",
        "blue": "blue",
        "accent": "accent",
        "muted": "muted",
    }

    def set_status(self, text, tone="green"):
        self.status_text = str(text)
        self.status_tone = tone if tone in self.TONE_COLORS else "green"
        color = COLORS[self.TONE_COLORS[self.status_tone]]
        try:
            self.header_badge.set(self.status_text, self.status_tone)
        except (tk.TclError, AttributeError):
            pass
        try:
            self.footer_status.configure(text=self.status_text)
            self.footer_dot.delete("all")
            self.footer_dot.create_oval(1, 1, 9, 9, fill=color, outline=color)
        except (tk.TclError, AttributeError):
            pass
        try:
            self.sidebar.set_status(self.status_text, self.status_tone)
        except (tk.TclError, AttributeError):
            pass
        if hasattr(self, "dashboard_page"):
            try:
                self.dashboard_page.set_status(self.status_text, self.status_tone)
            except Exception:
                pass

    def toast(self, message, tone="info", title=None, duration=4000):
        if self.toasts is None:
            return
        try:
            self.toasts.show(str(message), tone=tone, title=title, duration=duration)
        except Exception:
            pass

    def log(self, message, level="info"):
        """Registra un mensaje desde cualquier parte de la interfaz."""
        try:
            self.log_manager.log(str(message), level)
        except Exception:
            pass
        if self._current_page == "logs" and hasattr(self, "logs_page"):
            try:
                self.logs_page.refresh_stats()
            except Exception:
                pass

    def _update_activity(self):
        if not hasattr(self, "activity_frame"):
            return
        busy = self.task_manager.busy_count
        try:
            if busy:
                if not self.activity_frame.winfo_manager():
                    self.activity_frame.pack(side="right", padx=(0, 4))
                self.activity_spinner.start()
                self.activity_label.configure(
                    text=t("Procesando...")
                    if busy == 1
                    else t("Tareas en curso: {count}", count=busy)
                )
            else:
                self.activity_spinner.stop()
                self.activity_frame.pack_forget()
        except tk.TclError:
            pass

    def _update_footer_tools(self):
        if not hasattr(self, "footer_tools"):
            return
        parts = []
        parts.append(("ADB", bool(self.adb_path)))
        parts.append(("scrcpy", bool(self.scrcpy_path)))
        try:
            self.footer_tools.configure(
                text="   ".join(
                    f"{'●' if ok else '○'} {name}" for name, ok in parts
                )
            )
        except tk.TclError:
            pass

    # ======================================================
    # Tareas
    # ======================================================

    def run_task(
        self,
        key,
        function,
        buttons=(),
        controls=(),
        loading_text=None,
        status=None,
        tone="accent",
        on_success=None,
        on_error=None,
        on_progress=None,
        on_cancel=None,
        done_status=None,
        toast_error=True,
        error_status=True,
    ):
        key = str(key)
        if key in self._active or self.task_manager.is_busy(key):
            self.toast(t("Espera a que termine la operacion actual."), "warning")
            return False

        buttons = [button for button in buttons if button is not None]
        controls = [control for control in controls if control is not None]

        for button in buttons:
            try:
                button.set_loading(True, loading_text)
            except Exception:
                pass

        saved_controls = []
        for control in controls:
            try:
                previous = control.cget("state")
                saved_controls.append((control, previous))
                control.configure(state="disabled")
            except Exception:
                continue

        self._active[key] = {
            "buttons": buttons,
            "controls": saved_controls,
            "on_cancel": on_cancel,
            "toast_error": toast_error,
            "error_status": error_status,
            "done_status": done_status,
        }
        if status:
            self.set_status(status, tone)
        self._update_activity()

        try:
            self.task_manager.submit(
                function,
                key,
                on_success=on_success,
                on_error=on_error,
                on_progress=on_progress,
            )
        except RuntimeError as error:
            self._restore_task(key)
            self.toast(str(error), "warning")
            return False
        return True

    def _restore_task(self, key):
        record = self._active.pop(key, None)
        if not record:
            return
        for button in record.get("buttons", []):
            try:
                button.set_loading(False)
            except Exception:
                pass
        for control, previous in record.get("controls", []):
            try:
                control.configure(state=previous)
            except Exception:
                pass
        self._update_activity()

    def cancel_task(self, key):
        return self.task_manager.cancel(key)

    def poll_events(self):
        if self._closing:
            return
        try:
            for kind, key, payload, callback in self.task_manager.get_events():
                if kind == "log":
                    if isinstance(payload, tuple):
                        self.log_manager.append(*payload)
                    else:
                        self.log_manager.append(str(payload))
                    if self._current_page == "logs" and hasattr(self, "logs_page"):
                        try:
                            self.logs_page.refresh_stats()
                        except Exception:
                            pass
                    continue

                if kind == "progress":
                    if callback:
                        try:
                            callback(payload[0], payload[1])
                        except Exception as error:
                            self.log(f"Error de progreso: {error}", "error")
                    continue

                if kind in {"success", "error", "cancelled"}:
                    record = self._active.get(key, {})
                    self._restore_task(key)

                    if kind == "success":
                        done_status = record.get("done_status")
                        if done_status:
                            self.set_status(done_status, "green")
                        if callback:
                            self._safe_call(callback, payload)
                    elif kind == "error":
                        message = str(payload)
                        self.log(message, "error")
                        if record.get("error_status", True):
                            self.set_status(t("Error en la operacion"), "red")
                        if callback:
                            self._safe_call(callback, message)
                        if record.get("toast_error", True):
                            first_lines = "\n".join(message.splitlines()[:2])[:260]
                            self.toast(
                                first_lines,
                                "error",
                                title=t("No se pudo completar la operacion"),
                                duration=6500,
                            )
                    else:
                        self.set_status(t("Operacion cancelada"), "yellow")
                        cancel_callback = record.get("on_cancel")
                        if cancel_callback:
                            self._safe_call(cancel_callback)
                    continue

                if kind == "finished":
                    self._update_activity()
        except Exception as error:
            self.log(f"ERROR en el bucle de eventos: {error}", "error")
        finally:
            if not self._closing:
                try:
                    self.root.after(100, self.poll_events)
                except tk.TclError:
                    pass

    def _safe_call(self, callback, *args):
        try:
            callback(*args)
        except Exception as error:
            self.log(f"ERROR en callback: {error}", "error")

    # ======================================================
    # Inicio y refresco
    # ======================================================

    def _startup(self):
        self.refresh_interfaces(silent=True)
        self.refresh_devices(silent=True)
        self.dashboard_page.refresh_stats()
        if self.preferences.get("auto_scrcpy"):
            self.log(t("Abrir scrcpy al conectar") + ": " + t("Si"), "debug")

    def refresh_interfaces(
        self,
        buttons=(),
        controls=(),
        silent=False,
        on_success=None,
        on_error=None,
    ):
        def task(_context):
            interfaces = get_interfaces()
            if not interfaces:
                raise RuntimeError(
                    t("No se encontraron interfaces IPv4 activas.")
                )
            default = get_default_interface(interfaces)
            return {"interfaces": interfaces, "default": default}

        def done(data):
            self.interfaces = data["interfaces"]
            names = [interface.name for interface in self.interfaces]
            current = self.interface_var.get()
            selected = data["default"] if data["default"] in names else getattr(
                self, "_last_interface", names[0]
            )
            if current in names:
                selected = current
            if selected not in names:
                selected = names[0]
            self.interface_var.set(selected)
            self._last_interface = selected
            self.scan_page.set_interfaces(self.interfaces, selected)
            self.log("Interfaces: " + ", ".join(names), "debug")
            if on_success:
                on_success(data)

        return self.run_task(
            "interfaces",
            task,
            buttons=buttons,
            controls=controls,
            loading_text=t("Detectando..."),
            status=t("Detectando interfaces..."),
            tone="blue",
            on_success=done,
            on_error=on_error,
            done_status=t("Listo"),
            toast_error=not silent,
            error_status=not silent,
        )

    def refresh_devices(self, buttons=(), silent=False, on_success=None, on_error=None):
        def task(_context):
            return self.adb.devices(quiet=silent)

        def done(devices):
            self.adb_devices = devices
            self.dashboard_page.refresh_devices(devices)
            self.devices_page.refresh_live(devices)
            self.dashboard_page.refresh_stats()
            self._update_footer_tools()
            if on_success:
                on_success(devices)

        def failed(_message):
            self.adb_devices = []
            self.dashboard_page.refresh_devices([])
            self.devices_page.refresh_live([])
            self.dashboard_page.refresh_stats()
            if on_error:
                on_error(_message)

        return self.run_task(
            "devices",
            task,
            buttons=buttons,
            loading_text=t("Actualizando..."),
            status=None if silent else t("Actualizando dispositivos..."),
            on_success=done,
            on_error=failed,
            done_status=None if silent else t("Listo"),
            toast_error=not silent,
            error_status=not silent,
        )

    def _auto_refresh(self):
        try:
            if (
                not self._closing
                and self.preferences.get("auto_refresh")
                and self.task_manager.busy_count == 0
            ):
                self.refresh_devices(silent=True)
        finally:
            if not self._closing:
                try:
                    self.root.after(9000, self._auto_refresh)
                except tk.TclError:
                    pass

    # ======================================================
    # Acciones: escaneo
    # ======================================================

    def scan_network(
        self,
        interface_name,
        on_success=None,
        on_progress=None,
        on_cancel=None,
        on_error=None,
        buttons=(),
        controls=(),
    ):
        interface = None
        for item in self.interfaces:
            if item.name == interface_name:
                interface = item
                break
        if interface is None and self.interfaces:
            interface = self.interfaces[0]
        if interface is None:
            self.toast(t("No se encontraron interfaces IPv4 activas."), "warning")
            return False

        def task(context):
            return discover(
                interface,
                self.adb,
                saved_devices=list(self.store.devices),
                progress=context.report,
                cancel_event=context.cancel_event,
                log=lambda message: self.log(message, "debug"),
            )

        return self.run_task(
            "scan",
            task,
            buttons=buttons,
            controls=controls,
            loading_text=t("Escaneando..."),
            status=t("Escaneando red..."),
            tone="accent",
            on_success=on_success,
            on_error=on_error,
            on_progress=on_progress,
            on_cancel=on_cancel,
            done_status=t("Busqueda completada"),
        )

    def detect_connect_port(
        self,
        ip,
        buttons=(),
        controls=(),
        on_success=None,
        on_error=None,
    ):
        if not ip or not valid_host(ip):
            self.toast(t("Introduce una direccion IP valida."), "warning")
            return False

        def task(context):
            context.report(0.25, t("Buscando servicios mDNS"))
            services = self.adb.mdns_services()
            ports = self.adb.find_connect_ports(ip, services)
            if not ports:
                context.report(0.7, t("Buscando dispositivos en la subred"))
                if port_open(ip, 5555, timeout=0.7):
                    ports = [5555]
            return ports

        def done(ports):
            if ports:
                self.connect_port_var.set(str(ports[0]))
                self.toast(f"{t('Puerto detectado')}: {ports[0]}", "success")
                self.log(f"Puerto de conexion para {ip}: {ports[0]}", "success")
            else:
                self.toast(
                    t("No se detecto el puerto") + ". "
                    + t("Habilita la depuracion inalambrica o introduce el puerto manualmente."),
                    "warning",
                )

        return self.run_task(
            "detect-port",
            task,
            buttons=buttons,
            controls=controls,
            loading_text=t("Buscando..."),
            status=t("Buscando servicios mDNS"),
            on_success=done,
            on_error=on_error,
            done_status=t("Listo"),
        )

    # ======================================================
    # Acciones: emparejar / conectar
    # ======================================================

    def pair_device(
        self,
        ip,
        port,
        code,
        buttons=(),
        controls=(),
        on_success=None,
        on_error=None,
    ):
        if not valid_host(ip):
            self.toast(t("Introduce una direccion IP valida."), "warning")
            return False
        if not valid_port(port):
            self.toast(t("Introduce un puerto valido."), "warning")
            return False
        code = str(code or "").strip()
        if not code:
            self.toast(t("Introduce el codigo de emparejamiento."), "warning")
            return False

        def task(context):
            context.report(0.15, t("Emparejando con") + f" {ip}")
            result = self.adb.pair(ip, port, code)
            context.report(0.65, t("Emparejamiento completado"))
            ports = list(result.get("connect_ports") or [])
            if not ports:
                time.sleep(0.8)
                try:
                    ports = self.adb.find_connect_ports(ip)
                    result["connect_ports"] = ports
                except ADBError:
                    ports = []
            connected = None
            connect_error = None
            if ports:
                context.report(0.8, t("Conectando..."))
                try:
                    connected = self.adb.connect(ip, ports[0], timeout=25)
                    self.store.touch(ip, ports[0])
                except ADBError as error:
                    connect_error = str(error)
            return {
                "pair": result,
                "ports": ports,
                "connected": connected,
                "connect_error": connect_error,
            }

        def done(data):
            ports = data.get("ports") or []
            if ports:
                self.connect_port_var.set(str(ports[0]))
                self.ip_var.set(ip)
            if data.get("connected"):
                self.log(
                    f"{t('Emparejamiento completado')}: {ip}:{ports[0]}",
                    "success",
                )
                self.toast(t("Conectado correctamente"), "success")
                self.refresh_devices(silent=True)
            else:
                self.log(t("Emparejamiento completado"), "success")
                self.toast(t("Emparejamiento completado"), "success")
                if data.get("connect_error"):
                    self.log(data["connect_error"], "warning")
                    self.toast(
                        "\n".join(data["connect_error"].splitlines()[:2])[:260],
                        "warning",
                        title=t("Conexion automatica fallida"),
                        duration=6500,
                    )
                elif not ports:
                    self.toast(
                        t("No se detecto el puerto") + ". "
                        + t("Habilita la depuracion inalambrica o introduce el puerto manualmente."),
                        "warning",
                    )
            if on_success:
                on_success(data)

        return self.run_task(
            "pair",
            task,
            buttons=buttons,
            controls=controls,
            loading_text=t("Emparejando..."),
            status=t("Emparejando..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Emparejamiento completado"),
        )

    def connect_device(
        self,
        ip,
        port=None,
        launch_scrcpy=None,
        buttons=(),
        controls=(),
        on_success=None,
        on_error=None,
    ):
        if not valid_host(ip):
            self.toast(t("Introduce una direccion IP valida."), "warning")
            return False
        if port not in (None, "") and not valid_port(port):
            self.toast(t("Introduce un puerto valido."), "warning")
            return False
        port = int(port) if port not in (None, "") else None
        if launch_scrcpy is None:
            launch_scrcpy = bool(self.preferences.get("auto_scrcpy"))

        def task(context):
            context.report(0.1, t("Conectando con") + f" {ip}")
            result = self.adb.connect_auto(ip, port)
            target = result["target"]
            _host, actual_port = split_endpoint(target)
            if actual_port:
                self.store.touch(ip, actual_port)
            context.report(0.7, t("Conectado correctamente"))

            scrcpy_result = None
            scrcpy_error = None
            if launch_scrcpy:
                context.report(0.85, t("Iniciando scrcpy..."))
                try:
                    scrcpy_result = self.scrcpy.launch(
                        target,
                        self.preferences.get("scrcpy_args"),
                    )
                except ScrcpyError as error:
                    scrcpy_error = str(error)
            return {
                **result,
                "scrcpy": scrcpy_result,
                "scrcpy_error": scrcpy_error,
                "launch_requested": bool(launch_scrcpy),
            }

        def done(data):
            target = data["target"]
            host, actual_port = split_endpoint(target)
            if host:
                self.ip_var.set(host)
            if actual_port:
                self.connect_port_var.set(str(actual_port))
            self.log(f"{t('Dispositivo conectado')}: {target}", "success")
            if data.get("scrcpy_error"):
                self.toast(t("Conectado correctamente"), "success")
                self.toast(
                    "\n".join(data["scrcpy_error"].splitlines()[:2])[:260],
                    "warning",
                    title=t("scrcpy no pudo abrirse"),
                    duration=6500,
                )
                self.log(data["scrcpy_error"], "warning")
            elif data.get("scrcpy"):
                self.toast(
                    t("El dispositivo se ha conectado y scrcpy se esta abriendo."),
                    "success",
                )
            else:
                self.toast(t("Conectado correctamente"), "success")
            self.refresh_devices(silent=True)
            if on_success:
                on_success(data)

        return self.run_task(
            "connect",
            task,
            buttons=buttons,
            controls=controls,
            loading_text=t("Conectando..."),
            status=t("Conectando..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Dispositivo conectado"),
        )

    def disconnect_device(
        self,
        ip,
        port=None,
        buttons=(),
        on_success=None,
        on_error=None,
    ):
        if not ip:
            self.toast(t("Introduce una direccion IP valida."), "warning")
            return False
        target = normalize_endpoint(ip, port) if port else str(ip).strip()

        def task(_context):
            if port:
                self.scrcpy.stop_target(target)
                return self.adb.disconnect(ip, port)
            return self.adb.disconnect_all()

        def done(output):
            self.log(f"{t('Desconectado')}: {target}", "success")
            self.toast(t("Desconectado"), "success")
            self.refresh_devices(silent=True)
            if on_success:
                on_success(output)

        return self.run_task(
            "disconnect",
            task,
            buttons=buttons,
            loading_text=t("Desconectando..."),
            status=t("Desconectando..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Desconectado"),
        )

    def disconnect_target(
        self,
        target,
        buttons=(),
        on_success=None,
        on_error=None,
    ):
        target = str(target or "").strip()
        if not target:
            self.toast(t("Selecciona un dispositivo."), "warning")
            return False

        def task(_context):
            self.scrcpy.stop_target(target)
            return self.adb.run(["disconnect", target], timeout=20).combined

        def done(output):
            self.log(f"{t('Desconectado')}: {target}", "success")
            self.toast(t("Desconectado"), "success")
            self.refresh_devices(silent=True)
            if on_success:
                on_success(output)

        return self.run_task(
            "disconnect",
            task,
            buttons=buttons,
            loading_text=t("Desconectando..."),
            status=t("Desconectando..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Desconectado"),
        )

    def launch_scrcpy(self, target, buttons=(), on_success=None, on_error=None):
        target = str(target or "").strip()
        if not target:
            self.toast(t("Selecciona un dispositivo."), "warning")
            return False

        def task(_context):
            if not self.adb.is_connected(target):
                raise ADBError(
                    t("El dispositivo no esta conectado."),
                    hint=t("Conectalo primero desde Escanear red o Dispositivos."),
                )
            return self.scrcpy.launch(
                target,
                self.preferences.get("scrcpy_args"),
            )

        def done(result):
            self.log(
                f"scrcpy: {result['target']} (PID {result['pid']})",
                "success",
            )
            self.toast(t("scrcpy iniciado"), "success")
            self.dashboard_page.refresh_stats()
            if on_success:
                on_success(result)

        return self.run_task(
            "scrcpy",
            task,
            buttons=buttons,
            loading_text=t("Iniciando..."),
            status=t("Iniciando scrcpy..."),
            on_success=done,
            on_error=on_error,
            done_status=t("scrcpy iniciado"),
        )

    def enable_wireless(self, serial, buttons=(), on_success=None, on_error=None):
        serial = str(serial or "").strip()
        if not serial:
            self.toast(t("Selecciona un dispositivo."), "warning")
            return False

        def task(_context):
            return self.adb.enable_tcpip(serial, 5555)

        def done(data):
            if not data.get("ip"):
                self.toast(t("No se pudo obtener la IP del dispositivo."), "error")
                return
            self.ip_var.set(data["ip"])
            self.connect_port_var.set(str(data["port"]))
            self.log(
                f"{t('Modo inalambrico activado')}: {data['ip']}:{data['port']}",
                "success",
            )
            self.toast(
                t("Modo inalambrico activado") + f": {data['ip']}:{data['port']}",
                "success",
            )
            if on_success:
                on_success(data)

        return self.run_task(
            "enable-wireless",
            task,
            buttons=buttons,
            loading_text=t("Activando..."),
            status=t("Activando modo inalambrico..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Modo inalambrico activado"),
        )

    # ======================================================
    # Dispositivos guardados
    # ======================================================

    def save_device(self, name, ip, port):
        if not valid_host(ip):
            self.toast(t("Introduce una direccion IP valida."), "warning")
            return False
        if not valid_port(port):
            self.toast(t("Introduce un puerto valido."), "warning")
            return False
        name = str(name or "").strip() or ip
        try:
            index = self.store.add(name, ip.strip(), int(port))
        except OSError as error:
            self.toast(
                f"{t('No se pudo guardar el dispositivo')}: {error}",
                "error",
            )
            return False
        self.log(f"{t('Dispositivo guardado')}: {name} ({ip}:{port})", "success")
        self.toast(t("Dispositivo guardado"), "success")
        self.devices_page.refresh_saved()
        self.dashboard_page.refresh_stats()
        return index

    def rename_device(self, index, name):
        name = str(name or "").strip()
        if not name:
            self.toast(t("El nombre no puede estar vacio."), "warning")
            return False
        try:
            if not self.store.rename(index, name):
                self.toast(t("Selecciona un dispositivo guardado."), "warning")
                return False
        except (OSError, ValueError) as error:
            self.toast(str(error), "error")
            return False
        self.log(f"{t('Dispositivo renombrado')}: {name}", "success")
        self.toast(t("Dispositivo renombrado"), "success")
        self.devices_page.refresh_saved()
        return True

    def delete_device(self, index):
        device = self.store.get(index)
        if device is None:
            self.toast(t("Selecciona un dispositivo guardado."), "warning")
            return False
        try:
            if not self.store.delete(index):
                return False
        except OSError as error:
            self.toast(str(error), "error")
            return False
        self.log(f"{t('Dispositivo eliminado')}: {device['name']}", "success")
        self.toast(t("Dispositivo eliminado"), "success")
        self.devices_page.refresh_saved()
        self.dashboard_page.refresh_stats()
        return True

    # ======================================================
    # Diagnostico y preferencias
    # ======================================================

    def restart_adb(self, buttons=(), on_success=None, on_error=None):
        def task(_context):
            self.adb.restart_server()
            try:
                return self.adb.version()
            except ADBError:
                return "ADB"

        def done(version):
            self.log(f"{t('Servidor ADB reiniciado')}. {version}", "success")
            self.toast(t("Servidor ADB reiniciado"), "success")
            self.refresh_devices(silent=True)
            if on_success:
                on_success(version)

        return self.run_task(
            "restart-adb",
            task,
            buttons=buttons,
            loading_text=t("Reiniciando..."),
            status=t("Restaurando servidor ADB"),
            on_success=done,
            on_error=on_error,
            done_status=t("Servidor ADB reiniciado"),
        )

    def check_mdns(self, buttons=(), on_success=None, on_error=None):
        def task(_context):
            return self.adb.mdns_check()

        def done(data):
            ok, text = data
            self.log(f"mDNS: {text}", "success" if ok else "warning")
            self.toast(
                t("mDNS disponible") if ok else t("mDNS no disponible"),
                "success" if ok else "warning",
            )
            if on_success:
                on_success(data)

        return self.run_task(
            "mdns",
            task,
            buttons=buttons,
            loading_text=t("Comprobando..."),
            status=t("Comprobando mDNS..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Listo"),
        )

    def adb_version(self, buttons=(), on_success=None, on_error=None):
        def task(_context):
            return self.adb.version()

        def done(version):
            self.log(f"{t('Version de ADB')}: {version}", "success")
            self.toast(version, "info", title=t("Version de ADB"))
            if on_success:
                on_success(version)

        return self.run_task(
            "adb-version",
            task,
            buttons=buttons,
            loading_text=t("Comprobando..."),
            status=t("Comprobando..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Listo"),
        )

    def diagnose(self, buttons=(), on_success=None, on_error=None):
        def task(_context):
            return self.adb.diagnostics()

        def done(report):
            self.log(t("Diagnostico") + ": " + str(report.get("version")), "info")
            if on_success:
                on_success(report)

        return self.run_task(
            "diagnostics",
            task,
            buttons=buttons,
            loading_text=t("Comprobando..."),
            status=t("Comprobando..."),
            on_success=done,
            on_error=on_error,
            done_status=t("Listo"),
        )

    def change_language(self, language):
        language = str(language).lower()
        if language == get_language():
            return
        self.preferences.set("language", language)
        try:
            self.preferences.save()
        except OSError as error:
            self.toast(str(error), "error")
            return
        set_language(language)
        self.toast(t("Idioma actualizado"), "success")
        self.root.after(20, self._rebuild_when_idle)

    def change_theme(self, theme_name):
        theme_name = str(theme_name).lower()
        if theme_name == theme.get_theme():
            return
        self.preferences.set("theme", theme_name)
        try:
            self.preferences.save()
        except OSError as error:
            self.toast(str(error), "error")
            return
        theme.set_theme(theme_name)
        self.toast(t("Tema actualizado"), "success")
        self.root.after(20, self._rebuild_when_idle)

    def _rebuild_when_idle(self):
        if self._closing:
            return
        if self.task_manager.busy_count:
            try:
                self.root.after(350, self._rebuild_when_idle)
            except tk.TclError:
                pass
            return
        self.rebuild_ui()

    def save_preferences(self, **values):
        for key, value in values.items():
            self.preferences.set(key, value)
        try:
            self.preferences.save()
        except OSError as error:
            self.toast(str(error), "error")
            return False
        return True

    def reload_tools(self):
        self.adb_path = get_adb_path(self.preferences.get("adb_path") or None)
        self.scrcpy_path = get_scrcpy_path(self.preferences.get("scrcpy_path") or None)
        self.adb.set_path(self.adb_path)
        self.scrcpy.set_paths(self.scrcpy_path, self.adb_path)
        self._update_footer_tools()
        if hasattr(self, "settings_page"):
            self.settings_page.refresh_tools()
        if hasattr(self, "dashboard_page"):
            self.dashboard_page.refresh_stats()

    def open_config_folder(self):
        if open_in_file_manager(CONFIG_DIR):
            self.log(t("Abrir carpeta") + f": {CONFIG_DIR}", "debug")
        else:
            self.toast(str(CONFIG_DIR), "info", title=t("Carpeta de configuracion"))

    def copy_to_clipboard(self, text, message=None):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(str(text))
            self.root.update_idletasks()
        except tk.TclError:
            return False
        if message:
            self.toast(message, "success")
        return True

    # ======================================================
    # Dialogos
    # ======================================================

    def confirm(self, title, message, confirm_text=None, danger=False):
        dialog = ModalDialog(self.root, title, message, width=440)
        result = {"value": False}

        def accept():
            result["value"] = True
            dialog.close(True)

        dialog.add_button(
            confirm_text or t("Continuar"),
            accept,
            "danger" if danger else "primary",
        )
        dialog.wait()
        return result["value"]

    def ask_text(self, title, message, initial="", confirm_text=None):
        dialog = ModalDialog(self.root, title, message, width=440)
        from ui.widgets import LabeledField

        variable = tk.StringVar(value=initial)
        field = LabeledField(
            dialog.body,
            t("Nuevo nombre"),
            variable,
            bg=COLORS["surface"],
        )
        field.pack(fill="x")
        field.focus()
        result = {"value": None}

        def accept():
            value = variable.get().strip()
            if not value:
                self.toast(t("El nombre no puede estar vacio."), "warning")
                return
            result["value"] = value
            dialog.close(value)

        dialog.add_button(
            confirm_text or t("Guardar"),
            accept,
            "primary",
        )
        dialog.bind("<Return>", lambda _event: accept())
        dialog.body.update_idletasks()
        dialog._center()
        dialog.wait()
        return result["value"]

    # ======================================================
    # Ventana
    # ======================================================

    def _on_root_configure(self, event):
        if event.widget is not self.root:
            return
        width = event.width
        if width < 1080 and not self._compact_sidebar:
            self._compact_sidebar = True
            if self.sidebar is not None:
                self.sidebar.set_compact(True)
        elif width >= 1150 and self._compact_sidebar:
            self._compact_sidebar = False
            if self.sidebar is not None:
                self.sidebar.set_compact(False)

        if self._geometry_after is not None:
            try:
                self.root.after_cancel(self._geometry_after)
            except tk.TclError:
                pass
        self._geometry_after = self.root.after(600, self._save_geometry)

    def _save_geometry(self):
        self._geometry_after = None
        try:
            if self.root.state() != "normal":
                return
        except tk.TclError:
            return
        try:
            geometry = self.root.geometry()
        except tk.TclError:
            return
        self.preferences.set("window_geometry", geometry)

    def _restore_geometry(self):
        geometry = self.preferences.get("window_geometry")
        if geometry:
            try:
                self.root.geometry(geometry)
                return
            except tk.TclError:
                pass
        self.root.geometry("1320x860")

    def close(self):
        if self.task_manager.busy_count:
            if not self.confirm(
                t("Cerrar aplicacion"),
                t("Hay una operacion en ejecucion. ¿Deseas cerrar de todos modos?"),
                confirm_text=t("Cerrar"),
                danger=True,
            ):
                return
        self._closing = True
        self._save_geometry()
        try:
            self.preferences.save()
        except OSError:
            pass
        self.task_manager.closing = True
        self.task_manager.cancel_all()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

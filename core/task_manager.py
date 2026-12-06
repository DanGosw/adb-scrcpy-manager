#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Gestor de tareas en segundo plano con progreso, cancelacion y callbacks.

La interfaz nunca ejecuta operaciones bloqueantes en el hilo principal: las
tareas publican eventos que ``poll_events`` consume desde el hilo de Tk.
"""

from __future__ import annotations

import queue
import threading


class TaskCancelled(Exception):
    pass


class TaskContext:
    def __init__(self, manager, key, cancel_event, on_progress=None):
        self._manager = manager
        self.key = key
        self._cancel_event = cancel_event
        self._on_progress = on_progress

    @property
    def cancelled(self):
        return self._cancel_event.is_set()

    @property
    def cancel_event(self):
        return self._cancel_event

    def check_cancel(self):
        if self.cancelled:
            raise TaskCancelled()

    def report(self, value, message=None):
        self._manager.post(
            "progress",
            self.key,
            (float(value), message),
            self._on_progress,
        )

    def log(self, message):
        self._manager.post("log", self.key, str(message))


class TaskManager:
    def __init__(self):
        self.events = queue.Queue()
        self._running = {}
        self._lock = threading.Lock()
        self.closing = False

    # ------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------

    def submit(self, function, key, on_success=None, on_error=None, on_progress=None):
        key = str(key)
        with self._lock:
            if key in self._running:
                raise RuntimeError("Ya hay una tarea con esa clave en ejecucion.")
            if self.closing:
                raise RuntimeError("La aplicacion se esta cerrando.")
            cancel_event = threading.Event()
            self._running[key] = cancel_event

        self.post("start", key, None)

        def execute():
            context = TaskContext(self, key, cancel_event, on_progress)
            try:
                result = function(context)
            except TaskCancelled:
                self.post("cancelled", key, None)
            except Exception as error:  # noqa: BLE001 - se muestra al usuario
                self.post("error", key, str(error), on_error)
            else:
                self.post("success", key, result, on_success)
            finally:
                with self._lock:
                    if self._running.get(key) is cancel_event:
                        self._running.pop(key, None)
                self.post("finished", key, None)

        thread = threading.Thread(
            target=execute,
            name=f"adbwm-{key}",
            daemon=True,
        )
        thread.start()
        return key

    def cancel(self, key):
        with self._lock:
            event = self._running.get(str(key))
        if event is not None:
            event.set()
            return True
        return False

    def cancel_all(self):
        with self._lock:
            events = list(self._running.values())
        for event in events:
            event.set()

    # ------------------------------------------------------
    # Estado
    # ------------------------------------------------------

    def is_busy(self, key=None):
        with self._lock:
            if key is None:
                return bool(self._running)
            return str(key) in self._running

    @property
    def busy(self):
        return self.is_busy()

    @property
    def busy_count(self):
        with self._lock:
            return len(self._running)

    # ------------------------------------------------------
    # Eventos
    # ------------------------------------------------------

    def post(self, kind, key, payload, callback=None):
        self.events.put((kind, key, payload, callback))

    def get_events(self):
        events = []
        while True:
            try:
                events.append(self.events.get_nowait())
            except queue.Empty:
                break
        return events

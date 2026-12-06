#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Gestion multiplataforma del proceso scrcpy."""

from __future__ import annotations

import os
import shlex
import subprocess
import threading
import time
from pathlib import Path


class ScrcpyError(RuntimeError):
    pass


class ScrcpyManager:
    def __init__(self, scrcpy_path, log_path, adb_path=None):
        self.scrcpy_path = scrcpy_path
        self.adb_path = adb_path
        self.log_path = Path(log_path)
        self._processes = {}
        self._lock = threading.Lock()

    def set_paths(self, scrcpy_path, adb_path=None):
        self.scrcpy_path = scrcpy_path
        self.adb_path = adb_path

    def require_scrcpy(self):
        if not self.scrcpy_path:
            raise ScrcpyError(
                "No se encontro scrcpy. Coloca scrcpy (scrcpy.exe en Windows) "
                "en la carpeta tools junto a la aplicacion."
            )
        return self.scrcpy_path

    def _rotate_log(self):
        try:
            if self.log_path.exists() and self.log_path.stat().st_size > 2_000_000:
                backup = self.log_path.with_suffix(".old.log")
                try:
                    backup.unlink()
                except OSError:
                    pass
                self.log_path.replace(backup)
        except OSError:
            pass

    def active(self):
        """Lista de procesos scrcpy vivos: ``[{pid, target}]``."""
        alive = []
        with self._lock:
            for pid, item in list(self._processes.items()):
                process = item["process"]
                if process.poll() is None:
                    alive.append({"pid": pid, "target": item["target"]})
                else:
                    self._processes.pop(pid, None)
        return alive

    def is_running(self, target):
        return any(item["target"] == target for item in self.active())

    def launch(self, target, extra_args=""):
        """Inicia scrcpy como proceso independiente y registra su salida."""
        self.require_scrcpy()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._rotate_log()

        arguments = [self.scrcpy_path, "-s", str(target)]
        if extra_args and str(extra_args).strip():
            try:
                arguments.extend(shlex.split(str(extra_args)))
            except ValueError as error:
                raise ScrcpyError(f"Argumentos de scrcpy invalidos: {error}") from error

        options = {}
        environment = os.environ.copy()
        if self.adb_path:
            environment["ADB"] = self.adb_path
        if os.name == "nt":
            options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            options["start_new_session"] = True

        with self.log_path.open("a", encoding="utf-8", errors="replace") as logfile:
            logfile.write(f"\n\n--- Inicio scrcpy: {target} ---\n")
            logfile.flush()
            try:
                process = subprocess.Popen(
                    arguments,
                    stdin=subprocess.DEVNULL,
                    stdout=logfile,
                    stderr=subprocess.STDOUT,
                    env=environment,
                    **options,
                )
            except OSError as error:
                raise ScrcpyError(f"No se pudo iniciar scrcpy: {error}") from error

        with self._lock:
            self._processes[process.pid] = {"process": process, "target": str(target)}

        time.sleep(1.1)
        if process.poll() is not None:
            with self._lock:
                self._processes.pop(process.pid, None)
            tail = self._tail()
            raise ScrcpyError(
                "scrcpy se cerro durante el inicio.\n\n"
                f"Registro:\n{tail}"
            )

        return {"target": str(target), "pid": process.pid}

    def stop(self, pid):
        with self._lock:
            item = self._processes.pop(int(pid), None)
        if item is None:
            return False
        process = item["process"]
        try:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
            return True
        except OSError:
            return False

    def stop_target(self, target):
        stopped = False
        for item in self.active():
            if item["target"] == target:
                stopped = self.stop(item["pid"]) or stopped
        return stopped

    def _tail(self, limit=4000):
        try:
            data = self.log_path.read_text(encoding="utf-8", errors="replace")
            return data[-limit:]
        except OSError:
            return "No se pudo leer el registro de scrcpy."

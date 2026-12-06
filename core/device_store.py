#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Persistencia local y segura de dispositivos ADB."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime

from config.settings import CONFIG_DIR, DEVICES_FILE
from core.validators import valid_host, valid_port


def _now():
    return datetime.now().isoformat(timespec="seconds")


class DeviceStore:
    def __init__(self, path=None):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.path = DEVICES_FILE if path is None else path
        self.devices = self.load()

    # ------------------------------------------------------
    # Carga / guardado
    # ------------------------------------------------------

    def load(self):
        data = self._load_file(self.path)
        if data is None:
            backup = self.path.with_suffix(".bak")
            data = self._load_file(backup)
        return data or []

    @staticmethod
    def _load_file(path):
        try:
            if not path.exists():
                return None
            with path.open("r", encoding="utf-8") as file:
                raw = json.load(file)
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(raw, list):
            return None
        valid = []
        seen = set()
        for device in raw:
            if not isinstance(device, dict):
                continue
            if not all(key in device for key in ("name", "ip", "port")):
                continue
            ip = str(device.get("ip", "")).strip()
            if not valid_host(ip):
                continue
            if not valid_port(device.get("port")):
                continue
            key = (ip, int(device["port"]))
            if key in seen:
                continue
            seen.add(key)
            item = {
                "name": str(device.get("name") or ip),
                "ip": ip,
                "port": int(device["port"]),
            }
            for extra in ("created", "updated", "last_seen"):
                if isinstance(device.get(extra), str):
                    item[extra] = device[extra]
            valid.append(item)
        return valid

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            backup = self.path.with_suffix(".bak")
            if self.path.exists():
                try:
                    shutil.copy2(self.path, backup)
                except OSError:
                    pass
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=CONFIG_DIR,
                prefix=f"{self.path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as file:
                temp_path = file.name
                json.dump(self.devices, file, indent=4, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            if os.name != "nt":
                os.chmod(temp_path, 0o600)
            os.replace(temp_path, self.path)
        except OSError:
            if temp_path:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
            raise
        return True

    # ------------------------------------------------------
    # API
    # ------------------------------------------------------

    def __len__(self):
        return len(self.devices)

    def get(self, index):
        if isinstance(index, int) and 0 <= index < len(self.devices):
            return self.devices[index]
        return None

    def find(self, ip, port=None):
        for index, device in enumerate(self.devices):
            if device["ip"] != ip:
                continue
            if port is None or int(device["port"]) == int(port):
                return index, device
        return None, None

    def add(self, name, ip, port):
        port = int(port)
        now = _now()
        index, device = self.find(ip)
        if device is not None:
            old = dict(device)
            device.update(
                name=name or device["name"],
                ip=ip,
                port=port,
                updated=now,
                last_seen=now,
            )
            try:
                self.save()
            except OSError:
                device.clear()
                device.update(old)
                raise
            return index

        item = {
            "name": name or ip,
            "ip": ip,
            "port": port,
            "created": now,
            "updated": now,
            "last_seen": now,
        }
        self.devices.append(item)
        try:
            self.save()
        except OSError:
            self.devices.pop()
            raise
        return len(self.devices) - 1

    def touch(self, ip, port=None):
        index, device = self.find(ip, port)
        if device is None:
            return False
        device["last_seen"] = _now()
        try:
            self.save()
        except OSError:
            return False
        return True

    def delete(self, index):
        if not isinstance(index, int) or not 0 <= index < len(self.devices):
            return False
        removed = self.devices.pop(index)
        try:
            self.save()
        except OSError:
            self.devices.insert(index, removed)
            raise
        return True

    def rename(self, index, name):
        if not isinstance(index, int) or not 0 <= index < len(self.devices):
            return False
        name = str(name).strip()
        if not name:
            raise ValueError("El nombre no puede estar vacio.")
        old_name = self.devices[index]["name"]
        self.devices[index]["name"] = name
        self.devices[index]["updated"] = _now()
        try:
            self.save()
        except OSError:
            self.devices[index]["name"] = old_name
            raise
        return True

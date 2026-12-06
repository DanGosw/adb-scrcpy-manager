#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Descubrimiento de dispositivos Android sin Nmap.

Combina tres fuentes:
  1. Servicios mDNS que publica el propio ADB (puerto TLS real).
  2. Sondeo TCP de los hosts de la subred (puerto 5555 y puertos guardados).
  3. Cache ARP/vecinos para mostrar equipos presentes en la red.
"""

from __future__ import annotations

import ipaddress
import threading
from dataclasses import dataclass

from core.i18n import t
from core.network import (
    Interface,
    get_arp_table,
    port_open,
    reverse_lookup,
    scan_hosts,
)


@dataclass
class DiscoveredDevice:
    ip: str
    port: int | None = None
    pairing_port: int | None = None
    name: str = ""
    source: str = "network"
    state: str = "host"
    mac: str = ""

    @property
    def key(self):
        return f"{self.ip}:{self.port or 0}"

    def to_dict(self):
        return {
            "ip": self.ip,
            "port": self.port,
            "pairing_port": self.pairing_port,
            "name": self.name,
            "source": self.source,
            "state": self.state,
            "mac": self.mac,
        }


def _merge(devices, device: DiscoveredDevice):
    existing = devices.get(device.ip)
    if existing is None:
        devices[device.ip] = device
        return
    existing.port = device.port or existing.port
    existing.pairing_port = device.pairing_port or existing.pairing_port
    existing.name = existing.name or device.name
    existing.mac = existing.mac or device.mac
    if device.source not in existing.source.split(", "):
        existing.source = f"{existing.source}, {device.source}"
    rank = {"wireless": 4, "legacy": 3, "saved": 2, "pairing": 1, "host": 0}
    if rank.get(device.state, 0) > rank.get(existing.state, 0):
        existing.state = device.state


def discover(
    interface: Interface,
    adb,
    saved_devices=None,
    progress=None,
    cancel_event: threading.Event | None = None,
    log=None,
):
    """
    Devuelve una lista de ``DiscoveredDevice`` ordenada por utilidad.

    ``progress(fraccion, mensaje)`` y ``log(mensaje)`` son opcionales.
    """

    def report(value, message=None):
        if progress is not None:
            try:
                progress(max(0.0, min(1.0, value)), message)
            except Exception:
                pass

    def write(message):
        if log is not None:
            try:
                log(message)
            except Exception:
                pass

    def cancelled():
        return cancel_event is not None and cancel_event.is_set()

    saved_devices = saved_devices or []
    devices = {}

    # 1. mDNS -------------------------------------------------
    report(0.02, t("Buscando servicios mDNS"))
    write(t("Buscando servicios mDNS"))
    services = []
    try:
        services = adb.mdns_services()
    except Exception as error:  # noqa: BLE001
        write(f"mDNS: {error}")
    if cancelled():
        return []

    for service in services:
        if service.kind == "connect":
            _merge(
                devices,
                DiscoveredDevice(
                    ip=service.host,
                    port=service.port,
                    name=service.name,
                    source="mDNS",
                    state="wireless",
                ),
            )
        elif service.kind == "legacy":
            _merge(
                devices,
                DiscoveredDevice(
                    ip=service.host,
                    port=service.port,
                    name=service.name,
                    source="mDNS",
                    state="legacy",
                ),
            )
        else:
            _merge(
                devices,
                DiscoveredDevice(
                    ip=service.host,
                    pairing_port=service.port,
                    name=service.name,
                    source="mDNS",
                    state="pairing",
                ),
            )
    if services:
        write(t("Servicios mDNS detectados") + f": {len(services)}")

    # 2. Sondeo TCP de la subred ------------------------------
    report(0.08, t("Buscando dispositivos en la subred"))
    write(t("Buscando dispositivos en la subred") + f": {interface.address}")
    ports = [5555]
    for device in saved_devices:
        try:
            port = int(device.get("port"))
        except (TypeError, ValueError):
            continue
        if 1 <= port <= 65535:
            ports.append(port)
    ports = list(dict.fromkeys(ports))[:6]

    def scan_progress(done, total):
        fraction = 0.08 + 0.72 * (done / max(1, total))
        report(fraction, t("Escaneando red..."))

    try:
        open_hosts = scan_hosts(
            interface,
            ports,
            timeout=0.22,
            workers=128,
            progress=scan_progress,
            cancel_event=cancel_event,
        )
    except Exception as error:  # noqa: BLE001
        write(f"TCP: {error}")
        open_hosts = []

    if cancelled():
        return []

    arp = get_arp_table()
    for result in open_hosts:
        ip = result["ip"]
        open_ports = result["ports"]
        preferred = next(
            (port for port in open_ports if port != 5555),
            open_ports[0] if open_ports else None,
        )
        _merge(
            devices,
            DiscoveredDevice(
                ip=ip,
                port=preferred,
                source="TCP",
                state="legacy" if preferred == 5555 else "wireless",
                mac=arp.get(ip, ""),
            ),
        )

    # 3. Dispositivos guardados que no respondieron al sondeo --
    for device in saved_devices:
        ip = str(device.get("ip", "")).strip()
        try:
            port = int(device.get("port"))
        except (TypeError, ValueError):
            continue
        if not ip or cancelled():
            continue
        if ip in devices and devices[ip].port:
            continue
        if port_open(ip, port, timeout=0.35):
            _merge(
                devices,
                DiscoveredDevice(
                    ip=ip,
                    port=port,
                    name=str(device.get("name") or ""),
                    source="Guardado",
                    state="saved",
                    mac=arp.get(ip, ""),
                ),
            )

    # 4. Vecinos ARP dentro de la subred ----------------------
    try:
        network = interface.network
        for ip, mac in arp.items():
            if ip in devices:
                devices[ip].mac = devices[ip].mac or mac
                continue
            try:
                address = ipaddress.ip_address(ip)
            except ValueError:
                continue
            if address not in network:
                continue
            _merge(
                devices,
                DiscoveredDevice(
                    ip=ip,
                    source="ARP",
                    state="host",
                    mac=mac,
                ),
            )
    except (ValueError, TypeError):
        pass

    if cancelled():
        return []

    # 5. Nombres amigables ------------------------------------
    report(0.9, t("Buscando dispositivos en la subred"))
    pending = [device for device in devices.values() if not device.name]
    if pending:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=min(8, len(pending))) as executor:
            names = list(executor.map(lambda item: reverse_lookup(item.ip), pending))
        for device, name in zip(pending, names):
            if name:
                device.name = name

    ordered = sorted(
        devices.values(),
        key=lambda item: (
            {"wireless": 0, "legacy": 1, "saved": 2, "pairing": 3, "host": 4}.get(
                item.state, 5
            ),
            _ip_sort_key(item.ip),
        ),
    )
    report(1.0, t("Escaneo finalizado"))
    write(t("Escaneo finalizado") + f": {len(ordered)}")
    return ordered


def _valid_ip(value):
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def _ip_sort_key(value):
    """Clave mixta segura para ordenar IPs y nombres."""
    if _valid_ip(value):
        return (0, int(ipaddress.ip_address(value)))
    return (1, str(value).casefold())

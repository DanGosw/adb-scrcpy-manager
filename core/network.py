#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Deteccion multiplataforma de interfaces, vecinos y puertos abiertos.

Sin psutil, sin Nmap y sin dependencias de terceros: solo biblioteca estandar
y comandos del sistema operativo.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_IPV4_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")
_MAC_RE = re.compile(r"\b([0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5})\b")


def _run(command, timeout=8):
    options = {}
    if IS_WINDOWS:
        options["creationflags"] = _CREATE_NO_WINDOW
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            **options,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


@dataclass(frozen=True)
class Interface:
    name: str
    ip: str
    prefix: int
    netmask: str
    network: ipaddress.IPv4Network

    @property
    def address(self):
        return str(self.network)

    def hosts(self, limit=1024):
        """Hosts escaneables. Para redes enormes se limita a la /24 local."""
        network = self.network
        if network.num_addresses > limit + 2:
            try:
                network = ipaddress.ip_network(f"{self.ip}/24", strict=False)
            except ValueError:
                return []
        try:
            return [str(host) for host in network.hosts()]
        except ValueError:
            return []


def _clean_interfaces(items):
    result = []
    seen = set()
    for name, ip, prefix in items:
        try:
            interface_ip = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if interface_ip.version != 4:
            continue
        if interface_ip.is_loopback or interface_ip.is_link_local:
            continue
        if str(interface_ip) == "0.0.0.0":
            continue
        try:
            prefix = int(prefix)
            if not 0 < prefix <= 32:
                continue
            network = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
            netmask = str(network.netmask)
        except (ValueError, TypeError):
            continue
        lowered = name.casefold()
        if "loopback" in lowered or lowered in {"lo", "lo0"}:
            continue
        key = (name, str(interface_ip))
        if key in seen:
            continue
        seen.add(key)
        result.append(
            Interface(
                name=name,
                ip=str(interface_ip),
                prefix=prefix,
                netmask=netmask,
                network=network,
            )
        )
    return sorted(result, key=lambda item: (item.name.casefold(), item.ip))


def _windows_interfaces():
    command = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "Get-NetIPAddress -AddressFamily IPv4 |"
        "Select-Object IPAddress,PrefixLength,InterfaceAlias |"
        "ConvertTo-Json -Compress"
    )
    result = _run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
        ],
        timeout=10,
    )
    items = []
    if result is not None and result.returncode == 0 and result.stdout.strip():
        try:
            data = json.loads(result.stdout)
            if isinstance(data, dict):
                data = [data]
            for entry in data:
                ip = entry.get("IPAddress")
                prefix = entry.get("PrefixLength")
                name = entry.get("InterfaceAlias") or "Windows"
                if ip and prefix is not None:
                    items.append((str(name), str(ip), int(prefix)))
        except (json.JSONDecodeError, TypeError, ValueError):
            items = []

    if not items:
        # Respaldo: analiza ipconfig. Funciona con salidas en espanol e ingles.
        result = _run(["ipconfig", "/all"], timeout=10)
        if result is not None:
            name = "Windows"
            pending_ip = None
            for raw_line in result.stdout.splitlines():
                line = raw_line.strip()
                if not raw_line.startswith((" ", "\t")) and line.endswith(":"):
                    name = line[:-1].strip() or name
                    pending_ip = None
                    continue
                if not line:
                    continue
                lower = line.casefold()
                if "ipv4" in lower:
                    match = _IPV4_RE.search(line)
                    if match:
                        pending_ip = match.group(1)
                    continue
                if ("subnet" in lower or "mascara" in lower or "máscara" in lower) and pending_ip:
                    match = _IPV4_RE.search(line)
                    if match:
                        try:
                            prefix = ipaddress.ip_network(
                                f"{pending_ip}/{match.group(1)}", strict=False
                            ).prefixlen
                        except ValueError:
                            prefix = 24
                        items.append((name, pending_ip, prefix))
                    pending_ip = None
    return _clean_interfaces(items)


def _linux_interfaces():
    result = _run(["ip", "-o", "-4", "addr", "show"], timeout=6)
    items = []
    if result is not None and result.returncode == 0:
        pattern = re.compile(
            r"^\d+:\s+(\S+)\s+inet\s+(\d{1,3}(?:\.\d{1,3}){3})/(\d{1,2})"
        )
        for line in result.stdout.splitlines():
            match = pattern.search(line)
            if match:
                items.append((match.group(1), match.group(2), match.group(3)))
    if items:
        return _clean_interfaces(items)

    # Respaldo con ifconfig (algunas distribuciones minimalistas).
    result = _run(["ifconfig"], timeout=6)
    if result is not None:
        current = "Linux"
        pending_ip = None
        for line in result.stdout.splitlines():
            if line and not line.startswith((" ", "\t")) and ":" in line:
                current = line.split(":", 1)[0]
            if "inet " in line and "addr:" not in line:
                match = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", line)
                if match:
                    pending_ip = match.group(1)
                    mask_match = re.search(r"netmask\s+(\d+\.\d+\.\d+\.\d+)", line)
                    if mask_match:
                        try:
                            prefix = ipaddress.ip_network(
                                f"{pending_ip}/{mask_match.group(1)}", strict=False
                            ).prefixlen
                        except ValueError:
                            prefix = 24
                        items.append((current, pending_ip, prefix))
                        pending_ip = None
            elif "netmask" in line and pending_ip:
                mask_match = re.search(r"netmask\s+(\d+\.\d+\.\d+\.\d+)", line)
                if mask_match:
                    try:
                        prefix = ipaddress.ip_network(
                            f"{pending_ip}/{mask_match.group(1)}", strict=False
                        ).prefixlen
                    except ValueError:
                        prefix = 24
                    items.append((current, pending_ip, prefix))
                    pending_ip = None
    return _clean_interfaces(items)


def _macos_interfaces():
    result = _run(["ifconfig"], timeout=6)
    items = []
    if result is None:
        return items
    current = "macOS"
    for line in result.stdout.splitlines():
        if line and not line.startswith((" ", "\t")) and ":" in line:
            current = line.split(":", 1)[0]
        match = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", line)
        if match and "netmask" in line:
            mask_match = re.search(r"netmask\s+(0x[0-9a-fA-F]+)", line)
            prefix = 24
            if mask_match:
                try:
                    prefix = bin(int(mask_match.group(1), 16)).count("1")
                except ValueError:
                    prefix = 24
            items.append((current, match.group(1), prefix))
    return _clean_interfaces(items)


def get_interfaces():
    """Devuelve las interfaces IPv4 activas con su subred real."""
    if IS_WINDOWS:
        result = _windows_interfaces()
    elif IS_MACOS:
        result = _macos_interfaces()
    else:
        result = _linux_interfaces()
    if result:
        return result

    # Ultimo recurso multiplataforma: nombres + resolucion del hostname.
    items = []
    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        addresses = []
    for index, entry in enumerate(addresses):
        ip = entry[4][0]
        items.append((f"Interfaz {index + 1}", ip, 24))
    return _clean_interfaces(items)


def get_default_interface(interfaces=None):
    """Nombre de la interfaz usada por la ruta predeterminada."""
    interfaces = interfaces or get_interfaces()
    local_ip = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 80))
            local_ip = sock.getsockname()[0]
    except OSError:
        local_ip = None

    if local_ip:
        for interface in interfaces:
            if interface.ip == local_ip:
                return interface.name

    # Respaldo: ruta predeterminada del sistema.
    if not IS_WINDOWS:
        result = _run(["ip", "-4", "route", "show", "default"], timeout=5)
        if result is not None:
            for line in result.stdout.splitlines():
                parts = line.split()
                if "dev" in parts:
                    index = parts.index("dev")
                    if index + 1 < len(parts):
                        return parts[index + 1]
    else:
        result = _run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "(Get-NetRoute -DestinationPrefix 0.0.0.0/0 |"
                " Sort-Object RouteMetric | Select-Object -First 1).InterfaceAlias",
            ],
            timeout=8,
        )
        if result is not None and result.returncode == 0:
            name = result.stdout.strip()
            if name:
                return name

    return interfaces[0].name if interfaces else None


def get_interface_by_name(name, interfaces=None):
    interfaces = interfaces or get_interfaces()
    for interface in interfaces:
        if interface.name == name:
            return interface
    return None


def get_arp_table():
    """Tabla ARP/vecinos: IP -> MAC. Solo lectura de la cache del sistema."""
    table = {}
    commands = []
    if IS_WINDOWS:
        commands.append(["arp", "-a"])
    else:
        commands.append(["ip", "neigh", "show"])
        commands.append(["arp", "-an"])

    for command in commands:
        result = _run(command, timeout=6)
        if result is None:
            continue
        for line in result.stdout.splitlines():
            if "incomplete" in line.casefold() or "failed" in line.casefold():
                continue
            ip_match = _IPV4_RE.search(line)
            mac_match = _MAC_RE.search(line)
            if ip_match and mac_match:
                ip = ip_match.group(1)
                try:
                    if ipaddress.ip_address(ip).is_multicast:
                        continue
                except ValueError:
                    continue
                table[ip] = mac_match.group(1).replace("-", ":").upper()
        if table:
            break
    return table


def reverse_lookup(ip, timeout=0.45):
    """Resolver inverso con limite de tiempo, sin bloquear el escaneo."""
    if not ip:
        return ""

    def resolve():
        try:
            host, _, _ = socket.gethostbyaddr(ip)
            return host
        except (OSError, UnicodeError):
            return ""

    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="reverse-dns")
    try:
        future = executor.submit(resolve)
        return future.result(timeout=timeout) or ""
    except Exception:
        return ""
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def port_open(ip, port, timeout=0.25):
    try:
        with socket.create_connection((ip, int(port)), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def scan_hosts(
    interface: Interface,
    ports,
    timeout=0.25,
    workers=128,
    progress=None,
    cancel_event: threading.Event | None = None,
):
    """
    Escanea los hosts de la subred buscando los puertos indicados.

    Devuelve una lista de diccionarios ``{"ip", "ports"}`` con los hosts que
    tienen al menos un puerto abierto. ``progress(done, total)`` se invoca
    desde el hilo de trabajo.
    """
    ports = [int(port) for port in dict.fromkeys(ports) if port]
    hosts = interface.hosts()
    total = max(1, len(hosts))
    results = []
    if not ports or not hosts:
        return results

    def probe(ip):
        if cancel_event is not None and cancel_event.is_set():
            return None
        open_ports = [port for port in ports if port_open(ip, port, timeout=timeout)]
        if open_ports:
            return {"ip": ip, "ports": open_ports}
        return None

    done = 0
    with ThreadPoolExecutor(max_workers=min(workers, max(8, len(hosts)))) as executor:
        futures = {executor.submit(probe, ip): ip for ip in hosts}
        for future in as_completed(futures):
            done += 1
            if cancel_event is not None and cancel_event.is_set():
                break
            try:
                result = future.result()
            except Exception:
                result = None
            if result:
                results.append(result)
            if progress is not None:
                try:
                    progress(done, total)
                except Exception:
                    pass

    if cancel_event is not None and cancel_event.is_set():
        for future in futures:
            future.cancel()

    return sorted(results, key=lambda item: ipaddress.ip_address(item["ip"]))

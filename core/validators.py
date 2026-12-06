#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Validacion y normalizacion de direcciones ADB."""

from __future__ import annotations

import ipaddress
import re

_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,252}$")


def valid_port(value) -> bool:
    try:
        port = int(str(value).strip())
    except (TypeError, ValueError):
        return False
    return 1 <= port <= 65535


def valid_ip(value) -> bool:
    try:
        ipaddress.ip_address(str(value).strip())
        return True
    except (AttributeError, ValueError):
        return False


def valid_host(value) -> bool:
    """Acepta IPv4, IPv6 o un nombre de host razonable."""
    value = str(value).strip()
    if not value:
        return False
    if valid_ip(value):
        return True
    return bool(_HOSTNAME_RE.match(value))


def valid_pairing_code(value) -> bool:
    value = str(value).strip()
    return bool(value) and 3 <= len(value) <= 32 and value.isalnum()


def normalize_endpoint(host, port=None) -> str:
    """Construye ``host:port`` soportando IPv6 entre corchetes."""
    host = str(host).strip()
    if not host:
        raise ValueError("Introduce una direccion IP valida.")
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if host.count(":") >= 2 and not host.startswith("["):
        host = f"[{host}]"
    if port is None:
        return host
    port = int(port)
    if not 1 <= port <= 65535:
        raise ValueError("Introduce un puerto valido.")
    return f"{host}:{port}"


def split_endpoint(value):
    """Divide ``host:port`` en (host, puerto). Devuelve puerto None si falta."""
    value = str(value).strip()
    if value.startswith("["):
        end = value.find("]")
        if end == -1:
            return value, None
        host = value[1:end]
        tail = value[end + 1 :]
        if tail.startswith(":") and tail[1:].isdigit():
            return host, int(tail[1:])
        return host, None
    if value.count(":") == 1:
        host, port = value.rsplit(":", 1)
        if port.isdigit():
            return host, int(port)
    return value, None

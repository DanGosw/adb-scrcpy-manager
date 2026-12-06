#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Capa ADB robusta para depuracion inalambrica.

Incluye:
  * Deteccion de servicios mDNS (``adb mdns services``) para obtener el puerto
    TLS real de conexion, que es distinto del puerto de emparejamiento.
  * Recuperacion automatica del error "failed to read state: Success"
    reiniciando el servidor ADB y reintentando la conexion.
  * Espera activa a que el dispositivo pase a estado ``device``.
  * Compatibilidad con dispositivos antiguos (``adb tcpip 5555``).
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import subprocess
import threading
import time
from dataclasses import dataclass, field

from core.i18n import t
from core.validators import normalize_endpoint, split_endpoint

IS_WINDOWS = os.name == "nt"
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_FAILURE_MARKERS = (
    "cannot connect",
    "failed to connect",
    "unable to connect",
    "connection refused",
    "failed to authenticate",
    "no route to host",
    "timed out",
    "timeout",
    "connection reset",
    "protocol fault",
    "failed to read state",
    "could not read status",
    "error:",
)
_GLITCH_MARKERS = (
    "failed to read state",
    "could not read status",
    "protocol fault",
    "connection reset",
    "daemon not running",
    "server didn't ack",
    "adb server version",
)
_SUCCESS_MARKERS = (
    "connected to",
    "already connected",
)


class ADBError(RuntimeError):
    """Error de ADB con mensaje corto, pista accionable y salida tecnica."""

    def __init__(self, message, hint="", details=""):
        self.message = message
        self.hint = hint
        self.details = details
        parts = [message]
        if details:
            parts.append(details)
        if hint:
            parts.append(hint)
        super().__init__("\n\n".join(part for part in parts if part))

    @property
    def short(self):
        return self.message


@dataclass
class CommandResult:
    stdout: str
    stderr: str
    returncode: int

    @property
    def combined(self):
        return "\n".join(part for part in (self.stdout.strip(), self.stderr.strip()) if part)


@dataclass
class AdbDevice:
    serial: str
    state: str
    properties: dict = field(default_factory=dict)
    raw: str = ""

    @property
    def is_tcp(self):
        return ":" in self.serial

    @property
    def ip(self):
        return split_endpoint(self.serial)[0]

    @property
    def port(self):
        return split_endpoint(self.serial)[1]

    @property
    def model(self):
        return (
            self.properties.get("model")
            or self.properties.get("device")
            or ""
        ).replace("_", " ")

    @property
    def connected(self):
        return self.state == "device"

    @property
    def display_name(self):
        return self.model or self.serial


@dataclass
class MdnsService:
    name: str
    service: str
    host: str
    port: int

    @property
    def kind(self):
        lowered = self.service.casefold()
        if "pairing" in lowered:
            return "pairing"
        if "connect" in lowered:
            return "connect"
        return "legacy"

    @property
    def address(self):
        return f"{self.host}:{self.port}"


class ADBManager:
    def __init__(self, adb_path=None, logger=None):
        self.adb_path = adb_path
        self._logger = logger
        self._lock = threading.RLock()

    # ------------------------------------------------------
    # Infraestructura
    # ------------------------------------------------------

    def set_path(self, adb_path):
        self.adb_path = adb_path

    def set_logger(self, logger):
        self._logger = logger

    def _log(self, message):
        if not self._logger:
            return
        try:
            self._logger(message)
        except Exception:
            pass

    def require_adb(self):
        if not self.adb_path:
            raise ADBError(
                t("No se encontro ADB."),
                hint=t(
                    "Coloca adb (adb.exe en Windows) en la carpeta tools junto a la aplicacion."
                ),
            )
        return self.adb_path

    def run(
        self,
        arguments,
        timeout=30,
        check=False,
        env_extra=None,
        stdin=None,
        quiet=False,
    ) -> CommandResult:
        with self._lock:
            command = [self.require_adb()] + [str(argument) for argument in arguments]
            options = {}
            if IS_WINDOWS:
                options["creationflags"] = _CREATE_NO_WINDOW
            env = None
            if env_extra:
                env = os.environ.copy()
                env.update({str(key): str(value) for key, value in env_extra.items()})
            if not quiet:
                self._log("adb " + " ".join(str(argument) for argument in arguments))
            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                    check=False,
                    input=stdin,
                    env=env,
                    **options,
                )
            except subprocess.TimeoutExpired as error:
                raise ADBError(
                    t("ADB supero el limite de {seconds} segundos.", seconds=timeout),
                    hint=t(
                        "Comprueba la conexion de red o reinicia el servidor ADB."
                    ),
                ) from error
            except OSError as error:
                raise ADBError(
                    t("No se pudo ejecutar ADB: {error}", error=error),
                    hint=t(
                        "Verifica la ruta de ADB en Ajustes > Herramientas."
                    ),
                ) from error

            output = result.stdout or ""
            error = result.stderr or ""
            if error.strip():
                if not quiet:
                    self._log(error.strip())
            if output.strip() and arguments and arguments[0] != "start-server":
                if not quiet:
                    self._log(output.strip())
            response = CommandResult(output.strip(), error.strip(), result.returncode)
            if check and result.returncode != 0:
                raise ADBError(
                    t("ADB devolvio un error."),
                    details=response.combined,
                )
            return response

    # ------------------------------------------------------
    # Servidor
    # ------------------------------------------------------

    def version(self):
        result = self.run(["version"], timeout=10)
        lines = result.combined.splitlines()
        return lines[0].strip() if lines else "ADB"

    def start_server(self):
        result = self.run(["start-server"], timeout=30)
        return result.combined

    def kill_server(self):
        result = self.run(["kill-server"], timeout=20)
        return result.combined

    def restart_server(self):
        self._log(t("Restaurando servidor ADB"))
        try:
            self.kill_server()
        except ADBError:
            pass
        time.sleep(0.4)
        self.start_server()
        time.sleep(0.8)
        return True

    # ------------------------------------------------------
    # Dispositivos
    # ------------------------------------------------------

    @staticmethod
    def parse_devices(output: str):
        devices = []
        for raw_line in (output or "").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith(("*", "adb server", "List of devices", "error:", "ERROR")):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            serial = parts[0]
            rest = line[len(serial):].strip()
            if rest.casefold().startswith("no permissions"):
                state = "no permissions"
                rest = rest[len("no permissions"):].strip()
            else:
                state = parts[1]
                rest = rest[len(state):].strip()
            properties = {}
            for token in rest.split():
                if ":" in token:
                    key, value = token.split(":", 1)
                    properties[key] = value
            devices.append(
                AdbDevice(
                    serial=serial,
                    state=state,
                    properties=properties,
                    raw=line,
                )
            )
        return devices

    def devices(self, long_format=True, quiet=False):
        result = self.run(
            ["devices", "-l"] if long_format else ["devices"],
            timeout=25,
            quiet=quiet,
        )
        if result.returncode != 0 and not result.stdout.strip():
            raise ADBError(
                t("No se pudo leer la lista de dispositivos ADB."),
                details=result.combined,
                hint=t("Reinicia el servidor ADB y vuelve a intentarlo."),
            )
        return self.parse_devices(result.combined)

    def get_connected_devices(self, quiet=True):
        return {
            device.serial: device
            for device in self.devices(quiet=quiet)
            if device.connected
        }

    def get_device(self, serial, quiet=True):
        for device in self.devices(quiet=quiet):
            if device.serial == serial:
                return device
        return None

    def get_device_state(self, serial):
        try:
            device = self.get_device(serial)
        except ADBError:
            return None
        return device.state if device else None

    def is_connected(self, serial):
        try:
            device = self.get_device(serial)
        except ADBError:
            return False
        return bool(device and device.connected)

    def wait_for_state(self, serial, timeout=8):
        deadline = time.monotonic() + timeout
        last_state = None
        while time.monotonic() < deadline:
            last_state = self.get_device_state(serial)
            if last_state == "device":
                return last_state
            if last_state in {"unauthorized", "authorizing", "no permissions"}:
                return last_state
            time.sleep(0.5)
        return last_state

    # ------------------------------------------------------
    # mDNS
    # ------------------------------------------------------

    def mdns_check(self):
        """Devuelve (disponible, texto). Prueba el backend openscreen si hace falta."""
        attempts = [None]
        if IS_WINDOWS:
            attempts.append({"ADB_MDNS_OPENSCREEN": "1"})
        last = ""
        for env_extra in attempts:
            try:
                result = self.run(
                    ["mdns", "check"],
                    timeout=15,
                    env_extra=env_extra,
                )
                last = result.combined
            except ADBError as error:
                last = str(error)
            lowered = last.casefold()
            if "mdns daemon version" in lowered or "discovery" in lowered:
                if "error" not in lowered and "unavailable" not in lowered:
                    return True, last
        return False, last

    def mdns_services(self):
        """Lista los servicios ``_adb-tls-connect`` y ``_adb-tls-pairing``."""
        attempts = [None]
        if IS_WINDOWS:
            attempts.append({"ADB_MDNS_OPENSCREEN": "1"})
        output = ""
        for env_extra in attempts:
            try:
                result = self.run(
                    ["mdns", "services"],
                    timeout=15,
                    env_extra=env_extra,
                )
                output = result.combined
                if "list of discovered" in output.casefold():
                    break
            except ADBError as error:
                output = str(error)
        services = []
        for raw_line in output.splitlines():
            line = raw_line.strip()
            if not line or line.casefold().startswith(
                ("list of", "error", "warning", "*")
            ):
                continue
            parts = line.split()
            if len(parts) < 3:
                continue
            name, service, address = parts[0], parts[1], parts[-1]
            service = service.rstrip(".")
            host, port = self._parse_mdns_address(address)
            if not host or not port:
                continue
            services.append(
                MdnsService(name=name, service=service, host=host, port=port)
            )

        unique = {}
        for item in services:
            unique[(item.host, item.port, item.service)] = item
        return sorted(
            unique.values(),
            key=lambda item: (item.kind, item.host, item.port),
        )

    @staticmethod
    def _parse_mdns_address(address):
        address = address.strip().rstrip(".")
        if address.startswith("["):
            end = address.find("]")
            if end == -1:
                return "", None
            host = address[1:end]
            tail = address[end + 1:]
            if tail.startswith(":") and tail[1:].isdigit():
                return host, int(tail[1:])
            return "", None
        if ":" not in address:
            return "", None
        host, port = address.rsplit(":", 1)
        try:
            return host.strip("[]"), int(port)
        except ValueError:
            return "", None

    def find_connect_ports(self, ip, services=None):
        services = services if services is not None else self.mdns_services()
        ports = []
        for service in services:
            if service.kind in {"connect", "legacy"} and self._same_host(service.host, ip):
                ports.append(service.port)
        return list(dict.fromkeys(ports))

    @staticmethod
    def _same_host(first, second):
        try:
            return ipaddress.ip_address(first) == ipaddress.ip_address(second)
        except (ValueError, TypeError):
            return str(first).strip() == str(second).strip()

    # ------------------------------------------------------
    # Conexion
    # ------------------------------------------------------

    def connect(self, ip, port, timeout=25, auto_recover=True):
        target = normalize_endpoint(ip, port)
        last_output = ""
        recovered = False

        for attempt in range(3):
            try:
                result = self.run(["connect", target], timeout=timeout)
                output = result.combined
            except ADBError as error:
                output = str(error)
            last_output = output
            lowered = output.casefold()

            hard_failure = any(marker in lowered for marker in _FAILURE_MARKERS)
            glitch = any(marker in lowered for marker in _GLITCH_MARKERS)
            success_marker = (
                any(marker in lowered for marker in _SUCCESS_MARKERS)
                and "failed" not in lowered
                and "cannot" not in lowered
            )

            if glitch and not success_marker and auto_recover and not recovered:
                # Este es el caso "failed to read state: Success": el cliente
                # y el servidor ADB estan desincronizados. Reiniciar el
                # servidor con el binario correcto lo resuelve en la mayoria
                # de equipos.
                recovered = True
                self._log(t("Reintentando conexion"))
                self.restart_server()
                time.sleep(1.0)
                continue

            if hard_failure and not success_marker:
                # Un reintento tras un fallo duro puede resolver daemons
                # colgados o conexiones TLS a medio abrir.
                if attempt == 0:
                    time.sleep(0.6)
                    continue
                raise self._connection_error(target, output)

            # Salida sin marcador claro: comprobamos el estado real.
            state = self.wait_for_state(target, timeout=7)
            if state == "device":
                return {
                    "target": target,
                    "state": state,
                    "output": output,
                    "recovered": recovered,
                }
            if state in {"unauthorized", "authorizing", "no permissions"}:
                raise ADBError(
                    t("Dispositivo no autorizado"),
                    hint=t(
                        "Debes aceptar la solicitud de depuracion USB en el movil."
                    ),
                    details=output,
                )
            if state == "offline":
                try:
                    self.run(["disconnect", target], timeout=15)
                except ADBError:
                    pass
                time.sleep(0.5)
                if attempt == 0:
                    continue

            if success_marker and attempt == 0:
                time.sleep(0.8)
                continue

            last_output = output or f"{t('Estado')}: {state or t('Desconocido')}"

        raise self._connection_error(target, last_output)

    def _connection_error(self, target, output):
        lowered = (output or "").casefold()
        hint_parts = []
        if "failed to read state" in lowered or "could not read status" in lowered:
            hint_parts.append(t("Reinicia el servidor ADB y vuelve a intentarlo."))
        if "refused" in lowered:
            hint_parts.append(t("Usa el puerto de conexion, no el de emparejamiento."))
            hint_parts.append(t("Habilita la depuracion inalambrica o introduce el puerto manualmente."))
        if "authenticate" in lowered or "unauthorized" in lowered:
            hint_parts.append(t("Empareja el dispositivo con su codigo antes de conectar."))
        if "timed out" in lowered or "timeout" in lowered or "route" in lowered:
            hint_parts.append(t("Comprueba que el movil y el PC estan en la misma red y sin VPN."))
        if "protocol fault" in lowered or "reset" in lowered:
            hint_parts.append(t("Otro programa puede estar usando el puerto 5037."))
        if not hint_parts:
            hint_parts.append(t("Comprueba que el movil y el PC estan en la misma red y sin VPN."))
            hint_parts.append(t("Reinicia el servidor ADB y vuelve a intentarlo."))
        return ADBError(
            t("No se pudo conectar con {target}", target=target),
            hint="\n".join(dict.fromkeys(hint_parts)),
            details=output,
        )

    def connect_auto(self, ip, port=None, timeout=25):
        """
        Conecta probando el puerto indicado, los puertos mDNS y 5555.

        Es clave para Android 11+: el puerto de conexion cambia y no coincide
        con el de emparejamiento. mDNS lo publica como _adb-tls-connect._tcp.
        """
        candidates = []
        if port:
            candidates.append(int(port))

        services = []
        try:
            services = self.mdns_services()
        except ADBError:
            pass
        candidates.extend(self.find_connect_ports(ip, services))
        candidates.append(5555)
        candidates = list(dict.fromkeys(candidate for candidate in candidates if candidate))

        errors = []
        for candidate in candidates:
            try:
                result = self.connect(ip, candidate, timeout=timeout)
                result["attempted_ports"] = candidates
                return result
            except ADBError as error:
                errors.append(f"{candidate}: {error.message}")

        raise ADBError(
            t("No se pudo conectar con {ip}", ip=ip),
            hint=(
                t("Usa el puerto de conexion, no el de emparejamiento.")
                + "\n"
                + t("Comprueba que el movil y el PC estan en la misma red y sin VPN.")
            ),
            details="\n".join(errors),
        )

    def disconnect(self, ip, port=None):
        target = normalize_endpoint(ip, port) if port else str(ip).strip()
        result = self.run(["disconnect", target], timeout=20)
        return result.combined

    def disconnect_all(self):
        return self.run(["disconnect"], timeout=20).combined

    # ------------------------------------------------------
    # Emparejamiento
    # ------------------------------------------------------

    def pair(self, ip, port, code, timeout=60):
        target = normalize_endpoint(ip, port)
        result = self.run(["pair", target, str(code).strip()], timeout=timeout)
        output = result.combined
        lowered = output.casefold()
        success = (
            "successfully paired" in lowered
            or "already paired" in lowered
            or "paired to" in lowered
        )
        if not success or any(
            marker in lowered
            for marker in ("failed to pair", "could not pair", "unable to pair")
        ):
            hint = t(
                "Introduce el codigo que muestra Android en Opciones de desarrollador > Depuracion inalambrica."
            )
            if "incorrect" in lowered or "invalid" in lowered or "wrong" in lowered:
                hint = t("El codigo de emparejamiento no es correcto o ha caducado.")
            elif "refused" in lowered:
                hint = t("Usa el puerto que aparece en la pantalla de emparejamiento.")
            elif "timeout" in lowered or "timed out" in lowered:
                hint = t("Comprueba que el movil y el PC estan en la misma red y sin VPN.")
            raise ADBError(
                t("No se pudo emparejar con {target}", target=target),
                hint=hint,
                details=output,
            )

        services = []
        try:
            services = self.mdns_services()
        except ADBError:
            pass
        endpoints = self.find_connect_ports(ip, services)
        return {
            "target": target,
            "output": output,
            "connect_ports": endpoints,
            "services": services,
        }

    # ------------------------------------------------------
    # Utilidades de dispositivo
    # ------------------------------------------------------

    def device_ip(self, serial):
        candidates = [
            ["-s", serial, "shell", "ip", "-f", "inet", "addr", "show", "wlan0"],
            ["-s", serial, "shell", "ip", "-f", "inet", "addr", "show"],
            ["-s", serial, "shell", "ip", "route", "get", "8.8.8.8"],
        ]
        for arguments in candidates:
            try:
                result = self.run(arguments, timeout=15)
            except ADBError:
                continue
            match = re.search(r"inet\s+(\d{1,3}(?:\.\d{1,3}){3})", result.combined)
            if not match:
                match = re.search(r"src\s+(\d{1,3}(?:\.\d{1,3}){3})", result.combined)
            if match:
                ip = match.group(1)
                try:
                    address = ipaddress.ip_address(ip)
                except ValueError:
                    continue
                if address.is_loopback or address.is_link_local:
                    continue
                return ip
        return None

    def enable_tcpip(self, serial, port=5555):
        result = self.run(
            ["-s", serial, "tcpip", str(int(port))],
            timeout=40,
        )
        output = result.combined
        if "restarting" not in output.casefold() and "tcp mode" not in output.casefold():
            raise ADBError(
                t("No se pudo activar el modo inalambrico."),
                details=output,
                hint=t("Conecta el movil por USB y acepta la autorizacion."),
            )
        time.sleep(1.2)
        ip = self.device_ip(serial)
        return {"ip": ip, "port": int(port), "output": output}

    def getprop(self, serial, prop):
        result = self.run(
            ["-s", serial, "shell", "getprop", prop],
            timeout=12,
        )
        return result.combined.strip()

    # ------------------------------------------------------
    # Diagnostico
    # ------------------------------------------------------

    def diagnostics(self):
        report = {
            "adb_path": self.adb_path,
            "version": "",
            "mdns_ok": False,
            "mdns_text": "",
            "services": [],
            "devices": [],
            "server": "",
        }
        try:
            report["version"] = self.version()
        except ADBError as error:
            report["version"] = error.message
        try:
            report["devices"] = [
                f"{device.serial}\t{device.state}" for device in self.devices()
            ]
        except ADBError as error:
            report["server"] = error.message
        try:
            report["mdns_ok"], report["mdns_text"] = self.mdns_check()
        except ADBError as error:
            report["mdns_text"] = error.message
        try:
            report["services"] = [
                f"{service.name}\t{service.service}\t{service.address}"
                for service in self.mdns_services()
            ]
        except ADBError:
            pass
        return report

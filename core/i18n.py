#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Traduccion ligera sin dependencias externas.

El espanol es el idioma de referencia: las cadenas de la interfaz se escriben
en espanol y ``t()`` devuelve su traduccion cuando el idioma activo es ingles.
Si una cadena no tiene traduccion se devuelve tal cual, de modo que nunca se
rompe la interfaz por una clave ausente.
"""

from __future__ import annotations

LANGUAGES = {
    "es": "Espanol",
    "en": "English",
}

_current = {"language": "es"}

# Cadenas en espanol -> traduccion al ingles.
_EN = {
    # Navegacion
    "Resumen": "Overview",
    "Escanear red": "Scan network",
    "Dispositivos": "Devices",
    "Registro": "Activity log",
    "Ajustes": "Settings",
    "ESPACIO DE TRABAJO": "WORKSPACE",
    "CONFIGURACION": "CONFIGURATION",
    "Android device management": "Android device management",
    "Estado general del sistema": "System overview",

    # Generales
    "Preparado": "Ready",
    "Procesando...": "Working...",
    "Operacion completada": "Operation completed",
    "Error en la operacion": "Operation failed",
    "Cancelado": "Cancelled",
    "Actualizar": "Refresh",
    "Guardar": "Save",
    "Guardado": "Saved",
    "Cancelar": "Cancel",
    "Conectar": "Connect",
    "Desconectar": "Disconnect",
    "Reconectar": "Reconnect",
    "Renombrar": "Rename",
    "Eliminar": "Delete",
    "Copiar": "Copy",
    "Limpiar": "Clear",
    "Exportar": "Export",
    "Cerrar": "Close",
    "Continuar": "Continue",
    "Disponible": "Available",
    "No encontrado": "Not found",
    "Desconocido": "Unknown",
    "Ninguno": "None",
    "Ninguna": "None",
    "Cargando...": "Loading...",
    "Listo": "Ready",
    "Activo": "Active",
    "Inactivo": "Inactive",
    "Si": "Yes",
    "No": "No",
    "Todo": "All",

    # Marca / cabecera
    "Gestion inalambrica de Android": "Wireless Android management",
    "Version {version}": "Version {version}",

    # Dashboard
    "Bienvenido de nuevo": "Welcome back",
    "Conecta, refleja y administra tus dispositivos Android sin cables.":
        "Connect, mirror and manage your Android devices without cables.",
    "Control total, sin cables": "Full control, without cables",
    "ADB inalambrico, scrcpy y diagnostico en un solo lugar.":
        "Wireless ADB, scrcpy and diagnostics in one place.",
    "Abrir escaneo": "Open scan",
    "Ver dispositivos": "View devices",
    "Android Debug Bridge": "Android Debug Bridge",
    "Dispositivos guardados": "Saved devices",
    "Conectados ahora": "Connected now",
    "Dispositivos conectados": "Connected devices",
    "No hay dispositivos conectados": "No devices connected",
    "Conecta un dispositivo para verlo aqui, o inicia un escaneo de red.":
        "Connect a device to see it here, or start a network scan.",
    "Acciones rapidas": "Quick actions",
    "Diagnostico": "Diagnostics",
    "Reiniciar servidor ADB": "Restart ADB server",
    "Comprobar mDNS": "Check mDNS",
    "Actualizar dispositivos": "Refresh devices",
    "Ver registro": "View log",
    "Estado del sistema": "System status",
    "Todo listo": "All set",
    "Requiere atencion": "Needs attention",
    "Escanea o conecta un dispositivo para comenzar.":
        "Scan or connect a device to get started.",
    "Nivel": "Level",

    # Escaneo
    "Descubre dispositivos Android en tu red local y conectalos en segundos.":
        "Discover Android devices on your local network and connect in seconds.",
    "Red local": "Local network",
    "Selecciona la interfaz de red que se usara para descubrir dispositivos.":
        "Choose the network interface used to discover devices.",
    "Interfaz de red": "Network interface",
    "Escaneando red...": "Scanning network...",
    "Busqueda completada": "Search finished",
    "Detener": "Stop",
    "Dispositivos encontrados": "Discovered devices",
    "Haz doble clic en un resultado para rellenar los datos de conexion.":
        "Double-click a result to fill in the connection details.",
    "No se han encontrado dispositivos": "No devices found",
    "Inicia un escaneo o usa el emparejamiento manual.":
        "Start a scan or use manual pairing.",
    "Dispositivo": "Device",
    "Direccion IP": "IP address",
    "Puerto": "Port",
    "Origen": "Source",
    "Estado": "Status",
    "Depuracion inalambrica": "Wireless debugging",
    "Red": "Network",
    "Emparejamiento ADB": "ADB pairing",
    "Introduce el codigo que muestra Android en Opciones de desarrollador > Depuracion inalambrica.":
        "Enter the code shown by Android in Developer options > Wireless debugging.",
    "Emparejar dispositivo": "Pair device",
    "Emparejando...": "Pairing...",
    "Codigo de emparejamiento": "Pairing code",
    "Puerto de emparejamiento": "Pairing port",
    "Conexion ADB": "ADB connection",
    "Conecta con un dispositivo ya emparejado. El puerto se detecta automaticamente.":
        "Connect to a paired device. The port is detected automatically.",
    "Puerto de conexion": "Connection port",
    "Detectar automaticamente": "Detect automatically",
    "Conectar + scrcpy": "Connect + scrcpy",
    "Conectando...": "Connecting...",
    "Guardar dispositivo": "Save device",
    "Almacena la IP y el puerto para reconectar mas tarde.":
        "Store the IP and port to reconnect later.",
    "Nombre del dispositivo": "Device name",
    "Se guarda la IP y el puerto. El codigo de emparejamiento nunca se almacena.":
        "The IP and port are stored. The pairing code is never saved.",
    "Como conectar paso a paso": "How to connect, step by step",
    "1. En el movil: Ajustes > Opciones de desarrollador > Depuracion inalambrica.\n"
    "2. Pulsa 'Emparejar dispositivo con codigo' y copia la IP, el puerto y el codigo.\n"
    "3. Introduce esos datos arriba y pulsa Emparejar. La app detecta sola el puerto de conexion.":
        "1. On the phone: Settings > Developer options > Wireless debugging.\n"
        "2. Tap 'Pair device with pairing code' and copy the IP, port and code.\n"
        "3. Enter them above and press Pair. The app finds the connection port automatically.",
    "Si la conexion falla, reinicia el servidor ADB o comprueba que el movil y el PC esten en la misma red (sin VPN).":
        "If the connection fails, restart the ADB server or make sure the phone and PC share the same network (no VPN).",
    "Usar seleccion": "Use selection",
    "Conectar seleccionado": "Connect selected",
    "Activar inalambrico por USB": "Enable wireless over USB",
    "Conecta el movil por USB para activar el modo inalambrico.":
        "Connect the phone over USB to enable wireless mode.",
    "Escaneo": "Scan",
    "Emparejar": "Pair",
    "Conexion": "Connection",

    # Dispositivos
    "Administra tus dispositivos guardados y las conexiones ADB activas.":
        "Manage your saved devices and active ADB connections.",
    "Selecciona un dispositivo para administrar su conexion.":
        "Select a device to manage its connection.",
    "Haz doble clic en una fila para conectar y abrir scrcpy.":
        "Double-click a row to connect and open scrcpy.",
    "No hay dispositivos guardados": "No saved devices",
    "Guarda un dispositivo desde el escaneo para reutilizarlo.":
        "Save a device from the scan page to reuse it.",
    "Acciones": "Actions",
    "Abrir scrcpy": "Open scrcpy",
    "Iniciar scrcpy": "Start scrcpy",
    "Listar dispositivos ADB": "List ADB devices",
    "Ultima vez": "Last seen",
    "Nunca": "Never",
    "Selecciona una fila para usar las acciones.":
        "Select a row to use the actions.",
    "Informacion": "Information",
    "Estas herramientas usan la IP y el puerto seleccionados. Tambien puedes reconectar un dispositivo guardado.":
        "These tools use the selected IP and port. You can also reconnect a saved device.",
    "Conexiones activas": "Active connections",
    "Serie / Direccion": "Serial / Address",
    "Modelo": "Model",
    "Acciones de conexion": "Connection actions",

    # Registro
    "Historial de operaciones y diagnostico.": "Operation and diagnostic history.",
    "Consola de actividad": "Activity console",
    "Mensajes del sistema, conexiones y operaciones ADB.":
        "System messages, connections and ADB operations.",
    "Autoscroll": "Auto-scroll",
    "Filtrar": "Filter",
    "Todo el registro": "Whole log",
    "Solo errores": "Errors only",
    "Solo avisos": "Warnings only",
    "No hay mensajes que mostrar": "No messages to display",
    "El registro se ha copiado al portapapeles.":
        "The log has been copied to the clipboard.",
    "Registro exportado en:": "Log exported to:",
    "Registro limpiado.": "Log cleared.",

    # Ajustes
    "Configuracion y herramientas del sistema.": "System configuration and tools.",
    "Apariencia": "Appearance",
    "Idioma y tema visual de la aplicacion.":
        "Language and visual theme of the application.",
    "Idioma": "Language",
    "Tema": "Theme",
    "Oscuro": "Dark",
    "Claro": "Light",
    "Comportamiento": "Behavior",
    "Preferencias de conexion y escaneo.":
        "Connection and scanning preferences.",
    "Abrir scrcpy al conectar": "Open scrcpy when connecting",
    "Actualizar estado automaticamente": "Refresh status automatically",
    "Tiempo maximo de escaneo (s)": "Scan timeout (s)",
    "Argumentos extra de scrcpy": "Extra scrcpy arguments",
    "Ejemplo: --max-size=1280 --stay-awake":
        "Example: --max-size=1280 --stay-awake",
    "Herramientas": "Tools",
    "Rutas de ADB y scrcpy usadas por la aplicacion.":
        "ADB and scrcpy paths used by the application.",
    "Restablecer": "Reset",
    "Seleccionar...": "Browse...",
    "ADB y scrcpy se detectan automaticamente. Puedes elegir otra ubicacion si lo necesitas.":
        "ADB and scrcpy are detected automatically. You can choose another location if needed.",
    "Diagnostico y mantenimiento": "Diagnostics and maintenance",
    "Comprueba el servidor y la deteccion de servicios.":
        "Check the server and service discovery.",
    "Comprobar version de ADB": "Check ADB version",
    "Almacenamiento": "Storage",
    "Carpeta de configuracion": "Configuration folder",
    "Archivo de dispositivos": "Devices file",
    "Archivo de preferencias": "Preferences file",
    "Abrir carpeta": "Open folder",
    "Los codigos de emparejamiento nunca se almacenan.":
        "Pairing codes are never stored.",
    "Acerca de": "About",
    "Gestor de dispositivos Android con ADB y scrcpy. Funciona en Windows y Linux.":
        "Android device manager powered by ADB and scrcpy. Works on Windows and Linux.",
    "Interfaz con Python y Tkinter, sin dependencias externas de red.":
        "Built with Python and Tkinter, with no external network dependencies.",
    "Los cambios de idioma y tema se aplican al instante.":
        "Language and theme changes apply instantly.",

    # Mensajes / toasts
    "Dispositivo guardado": "Device saved",
    "Dispositivo eliminado": "Device removed",
    "Dispositivo renombrado": "Device renamed",
    "Conectado correctamente": "Connected successfully",
    "Desconectado": "Disconnected",
    "Emparejamiento completado": "Pairing completed",
    "Servidor ADB reiniciado": "ADB server restarted",
    "mDNS disponible": "mDNS available",
    "mDNS no disponible": "mDNS unavailable",
    "Version de ADB": "ADB version",
    "Escaneo cancelado": "Scan cancelled",
    "No se pudo guardar el dispositivo": "The device could not be saved",
    "No se pudo completar la operacion": "The operation could not be completed",
    "Selecciona un dispositivo guardado.": "Select a saved device.",
    "Selecciona un resultado del escaneo.": "Select a scan result.",
    "Introduce una direccion IP valida.": "Enter a valid IP address.",
    "Introduce un puerto valido.": "Enter a valid port.",
    "Introduce el codigo de emparejamiento.": "Enter the pairing code.",
    "Idioma actualizado": "Language updated",
    "Tema actualizado": "Theme updated",
    "Ajustes guardados": "Settings saved",
    "Espera a que termine la operacion actual.": "Wait for the current operation to finish.",
    "No hay una operacion en curso.": "There is no operation in progress.",
    "El dispositivo se ha conectado y scrcpy se esta abriendo.":
        "The device is connected and scrcpy is opening.",
    "Puerto detectado": "Port detected",
    "No se detecto el puerto": "Port not detected",
    "Habilita la depuracion inalambrica o introduce el puerto manualmente.":
        "Enable wireless debugging or enter the port manually.",
    "Conecta el movil por USB y acepta la autorizacion.":
        "Connect the phone over USB and accept the authorization.",
    "Modo inalambrico activado": "Wireless mode enabled",
    "Usa la IP que aparece arriba para conectarte.":
        "Use the IP shown above to connect.",
    "Operacion cancelada": "Operation cancelled",
    "No hay tareas en curso": "No tasks are running",
    "Cerrar aplicacion": "Close application",
    "Hay una operacion en ejecucion. ¿Deseas cerrar de todos modos?":
        "An operation is running. Close anyway?",
    "¿Eliminar {name}?": "Delete {name}?",
    "Nuevo nombre": "New name",
    "Renombrar dispositivo": "Rename device",
    "El nombre no puede estar vacio.": "The name cannot be empty.",

    # Diagnosticos ADB
    "Conectando con": "Connecting to",
    "Emparejando con": "Pairing with",
    "Dispositivo conectado": "Device connected",
    "Escaneando la red": "Scanning network",
    "Buscando servicios mDNS": "Looking for mDNS services",
    "Servicios mDNS detectados": "mDNS services detected",
    "Buscando dispositivos en la subred": "Scanning subnet for devices",
    "Escaneo finalizado": "Scan finished",
    "Restaurando servidor ADB": "Restarting ADB server",
    "Reintentando conexion": "Retrying connection",
    "El dispositivo no responde": "The device is not responding",
    "Dispositivo no autorizado": "Device unauthorized",
    "Debes aceptar la solicitud de depuracion USB en el movil.":
        "You must accept the USB debugging prompt on the phone.",
    "Emparejamiento requerido": "Pairing required",
    "Empareja el dispositivo con su codigo antes de conectar.":
        "Pair the device with its code before connecting.",
    "Usa el puerto de conexion, no el de emparejamiento.":
        "Use the connection port, not the pairing port.",
    "Reinicia el servidor ADB y vuelve a intentarlo.":
        "Restart the ADB server and try again.",
    "Comprueba que el movil y el PC estan en la misma red y sin VPN.":
        "Make sure the phone and PC are on the same network and no VPN is active.",
    "Otro programa puede estar usando el puerto 5037.":
        "Another program may be using port 5037.",

    # Ampliacion: estados y acciones
    "Conectado": "Connected",
    "Sin conexion": "Offline",
    "No autorizado": "Unauthorized",
    "Autorizando": "Authorizing",
    "Sin permisos": "No permissions",
    "Recovery": "Recovery",
    "Bootloader": "Bootloader",
    "Conexiones ADB activas en este equipo.":
        "Active ADB connections on this computer.",
    "Atajos a las operaciones mas frecuentes.":
        "Shortcuts to the most common operations.",
    "Tareas en curso: {count}": "{count} tasks running",
    "Detectando...": "Detecting...",
    "Detectando interfaces...": "Detecting interfaces...",
    "Actualizando...": "Refreshing...",
    "Actualizando dispositivos...": "Refreshing devices...",
    "Buscando...": "Searching...",
    "Escaneando...": "Scanning...",
    "Iniciando...": "Starting...",
    "Activando...": "Enabling...",
    "Reiniciando...": "Restarting...",
    "Comprobando...": "Checking...",
    "Desconectando...": "Disconnecting...",
    "Iniciando scrcpy...": "Starting scrcpy...",
    "Activando modo inalambrico...": "Enabling wireless mode...",
    "scrcpy iniciado": "scrcpy started",
    "scrcpy no pudo abrirse": "scrcpy could not start",
    "No se pudo obtener la IP del dispositivo.":
        "Could not get the device IP address.",
    "No se encontraron interfaces IPv4 activas.":
        "No active IPv4 interfaces were found.",
    "El dispositivo no esta conectado.": "The device is not connected.",
    "Conectalo primero desde Escanear red o Dispositivos.":
        "Connect it first from Scan network or Devices.",
    "Selecciona un dispositivo.": "Select a device.",
    "Selecciona un dispositivo conectado por USB.":
        "Select a device connected over USB.",
    "Selecciona una interfaz para comenzar.":
        "Select an interface to get started.",
    "Buscando servicios mDNS y dispositivos en la subred.":
        "Looking for mDNS services and devices on the subnet.",
    "Cancelando...": "Cancelling...",
    "La misma IP del movil en la red local.":
        "The phone's IP address on the local network.",
    "Aparece junto al codigo de 6 digitos.":
        "It appears next to the 6-digit code.",
    "Solo se usa para emparejar; nunca se almacena.":
        "Used only for pairing; it is never stored.",
    "Al emparejar, la app detecta el puerto de conexion y conecta automaticamente.":
        "After pairing, the app finds the connection port and connects automatically.",
    "Se rellena al elegir un resultado.": "Filled in when you pick a result.",
    "Vacio = deteccion automatica.": "Empty = automatic detection.",
    "Si lo dejas vacio se usara la direccion IP.":
        "If left empty, the IP address is used.",
    "Android 11 o superior.": "Android 11 or newer.",
    "Solo emparejamiento": "Pairing only",
    "Anadir dispositivo": "Add device",
    "Anadir manualmente": "Add manually",
    "Introduce la IP y el puerto de un dispositivo ya emparejado.":
        "Enter the IP and port of an already paired device.",
    "Nombre": "Name",
    "Normalmente 5555 o el que detecte la app.":
        "Usually 5555 or the port detected by the app.",
    "No hay dispositivos ADB detectados": "No ADB devices detected",
    "Conecta un dispositivo por USB o inicia un escaneo de red.":
        "Connect a device over USB or start a network scan.",
    "Selecciona una conexion para usar las acciones.":
        "Select a connection to use the actions.",
    "Activar inalambrico": "Enable wireless",
    "Eliminar dispositivo": "Delete device",
    "Tipo": "Type",
    "Los dispositivos guardados se reconectan con ADB y scrcpy. Si un puerto dejo de responder, vuelve a escanear la red o actualiza el puerto de conexion desde la pagina de escaneo.":
        "Saved devices reconnect through ADB and scrcpy. If a port stops responding, scan the network again or update the connection port from the scan page.",
    "Registro de operaciones": "Operation log",
    "Buscar en el registro": "Search the log",
    "Actividad": "Activity",
    "Depuracion": "Debug",
    "Mensajes": "Messages",
    "Errores": "Errors",
    "Avisos": "Warnings",
    "Correctos": "Successful",
    "Exportar registro": "Export log",
    "Copiar registro": "Copy log",
    "Limpiar registro": "Clear log",
    "No se pudo exportar el registro": "The log could not be exported",
    "Archivo de registro": "Log file",
    "Archivo de texto": "Text file",
    "Todos los archivos": "All files",
    "Seleccionar ADB": "Select ADB",
    "Seleccionar scrcpy": "Select scrcpy",
    "Restablecer rutas": "Reset paths",
    "Ruta de ADB actualizada": "ADB path updated",
    "Ruta de scrcpy actualizada": "scrcpy path updated",
    "Rutas restablecidas": "Paths reset",
    "Introduce un tiempo de escaneo valido.":
        "Enter a valid scan timeout.",
    "El tiempo debe estar entre 5 y 300 segundos.":
        "The timeout must be between 5 and 300 seconds.",
    "Ejecutar diagnostico": "Run diagnostics",
    "Resumen del entorno ADB y los servicios detectados.":
        "Summary of the ADB environment and discovered services.",
    "Servidor": "Server",
    "Servicios mDNS": "mDNS services",
    "Diagnostico copiado al portapapeles.":
        "Diagnostics copied to the clipboard.",
    "Ejecutable": "Executable",
    "Ruta de ADB": "ADB path",
    "Ruta de scrcpy": "scrcpy path",
    "Los interruptores se guardan automaticamente.":
        "Switches are saved automatically.",
    "Lanza la ventana del dispositivo automaticamente al conectar.":
        "Open the device window automatically after connecting.",
    "Comprueba las conexiones ADB cada pocos segundos.":
        "Check ADB connections every few seconds.",
    "Guardar preferencias": "Save preferences",

    # Mensajes del motor ADB
    "No se encontro ADB.": "ADB was not found.",
    "Coloca adb (adb.exe en Windows) en la carpeta tools junto a la aplicacion.":
        "Place adb (adb.exe on Windows) in the tools folder next to the application.",
    "ADB supero el limite de {seconds} segundos.":
        "ADB exceeded the {seconds}-second limit.",
    "Comprueba la conexion de red o reinicia el servidor ADB.":
        "Check the network connection or restart the ADB server.",
    "No se pudo ejecutar ADB: {error}": "ADB could not be started: {error}",
    "Verifica la ruta de ADB en Ajustes > Herramientas.":
        "Check the ADB path in Settings > Tools.",
    "ADB devolvio un error.": "ADB returned an error.",
    "No se pudo leer la lista de dispositivos ADB.":
        "The ADB device list could not be read.",
    "No se pudo conectar con {target}": "Could not connect to {target}",
    "No se pudo conectar con {ip}": "Could not connect to {ip}",
    "No se pudo emparejar con {target}": "Could not pair with {target}",
    "El codigo de emparejamiento no es correcto o ha caducado.":
        "The pairing code is incorrect or has expired.",
    "Usa el puerto que aparece en la pantalla de emparejamiento.":
        "Use the port shown on the pairing screen.",
    "No se pudo activar el modo inalambrico.":
        "Wireless mode could not be enabled.",
}

_TRANSLATIONS = {"en": _EN}


def set_language(language: str):
    language = str(language).strip().lower()
    if language not in LANGUAGES:
        language = "es"
    _current["language"] = language


def get_language():
    return _current["language"]


def t(text: str, **kwargs):
    """Traduce una cadena espanola y aplica formato si hace falta."""
    text = str(text)
    translated = text
    if _current["language"] != "es":
        translated = _TRANSLATIONS.get(_current["language"], {}).get(text, text)
    if kwargs:
        try:
            return translated.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return translated
    return translated

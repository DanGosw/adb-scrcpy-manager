# ADB Wireless Manager

Aplicación de escritorio para gestionar dispositivos Android con ADB inalámbrico y scrcpy, sin cables.

Interfaz en Python con CustomTkinter y tema oscuro/claro, soporte bilingüe (español/inglés), descubrimiento de dispositivos en la red (mDNS de ADB, sondeo TCP y caché ARP/vecinos) y tareas en segundo plano con cancelación, estados de carga (spinners, botones en estado de carga, barras de progreso) y toasts.

## Características

- **Conexión ADB confiable**: usa el puerto TLS real publicado en mDNS (`_adb-tls-connect._tcp`), no el puerto de emparejamiento. Si aparece el error `failed to read state: Success`, reinicia el servidor ADB y reintenta.
- **Descubrimiento sin dependencias externas**: servicios mDNS de ADB (`adb mdns services`), sondeo TCP de puertos (5555, puertos guardados) y caché ARP/vecinos. No usa Nmap ni psutil.
- **Emparejamiento por código** con detección automática del puerto de conexión tras emparejar.
- **scrcpy** con gestión de procesos (inicio/parada, registro con rotación, argumentos extra, modo "abrir al conectar").
- **Preferencias persistentes**: idioma, tema, auto-scrcpy, auto-refresh, timeout de escaneo, argumentos de scrcpy, rutas de adb/scrcpy y geometría de la ventana.
- **Registro** con historial, niveles, filtros, autoscroll, exportación e importación al portapapeles.
- Funciona en **Windows y Linux**. La distribución puede incluir binarios portables locales en `tools`; si no están, la aplicación busca `adb` y `scrcpy` en el PATH.

## Requisitos

- Python 3.10+ (solo para ejecutar desde fuente).
- Dependencias de interfaz: `pip install -r requirements.txt`.
- Binarios externos: `adb` y `scrcpy`. Para Windows: `adb.exe`, `scrcpy.exe`, sus DLLs y `scrcpy-server`. Para Linux: binarios ejecutables en `tools` o instalados en el PATH.

## Ejecución desde fuente

```powershell
python main.py
```

## Compilación Windows

Ejecuta `build_windows.bat` en esta carpeta. Genera el ejecutable en una carpeta `dist/build-*/ADBWirelessManager/` y copia la carpeta `tools` junto al ejecutable (adb, scrcpy y sus DLLs).

## Compilación Linux

```bash
bash build_linux.sh
```

## Estructura

- `main.py` — punto de entrada.
- `config/` — configuración y rutas de binarios.
- `core/` — capa ADB, escaneo, tareas, preferencias, registro, dispositivos, i18n, validadores y scrcpy.
- `ui/` — shell, barra lateral, temas, widgets personalizados, páginas.
- `tools/` — recursos gráficos y, opcionalmente, binarios portables locales (ignorados por Git).
- `ADBWirelessManager.spec`, `build_windows.bat`, `build_linux.sh` — build.

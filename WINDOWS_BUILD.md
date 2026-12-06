# ADB Wireless Manager — notas de compilación en Windows

## Build

1. Instala Python 3.10+ y asegúrate de que el launcher (`py`) está disponible.
2. Abre este directorio y ejecuta `build_windows.bat`.
3. El ejecutable se genera en `dist/ADBWirelessManager/ADBWirelessManager.exe`.
4. Mantén toda la carpeta `dist/ADBWirelessManager` (el EXE y la carpeta `tools`).

## Herramientas portables (solo adb y scrcpy)

Crea una carpeta `tools` junto a `main.py` y coloca allí el contenido completo de las distribuciones oficiales:

- Android SDK Platform-Tools (Windows): `adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll`.
- scrcpy para Windows: `scrcpy.exe`, `scrcpy-server`, y los DLLs del release (`SDL2.dll`, `avcodec-*.dll`, etc.).

No hace falta Nmap ni psutil: la aplicación no usa dependencias Python de red. El escaneo usa los servicios mDNS de ADB, sondeo TCP directo y la caché ARP/vecinos. La interfaz utiliza CustomTkinter, que `build_windows.bat` instala si falta.

## Datos del usuario

Dispositivos guardados y logs van en `%APPDATA%\ADBWirelessManager` (o `ADBWM_CONFIG_DIR`).

## Linux

- Compilación: `bash build_linux.sh`.
- scrcpy se busca en `~/Documents/scrcpy-linux-x86_64-v5.0.1`, luego en `tools`, luego en PATH.
- Escaneo: `ip`/`ifconfig` para interfaces, sondeo TCP de puertos abiertos y mDNS de ADB.

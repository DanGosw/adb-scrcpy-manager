# Compilar el instalador de Windows

1. Instala Node.js 20 o superior y Rust estable.
2. Instala Visual Studio Build Tools con **Desktop development with C++**.
3. Ejecuta `build_windows.bat` desde la raíz del proyecto.

El instalador NSIS se guarda en `installers/windows/`. En Linux, `bash build_linux.sh` genera paquetes en `installers/linux/`.

Desde **Ajustes → Herramientas**, elige `adb.exe` y `scrcpy.exe` si los instalaste fuera del PATH. Conserva los archivos de cada herramienta en su carpeta original.

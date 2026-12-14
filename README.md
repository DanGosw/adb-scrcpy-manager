# ADB Wireless Manager

Aplicación de escritorio para descubrir, emparejar y administrar dispositivos Android mediante ADB inalámbrico, con control remoto a través de scrcpy.

La versión 4 usa Tauri 2, Rust y React/TypeScript. La interfaz es responsive, funciona con teclado y adapta navegación y controles a ventanas estrechas. Los procesos ADB y scrcpy se ejecutan localmente; la aplicación no envía datos a un servicio remoto.

## Funciones

- Dispositivos ADB conectados y actualización periódica.
- Descubrimiento de servicios mDNS, emparejamiento con código y conexión manual.
- Equipos guardados en el directorio de configuración de la aplicación.
- Inicio de scrcpy, registro reciente de acciones, diagnóstico y temas claro/oscuro.
- Estados de espera y progreso, mensajes de error accionables, navegación móvil y scroll con soporte de movimiento reducido.

## Requisitos

- Node.js 20 o superior y Rust estable mediante rustup.
- ADB y scrcpy instalados en el `PATH`, o distribuidos junto a la aplicación en `tools/`.
- En Linux, WebKitGTK 4.1 y las dependencias de compilación del sistema.

### Linux (Debian/Ubuntu)

```bash
sudo apt install libwebkit2gtk-4.1-dev build-essential curl wget file libxdo-dev libssl-dev librsvg2-dev libayatana-appindicator3-dev
bash build_linux.sh
```

Los paquetes `.deb` y `.AppImage` quedan en `installers/linux/`.

### Windows

Instala Node.js 20+, Rust estable y Visual Studio Build Tools con el workload **Desktop development with C++**. Luego ejecuta `build_windows.bat`.

El instalador NSIS queda en `installers/windows/`.

### Desarrollo

```bash
npm ci
npm run tauri dev
```

## Compilaciones automáticas

GitHub Actions construye NSIS en Windows y paquetes `.deb` y `.AppImage` en Ubuntu por cada push a `main`. Descárgalos desde la pestaña **Actions** del repositorio.

## Datos locales

Los dispositivos guardados se escriben como `devices.json` dentro del directorio de configuración de Tauri. Los binarios de ADB/scrcpy son específicos de cada plataforma y no se incluyen en Git; puedes elegir sus ejecutables en **Ajustes → Herramientas**. Al restaurar la detección automática, la aplicación busca primero las herramientas portables y luego las del PATH.

## Estructura

- `src/` — interfaz React/TypeScript y estilos.
- `src-tauri/` — integración nativa Rust, comandos y empaquetado.
- `core/`, `ui/`, `main.py` — implementación Python anterior, conservada como referencia durante la migración.

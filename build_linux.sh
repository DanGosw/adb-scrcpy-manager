#!/usr/bin/env bash
# Compila ADB Wireless Manager en Linux y deja los binarios junto al ejecutable.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "==> Comprobando herramientas portables"
if [ ! -f tools/adb ]; then
  echo "[WARN] No se encontro tools/adb. La app usara el adb del PATH."
fi
if [ ! -f tools/scrcpy ]; then
  echo "[WARN] No se encontro tools/scrcpy. La app usara el scrcpy del PATH."
fi

"$PYTHON" -m pip install -r requirements.txt pyinstaller
"$PYTHON" -m PyInstaller --noconfirm --clean ADBWirelessManager.spec

OUT="dist/ADBWirelessManager/tools"
mkdir -p "$OUT"
if [ -d tools ]; then
  cp -a tools/. "$OUT"/
fi
for binary in adb scrcpy; do
  if [ -f "$OUT/$binary" ]; then
    chmod +x "$OUT/$binary"
  fi
done

for doc in README.md WINDOWS_BUILD.md; do
  if [ -f "$doc" ]; then
    cp "$doc" "dist/ADBWirelessManager/$doc"
  fi
done

echo
echo "Build completado: dist/ADBWirelessManager/ADBWirelessManager"
echo "La carpeta tools se copia junto al ejecutable."

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
command -v npm >/dev/null || { echo "Instala Node.js 20 o superior." >&2; exit 1; }
command -v cargo >/dev/null || { echo "Instala Rust con rustup." >&2; exit 1; }
if ! pkg-config --exists webkit2gtk-4.1; then
  echo "Falta WebKitGTK 4.1. En Debian/Ubuntu: sudo apt install libwebkit2gtk-4.1-dev build-essential curl wget file libxdo-dev libssl-dev librsvg2-dev libayatana-appindicator3-dev" >&2
  exit 1
fi
npm ci
npm run tauri build -- --bundles deb,appimage
echo "Instaladores Linux en src-tauri/target/release/bundle/"

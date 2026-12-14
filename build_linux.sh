#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# npm ci replaces node_modules and Tauri shares the bundle directory.
exec 9<.
if ! flock -n 9; then
  echo "Ya hay una compilación en curso en este proyecto. Espera a que termine." >&2
  exit 75
fi

# Prefer the project-local toolchain when installed without root access.
local_build="$PWD/.linux-build"
if [[ -x "$local_build/cargo/bin/cargo" ]]; then
  export CARGO_HOME="$local_build/cargo" RUSTUP_HOME="$local_build/rustup"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
if [[ -d "$local_build/sysroot/usr" ]]; then
  prefix="$local_build/sysroot/usr"
  lib="$prefix/lib/$(gcc -print-multiarch)"
  export PATH="$prefix/bin:$PATH"
  export PKG_CONFIG_PATH="$lib/pkgconfig:$prefix/share/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
  export LIBRARY_PATH="$lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
  export LD_LIBRARY_PATH="$lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-5}"
fi
command -v npm >/dev/null || { echo "Instala Node.js 20 o superior." >&2; exit 1; }
command -v cargo >/dev/null || { echo "Instala Rust con rustup." >&2; exit 1; }
if ! pkg-config --exists webkit2gtk-4.1; then
  echo "Falta WebKitGTK 4.1. En Debian/Ubuntu: sudo apt install libwebkit2gtk-4.1-dev build-essential curl wget file libxdo-dev libssl-dev librsvg2-dev libayatana-appindicator3-dev" >&2
  exit 1
fi
npm ci --prefer-offline --no-audit
npm run build:installers

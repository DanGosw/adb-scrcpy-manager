import { copyInstaller } from "./copy-installer.mjs";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdirSync, readdirSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const platforms = {
  win32: { folder: "windows", bundles: { nsis: ".exe" } },
  linux: { folder: "linux", bundles: { deb: ".deb", appimage: ".AppImage" } },
};

const platform = platforms[process.platform];
if (!platform) throw new Error("Los instaladores se compilan en Windows o Linux.");

const root = fileURLToPath(new URL("../", import.meta.url));
const target = resolve(root, process.env.CARGO_TARGET_DIR || "src-tauri/target");
const build = spawn(process.execPath, [
  process.env.npm_execpath, "run", "tauri", "build", "--",
  "--bundles", Object.keys(platform.bundles).join(","),
], {
  cwd: root,
  env: { ...process.env, CARGO_TARGET_DIR: target },
  stdio: ["inherit", "inherit", "pipe"],
});

let log = "";
build.stderr.setEncoding("utf8");
build.stderr.on("data", chunk => {
  process.stderr.write(chunk);
  log += chunk;
});
const [status] = await once(build, "close");
if (status !== 0) process.exit(status ?? 1);

const artifacts = Object.entries(platform.bundles).flatMap(([bundle, extension]) => {
  const directory = join(target, "release", "bundle", bundle);
  const reported = log.split(/\r?\n/)
    .map(line => line.trim())
    .filter(line => line.startsWith(directory) && line.endsWith(extension));
  if (reported.length) return reported;
  const files = readdirSync(directory, { withFileTypes: true })
    .filter(file => file.isFile() && file.name.endsWith(extension));
  if (files.length !== 1) throw new Error(`No se pudo identificar el instalador generado en ${directory}.`);
  return files.map(file => join(directory, file.name));
});

const destination = join(root, "installers", platform.folder);
mkdirSync(destination, { recursive: true });
for (const artifact of artifacts) {
  copyInstaller(artifact, join(destination, basename(artifact)));
}
console.log(`Instaladores en ${destination}`);

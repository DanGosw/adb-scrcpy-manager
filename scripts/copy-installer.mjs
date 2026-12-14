import { copyFileSync, renameSync, rmSync } from "node:fs";

export function copyInstaller(source, destination) {
  if (process.platform !== "linux") {
    copyFileSync(source, destination);
    return;
  }

  // Replace the directory entry instead of writing into a running AppImage.
  const temporary = `${destination}.${process.pid}.tmp`;
  try {
    copyFileSync(source, temporary);
    renameSync(temporary, destination);
  } finally {
    rmSync(temporary, { force: true });
  }
}

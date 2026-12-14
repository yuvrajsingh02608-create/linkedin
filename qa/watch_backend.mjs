import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const backendDir = path.resolve(__dirname, "../backend");
const pythonBin = path.join(backendDir, ".venv/bin/python");

let timer = null;
let running = false;
let pending = false;

function runBackendTests() {
  if (running) {
    pending = true;
    return;
  }
  running = true;
  console.log(`\n[qa:watch] Running backend tests at ${new Date().toLocaleTimeString()}...`);

  const proc = spawn(pythonBin, ["manage.py", "test", "-v", "2"], {
    cwd: backendDir,
    stdio: "inherit",
  });

  proc.on("close", (code) => {
    running = false;
    console.log(`[qa:watch] Backend tests exited with code ${code}. Watching for changes...`);
    if (pending) {
      pending = false;
      runBackendTests();
    }
  });
}

fs.watch(backendDir, { recursive: true }, (_eventType, filename) => {
  if (!filename) return;
  if (
    filename.includes(".venv") ||
    filename.includes("__pycache__") ||
    filename.includes("db.sqlite3") ||
    filename.startsWith("media")
  ) {
    return;
  }
  if (!filename.endsWith(".py")) return;

  clearTimeout(timer);
  timer = setTimeout(runBackendTests, 250);
});

runBackendTests();

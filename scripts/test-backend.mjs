// Runs the backend pytest suite with the project venv Python when one exists.
// No dependencies. No shell: cmd.exe on Windows cannot run ".venv/bin/python.exe"
// style paths in hook commands, so hooks call this script through node instead.

import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const pytestArgs = ["-m", "pytest", "backend/tests", "-q", "-x"];

const venvCandidates = [
  join(root, ".venv", "Scripts", "python.exe"),
  join(root, ".venv", "bin", "python.exe"),
  join(root, ".venv", "bin", "python"),
];

function findPython() {
  for (const candidate of venvCandidates) {
    if (existsSync(candidate)) {
      return candidate;
    }
  }
  for (const name of ["python3", "python"]) {
    const probe = spawnSync(name, ["--version"], { stdio: "ignore" });
    if (!probe.error && probe.status === 0) {
      return name;
    }
  }
  return null;
}

const python = findPython();
if (python === null) {
  console.error(
    "test-backend: no Python found. Create the venv (python -m venv .venv, then " +
      "pip install -r requirements-dev.txt) or put python3 or python on the PATH.",
  );
  process.exit(1);
}

console.log(`test-backend: using ${python}`);
const run = spawnSync(python, pytestArgs, { cwd: root, stdio: "inherit" });

if (run.error) {
  console.error(`test-backend: could not start ${python}: ${run.error.message}`);
  process.exit(1);
}
process.exit(run.status ?? 1);

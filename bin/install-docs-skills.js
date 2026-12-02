#!/usr/bin/env node
// Thin wrapper: the installer lives in scripts/install_docs_skills.py (the skills need Python anyway).

const { spawnSync } = require("child_process");
const path = require("path");

const script = path.resolve(__dirname, "..", "scripts", "install_docs_skills.py");
const args = process.argv.slice(2);
const candidates = process.platform === "win32"
  ? [["python", []], ["py", ["-3"]], ["python3", []]]
  : [["python3", []], ["python", []]];

for (const [command, prefix] of candidates) {
  const result = spawnSync(command, [...prefix, script, ...args], { stdio: "inherit" });
  if (result.error && result.error.code === "ENOENT") {
    continue;
  }
  process.exit(result.status === null ? 1 : result.status);
}

console.error("Python 3 was not found. Install Python 3.10+ and run again.");
process.exit(1);

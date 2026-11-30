#!/usr/bin/env node
// PostToolUse formatter (Write|Edit|MultiEdit): formats the file Claude just changed.
//   backend/**/*.py                     -> ruff format (backend/.venv)
//   frontend/src/**/*.{ts,tsx,css,json} -> prettier (frontend/node_modules)
// Never fails and never blocks: if a tool is missing, the hook silently does nothing.
// Set WASSEL_HOOK_DEBUG=1 to print what the hook resolved and what the formatter returned.
import { existsSync, readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import path from "node:path";

const debug = process.env.WASSEL_HOOK_DEBUG === "1";
const log = (...parts) => debug && process.stderr.write(`[format-hook] ${parts.join(" ")}\n`);

function run(command, args, cwd) {
  const result = spawnSync(command, args, { cwd, encoding: "utf8", timeout: 25_000, windowsHide: true });
  log("ran", path.basename(command), "status", result.status, result.error?.message ?? "", (result.stderr ?? "").trim());
}

try {
  const input = JSON.parse(readFileSync(0, "utf8") || "{}");
  const target = input?.tool_response?.filePath ?? input?.tool_input?.file_path;
  const projectDir = process.env.CLAUDE_PROJECT_DIR || input.cwd || process.cwd();
  if (target) {
    const absolute = path.resolve(projectDir, target);
    const rel = path.relative(projectDir, absolute).split(path.sep).join("/");
    log("target", absolute, "rel", rel, "exists", existsSync(absolute));

    if (existsSync(absolute) && rel.startsWith("backend/") && rel.endsWith(".py")) {
      const venvPython =
        process.platform === "win32"
          ? path.join(projectDir, "backend", ".venv", "Scripts", "python.exe")
          : path.join(projectDir, "backend", ".venv", "bin", "python");
      if (existsSync(venvPython)) run(venvPython, ["-m", "ruff", "format", absolute], path.join(projectDir, "backend"));
      else log("no backend venv at", venvPython);
    } else if (existsSync(absolute) && rel.startsWith("frontend/src/") && /\.(tsx?|css|json)$/.test(rel)) {
      const prettierCli = path.join(projectDir, "frontend", "node_modules", "prettier", "bin", "prettier.cjs");
      if (existsSync(prettierCli)) {
        run(process.execPath, [prettierCli, "--write", "--log-level", "warn", absolute], path.join(projectDir, "frontend"));
      } else log("no prettier at", prettierCli);
    }
  }
} catch (error) {
  log("error", error?.message ?? String(error)); // formatting is best-effort
}
process.exit(0);

#!/usr/bin/env node
// PreToolUse guard (Write|Edit|MultiEdit|NotebookEdit): refuse edits to secrets and private
// runtime data. Exit code 2 blocks the tool call and shows stderr to Claude.
// Protected: .env / .env.* (except .env.example), private keys and certificates,
// backend/storage/** (encrypted patient documents), .tools/** (portable Ollama, embedded DB).
import { readFileSync } from "node:fs";
import path from "node:path";

let input = {};
try {
  input = JSON.parse(readFileSync(0, "utf8") || "{}");
} catch {
  process.exit(0); // unreadable payload: never block on our own bug
}

const target = input?.tool_input?.file_path ?? input?.tool_input?.notebook_path;
if (!target) process.exit(0);

const projectDir = process.env.CLAUDE_PROJECT_DIR || input.cwd || process.cwd();
const absolute = path.resolve(projectDir, target);
const rel = path.relative(projectDir, absolute).split(path.sep).join("/");
const base = path.basename(absolute).toLowerCase();

const rules = [
  [base === ".env" || (base.startsWith(".env.") && base !== ".env.example"), "an environment file holding secrets"],
  [/\.(pem|key|p12|pfx|crt)$/.test(base), "a private key or certificate"],
  [rel === "backend/storage" || rel.startsWith("backend/storage/"), "encrypted patient-document storage"],
  [rel === ".tools" || rel.startsWith(".tools/"), "local tooling (portable Ollama / embedded PostgreSQL)"],
];

for (const [blocked, reason] of rules) {
  if (blocked) {
    process.stderr.write(
      `Blocked by .claude/hooks/protect-sensitive.mjs: "${rel}" is ${reason}. ` +
        "Secrets come from scripts/bootstrap_env.py; change this file by hand if you really must.\n",
    );
    process.exit(2);
  }
}
process.exit(0);

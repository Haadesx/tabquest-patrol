#!/usr/bin/env node
// Fake TabQuest CLI for tests. Mimics `explore` and `codegen`.
// Environment:
//   FAKE_EXIT         exit code after work (default 0)
//   FAKE_SLEEP_MS     sleep before doing anything (to trigger a timeout)
//   FAKE_OUTPUT_BYTES write this many bytes to stdout
//   FAKE_OUTPUT_TEXT  write this text to stdout (v1.4: ANSI escapes)
//   FAKE_FINDINGS     JSON array of findings for the trace (default: one trap)
//   FAKE_TRUNCATED    "1" to mark the trace truncated
//   FAKE_NO_TRACE     "1" to skip writing the trace
//   FAKE_BAD_TRACE    "1" to write invalid JSON
//   FAKE_BIG_TRACE    byte size of padding to put in the trace
//   FAKE_ARGV_FILE    path to write process.argv.slice(2) as JSON
const fs = require('node:fs');
const path = require('node:path');

const args = process.argv.slice(2);
const env = process.env;

function opt(name) {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
}

if (env.FAKE_ARGV_FILE) fs.writeFileSync(env.FAKE_ARGV_FILE, JSON.stringify(args));

const sleepMs = Number(env.FAKE_SLEEP_MS || 0);
const finish = () => {
  const exit = Number(env.FAKE_EXIT || 0);
  if (env.FAKE_OUTPUT_BYTES) process.stdout.write('x'.repeat(Number(env.FAKE_OUTPUT_BYTES)));
  if (env.FAKE_OUTPUT_TEXT) process.stdout.write(env.FAKE_OUTPUT_TEXT);
  const cmd = args[0];
  if (cmd === 'explore') {
    const out = opt('--out');
    if (exit !== 2 && !env.FAKE_NO_TRACE && out) {
      if (env.FAKE_BAD_TRACE === '1') {
        fs.writeFileSync(out, '{not json');
      } else {
        const findings = env.FAKE_FINDINGS
          ? JSON.parse(env.FAKE_FINDINGS)
          : [{ kind: 'trap', nodes: ['a#1'], container: 'dialog#m', replay: ['Tab', 'Tab'], explanation: 'focus cycles inside the dialog' }];
        const trace = {
          schema: 'tabquest.trace/v1',
          task: { id: 'fake', title: 'fake', startUrl: '/', goal: { type: 'textVisible', text: 'x' }, keys: ['Tab'], bounds: { maxMacroStates: 1, maxTabRing: 1, maxDepth: 1, timeoutMs: 1 } },
          recordedAt: '2026-01-01T00:00:00.000Z',
          engine: 'playwright',
          browser: 'fake',
          nodes: {}, macros: {}, edges: [], steps: [],
          findings,
          stats: { macroStates: 1, nodes: 1, presses: 1, ms: 1, truncated: env.FAKE_TRUNCATED === '1' },
          pad: env.FAKE_BIG_TRACE ? 'p'.repeat(Number(env.FAKE_BIG_TRACE)) : undefined,
        };
        fs.writeFileSync(out, JSON.stringify(trace));
      }
    }
  } else if (cmd === 'codegen') {
    const out = opt('--out');
    const tracePath = args[1];
    let id = 'fake';
    try { id = JSON.parse(fs.readFileSync(tracePath, 'utf8')).task.id; } catch (e) { /* keep default */ }
    if (exit !== 2 && out) {
      fs.mkdirSync(out, { recursive: true });
      fs.writeFileSync(path.join(out, id + '.spec.ts'), "import { test } from '@playwright/test';\ntest('" + id + "', async () => {});\n");
    }
  }
  process.exit(exit);
};

if (sleepMs > 0) setTimeout(finish, sleepMs); else finish();

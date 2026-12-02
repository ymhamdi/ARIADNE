#!/usr/bin/env node
// WASSEL CARE - browser end-to-end driver over the Chrome DevTools Protocol.
// No npm packages: Node >= 22 (built-in fetch + WebSocket). Edge/Chrome must already run with
// --remote-debugging-port (scripts/e2e/run-e2e.ps1 launches a fresh headless Edge).
//
//   node scripts/e2e/cdp-driver.mjs run   --cdp 9333 --base http://127.0.0.1:5173 --out e2e-artifacts/qa FLOW.json...
//       replays flow files (scripts/e2e/flows/*.json) and writes <out>/report-<flow>.json
//   node scripts/e2e/cdp-driver.mjs serve --cdp 9333 --listen 9400 ...
//       keeps one session open; POST a JSON array of actions to http://127.0.0.1:9400/run
//
// Every action is a one-key object (see ACTIONS below), e.g. {"click": "Se connecter"},
// {"fill": ["Adresse e-mail", "x@example.com"]}, {"waitText": "Bonjour", "timeout": 20000},
// {"shots": "patient-dashboard"} (390x844, 820x1180 and 1366x900). Clicks are real mouse events at the
// element centre, typing uses Input.insertText, file inputs use DOM.setFileInputFiles. Console errors,
// uncaught exceptions, Log errors and HTTP responses >= 400 / failed requests are recorded all the time.

import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

const args = parseArgs(process.argv.slice(2));
const MODE = args._[0] ?? 'run';
const CDP_PORT = Number(args.cdp ?? 9333);
const BASE = String(args.base ?? 'http://127.0.0.1:5173').replace(/\/$/, '');
const OUT = path.resolve(String(args.out ?? 'e2e-artifacts/qa'));
const VIEWPORTS = [
  [390, 844],
  [820, 1180],
  [1366, 900],
];
const DEFAULT_TIMEOUT = 10_000;
fs.mkdirSync(OUT, { recursive: true });

function parseArgs(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i].startsWith('--')) {
      out[argv[i].slice(2)] = argv[i + 1];
      i += 1;
    } else out._.push(argv[i]);
  }
  return out;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function retry(fn, timeout = DEFAULT_TIMEOUT, interval = 200) {
  const end = Date.now() + timeout;
  for (;;) {
    try {
      return await fn();
    } catch (error) {
      if (Date.now() > end) throw error;
    }
    await sleep(interval);
  }
}

// ---------------------------------------------------------------------------------------------
// DevTools connection
// ---------------------------------------------------------------------------------------------
class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.nextId = 0;
    this.pending = new Map();
    this.handlers = new Map();
    ws.addEventListener('message', (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id !== undefined) {
        const waiter = this.pending.get(msg.id);
        if (!waiter) return;
        this.pending.delete(msg.id);
        if (msg.error) waiter.reject(new Error(`${waiter.method}: ${msg.error.message}`));
        else waiter.resolve(msg.result);
      } else {
        for (const fn of this.handlers.get(msg.method) ?? []) fn(msg.params);
      }
    });
  }

  static async connect(port) {
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    let page = targets.find((t) => t.type === 'page');
    if (!page) {
      page = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
    }
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      ws.addEventListener('open', resolve, { once: true });
      ws.addEventListener('error', reject, { once: true });
    });
    return new Cdp(ws);
  }

  send(method, params = {}, timeout = 90_000) {
    const id = (this.nextId += 1);
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`${method}: CDP timeout`));
      }, timeout);
      this.pending.set(id, {
        method,
        resolve: (v) => (clearTimeout(timer), resolve(v)),
        reject: (e) => (clearTimeout(timer), reject(e)),
      });
    });
  }

  on(method, fn) {
    if (!this.handlers.has(method)) this.handlers.set(method, []);
    this.handlers.get(method).push(fn);
  }

  once(method, timeout) {
    return new Promise((resolve, reject) => {
      let done = false;
      const timer = setTimeout(() => {
        done = true;
        reject(new Error(`timeout waiting for ${method}`));
      }, timeout);
      this.on(method, (params) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        resolve(params);
      });
    });
  }
}

const shortUrl = (url) => String(url ?? '').replace(BASE, '').replace('http://127.0.0.1:8000', '');

function formatArg(arg) {
  if (arg.value !== undefined) return typeof arg.value === 'string' ? arg.value : JSON.stringify(arg.value);
  return arg.description ?? arg.unserializableValue ?? arg.type;
}

async function openSession() {
  const cdp = await Cdp.connect(CDP_PORT);
  const state = { console: [], network: [], requests: new Map(), errorBodies: new Map(), viewport: [1366, 900] };
  const where = () => state.lastUrl ?? '';
  cdp.on('Runtime.consoleAPICalled', (p) => {
    if (!['error', 'assert', 'warning'].includes(p.type)) return;
    state.console.push({ level: p.type, text: p.args.map(formatArg).join(' ').slice(0, 600), at: where() });
  });
  cdp.on('Runtime.exceptionThrown', ({ exceptionDetails: d }) => {
    state.console.push({ level: 'exception', text: (d.exception?.description ?? d.text).slice(0, 600), at: where() });
  });
  cdp.on('Log.entryAdded', ({ entry }) => {
    if (entry.level !== 'error') return;
    state.console.push({ level: `log-${entry.source}`, text: `${entry.text} ${shortUrl(entry.url)}`.slice(0, 600), at: where() });
  });
  cdp.on('Network.requestWillBeSent', (p) => {
    state.requests.set(p.requestId, { method: p.request.method, url: p.request.url });
  });
  cdp.on('Network.responseReceived', (p) => {
    if (p.response.status < 400) return;
    const req = state.requests.get(p.requestId) ?? {};
    const entry = { method: req.method, url: shortUrl(p.response.url), status: p.response.status, at: where() };
    state.network.push(entry);
    if (p.response.url.includes('/api/')) state.errorBodies.set(p.requestId, entry);
  });
  cdp.on('Network.loadingFinished', async (p) => {
    const entry = state.errorBodies.get(p.requestId);
    if (!entry) return;
    state.errorBodies.delete(p.requestId);
    try {
      const { body } = await cdp.send('Network.getResponseBody', { requestId: p.requestId });
      entry.body = body.slice(0, 300);
    } catch {
      /* body no longer available */
    }
  });
  cdp.on('Network.loadingFailed', (p) => {
    const req = state.requests.get(p.requestId) ?? {};
    state.network.push({ method: req.method, url: shortUrl(req.url), failed: p.errorText, canceled: Boolean(p.canceled), at: where() });
  });
  cdp.on('Page.javascriptDialogOpening', (p) => {
    state.console.push({ level: 'dialog', text: `${p.type}: ${p.message}`, at: where() });
    cdp.send('Page.handleJavaScriptDialog', { accept: true }).catch(() => {});
  });
  cdp.on('Page.frameNavigated', ({ frame }) => {
    if (!frame.parentId) state.lastUrl = shortUrl(frame.url);
  });
  cdp.on('Page.navigatedWithinDocument', ({ url }) => {
    state.lastUrl = shortUrl(url);
  });
  for (const method of ['Page.enable', 'Runtime.enable', 'Log.enable', 'Network.enable', 'DOM.enable']) {
    await cdp.send(method);
  }
  return { cdp, state };
}

// ---------------------------------------------------------------------------------------------
// In-page helpers (installed on demand; survive SPA navigation, re-installed after reloads)
// ---------------------------------------------------------------------------------------------
const PAGE_HELPERS = String.raw`(() => {
  if (window.__qa && window.__qa.v === 3) return;
  const norm = (s) => String(s ?? '').replace(/\s+/g, ' ').trim();
  const low = (s) => norm(s).toLowerCase();
  const visible = (el) => {
    if (!el || !el.getClientRects().length) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none';
  };
  const CLICKABLE = 'a[href], button, [role=button], [role=tab], [role=menuitem], [role=option], [role=link], [role=switch], [role=checkbox], [role=radio], summary, input[type=checkbox], input[type=radio], input[type=submit], label';
  const FIELDS = 'input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=file]):not([type=button]), textarea, select';
  const labelOf = (el) => {
    const parts = [];
    if (el.id) document.querySelectorAll('label[for="' + CSS.escape(el.id) + '"]').forEach((l) => parts.push(l.innerText));
    const wrap = el.closest('label');
    if (wrap) parts.push(wrap.innerText);
    const by = el.getAttribute('aria-labelledby');
    if (by) parts.push(by.split(/\s+/).map((id) => document.getElementById(id)?.innerText ?? '').join(' '));
    for (const a of ['aria-label', 'placeholder', 'name', 'title']) if (el.getAttribute(a)) parts.push(el.getAttribute(a));
    return norm(parts.join(' | '));
  };
  const textOf = (el) => norm(el.getAttribute('aria-label') || el.innerText || el.value || el.getAttribute('title') || '');
  const describe = (el) => el.tagName.toLowerCase() + '"' + (textOf(el) || labelOf(el)).slice(0, 50) + '"';
  const rank = (els, text, getText, exact) => {
    const t = low(text);
    const scored = [];
    for (const el of els) {
      const s = low(getText(el));
      if (!s) continue;
      const score = s === t ? 3 : exact ? 0 : s.startsWith(t) ? 2 : s.includes(t) ? 1 : 0;
      if (score) scored.push([score, el]);
    }
    scored.sort((a, b) => b[0] - a[0]);
    return scored.map((x) => x[1]);
  };
  const candidates = (root, spec, kind) => {
    if (spec.css) return [...root.querySelectorAll(spec.css)].filter(visible);
    if (kind === 'field') return rank([...root.querySelectorAll(FIELDS)].filter(visible), spec.label ?? spec.text, labelOf, spec.exact);
    return rank([...root.querySelectorAll(spec.sel || CLICKABLE)].filter(visible), spec.text, textOf, spec.exact);
  };
  const roots = (spec) => {
    if (spec.within) {
      if (spec.within.startsWith('css=')) return [...document.querySelectorAll(spec.within.slice(4))].filter(visible);
      const t = low(spec.within);
      return [...document.querySelectorAll('[role=dialog], dialog, form, section, article, li, fieldset, tr, aside, div')]
        .filter((el) => visible(el) && low(el.innerText).includes(t))
        .sort((a, b) => a.innerText.length - b.innerText.length);
    }
    const dialogs = [...document.querySelectorAll('[role=dialog], [role=alertdialog], dialog[open]')].filter(visible);
    return spec.global || !dialogs.length ? [document] : [dialogs[dialogs.length - 1], document];
  };
  const find = (spec, kind) => {
    const nth = spec.nth || 0;
    let best = 0;
    const rs = roots(spec);
    if (!rs.length) throw new Error('container not found: ' + spec.within);
    for (const root of rs) {
      const list = candidates(root, spec, kind);
      if (list.length > nth) return list[nth];
      best = Math.max(best, list.length);
    }
    throw new Error('not found: ' + JSON.stringify(spec) + ' (' + best + ' matches)');
  };
  const point = (el) => {
    el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2);
    const y = Math.round(r.top + r.height / 2);
    const top = document.elementFromPoint(x, y);
    const covered = top && top !== el && !el.contains(top) && !top.contains(el) ? describe(top) : null;
    window.__qa.last = el;
    return { x, y, w: Math.round(r.width), h: Math.round(r.height), desc: describe(el), covered,
      disabled: Boolean(el.disabled) || el.getAttribute('aria-disabled') === 'true', tag: el.tagName, type: el.type || '' };
  };
  const setNative = (el, value) => {
    const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  };
  window.__qa = {
    v: 3,
    target: (spec, kind) => point(find(spec, kind)),
    value: () => window.__qa.last?.value,
    setValue: (spec, value) => { const el = find(spec, 'field'); setNative(el, value); return el.value; },
    setSelect: (spec, option) => {
      const el = find(spec, 'field');
      if (el.tagName !== 'SELECT') throw new Error('not a select: ' + describe(el));
      const opts = [...el.options];
      const o = opts.find((x) => low(x.text) === low(option) || x.value === option) || opts.find((x) => low(x.text).includes(low(option)));
      if (!o) throw new Error('option "' + option + '" not in: ' + opts.map((x) => x.text).slice(0, 30).join(' | '));
      setNative(el, o.value);
      return o.text;
    },
    has: (texts) => { const body = low(document.body.innerText); return texts.find((t) => body.includes(low(t))) ?? null; },
    text: (css, max) => {
      const el = (css && document.querySelector(css)) || document.querySelector('main') || document.body;
      return el.innerText.replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim().slice(0, max);
    },
    snap: (max) => {
      const dialogs = [...document.querySelectorAll('[role=dialog], [role=alertdialog], dialog[open]')].filter(visible);
      const root = dialogs.length ? dialogs[dialogs.length - 1] : document;
      const out = { url: location.pathname + location.search, title: document.title };
      if (dialogs.length) out.dialog = norm(root.querySelector('h1,h2,h3')?.innerText ?? root.getAttribute('aria-label') ?? '').slice(0, 80);
      out.h = [...document.querySelectorAll('h1, h2, h3')].filter(visible).map((e) => e.tagName[1] + ':' + norm(e.innerText).slice(0, 70)).slice(0, 18);
      out.alerts = [...document.querySelectorAll('[role=alert], [role=status], [aria-live]')].filter(visible)
        .map((e) => norm(e.innerText).slice(0, 200)).filter(Boolean).slice(0, 8);
      const els = [];
      const seen = new Set();
      for (const el of root.querySelectorAll(CLICKABLE + ', ' + FIELDS)) {
        if (!visible(el) || el.tagName === 'LABEL') continue;
        let d;
        if (el.matches(FIELDS)) {
          const v = el.tagName === 'SELECT' ? el.options[el.selectedIndex]?.text : el.value;
          d = (el.tagName === 'SELECT' ? 'sel' : el.tagName === 'TEXTAREA' ? 'txt' : 'in[' + el.type + ']') + ' "' + labelOf(el).slice(0, 60) + '"' + (v ? ' =' + norm(v).slice(0, 40) : '');
        } else if (el.matches('input[type=checkbox], input[type=radio], [role=checkbox], [role=switch], [role=radio]')) {
          const on = el.checked || el.getAttribute('aria-checked') === 'true';
          d = 'chk' + (on ? '[x]' : '[ ]') + ' "' + (labelOf(el) || textOf(el)).slice(0, 60) + '"';
        } else {
          const role = el.getAttribute('role');
          const tag = el.tagName === 'A' ? 'a' : role === 'tab' ? 'tab' + (el.getAttribute('aria-selected') === 'true' ? '*' : '') : 'b';
          d = tag + ' "' + textOf(el).slice(0, 60) + '"' + (el.disabled || el.getAttribute('aria-disabled') === 'true' ? ' (disabled)' : '');
        }
        if (seen.has(d)) continue;
        seen.add(d);
        els.push(d);
        if (els.length >= max) break;
      }
      out.els = els;
      out.overflowX = document.documentElement.scrollWidth - window.innerWidth;
      return out;
    },
  };
})()`;

async function page(sess, expression) {
  await sess.cdp.send('Runtime.evaluate', { expression: PAGE_HELPERS });
  const r = await sess.cdp.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) {
    throw new Error(String(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text).split('\n')[0]);
  }
  return r.result.value;
}

const call = (fn, ...params) => `window.__qa.${fn}(${params.map((p) => JSON.stringify(p)).join(', ')})`;

// ---------------------------------------------------------------------------------------------
// Input + actions
// ---------------------------------------------------------------------------------------------
async function mouseClick(cdp, x, y) {
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
  await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 });
}

const KEYS = {
  Enter: { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: '\r' },
  Escape: { key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 },
  Tab: { key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 },
  Backspace: { key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 },
  ArrowDown: { key: 'ArrowDown', code: 'ArrowDown', windowsVirtualKeyCode: 40 },
  ArrowUp: { key: 'ArrowUp', code: 'ArrowUp', windowsVirtualKeyCode: 38 },
  SelectAll: { key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, modifiers: 2, commands: ['selectAll'] },
};

async function pressKey(cdp, name) {
  const { commands, modifiers = 0, ...k } = KEYS[name];
  await cdp.send('Input.dispatchKeyEvent', { type: k.text ? 'keyDown' : 'rawKeyDown', modifiers, commands, ...k });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', modifiers, ...k });
}

async function setViewport(sess, [width, height]) {
  await sess.cdp.send('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: width <= 820, screenWidth: width, screenHeight: height,
  });
  sess.state.viewport = [width, height];
}

async function screenshot(sess, name, full = false) {
  const [w, h] = sess.state.viewport;
  const file = path.join(OUT, `${name}-${w}x${h}${full ? '-full' : ''}.jpg`);
  const params = { format: 'jpeg', quality: 80 };
  if (full) {
    const m = await sess.cdp.send('Page.getLayoutMetrics');
    const height = Math.min(Math.ceil(m.cssContentSize.height), 4000);
    Object.assign(params, { captureBeyondViewport: true, clip: { x: 0, y: 0, width: w, height, scale: 1 } });
  }
  const { data } = await sess.cdp.send('Page.captureScreenshot', params);
  fs.writeFileSync(file, Buffer.from(data, 'base64'));
  return path.relative(process.cwd(), file);
}

const asSpec = (v, key = 'text') => (typeof v === 'string' ? { [key]: v } : v);

// "${env:DEMO_PASSWORD}" -> value from the environment or the repo-root .env, so flow files, outputs and
// the journal never contain secrets.
function resolveEnv(value) {
  const m = /^\$\{env:(\w+)\}$/.exec(String(value));
  if (!m) return value;
  if (process.env[m[1]] !== undefined) return process.env[m[1]];
  const line = fs.existsSync('.env')
    ? fs.readFileSync('.env', 'utf8').split(/\r?\n/).find((l) => l.startsWith(`${m[1]}=`))
    : undefined;
  if (line === undefined) throw new Error(`${m[1]} is not set (environment or .env)`);
  return line.slice(m[1].length + 1).trim().replace(/^(['"])(.*)\1$/, '$2');
}

const ACTIONS = {
  async goto(sess, a) {
    const url = a.goto.startsWith('http') ? a.goto : BASE + a.goto;
    const loaded = sess.cdp.once('Page.loadEventFired', 30_000);
    await sess.cdp.send('Page.navigate', { url });
    await loaded;
    await sleep(300);
    return url;
  },
  async viewport(sess, a) {
    await setViewport(sess, a.viewport);
    await sleep(250);
    return a.viewport.join('x');
  },
  async click(sess, a) {
    const spec = asSpec(a.click);
    const p = await retry(() => page(sess, call('target', spec, 'click')), a.timeout);
    await mouseClick(sess.cdp, p.x, p.y);
    await sleep(a.settle ?? 200);
    return `${p.desc} ${p.w}x${p.h}${p.disabled ? ' DISABLED' : ''}${p.covered ? ` covered-by ${p.covered}` : ''}`;
  },
  async fill(sess, a) {
    const [label, raw] = Array.isArray(a.fill) ? a.fill : [a.fill, a.fill.value];
    const value = resolveEnv(raw);
    const spec = asSpec(label, 'label');
    const p = await retry(() => page(sess, call('target', spec, 'field')), a.timeout);
    if (p.tag === 'SELECT') return `select ${await page(sess, call('setSelect', spec, value))}`;
    if (['date', 'time', 'datetime-local', 'month', 'week', 'color', 'range'].includes(p.type)) {
      return `set ${await page(sess, call('setValue', spec, value))}`;
    }
    await mouseClick(sess.cdp, p.x, p.y);
    await pressKey(sess.cdp, 'SelectAll');
    if (value === '') await pressKey(sess.cdp, 'Backspace');
    else await sess.cdp.send('Input.insertText', { text: value });
    await sleep(a.settle ?? 100);
    const now = await page(sess, call('value'));
    if (now !== value) {
      const shown = value === raw ? `"${String(now).slice(0, 60)}"` : 'different from the secret';
      throw new Error(`${p.desc}: value is ${shown} after typing`);
    }
    return p.desc;
  },
  async upload(sess, a) {
    const { root } = await sess.cdp.send('DOM.getDocument', { depth: 0 });
    const css = a.upload.css ?? 'input[type=file]';
    const { nodeId } = await retry(async () => {
      const r = await sess.cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: css });
      if (!r.nodeId) throw new Error(`file input not found: ${css}`);
      return r;
    }, a.timeout);
    const files = a.upload.files.map((f) => path.resolve(f));
    await sess.cdp.send('DOM.setFileInputFiles', { nodeId, files });
    await sleep(300);
    return files.map((f) => path.basename(f)).join(', ');
  },
  async key(sess, a) {
    await pressKey(sess.cdp, a.key);
    await sleep(150);
    return a.key;
  },
  async waitText(sess, a) {
    const texts = [a.waitText].flat();
    const t0 = Date.now();
    const hit = await retry(async () => {
      const found = await page(sess, call('has', texts));
      if (!found) throw new Error(`text not found within ${a.timeout ?? DEFAULT_TIMEOUT} ms: ${texts.join(' | ')}`);
      return found;
    }, a.timeout, 300);
    return `"${hit}" after ${Date.now() - t0} ms`;
  },
  async waitGone(sess, a) {
    const t0 = Date.now();
    await retry(async () => {
      if (await page(sess, call('has', [a.waitGone]))) throw new Error(`still present: ${a.waitGone}`);
    }, a.timeout, 300);
    return `gone after ${Date.now() - t0} ms`;
  },
  async waitUrl(sess, a) {
    return retry(async () => {
      const p = await page(sess, 'location.pathname + location.search');
      if (!new RegExp(a.waitUrl).test(p)) throw new Error(`url is ${p}, expected /${a.waitUrl}/`);
      return p;
    }, a.timeout);
  },
  async expect(sess, a) {
    const texts = [a.expect].flat();
    const missing = [];
    for (const t of texts) if (!(await page(sess, call('has', [t])))) missing.push(t);
    if (missing.length) throw new Error(`missing text: ${missing.join(' | ')}`);
    return 'ok';
  },
  async expectNot(sess, a) {
    const texts = [a.expectNot].flat();
    const present = [];
    for (const t of texts) if (await page(sess, call('has', [t]))) present.push(t);
    if (present.length) throw new Error(`unexpected text: ${present.join(' | ')}`);
    return 'ok';
  },
  async shot(sess, a) {
    return screenshot(sess, a.shot, a.full);
  },
  async shots(sess, a) {
    const before = sess.state.viewport;
    const files = [];
    for (const vp of a.sizes ?? VIEWPORTS) {
      await setViewport(sess, vp);
      await sleep(500);
      if (a.top !== false) await page(sess, 'window.scrollTo(0, 0)');
      const overflow = await page(sess, 'document.documentElement.scrollWidth - window.innerWidth');
      files.push(`${await screenshot(sess, a.shots, a.full)}${overflow > 0 ? ` OVERFLOW-X ${overflow}px` : ''}`);
    }
    await setViewport(sess, before);
    return files.join(' ; ');
  },
  async snap(sess, a) {
    return page(sess, call('snap', a.snap === true ? 80 : a.snap));
  },
  async text(sess, a) {
    return page(sess, call('text', a.text || null, a.max ?? 1500));
  },
  async eval(sess, a) {
    return page(sess, a.eval);
  },
  async scrollTo(sess, a) {
    const p = await retry(() => page(sess, call('target', asSpec(a.scrollTo), a.field ? 'field' : 'click')), a.timeout);
    return p.desc;
  },
  async scrollY(sess, a) {
    return page(sess, `window.scrollTo(0, ${Number(a.scrollY)}), window.scrollY`);
  },
  async sleep(sess, a) {
    await sleep(a.sleep);
    return `${a.sleep} ms`;
  },
};

async function runActions(sess, actions, log = []) {
  for (const [index, action] of actions.entries()) {
    const name = Object.keys(action).find((k) => ACTIONS[k]);
    const t0 = Date.now();
    if (!name) {
      log.push({ index, action, ok: false, error: 'unknown action' });
      return { ok: false, log };
    }
    try {
      const result = await ACTIONS[name](sess, action);
      log.push({ index, name, arg: action[name], ok: true, ms: Date.now() - t0, result });
    } catch (error) {
      log.push({ index, name, arg: action[name], ok: false, ms: Date.now() - t0, error: error.message });
      if (!action.optional) return { ok: false, log };
    }
  }
  return { ok: true, log };
}

// ---------------------------------------------------------------------------------------------
// Modes
// ---------------------------------------------------------------------------------------------
function formatBatch(result, newConsole, newNetwork, url) {
  const lines = [`url: ${url} ${result.ok ? 'OK' : 'FAILED'}`];
  for (const entry of result.log) {
    const arg = typeof entry.arg === 'string' ? entry.arg : JSON.stringify(entry.arg);
    const head = `[${entry.index}] ${entry.name ?? '?'} ${String(arg).slice(0, 90)}`;
    if (!entry.ok) lines.push(`${head} -> ERROR ${entry.error}`);
    else if (typeof entry.result === 'object') lines.push(`${head} ->\n${JSON.stringify(entry.result, null, 1)}`);
    else lines.push(`${head} -> ${entry.result} (${entry.ms} ms)`);
  }
  for (const c of newConsole) lines.push(`CONSOLE ${c.level} @${c.at}: ${c.text}`);
  for (const n of newNetwork) {
    lines.push(`NET ${n.method} ${n.url} ${n.status ?? n.failed}${n.canceled ? ' (canceled)' : ''}${n.body ? ` ${n.body}` : ''} @${n.at}`);
  }
  return lines.join('\n');
}

async function serve() {
  const sess = await openSession();
  await setViewport(sess, sess.state.viewport);
  const journal = path.join(OUT, 'driver-journal.jsonl');
  let queue = Promise.resolve();
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (chunk) => (body += chunk));
    req.on('end', () => {
      queue = queue.then(async () => {
        if (req.url === '/errors') {
          res.end(JSON.stringify({ console: sess.state.console, network: sess.state.network }, null, 1));
          return;
        }
        if (req.url === '/quit') {
          res.end('bye');
          setTimeout(() => process.exit(0), 100);
          return;
        }
        let actions;
        try {
          actions = JSON.parse(body);
        } catch (error) {
          res.end(`bad JSON: ${error.message}`);
          return;
        }
        const c0 = sess.state.console.length;
        const n0 = sess.state.network.length;
        const result = await runActions(sess, actions);
        await sleep(150);
        const url = await page(sess, 'location.pathname + location.search').catch(() => '?');
        const newConsole = sess.state.console.slice(c0);
        const newNetwork = sess.state.network.slice(n0);
        fs.appendFileSync(journal, `${JSON.stringify({ at: new Date().toISOString(), actions, ok: result.ok, newConsole, newNetwork })}\n`);
        res.end(formatBatch(result, newConsole, newNetwork, url));
      });
    });
  });
  const port = Number(args.listen ?? 9400);
  server.listen(port, '127.0.0.1', () => console.log(`cdp-driver serving on http://127.0.0.1:${port}/run`));
}

async function runFlows(files) {
  const sess = await openSession();
  await setViewport(sess, [1366, 900]);
  let failures = 0;
  for (const file of files) {
    const flow = JSON.parse(fs.readFileSync(file, 'utf8'));
    const report = { flow: flow.name ?? path.basename(file), started: new Date().toISOString(), steps: [] };
    // Every flow starts signed out, whatever the previous flow left behind.
    await ACTIONS.goto(sess, { goto: '/' });
    await page(sess, 'sessionStorage.clear(), localStorage.clear()');
    let stopped = false;
    for (const step of flow.steps) {
      if (stopped) {
        report.steps.push({ name: step.name, status: 'not run' });
        continue;
      }
      const c0 = sess.state.console.length;
      const n0 = sess.state.network.length;
      const t0 = Date.now();
      const result = await runActions(sess, step.actions);
      const entry = {
        name: step.name,
        status: result.ok ? 'pass' : 'fail',
        ms: Date.now() - t0,
        console: sess.state.console.slice(c0),
        network: sess.state.network.slice(n0),
      };
      if (!result.ok) {
        failures += 1;
        entry.error = result.log.at(-1);
        entry.screenshot = await screenshot(sess, `FAIL-${(flow.name ?? 'flow').replace(/\W+/g, '_')}-${report.steps.length}`).catch(() => null);
        stopped = !step.continueOnFail;
      }
      entry.screens = result.log.filter((l) => l.ok && (l.name === 'shot' || l.name === 'shots')).map((l) => l.result);
      report.steps.push(entry);
      const net = entry.network.map((n) => `${n.method} ${n.url} ${n.status ?? n.failed}`).join(', ');
      console.log(`${entry.status.toUpperCase().padEnd(4)} ${report.flow} / ${step.name} (${entry.ms} ms)` +
        `${entry.error ? ` -> ${entry.error.name} ${JSON.stringify(entry.error.arg)}: ${entry.error.error}` : ''}` +
        `${entry.console.length ? ` console:${entry.console.length}` : ''}${net ? ` net: ${net}` : ''}`);
    }
    const out = path.join(OUT, `report-${report.flow.replace(/\W+/g, '_')}.json`);
    fs.writeFileSync(out, JSON.stringify(report, null, 1));
  }
  process.exit(failures ? 1 : 0);
}

if (MODE === 'serve') await serve();
else await runFlows(args._.slice(1));

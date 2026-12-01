#!/usr/bin/env node
// Builds the dashboard page as an Artifact fragment (the Artifact tool wraps it in a document).
//
//   node build_page.mjs publish <out.html>
//       Live page: no data baked in. It subscribes to the project's Artifact database.
//   node build_page.mjs snapshot <out.html> --data <dir> --now <iso>
//       Saved copy: the docs in <dir>/<collection>/<doc_id>.json are baked in. Each file is
//       {id, data, version?, updatedAt?} (an ArtifactData dump) or a bare body.
//   node build_page.mjs shared <out-dir> --project <name> [--now <iso>]
//       One page every account can publish: a tiny index.html plus files named by content
//       hash (script, style, data, pictures). Data comes from the local store (store.py). A
//       new name per content means a publish never overwrites a file it has not read.
//       Prints the `files` map to pass to the Artifact tool (new files only).
//   node build_page.mjs published <out-dir> --project <name>
//       After a successful publish: remember its files, so the next one sends only new ones.
//
// Fragment order: <title>, <style> (page.css), body markup (page.html), then for a snapshot
// the data as <script type="application/json">, then one <script> with fold.js, view.js and
// render.js in that order.
//
// Publish the live page with exactly CAPABILITIES (printed by `publish`). Every collection
// is readable by viewers and writable only at admin level (the owner and editors): agents
// write as the owner's own account, and the page itself writes only `archive`. setup.md
// repeats this declaration; a test keeps the two equal.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ASSETS = path.join(HERE, '..', 'assets');
export const COLLECTIONS = ['meta', 'claims', 'events', 'plans', 'pointers', 'direction', 'evidence', 'checks', 'archive', 'subplans', 'inspiration'];
export const CAPABILITIES = {
  db: { rules: COLLECTIONS.map(c => ({ path: c, read: 'view', write: 'admin' })) },
  user: {},
  assets: {},
};
const WRAPPER_KEYS = new Set(['id', 'data', 'version', 'updatedAt', 'createdAt', 'path']);

function read(name) { return fs.readFileSync(path.join(ASSETS, name), 'utf8'); }

function isWrapper(obj) {
  return obj && typeof obj === 'object' && !Array.isArray(obj) &&
    obj.data && typeof obj.data === 'object' && !Array.isArray(obj.data) &&
    Object.keys(obj).every(k => WRAPPER_KEYS.has(k));
}

// Read an out_dir dump into {collection: [{id, data, version?, updatedAt?}]}.
export function loadDumpDir(dir, names = COLLECTIONS) {
  const out = {};
  for (const c of names) {
    const cdir = path.join(dir, c);
    out[c] = [];
    if (!fs.existsSync(cdir)) continue;
    for (const f of fs.readdirSync(cdir).filter(f => f.endsWith('.json')).sort()) {
      const raw = JSON.parse(fs.readFileSync(path.join(cdir, f), 'utf8'));
      const fileId = f.slice(0, -'.json'.length);
      if (isWrapper(raw)) {
        const doc = { id: typeof raw.id === 'string' ? raw.id : fileId, data: raw.data };
        if (raw.version != null) doc.version = raw.version;
        if (raw.updatedAt != null) doc.updatedAt = raw.updatedAt;
        out[c].push(doc);
      } else {
        out[c].push({ id: fileId, data: raw });
      }
    }
  }
  return out;
}

function inlineScript() {
  const src = ['fold.js', 'view.js', 'render.js'].map(read).join('\n;\n');
  if (/<\/script/i.test(src)) throw new Error('an inlined script contains a closing script tag');
  return '<script>\n' + src + '\n</script>\n';
}

function shell(dataTag) {
  return [
    '<title>Project dashboard</title>\n',
    '<meta name="claude:viewport-fit-sides" content="cover">\n',
    '<style>\n' + read('page.css') + '\n</style>\n',
    read('page.html'),
    dataTag || '',
    inlineScript(),
  ].join('');
}

export function buildPublish() { return shell(''); }

export function buildSnapshot(collections, nowIso) {
  if (isNaN(Date.parse(nowIso))) throw new Error('--now must be an ISO time');
  const json = JSON.stringify({ now: new Date(Date.parse(nowIso)).toISOString(), collections }).replace(/</g, '\\u003c');
  return shell('<script type="application/json" id="dashboard-data">' + json + '</script>\n');
}

const IMG = new Set(['.png', '.jpg', '.jpeg', '.webp', '.gif']);
const SHARED = COLLECTIONS.concat('pictures');

export function buildShared(storeDir, outDir, nowIso) {
  if (isNaN(Date.parse(nowIso))) throw new Error('--now must be an ISO time');
  const collections = loadDumpDir(path.join(storeDir, 'data'), SHARED);
  const text = JSON.stringify(collections);
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  // Names this store has already published: a publish sends only what is new, so it never
  // touches a path the session has not read.
  const donePath = path.join(storeDir, 'published.json');
  const done = new Set(fs.existsSync(donePath) ? JSON.parse(fs.readFileSync(donePath, 'utf8')) : []);
  const files = {};
  const all = [];
  const missing = [];
  const hash = s => createHash('sha256').update(s).digest('hex').slice(0, 12);
  const put = (stem, ext, body) => {
    const name = stem + '-' + hash(body) + ext;
    fs.writeFileSync(path.join(outDir, name), body);
    all.push(name);
    if (!done.has(name)) files[name] = name;
    return name;
  };
  // Pictures ride in 16 packs keyed by the last hex digit of the name's content hash, so a new
  // picture changes one pack. The page loads a pack when one of its pictures scrolls near.
  const packs = new Map();
  for (const name of Array.from(new Set(Array.from(text.matchAll(/"(files\/[A-Za-z0-9._-]+)"/g), m => m[1]))).sort()) {
    const src = path.join(storeDir, name);
    const ext = path.extname(name);
    if (!fs.existsSync(src) || !IMG.has(ext)) { missing.push(name); continue; }
    const key = name.slice(0, -ext.length).slice(-1);
    if (!packs.has(key)) packs.set(key, {});
    packs.get(key)[name] = 'data:image/' + (ext === '.jpg' ? 'jpeg' : ext.slice(1)) + ';base64,' + fs.readFileSync(src).toString('base64');
  }
  const packFiles = {};
  for (const [key, body] of packs) packFiles[key] = put('pack-' + key, '.js', 'Object.assign(window.__DASHBOARD_PICS = window.__DASHBOARD_PICS || {}, ' + JSON.stringify(body) + ');\n');
  const payload = JSON.stringify({ now: new Date(Date.parse(nowIso)).toISOString(), collections, packs: packFiles });
  const css = put('page', '.css', read('page.css'));
  const data = put('data', '.js', 'window.__DASHBOARD_DATA = ' + payload + ';\n');
  const app = put('app', '.js', ['fold.js', 'view.js', 'render.js'].map(read).join('\n;\n'));
  fs.writeFileSync(path.join(outDir, 'index.html'), [
    '<title>Project dashboard</title>',
    '<meta name="claude:viewport-fit-sides" content="cover">',
    `<link rel="stylesheet" href="${css}">`,
    read('page.html').trimEnd(),
    `<script src="${data}"></script>`,
    `<script src="${app}"></script>`, ''].join('\n'));
  fs.writeFileSync(path.join(outDir, 'names.json'), JSON.stringify(all));
  return { files, missing };
}

function main(argv) {
  const [mode, out, ...rest] = argv;
  const opt = name => { const i = rest.indexOf(name); return i >= 0 ? rest[i + 1] : undefined; };
  if (!out || (mode !== 'publish' && mode !== 'snapshot' && mode !== 'shared' && mode !== 'published')) {
    console.error('usage: build_page.mjs publish <out.html>\n       build_page.mjs snapshot <out.html> --data <dir> --now <iso>\n       build_page.mjs shared <out-dir> --project <name> [--now <iso>]');
    return 2;
  }
  if (mode === 'shared' || mode === 'published') {
    const project = opt('--project');
    if (!project || !/^[A-Za-z0-9_-]+$/.test(project)) { console.error('shared needs --project <name>'); return 2; }
    const home = process.env.DASHBOARD_HOME || path.join(os.homedir(), '.claude', 'dashboards');
    const store = path.join(home, project);
    if (!fs.existsSync(path.join(store, 'data'))) { console.error('no local store: ' + store); return 2; }
    if (mode === 'published') {
      const p = path.join(store, 'published.json');
      const old = fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : [];
      const names = JSON.parse(fs.readFileSync(path.join(out, 'names.json'), 'utf8'));
      fs.writeFileSync(p, JSON.stringify(Array.from(new Set(old.concat(names)))));
      console.log('recorded ' + names.length + ' published files');
      return 0;
    }
    const r = buildShared(store, out, opt('--now') || new Date().toISOString());
    console.log(JSON.stringify({ page: path.join(out, 'index.html'), root: out, count: Object.keys(r.files).length, missing: r.missing, files: r.files }));
    return 0;
  }
  let html;
  if (mode === 'publish') html = buildPublish();
  else {
    const dir = opt('--data');
    const now = opt('--now');
    if (!dir || !now) { console.error('snapshot needs --data <dir> and --now <iso>'); return 2; }
    html = buildSnapshot(loadDumpDir(dir), now);
  }
  fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
  fs.writeFileSync(out, html);
  console.log(`wrote ${out} (${mode}, ${html.length} bytes)`);
  if (mode === 'publish') console.log('capabilities: ' + JSON.stringify(CAPABILITIES));
  return 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = main(process.argv.slice(2));
}

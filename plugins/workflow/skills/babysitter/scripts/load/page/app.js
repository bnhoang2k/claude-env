// The load page. One reading arrives every 2 seconds; everything on screen is drawn from it.

const $ = (id) => document.getElementById(id);
const page = $('page'), card = $('card'), list = $('list'), plot = $('plot'), jobs = $('jobs');
const OTHER = 'other', LEFT = 'left', SLOTS = 8;
const GB = 2 ** 30;
const METRICS = ['cpu', 'gpu', 'memory'];
const LABEL = { cpu: 'CPU', gpu: 'GPU', memory: 'Memory' };
const KIND = { graphics: 'Graphics', code: 'Tests and code' };
const LOAD = 88, LINE = 22, MOST = 7;      // the history: pixels of load, then of each job line, and lines in view
const still = matchMedia('(prefers-reduced-motion: reduce)');

// motion-kit v0.5.1: preset "calm", transition "move" (0.38 s, no bounce), as spring speed.
const SPRING = (2 * Math.PI) / (1.2 * 0.38);

let state = null;          // the newest reading
let past = [];             // up to 10 minutes of readings
let names = {};
let metric = 'cpu';
let range = 600;           // seconds of history on screen
let looking = null;        // the past moment on screen, or null for now
let held = false;          // that moment stays when the pointer leaves
let hovered = null;        // {id, x, y} under the pointer
let pinned = null;         // an agent kept lit by a click
let lastHeard = 0;

// Colors: an agent keeps its color for as long as it is on the page.

const slots = new Map();
try {
  for (const [id, n] of JSON.parse(localStorage.getItem('load-colors') || '[]')) slots.set(id, n);
} catch { /* a blocked or broken store only costs the remembered colors */ }

function giveColors() {
  const here = new Set([...state.agents.map((a) => a.id), ...state.spans.map((s) => s.agent), ...past.flatMap((p) => Object.keys(p.cpu))]);
  let changed = false;
  for (const id of slots.keys()) if (!here.has(id)) changed = slots.delete(id);
  const working = (id) => state.spans.some((s) => s.agent === id) || past.some((p) => (p.cpu[id] || 0) >= 0.3 || (p.gpu[id] || 0) >= 3 || (p.memory[id] || 0) >= GB);
  for (const { id } of state.agents) {
    if (id === OTHER || id === LEFT || slots.has(id) || !working(id)) continue;
    if (slots.size >= SLOTS) {                     // an agent quiet for the whole history gives its color up
      const quiet = [...slots.keys()].find((k) => !working(k));
      if (!quiet) continue;
      slots.delete(quiet);
    }
    const taken = new Set(slots.values());
    let slot = 1;
    while (taken.has(slot)) slot++;
    slots.set(id, slot);
    changed = true;
  }
  if (changed) try { localStorage.setItem('load-colors', JSON.stringify([...slots])); } catch { /* as above */ }
}
const colorName = (id) => id === OTHER ? '--other' : id === LEFT ? '--left' : slots.has(id) ? `--c${slots.get(id)}` : '--more';
let inks = {};
function readInks() {
  const css = getComputedStyle(document.documentElement);
  inks = {};
  for (const n of ['--other', '--left', '--more', '--edge', '--surface', '--free', '--count', ...Array.from({ length: SLOTS }, (_, i) => `--c${i + 1}`)]) inks[n] = css.getPropertyValue(n).trim();
}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { readInks(); drawAll(); });

// Pieces are always stacked in the same order: agents by color, then the rest.
const rank = (id) => id === OTHER ? 99 : id === LEFT ? 98 : slots.get(id) ?? 97;
const inOrder = (ids) => [...ids].sort((a, b) => rank(a) - rank(b) || (a < b ? -1 : 1));

// Words

const cores = (v) => v < 0.05 ? '0' : v < 9.95 ? v.toFixed(1) : String(Math.round(v));
const percent = (v) => v > 0 && v < 1 ? '<1%' : `${Math.round(v)}%`;
const bytes = (v) => v >= 0.95 * GB ? `${(v / GB).toFixed(v < 9.95 * GB ? 1 : 0)} GB` : `${Math.round(v / 2 ** 20)} MB`;
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
function lasted(seconds) {
  const s = Math.max(1, Math.round(seconds)), m = Math.floor(s / 60);
  const h = Math.floor(m / 60);
  return s < 60 ? `${s} s` : m < 60 ? `${m} min` : h < 48 ? `${h} h${m % 60 ? ` ${m % 60} min` : ''}` : `${Math.floor(h / 24)} days`;
}
function ago(seconds) {
  const s = Math.max(1, Math.round(seconds));
  return s < 60 ? `${s} s ago` : `${Math.floor(s / 60)} min ${s % 60} s ago`;
}
const STATE = { working: 'Working', idle: 'Idle', background: 'Programs still running', asking: 'Waiting for you' };

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
const setText = (node, text) => { if (node.textContent !== text) node.textContent = text; };

// Text too long for its place is shortened to whole letters that fit; the hover card has all of it.

const ruler = document.createElement('canvas').getContext('2d'), letters = new Intl.Segmenter();
const wide = (text) => ruler.measureText(text.replaceAll('1', '0')).width;      // digits all take the same width on the page
function cut(text, width, lines = 1) {
  if (wide(text) <= width) return text;
  let done = '', rest = text;
  while (lines-- > 1) {                            // full lines first, broken between words
    const words = rest.split(' ');
    let n = 0;
    while (n < words.length && wide(words.slice(0, n + 1).join(' ')) <= width) n++;
    if (!n) break;
    done += `${words.slice(0, n).join(' ')} `;
    rest = words.slice(n).join(' ');
    if (wide(rest) <= width) return done + rest;
  }
  const all = [...letters.segment(rest)].map((s) => s.segment);
  let low = 0, high = all.length;
  while (low < high) {
    const mid = (low + high + 1) >> 1;
    if (wide(`${all.slice(0, mid).join('').trimEnd()}\u2026`) <= width) low = mid; else high = mid - 1;
  }
  return `${done}${all.slice(0, low).join('').trimEnd()}\u2026`;
}
function say(node, text, lines = 1) {
  if (node.full === text) return;
  node.full = text;
  node.lines = lines;
  node.dataset.cut = '';
  node.textContent = text;
}
function trim() {
  const all = [...document.querySelectorAll('[data-cut]')].map((node) => ({ node, width: node.clientWidth }));
  for (const { node, width } of all) {
    const key = `${width} ${node.full}`;
    if (!width || node.fitted === key) continue;
    node.fitted = key;
    const css = getComputedStyle(node);
    ruler.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
    setText(node, css.whiteSpace === 'nowrap' || node.lines > 1 ? cut(node.full, width - 2, node.lines) : node.full);
  }
}

// How much of each meter a reading fills

const full = (m) => m === 'cpu' ? state.host.cores : m === 'gpu' ? 100 : state.host.memory;
function shares(point, m) {
  const parts = point[m];
  if (m !== 'memory') return parts;
  const asked = Object.values(parts).reduce((a, b) => a + b, 0);
  const scale = asked > point.memory_total ? point.memory_total / asked : 1;
  return Object.fromEntries(Object.entries(parts).map(([k, v]) => [k, v * scale]));
}

// Meters: values glide to each new reading, and follow the pointer directly while looking back

const shown = { cpu: new Map(), gpu: new Map(), memory: new Map() };
const totals = { cpu: { x: 0, v: 0, to: 0 }, gpu: { x: 0, v: 0, to: 0 }, memory: { x: 0, v: 0, to: 0 } };

function aim(point, jump) {
  for (const m of METRICS) {
    const to = shares(point, m);
    for (const id of Object.keys(to)) if (!shown[m].has(id)) shown[m].set(id, { x: 0, v: 0, to: 0 });
    for (const [id, s] of shown[m]) s.to = to[id] || 0;
    totals[m].to = point[`${m}_total`];
    if (jump) for (const s of [totals[m], ...shown[m].values()]) { s.x = s.to; s.v = 0; }
  }
  start();
}
let ticking = false, then = 0;
function start() { if (!ticking) { ticking = true; then = performance.now(); requestAnimationFrame(step); } }
function step(now) {
  const dt = Math.min(0.05, (now - then) / 1000);
  then = now;
  let moving = false;
  for (const m of METRICS) {
    const close = full(m) / 5000;
    for (const s of [totals[m], ...shown[m].values()]) {
      const far = s.x - s.to, push = s.v + SPRING * far, fade = Math.exp(-SPRING * dt);
      s.x = s.to + (far + push * dt) * fade;
      s.v = (s.v - SPRING * push * dt) * fade;
      if (Math.abs(s.x - s.to) < close && Math.abs(s.v) < close * 10) { s.x = s.to; s.v = 0; } else moving = true;
    }
    for (const [id, s] of shown[m]) if (!s.to && !s.x) shown[m].delete(id);
  }
  drawMeters();
  if (moving) requestAnimationFrame(step); else ticking = false;
}

const lit = () => pinned || hovered?.id || null;
const faded = (id) => lit() && lit() !== id && known(lit());
const known = (id) => id !== 'free' && id !== 'why';
const paint = (id) => faded(id) ? `color-mix(in srgb, var(${colorName(id)}) 26%, var(--free))` : `var(${colorName(id)})`;

function pieces(m) {
  let at = 0;
  const all = inOrder(shown[m].keys()).map((id) => { const from = at; at += shown[m].get(id).x; return { id, from, to: at }; }).filter((p) => p.to > p.from);
  // Agents too small for a color of their own share one piece, but can still be pointed at.
  all.forEach((p, i) => { p.joined = colorName(p.id) === '--more' && i + 1 < all.length && colorName(all[i + 1].id) === '--more'; });
  return all;
}
function fill(node, from, to, parts, gap) {
  // Hard color stops for the slice [from, to] of the meter, with a thin gap between agents.
  const pct = (v) => ((v - from) / (to - from)) * 100;
  const stops = [];
  parts.forEach((p, i) => {
    if (p.to <= from || p.from >= to) return;
    const a = Math.max(0, pct(p.from)), b = Math.min(100, pct(p.to));
    const last = i === parts.length - 1 || p.to >= to || p.joined;
    const end = last ? `${b}%` : `max(${a}%, calc(${b}% - ${gap}px))`;
    stops.push(`${paint(p.id)} ${a}% ${end}`);
    if (!last) stops.push(`var(--surface) ${end} ${b}%`);
  });
  const reach = Math.min(100, pct(parts.at(-1)?.to ?? 0));
  stops.push(`transparent ${Math.max(0, reach)}% 100%`);
  const image = `linear-gradient(90deg, ${stops.join(', ')})`;
  if (node.dataset.fill !== image) { node.dataset.fill = image; node.style.backgroundImage = image; }
}
function strong(node, value, rest) {
  if (!node.firstElementChild) node.replaceChildren(el('b'), document.createTextNode(''));
  setText(node.firstChild, value);
  if (node.lastChild.data !== rest) node.lastChild.data = rest;
}
function drawMeters() {
  if (!state) return;
  const cells = $('cores');
  const n = state.host.cores;
  if (cells.children.length !== n) {
    cells.replaceChildren(...Array.from({ length: n }, () => el('i')));
    cells.classList.toggle('many', n > 24);
    page.style.setProperty('--columns', n <= 12 ? n : Math.ceil(n / 2));
  }
  const cpu = pieces('cpu');
  [...cells.children].forEach((c, i) => fill(c, i, i + 1, cpu, 2));
  fill($('gpu'), 0, 100, pieces('gpu'), 2);
  fill($('memory'), 0, state.host.memory, pieces('memory'), 2);
  strong($('cpu-total'), cores(totals.cpu.x), ` of ${n} cores`);
  strong($('gpu-total'), percent(totals.gpu.x), '');
  const swapped = point().swapped || 0;
  strong($('memory-total'), (totals.memory.x / GB).toFixed(0), ` of ${Math.round(state.host.memory / GB)} GB${swapped >= GB ? `, ${bytes(swapped)} on disk` : ''}`);
}

// History

function canvas(node) {
  const { width, height } = node.getBoundingClientRect();
  const r = devicePixelRatio || 1;
  if (node.width !== Math.round(width * r) || node.height !== Math.round(height * r)) {
    node.width = Math.round(width * r); node.height = Math.round(height * r);
  }
  const g = node.getContext('2d');
  g.setTransform(r, 0, 0, r, 0, 0);
  g.clearRect(0, 0, width, height);
  return { g, width, height };
}
const across = (t, width) => width * (1 - (state.now.t - t) / range);
const inRange = () => { const i = past.findIndex((p) => p.t >= state.now.t - range); return i > 0 ? past.slice(i - 1) : past; };

function drawHistory() {
  const { g, width } = canvas($('history'));
  if (!width) return;
  const height = LOAD, top = full(metric), past = inRange();
  g.strokeStyle = inks['--edge'];
  g.lineWidth = 1;
  for (const y of [0.5, height / 2, height - 0.5]) { g.beginPath(); g.moveTo(0, y); g.lineTo(width, y); g.stroke(); }
  if (past.length < 2) return;
  const base = past.map(() => 0);
  const parts = past.map((p) => {
    const out = {};                               // agents without a color of their own are one band
    for (const [id, v] of Object.entries(shares(p, metric))) { const k = colorName(id) === '--more' && id !== lit() ? 'more' : id; out[k] = (out[k] || 0) + v; }
    return out;
  });
  for (const id of inOrder(new Set(parts.flatMap((p) => Object.keys(p))))) {
    const low = [...base];
    parts.forEach((p, i) => { base[i] += p[id] || 0; });
    g.beginPath();
    past.forEach((p, i) => g.lineTo(across(p.t, width), height - (base[i] / top) * height));
    for (let i = past.length - 1; i >= 0; i--) g.lineTo(across(past[i].t, width), height - (low[i] / top) * height);
    g.closePath();
    g.globalAlpha = faded(id) ? 0.25 : 1;
    g.fillStyle = inks[colorName(id)];
    g.fill();
  }
  g.globalAlpha = 1;
}

// Jobs over time: one line for each agent. An outlined stretch is a wait, a filled one is a turn.

function stretches() {
  const now = state.now.t, byAgent = new Map();
  for (const s of [...state.spans].sort((a, b) => a.from - b.from)) {
    if (!byAgent.has(s.agent)) byAgent.set(s.agent, []);
    const mine = byAgent.get(s.agent), wait = !s.turn, end = s.to || now;
    // Waits of one agent for the same kind of turn are one stretch, and so are the turns of a job that took them all
    const same = mine.find((m) => m.kind === s.kind && m.wait === wait && (wait ? m.end >= s.from : m.text === s.text && Math.abs(m.from - s.from) < 3));
    if (same) { same.end = Math.max(same.end, end); same.open ||= !s.to; same.jobs++; } else mine.push({ agent: s.agent, kind: s.kind, text: s.text, wait, from: s.from, end, open: !s.to, jobs: 1 });
  }
  for (const mine of byAgent.values()) {
    for (const w of mine) {
      if (!w.wait || w.open) continue;
      // The end of a wait is seen a reading late, so it can overlap the turn that ended it
      const turn = mine.find((m) => !m.wait && m.kind === w.kind && m.from > w.from && m.from < w.end && w.end - m.from < 15);
      if (turn) w.end = turn.from;
    }
  }
  return byAgent;
}
function jobLines() {
  const from = state.now.t - range, all = stretches(), out = [];
  const order = [...state.agents.map((a) => a.id).filter((id) => all.has(id)), ...[...all.keys()].filter((id) => !state.agents.some((a) => a.id === id)).sort()];
  for (const id of order) {
    const lines = [];
    for (const m of all.get(id)) {
      const line = lines.find((l) => l.at(-1).end <= m.from + 0.5) || lines[lines.push([]) - 1];
      line.push(m);
    }
    const seen = lines.map((l) => l.filter((m) => m.end > from)).filter((l) => l.length);
    seen.forEach((parts, i) => out.push({ id, first: !i, key: `${id} ${i}`, parts }));
  }
  return out;
}
const fits = (words, width) => words.find((w) => wide(w) + 20 <= width) || '';
function inkOn(color) {
  // Black or white, whichever reads better on this color
  const [r, g, b] = [1, 3, 5].map((i) => { const v = parseInt(color.slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 ? '#000' : '#fff';
}
function says(m, width) {
  if (!m.wait) { const text = width < 44 ? '' : cut(m.text || 'A job', width - 18); return text.length > 3 ? text : ''; }
  const time = lasted(m.end - m.from), word = m.open ? 'Waiting' : 'Waited', who = m.jobs > 1 && m.kind !== 'you' ? `${m.jobs} jobs ${word.toLowerCase()}` : word;
  return fits([`${who} for ${turnOf(m.kind)}, ${time}`, m.kind === 'you' ? `For you, ${time}` : `${word} ${time}`, time], width);
}
let tallest = 0;
function drawJobs() {
  const lines = jobLines(), width = plot.getBoundingClientRect().width, from = state.now.t - range;
  ruler.font = `500 12px ${getComputedStyle(document.body).fontFamily}`;
  jobs.hidden = !lines.length && !tallest;
  tallest = Math.max(tallest, lines.length > MOST ? MOST - 0.5 : lines.length);       // the area grows but never shrinks, so the lists below hold still
  jobs.style.height = `${tallest * LINE}px`;
  const old = new Map([...jobs.children].map((r) => [r.dataset.key, r]));
  lines.forEach((l, i) => {
    let row = old.get(l.key);
    old.delete(l.key);
    if (!row) {
      row = el('div', 'line');
      row.dataset.key = l.key;
      row.dataset.id = l.id;
      const name = el('span', 'name');
      name.append(el('span', 'dot'), el('span'));
      row.append(name, el('div', 'track'));
    }
    if (jobs.children[i] !== row) jobs.insertBefore(row, jobs.children[i] || null);
    row.style.setProperty('--color', `var(${colorName(l.id)})`);
    row.style.setProperty('--ink', inkOn(inks[colorName(l.id)]));
    row.firstChild.hidden = !l.first;
    say(row.firstChild.lastChild, nameOf(l.id));
    const track = row.lastChild;
    while (track.children.length > l.parts.length) track.lastChild.remove();
    l.parts.forEach((m, n) => {
      const bar = track.children[n] || track.appendChild(el('i'));
      const a = Math.max(0, across(m.from, width)), b = across(m.end, width);
      bar.className = m.kind === 'you' ? (m.open ? 'you' : 'you done') : m.wait ? 'wait' : 'turn';
      bar.stretch = m;
      bar.style.left = `${(a / width) * 100}%`;
      bar.style.width = `${(Math.max(3, b - a - (m.open ? 0 : 1)) / width) * 100}%`;
      setText(bar, says(m, b - a));
    });
  });
  for (const row of old.values()) row.remove();
  scrolled();
  dimJobs();
}
function scrolled() {
  const top = jobs.scrollTop, bottom = top + jobs.clientHeight;
  jobs.classList.toggle('more', jobs.scrollHeight > bottom + 4);
  [...jobs.children].forEach((row, i) => row.classList.toggle('away', (i + 1) * LINE <= top || i * LINE >= bottom));
}
// While a wait is pointed at, the turns that kept it waiting at that moment stay lit
const kept = (m, t) => !m.wait && m.from <= t && (m.open || m.end > t);
const inTheWay = (wait, t) => [...jobs.querySelectorAll('.turn')].map((b) => b.stretch).filter((m) => m.kind === wait.kind && kept(m, t));
function dimJobs() {
  const m = hovered?.stretch, way = m?.wait && m.kind !== 'you' ? inTheWay(m, point().t) : null;
  for (const bar of jobs.querySelectorAll('i')) bar.classList.toggle('dim', way ? !way.includes(bar.stretch) && !(bar.stretch.wait && bar.stretch.from === m.from && bar.stretch.agent === m.agent) : !!faded(bar.stretch.agent));
}
function drawTrends() {
  const past = inRange();
  for (const row of list.children) {
    const node = row.querySelector('canvas');
    if (!node || !node.offsetParent) continue;
    const id = row.dataset.id, { g, width, height } = canvas(node);
    const values = past.map((p) => p[metric][id] || 0);
    const floor = metric === 'cpu' ? 1 : metric === 'gpu' ? 10 : GB;
    const top = Math.max(floor, ...values);
    if (past.length < 2) continue;
    const y = (v) => height - 1.5 - (v / top) * (height - 3);
    g.beginPath();
    past.forEach((p, i) => g.lineTo(across(p.t, width), y(values[i])));
    g.strokeStyle = inks[colorName(id)];
    g.lineWidth = 1.5;
    g.lineJoin = 'round';
    g.stroke();
  }
}

// Agents

const ICON = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6.5 3.5h-3v9h9v-3M9.5 2.5h4v4M13.5 2.5 7.5 8.5"/></svg>';
function opener(link) {
  const open = el('a', 'open');
  open.innerHTML = ICON;
  open.setAttribute('aria-label', 'Open this session');
  if (link) open.href = link;
  return open;
}
function makeRow(id) {
  const row = el('div', 'row item');
  row.dataset.id = id;
  row.tabIndex = 0;
  row.setAttribute('role', 'listitem');
  const who = el('span', 'who'), box = el('span', 'names'), trend = el('span', 'trend');
  box.append(el('b'), el('small'));
  who.append(el('span', 'dot'), box);
  who.append(opener());
  trend.append(document.createElement('canvas'));
  row.append(who, trend, el('span', 'cpu'), el('span', 'gpu'), el('span', 'memory'));
  return row;
}
const turnOf = (kind) => kind === 'you' ? 'you' : `a ${kind === 'code' ? 'test' : 'graphics'} turn`;
// The wait that holds an agent up: its longest one, unless something else of its own is busy
function waitOf(a) {
  const wait = a.tasks?.filter((t) => t.wait).sort((x, y) => x.wait.since - y.wait.since)[0]?.wait;
  return wait && !a.tasks.some((t) => !t.wait && t.cpu >= 0.2) ? wait : null;
}
function under(a) {
  if (looking) {
    const then = state.spans.filter((s) => s.agent === a.id && s.from <= looking.t && (s.to || Infinity) > looking.t);
    const had = then.find((s) => s.turn) || then[0];
    return had ? (had.turn ? had.text : `Waiting for ${turnOf(had.kind)}`) : '';
  }
  if (a.id === OTHER) return '';
  if (a.state === 'left') return plural(new Set(a.programs.map((p) => p.from)).size, 'ended session');
  if (a.ask) return a.ask;
  const wait = waitOf(a);
  if (wait) return `Waiting for ${turnOf(wait.kind)}, ${lasted(state.now.t - wait.since)}`;
  if (a.state === 'background') return a.programs[0] ? `Still running ${a.programs[0].name}` : STATE.background;
  if (a.state === 'working') return a.step?.text || a.doing || 'Working';
  return 'Idle';
}
function drawList() {
  const agents = state.agents, p = point();
  const old = new Map([...list.children].map((r) => [r.dataset.id, r]));
  let at = list.firstElementChild;
  for (const a of agents) {
    const row = old.get(a.id) || makeRow(a.id);
    old.delete(a.id);
    if (row === at) at = at.nextElementSibling; else list.insertBefore(row, at);
    const colored = slots.has(a.id) || a.id === OTHER || a.id === LEFT;
    row.style.setProperty('--depth', a.depth);
    row.style.setProperty('--color', colored ? `var(${colorName(a.id)})` : 'transparent');
    row.style.setProperty('--ring', colored ? 'transparent' : 'var(--more)');
    setText(row.querySelector('b'), a.title);
    const small = row.querySelector('small'), words = under(a);
    say(small, words);
    small.hidden = !words && !looking;
    small.classList.toggle('asks', a.state === 'asking' && !looking);
    const open = row.querySelector('.open');
    open.hidden = !a.link;
    if (a.link && open.getAttribute('href') !== a.link) open.href = a.link;
    for (const [m, say] of [['cpu', cores], ['gpu', percent], ['memory', bytes]]) {
      const v = p[m][a.id] || 0, cell = row.querySelector(`.${m}`), text = say(v);
      setText(cell, text);
      cell.classList.toggle('zero', text === '0' || text === '0%' || text === '0 MB');
    }
    const used = (m) => p[m][a.id] || 0;
    row.setAttribute('aria-label', [a.title, words, `${cores(used('cpu'))} cores`, `${percent(used('gpu'))} of the GPU`, bytes(used('memory'))].filter(Boolean).join(', '));
  }
  for (const row of old.values()) row.remove();
  setText(document.querySelector('.head .who'), agents.some((a) => a.id !== OTHER && a.id !== LEFT) ? 'Agent' : 'No agents running');
}
// Turns

const WHY = {
  taken: ['All turns are taken', 'Every turn is taken. The longest wait goes first.'],
  'needs-all': ['Needs every turn', 'It needs every turn at once, so it starts when all the others finish.'],
  'behind-all': ['Behind a job that needs every turn', 'The job in front needs every turn at once, so nobody passes it.'],
  'behind-ended': ['A turn is stuck', 'A job ended without giving its turn back.'],
  'no-ticket': ['Not in the line', 'It did not join the line. It takes any turn that comes free, so others can pass it.'],
  free: ['A turn is free', 'A turn is free for it. Its own script has not taken it yet.'],
};
const nameOf = (id) => id === OTHER ? 'Unknown agent' : names[id] || 'Ended session';
function moment() {
  // Who had turns and who waited, now or at the moment under the pointer
  if (!looking) return state.turns;
  const out = {};
  for (const kind of Object.keys(KIND)) {
    const then = state.spans.filter((s) => s.kind === kind && s.from <= looking.t && (s.to || Infinity) > looking.t).map((s) => ({ ...s, since: s.from }));
    out[kind] = { held: then.filter((s) => s.turn), line: then.filter((s) => !s.turn).sort((a, b) => a.since - b.since) };
  }
  return out;
}
function questions() {
  // What agents ask the user, now or at the moment on screen
  if (looking) return state.spans.filter((s) => s.kind === 'you' && s.from <= looking.t && (s.to || Infinity) > looking.t).map((s) => ({ ...s, since: s.from, you: true }));
  return state.agents.filter((a) => a.ask).map((a) => ({ agent: a.id, text: a.ask, since: a.asked, link: a.link, you: true })).sort((a, b) => a.since - b.since);
}
function dot(id) {
  const d = el('span', 'dot');
  d.style.setProperty('--color', id ? `var(${colorName(id)})` : 'transparent');
  if (!id) d.style.setProperty('--ring', 'var(--other)');
  return d;
}
function job(t, place) {
  const row = el('div', place ? 'job waits' : 'job'), box = el('span', 'names');
  row.dataset.id = t.agent;
  row.tabIndex = 0;
  row.setAttribute('role', 'listitem');
  const waited = point().t - t.since;
  const why = place ? WHY[t.why]?.[0] : t.ended ? 'Ended, never gave it back' : '';
  row.job = { ...t, place };
  const what = el('b'), who = el('small', t.ended ? 'asks' : ''), under = (why ? `${why}, ` : '') + nameOf(t.agent);
  say(what, t.text || 'A job', 2);
  say(who, under);
  box.append(what, who);
  row.setAttribute('aria-label', [t.text || 'A job', under, lasted(waited)].join(', '));
  const mark = place ? el('span', 'place', String(place)) : dot(t.agent);
  mark.style.setProperty('--color', `var(${colorName(t.agent)})`);
  row.append(mark, box, el('time', '', lasted(waited)));
  if (t.link) box.append(opener(t.link));
  return row;
}
function drawTurns() {
  const out = [], now = moment(), asked = questions();
  let waiting = asked.length;
  const you = el('div', 'group');
  you.setAttribute('role', 'listitem');
  you.append(el('p', 'title', 'You'), el('p', '', asked.length ? `${asked.length} waiting` : 'No questions'));
  out.push(you, ...asked.map((t) => job(t)));
  for (const [kind, title] of Object.entries(KIND)) {
    const { held, line } = now[kind];
    waiting += line.length;
    const head = el('div', 'group'), free = state.of - held.length;
    head.setAttribute('role', 'listitem');
    head.append(el('p', 'title', title));
    for (let n = 1; n <= state.of; n++) head.append(dot(held.find((h) => h.turn === n)?.agent));
    head.append(el('p', '', line.length ? `${line.length} waiting` : free === state.of ? 'All free' : free ? `${free} free` : 'All taken'));
    out.push(head);
    const same = new Map();                       // one job can hold every turn
    for (const h of held) same.set(`${h.agent} ${h.text} ${Math.round(h.since / 3)}`, h);
    out.push(...[...same.values()].map((h) => job(h)), ...line.map((t, i) => job(t, i + 1)));
    if (!held.length && !line.length) out.push(el('p', 'quiet', 'No heavy jobs'));
  }
  // A job keeps its row from one reading to the next, so focus and scroll stay where they are
  const box = $('turns'), old = new Map(), key = (row) => row.job && `${row.job.agent} ${row.job.text} ${row.job.since}`;
  for (const row of box.children) if (key(row) && !old.has(key(row))) old.set(key(row), row);
  const rows = out.map((row) => {
    const kept = old.get(key(row));
    if (!kept) return row;
    old.delete(key(row));
    kept.className = row.className;
    kept.setAttribute('aria-label', row.getAttribute('aria-label'));
    kept.job = row.job;
    kept.replaceChildren(...row.childNodes);
    return kept;
  });
  for (const row of [...box.children]) if (!rows.includes(row)) row.remove();
  rows.forEach((row, i) => { if (box.children[i] !== row) box.insertBefore(row, box.children[i] || null); });
  setText($('waiting-count'), waiting ? String(waiting) : '');
  for (const row of box.children) row.classList.toggle('lit', !!lit() && row.dataset.id === lit());
}

function light() {
  const id = lit();
  for (const row of list.children) {
    row.classList.toggle('lit', row.dataset.id === id);
    row.classList.toggle('pinned', row.dataset.id === pinned);
  }
  for (const row of $('turns').children) row.classList.toggle('lit', !!id && row.dataset.id === id);
  drawMeters();
  drawHistory();
  dimJobs();
}

// Header

function headline() {
  const line = Object.values(moment()).reduce((n, k) => n + k.line.length, 0);
  const you = questions().length;
  const waits = (line ? `, ${plural(line, 'job')} waiting for a turn` : '') + (you ? `, ${you} waiting for you` : '');
  const end = past.indexOf(point()), recent = past.slice(Math.max(0, end - 4), end + 1);
  const mean = (m, id) => recent.reduce((s, p) => s + (p[m][id] || 0), 0) / recent.length;
  const ids = new Set(recent.flatMap((p) => [...Object.keys(p.cpu), ...Object.keys(p.gpu)]));
  let best = null, most = 0;
  for (const id of ids) {
    const load = Math.max(mean('cpu', id) / state.host.cores, mean('gpu', id) / 100) * (id === headline.id ? 1.25 : 1);
    if (load > most) { most = load; best = id; }
  }
  const total = (m) => recent.reduce((s, p) => s + p[`${m}_total`], 0) / recent.length;
  if (most < 0.15 && Math.max(total('cpu') / state.host.cores, total('gpu') / 100) >= 0.4) {
    const n = [...ids].filter((id) => id !== OTHER && id !== LEFT && (mean('cpu', id) >= 0.3 || mean('gpu', id) >= 3)).length;
    headline.id = null;
    say($('headline'), n > 1 ? `${n} agents ${looking ? 'were' : 'are'} sharing the Mac` : `Many small programs ${looking ? 'were' : 'are'} running`);
    say($('subline'), `${cores(total('cpu'))} of ${state.host.cores} cores, ${percent(total('gpu'))} of the GPU${waits}`);
    return;
  }
  if (most < 0.15) {
    headline.id = null;
    say($('headline'), looking ? 'Nothing heavy was running' : 'Nothing heavy is running');
    say($('subline'), `${cores(state.host.cores - point().cpu_total)} of ${state.host.cores} cores free${waits}`);
    return;
  }
  headline.id = best;
  const many = best === OTHER;
  const name = many ? 'Your apps and macOS' : best === LEFT ? 'A program left running' : names[best] || 'An ended session';
  say($('headline'), `${name} ${looking ? (many ? 'were' : 'was') : (many ? 'are' : 'is')} using the most`);
  say($('subline'), `${cores(mean('cpu', best))} of ${state.host.cores} cores, ${percent(mean('gpu', best))} of the GPU${waits}`);
}
function clock() {
  const stale = lastHeard && Date.now() - lastHeard > 8000;
  page.classList.toggle('stale', stale);
  page.classList.toggle('past-view', !!looking && !stale);
  const time = (t) => new Date(t).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  setText($('clock-text'), stale ? `Stopped at ${time(lastHeard)}` : looking ? ago(state.now.t - looking.t) : state ? 'Live' : 'Starting');
  document.title = !state ? 'Mac load' : stale ? 'Mac load, stopped' : `${state.agents.some((a) => a.ask) ? `(${state.agents.filter((a) => a.ask).length}) ` : ''}CPU ${Math.round((state.now.cpu_total / state.host.cores) * 100)}% GPU ${Math.round(state.now.gpu_total)}%`;
}

const point = () => looking || state.now;
function drawAll() {
  if (!state) return;
  drawList();
  drawTurns();
  drawJobs();
  light();
  drawTrends();
  headline();
  trim();
  clock();
  needle();
  if (hovered) showCard();
}

// Hover card

const matters = (p) => p.cpu >= 0.05 || p.gpu >= 1 || p.memory >= 0.1 * GB;
function programs(a) {
  const table = el('table'), head = el('tr');
  for (const t of ['Running', 'Cores', 'GPU', 'Memory']) head.append(el('th', '', t));
  table.append(head);
  for (const p of a.programs.filter(matters).slice(0, 5)) {
    const tr = el('tr'), name = el('td', '', p.name);
    if (p.count > 1) name.append(el('span', '', ` x${p.count}`));
    if (p.from) name.append(el('span', '', ` ${p.from}`));
    tr.append(name, el('td', '', cores(p.cpu)), el('td', '', percent(p.gpu)), el('td', '', bytes(p.memory)));
    table.append(tr);
  }
  return table;
}
function fillCard() {
  const { id } = hovered, out = [];
  if (hovered.job) {
    const { job: j } = hovered, time = lasted(point().t - j.since);
    out.push(el('h3', '', j.text || 'A job'), el('p', 'state', nameOf(id)));
    if (j.place) {
      out.push(el('p', 'now', `Waiting for ${time}, number ${j.place} in line`));
      if (WHY[j.why]) out.push(el('p', 'now', WHY[j.why][1]));
    } else if (j.you) out.push(el('p', 'now', `Waiting for you, ${time}`));
    else out.push(el('p', 'now', j.ended ? `This job ended without giving its turn back. It still blocks others.` : `Has had its turn for ${time}`));
  } else if (hovered.stretch) {
    const m = hovered.stretch, time = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    const when = `${lasted(m.end - m.from)}, ${m.open ? `since ${time(m.from)}` : `${time(m.from)} to ${time(m.end)}`}`;
    out.push(el('h3', '', m.wait && m.jobs > 1 && m.kind !== 'you' ? `${m.jobs} jobs` : m.text || 'A job'), el('p', 'state', nameOf(id)));
    out.push(el('p', 'now', `${m.wait ? (m.open ? 'Waiting for' : 'Waited for') : (m.open ? 'Has' : 'Had')} ${turnOf(m.kind)}: ${when}`));
    if (m.wait && m.kind !== 'you') {
      const way = inTheWay(m, point().t);
      out.push(el('p', 'reason', way.length ? `Who had ${m.kind === 'code' ? 'test' : 'graphics'} turns then` : 'No job had a turn then'));
      for (const w of way) {
        const line = el('div', 'holder'), box = el('span');
        box.append(el('b', '', nameOf(w.agent)), document.createTextNode(` ${w.text || 'A job'}`));
        line.append(dot(w.agent), box);
        out.push(line);
      }
    }
  } else if (id === 'why') out.push(el('p', '', $('why-text').textContent));
  else if (id === 'free') {
    const p = point(), m = hovered.metric;
    out.push(el('h3', '', m === 'cpu' ? `${cores(Math.max(0, state.host.cores - p.cpu_total))} cores free` : m === 'gpu' ? `${percent(100 - p.gpu_total)} of the GPU free` : `${bytes(state.host.memory - p.memory_total)} free`));
  } else {
    const a = state.agents.find((x) => x.id === id);
    out.push(el('h3', '', a?.title || names[id] || 'Ended session'));
    if (!a) out.push(el('p', 'state', 'Ended'));
    else {
      const wait = !looking && !a.ask && waitOf(a), say = wait ? `Waiting for ${turnOf(wait.kind)}` : STATE[a.state];
      if (say) out.push(el('p', 'state', a.step ? `${say}, step ${a.step.at} of ${a.step.of}` : say));
      if (!looking) {
        const now = a.ask || a.step?.text;
        if (now) out.push(el('p', 'now', now));
        const tasks = (a.tasks || []).slice(-4);
        if (a.doing && !a.ask && a.state === 'working' && !tasks.some((t) => t.text === a.doing)) out.push(el('p', 'now', a.doing));
        for (const t of tasks) {
          const line = el('div', 'task'), since = state.now.t - (t.wait?.since ?? t.since);
          line.append(el('span', '', t.text), el('span', '', t.wait ? `waiting ${lasted(since)}` : lasted(since)));
          out.push(line);
          if (t.wait) out.push(el('p', 'reason', `Number ${t.wait.place} in line. ${WHY[state.turns[t.wait.kind].line[t.wait.place - 1]?.why]?.[1] || ''}`));
        }
        if (a.programs.some(matters)) out.push(programs(a));
      } else {
        const p = looking;
        out.push(el('p', 'now', `${cores(p.cpu[id] || 0)} cores, ${percent(p.gpu[id] || 0)} of the GPU, ${bytes(p.memory[id] || 0)}`));
      }
      const place = [a.folder, a.branch].filter(Boolean).join(', ');
      if (place) out.push(el('p', 'place', place));
    }
  }
  card.classList.toggle('short', !known(id));
  card.replaceChildren(...out);
}
function showCard() {
  fillCard();
  card.hidden = false;
  const { width, height } = card.getBoundingClientRect(), edge = 12;
  const x = Math.min(Math.max(edge, hovered.x + 16), innerWidth - width - edge);
  let y = hovered.bottom + 8;
  if (y + height > innerHeight - edge) y = hovered.top - height - 8;
  y = Math.max(edge, Math.min(y, innerHeight - height - edge));
  card.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  card.classList.add('on');
}
function hover(next) {
  const before = lit();
  hovered = next;
  if (next) showCard(); else { card.classList.remove('on'); }
  if (before !== lit()) light(); else dimJobs();
}
card.addEventListener('transitionend', () => { if (!hovered) card.hidden = true; });

// A mouse shows the card while it is over a part. A finger shows it with a tap, until the next tap elsewhere.
const followed = [];
function follow(node, show) {
  followed.push(node);
  node.addEventListener('pointermove', (e) => { if (e.pointerType !== 'touch') show(e); });
  node.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch') hover(null); });
  node.addEventListener('click', show);
}
addEventListener('click', (e) => { if (!followed.some((n) => n.contains(e.target))) hover(null); });

function meterHover(node, m) {
  follow(node, (e) => {
    if (!state) return;
    let box = node.getBoundingClientRect(), value;
    if (m === 'cpu') {
      const i = [...node.children].findIndex((c) => { const b = c.getBoundingClientRect(); return e.clientX >= b.left - 3 && e.clientX <= b.right + 3 && e.clientY >= b.top - 3 && e.clientY <= b.bottom + 3; });
      if (i < 0) return;
      box = node.children[i].getBoundingClientRect();
      value = i + Math.min(1, Math.max(0, (e.clientX - box.left) / box.width));
    } else value = ((e.clientX - box.left) / box.width) * full(m);
    const on = pieces(m).find((p) => value >= p.from && value < p.to);
    hover({ id: on ? on.id : 'free', metric: m, x: e.clientX, top: box.top, bottom: box.bottom });
  });
  node.addEventListener('click', () => { if (hovered && known(hovered.id)) { pin(hovered.id); reveal(); } });
}
meterHover($('cores'), 'cpu');
meterHover($('gpu'), 'gpu');
meterHover($('memory'), 'memory');

const spot = (row, x) => { const b = row.getBoundingClientRect(); return { id: row.dataset.id, x: x ?? b.left + 24, top: b.top, bottom: b.bottom }; };
const pin = (id) => { pinned = pinned === id ? null : id; light(); };
function reveal() {
  // A pin made elsewhere brings its agent into view in the list
  const row = pinned && [...list.children].find((r) => r.dataset.id === pinned);
  if (!row) return;
  const a = row.getBoundingClientRect(), b = list.getBoundingClientRect();
  if (a.top < b.top) list.scrollTop += a.top - b.top - 4;
  else if (a.bottom > b.bottom) list.scrollTop += a.bottom - b.bottom + 4;
}
function rows(box, kind, after) {
  // Agents and turns are read the same way: point, tap, or Tab and arrows; click or Enter pins
  const show = (row, x) => hover(row ? { ...spot(row, x), job: row.job, box } : null);
  follow(box, (e) => show(e.target.closest(kind), e.clientX));
  box.addEventListener('scroll', () => { if (hovered?.box === box) hover(null); });
  box.addEventListener('click', (e) => {
    const row = e.target.closest(kind);
    if (!row || e.target.closest('.open')) return;
    pin(row.dataset.id);
    if (!pinned && e.pointerType === 'touch') hover(null);
    after?.();
  });
  box.addEventListener('focusin', (e) => { if (e.target.matches(`${kind}:focus-visible`)) show(e.target); });
  box.addEventListener('focusout', () => hover(null));
  box.addEventListener('keydown', (e) => {
    const all = [...box.querySelectorAll(kind)], at = all.indexOf(e.target);
    if (at < 0) return;
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pin(e.target.dataset.id); after?.(); }
    const next = e.key === 'ArrowDown' ? all[at + 1] : e.key === 'ArrowUp' ? all[at - 1] : null;
    if (next) { e.preventDefault(); next.focus(); }
  });
}
rows(list, '.item');
rows($('turns'), '.job', reveal);
const why = $('why');
followed.push(why);
const explain = () => { const b = why.getBoundingClientRect(); hover({ id: 'why', x: b.left - 16, top: b.top, bottom: b.bottom }); };
why.addEventListener('pointerenter', explain);
why.addEventListener('focus', explain);
why.addEventListener('click', explain);
why.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch') hover(null); });
why.addEventListener('blur', () => hover(null));
addEventListener('keydown', (e) => { if (e.key === 'Escape') { pinned = null; hover(null); live(); light(); } });

// Looking back

function look(p) {
  if (p === looking) return;
  looking = p;
  needle();
  const back = p ? Math.round(p.t - state.now.t) : 0;
  plot.setAttribute('aria-valuenow', back);
  plot.setAttribute('aria-valuetext', p ? ago(-back) : 'Now');
  aim(point(), !!p || still.matches);
  drawList();
  drawTurns();
  headline();
  trim();
  clock();
}
function needle() {
  if (!looking) return;
  if (looking.t < state.now.t - range) return live();        // it has left the history on screen
  $('needle').style.left = `${across(looking.t, plot.getBoundingClientRect().width)}px`;
}
function hold(on) {
  held = on && !!looking;
  page.classList.toggle('held', held);
  $('live').hidden = !held;
}
function live() { hold(false); look(null); }
$('live').addEventListener('click', () => { live(); plot.focus({ focusVisible: false }); });
function nearest(t) {
  return past.reduce((a, b) => Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a);
}
function scrub(e) {
  if (!past.length) return;
  const name = e.target.closest('.name');
  if (name) {                                  // the names are not on the time line
    if (!held) look(null);
    return hover(spot(name.parentElement, e.clientX));
  }
  const b = plot.getBoundingClientRect(), x = Math.min(1, Math.max(0, (e.clientX - b.left) / b.width));
  if (!held) look(nearest(state.now.t - (1 - x) * range));
  const bar = e.target.closest('.track i');
  hover(bar ? { ...spot(bar.closest('.line'), e.clientX), stretch: bar.stretch } : null);
}
// A click keeps the moment on screen, so the lists can be read; a click on the line lets go.
// A finger keeps it when it lifts.
for (const area of [plot, jobs]) {
  followed.push(area);
  area.addEventListener('pointerdown', (e) => { if (e.pointerType === 'touch') { hold(false); scrub(e); } });
  area.addEventListener('pointermove', scrub);
  area.addEventListener('pointerup', (e) => { if (e.pointerType === 'touch') hold(true); });
  area.addEventListener('pointercancel', () => { if (!held) live(); });
  area.addEventListener('click', (e) => {
    const name = e.target.closest('.name');
    if (name) { pin(name.parentElement.dataset.id); reveal(); return; }
    if (e.pointerType === 'touch' || !past.length) return;
    const b = plot.getBoundingClientRect(), same = held && Math.abs(e.clientX - b.left - across(looking.t, b.width)) < 8;
    hold(false);
    scrub(e);
    if (!same) hold(true);
  });
  area.addEventListener('pointerleave', (e) => {
    if (e.pointerType === 'touch') return;
    hover(null);
    if (!held && !plot.contains(e.relatedTarget) && !jobs.contains(e.relatedTarget)) look(null);
  });
}
jobs.addEventListener('scroll', () => { hover(null); scrolled(); });
plot.addEventListener('keydown', (e) => {
  const by = { ArrowLeft: -1, ArrowRight: 1, PageUp: -15, PageDown: 15 }[e.key];
  if (!by || !past.length) return;
  e.preventDefault();
  const i = Math.max(0, past.indexOf(point()) + by);
  if (i >= past.length - 1) return live();
  look(past[i]);
  hold(true);
});
function choices(name, choose) {
  const tabs = [...document.querySelectorAll(`button[data-${name}]`)];
  const pick = (tab) => {
    for (const t of tabs) { t.setAttribute('aria-checked', t === tab); t.tabIndex = t === tab ? 0 : -1; }
    choose(tab.dataset[name]);
  };
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => { if (state) pick(t); });
    t.addEventListener('keydown', (e) => {
      const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
      if (by && state) { e.preventDefault(); const n = tabs[(i + by + tabs.length) % tabs.length]; n.focus(); pick(n); }
    });
  });
}
choices('metric', (v) => { metric = v; setText($('trend-head'), LABEL[v]); drawHistory(); drawTrends(); });
choices('range', (v) => {
  range = Number(v);
  setText($('axis-from'), `${lasted(range)} ago`);
  setText($('axis-mid'), `${lasted(range / 2)} ago`);
  plot.setAttribute('aria-valuemin', -range);
  needle();
  drawHistory();
  if (state) { drawJobs(); trim(); }
  drawTrends();
});
choices('show', (v) => { $('lists').dataset.show = v; trim(); drawTrends(); reveal(); });

// Data

async function get(path) {
  const r = await fetch(path, { signal: AbortSignal.timeout(5000) });
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
function take(next) {
  if (!next.now) return;
  const first = !state;
  if (next.history) past = next.history;
  else if (next.now.t !== past.at(-1)?.t) past.push(next.now);
  past = past.filter((p) => p.t >= next.now.t - next.keep);
  if (past.at(-1)) next.now = past.at(-1);
  if (looking && !past.includes(looking)) looking = past.find((p) => p.t === looking.t) || null;
  if (!looking) hold(false);
  state = next;
  names = next.names;
  if (Date.now() / 1000 - next.now.t < 25) lastHeard = Date.now();
  if (pinned && !(pinned in names)) pinned = null;
  giveColors();
  page.classList.remove('waiting');
  aim(point(), still.matches || (first && document.hidden));
  drawAll();
}
let behind = true;
async function poll() {
  try {
    take(await get(behind ? '/api/history' : '/api/now'));
    behind = false;
  } catch {
    behind = true;            // after a gap, fetch the whole history again
    if (state) clock();
  }
  setTimeout(poll, state ? 2000 : 500);
}
addEventListener('resize', () => { if (state) { drawHistory(); drawJobs(); trim(); drawTrends(); } });
readInks();
poll();

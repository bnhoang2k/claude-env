// Settles what the ruler can only guess at, on the page as it is drawn.
//   Contrast: lintapple works out what is behind a text from the CSS. Over a picture, a canvas or a gradient
//     it cannot, and reports "contrast could not be measured". Here the letters are hidden and shown again,
//     and each letter is compared with the pixels right around its strokes. The worst letter decides.
//   Size: a page that grows as a whole on a big screen (a larger font size on <html>) is judged by its sizes
//     before it grew.
// It only ever looks at a finding lintapple made. A text it cannot read keeps that finding, with the reason.
// Not seen: a state that only shows on hover, focus or a click, and a change that comes and goes between two
// of the places it scrolls to. A page that changes while it scrolls needs a test of its own for that.

const PLACES = 16, STEP = 240;     // how many places down the page, and how far apart at least
const PANELS = 6;                  // panels that scroll by themselves
const AGAIN = 1000;                // ms between the two looks where the page opens
const SETTLE = 120, TRIES = 8;     // ms between two looks, and how often a moving place is looked at again
const FAINT_SHARE = 0.1;           // a letter fails when more than this share of its outline is too faint
// While it reads: nothing fades when the letters change color, and a cover that lets the pointer through still counts.
const STILL = '[data-lint-read], [data-lint-read] * { transition: none !important; } * { pointer-events: auto !important; }';
// The letters in one color, with nothing else of the text drawn. The part of a pixel that a letter covers is the
// difference between the letters in white and in black, whatever lies behind them.
const LETTERS = color => `[data-lint-now] { color: ${color} !important; -webkit-text-fill-color: ${color} !important;
  -webkit-text-stroke-color: transparent !important; text-shadow: none !important; text-decoration-color: transparent !important; }
  text[data-lint-now], tspan[data-lint-now] { fill: ${color} !important; stroke: transparent !important; }
  [data-lint-now][data-lint-clip], [data-lint-clip]:has([data-lint-now]) { background-image: none !important; background-color: transparent !important; }`;

// A style of the reader's own, put in through the CSSOM: a page may forbid <style> tags (Content-Security-Policy).
async function style(page, css) {
  const sheet = await page.evaluateHandle(css => { const s = new CSSStyleSheet(); s.replaceSync(css); document.adoptedStyleSheets.push(s); return s; }, css);
  return { remove: () => sheet.evaluate(s => { document.adoptedStyleSheets = document.adoptedStyleSheets.filter(x => x !== s); }) };
}

// lintapple's own selectors (html > body:nth-of-type(1) > ...), walked by hand: a tag name such as o:p is not valid in one.
const mark = (page, name, findings) => page.evaluate(({ name, selectors }) => selectors.forEach((selector, i) => {
  let e = document.documentElement;
  for (const part of selector.split(' > ').slice(1)) { const [, tag, at] = part.match(/^(.+):nth-of-type\((\d+)\)$/); e = [...e.children].filter(c => c.tagName.toLowerCase() === tag)[at - 1]; }
  e.setAttribute(name, i);
}), { name, selectors: findings.map(f => f.selector) });

export const unmeasured = f => f.rule === 'text-contrast' && f.status === 'unresolved';

// In the page: the letters of each marked text that are on the screen now.
function lettersNow(count) {
  const pen = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const rgba = color => { pen.clearRect(0, 0, 1, 1); pen.fillStyle = '#000'; pen.fillStyle = color; pen.fillRect(0, 0, 1, 1); return [...pen.getImageData(0, 0, 1, 1).data]; };
  const up = function* (e) { for (; e; e = e.parentElement ?? e.getRootNode().host) yield e; };
  const paints = e => {
    const s = getComputedStyle(e);
    if (!e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    return /^(img|canvas|video|iframe|path|rect|circle|ellipse|polygon|text|object|embed)$/i.test(e.tagName) || rgba(s.backgroundColor)[3] > 0 || s.backgroundImage !== 'none'
      || s.backdropFilter !== 'none' || [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) || ['::before', '::after'].some(p => getComputedStyle(e, p).content !== 'none');
  };
  for (const e of document.querySelectorAll('[data-lint-clip]')) e.removeAttribute('data-lint-clip');
  return Array.from({ length: count }, (_, i) => {
    const e = document.querySelector(`[data-lint-read="${i}"]`);
    if (!e) return { gone: true };
    const s = getComputedStyle(e), svg = e instanceof SVGElement;
    let opacity = 1, blended = false, clip = [0, 0, innerWidth, innerHeight], painted = false;
    for (const n of up(e)) {
      const c = getComputedStyle(n);
      opacity *= Number(c.opacity);
      if (c.visibility === 'hidden') opacity = 0;
      if (c.mixBlendMode !== 'normal' || c.filter !== 'none' || c.maskImage !== 'none') blended = true;
      if (c.webkitBackgroundClip === 'text') { painted = true; n.setAttribute('data-lint-clip', ''); }
      if (n !== document.documentElement && n !== document.body && (c.overflowX !== 'visible' || c.overflowY !== 'visible')) {
        const r = n.getBoundingClientRect();
        clip = [Math.max(clip[0], r.left), Math.max(clip[1], r.top), Math.min(clip[2], r.right), Math.min(clip[3], r.bottom)];
      }
    }
    const field = e.matches('input, textarea, select');
    const px = parseFloat(s.fontSize), large = px >= 24 || (px >= 56 / 3 && Number(s.fontWeight) >= 700);
    const color = rgba(svg ? s.fill : s.webkitTextFillColor);
    const out = { opacity, large, field, color: painted || svg && !/^(rgb|lab|okl|lch|color|hsl)/.test(s.fill) ? null : color, shadow: [e, ...e.querySelectorAll('*')].some(n => getComputedStyle(n).textShadow !== 'none'), blended, extra: [e, e.parentElement].some(n => ['::before', '::after'].some(p => /"[^"]*[^\s"][^"]*"/.test(getComputedStyle(n, p).content))), letters: [], total: 0, covered: false };
    if (field || opacity === 0) return out;
    let at = 0;
    for (const node of e.childNodes) {
      if (node.nodeType !== 3) continue;
      for (let i = 0; i < node.data.length; i++) {
        if (!node.data[i].trim()) continue;
        const id = at++, range = document.createRange();
        range.setStart(node, i); range.setEnd(node, i + 1);
        const r = range.getBoundingClientRect();
        if (r.width < 0.5 || r.height < 0.5) continue;
        out.total++;
        const box = [Math.max(r.left, clip[0]), Math.max(r.top, clip[1]), Math.min(r.right, clip[2]), Math.min(r.bottom, clip[3])];
        if (box[2] - box[0] < (r.width) * 0.9 || box[3] - box[1] < r.height * 0.6) continue;
        for (const [fx, fy] of [[0.5, 0.5], [0.25, 0.35], [0.75, 0.35], [0.25, 0.7], [0.75, 0.7]]) {
          for (const top of document.elementsFromPoint(r.left + r.width * fx, r.top + r.height * fy)) {
            if (top === e || top.contains(e) || e.contains(top)) break;
            if (paints(top)) { out.covered = true; break; }
          }
        }
        out.letters.push([id, ...box]);
      }
    }
    return out;
  });
}

// The texts in as few groups as it takes for no two in a group to lie over each other. A label on a big number is read with the
// number still drawn behind it. Letters side by side in a line only touch, so they stay together.
function apart(texts) {
  const box = t => t.letters.reduce((m, l) => [Math.min(m[0], l[1]), Math.min(m[1], l[2]), Math.max(m[2], l[3]), Math.max(m[3], l[4])], [Infinity, Infinity, -Infinity, -Infinity]);
  const over = (a, b) => Math.min(a[2], b[2]) - Math.max(a[0], b[0]) > 1 && Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > 1;
  const boxes = texts.map(box), groups = [];
  texts.forEach((t, i) => {
    const meets = j => over(boxes[i], boxes[j]) && t.letters.some(a => over(a.slice(1), boxes[j]) && texts[j].letters.some(b => over(a.slice(1), b.slice(1))));
    const group = groups.find(g => !g.some(meets));
    if (group) group.push(i); else groups.push([i]);
  });
  return groups;
}

// In the lab page: each letter against the pixels around its strokes, from a picture with and one without the letters.
async function compare({ shots, texts, share }) {
  const read = async png => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${png}`)).blob());
    const c = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true });
    c.drawImage(image, 0, 0);
    return c.getImageData(0, 0, image.width, image.height);
  };
  const [on, off, white, black, again] = await Promise.all(shots.map(read)), W = on.width, H = on.height;
  const light = ([r, g, b]) => { const f = v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  const at = (d, i) => [d.data[i], d.data[i + 1], d.data[i + 2]], gap = (a, b) => Math.max(...a.map((v, k) => Math.abs(v - b[k])));
  return texts.map(({ letters, color, opacity, large }) => {
    const need = large ? 3 : 4.5, done = [];
    let worst = null;
    for (const [id, l, t, r, b] of letters) {
      const x0 = Math.max(0, Math.floor(l) - 1), y0 = Math.max(0, Math.floor(t)), x1 = Math.min(W, Math.ceil(r) + 1), y1 = Math.min(H, Math.ceil(b)), w = x1 - x0;
      const cover = new Float32Array(w * (y1 - y0));
      let peak = 0, top = 0;
      for (let k = 0; k < cover.length; k++) {
        const i = ((y0 + Math.floor(k / w)) * W + x0 + k % w) * 4;
        if (gap(at(on, i), at(again, i)) > 6) return { moving: true };
        cover[k] = (white.data[i + 1] - black.data[i + 1]) / 255;
        if (cover[k] > peak) { peak = cover[k]; top = i; }
      }
      if (peak < 0.05) return { reason: 'some letters are not drawn' };
      const alpha = color ? (color[3] / 255) * opacity : 1, behind = at(off, top);
      const ink = back => color ? back.map((v, k) => color[k] * alpha + v * (1 - alpha)) : at(on, top);
      // The strongest pixel of the letter has to show the color that the page gives it.
      const solid = color ? behind.map((v, k) => v + (color[k] - v) * (color[3] / 255) * peak) : null;
      if (solid && gap(solid, at(on, top)) > 24) return { reason: 'the letters are not drawn in their own color' };
      const around = [], inside = k => cover[k] > peak * 0.3;
      for (let k = 0; k < cover.length; k++) {
        const x = k % w;
        if (!(inside(k) || (x > 0 && inside(k - 1)) || (x < w - 1 && inside(k + 1)) || inside(k - w) || inside(k + w))) continue;
        const back = at(off, ((y0 + Math.floor(k / w)) * W + x0 + x) * 4);
        around.push(ratio(light(ink(back)), light(back)));
      }
      around.sort((a, b) => a - b);
      const value = around[Math.floor(around.length * share)];
      if (!worst || value < worst.ratio) worst = { ratio: value, fails: value < need };
      done.push(id);
    }
    return { done, worst };
  });
}

async function read(page, lab, findings) {
  const n = findings.length, all = findings.map((_, i) => i);
  const state = findings.map(() => ({ seen: new Set(), total: 0, worst: null, reason: null }));
  const settled = i => state[i].reason || state[i].worst?.fails;
  await mark(page, 'data-lint-read', findings);
  const still = await style(page, STILL);
  // Only the part of the screen that holds the letters, and twice as many frames as it needs: the style just changed.
  const cdp = await page.context().newCDPSession(page);
  const shot = async clip => {
    await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
    return (await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, clip: { x: clip.x, y: clip.y, width: clip.width, height: clip.height, scale: 1 } })).data;
  };
  const drawn = async (color, clip) => { const letters = await style(page, LETTERS(color)); const png = await shot(clip); await letters.remove(); return png; };
  // Pictures are taken in page coordinates, letters are measured on the screen.
  const around = async texts => {
    const all = texts.flatMap(t => t.letters ?? []), edge = (k, pick, by) => Math[pick === Math.min ? 'floor' : 'ceil'](all.reduce((m, l) => pick(m, l[k]), pick === Math.min ? Infinity : -Infinity)) + by;
    const x = Math.max(0, edge(1, Math.min, -2)), y = Math.max(0, edge(2, Math.min, -2)), at = await page.evaluate(() => [scrollX, scrollY]);
    return { x, y, width: edge(3, Math.max, 2) - x, height: edge(4, Math.max, 2) - y, left: x, top: y, ...(at[0] || at[1] ? { x: x + at[0], y: y + at[1] } : {}) };
  };
  const moved = (letters, clip) => letters.map(([id, l, t, r, b]) => [id, l - clip.left, t - clip.top, r - clip.left, b - clip.top]);
  let first = null;

  const look = async () => {
    let open = all.filter(i => !settled(i)), moving = [];
    for (let round = 0; round < TRIES && open.length; round++) {
      await page.waitForTimeout(SETTLE);
      const now = await page.evaluate(lettersNow, n);
      first ??= now.map(t => t.opacity);
      open = open.filter(i => {
        const t = now[i], s = state[i];
        if (t.gone) return false;
        if (t.field) s.reason = 'text in a field';
        else if (t.blended) s.reason = 'blended, filtered or masked';
        else if (t.shadow) s.reason = 'the letters have a shadow';
        else if (t.extra) s.reason = 'some of its words come from the style sheet';
        s.total = Math.max(s.total, t.total);
        if (s.reason || !t.letters.length) return false;
        if (t.opacity < first[i] - 0.02) return false;  // fading in or out as the page scrolls
        if (t.covered) { s.reason = 'something lies over the letters'; return false; }
        return true;
      });
      if (!open.length) break;
      const clip = await around(open.map(i => now[i]));
      const before = await shot(clip);
      await page.waitForTimeout(SETTLE);
      const on = await shot(clip);
      if (before !== on) continue;  // still scrolling or fading: look again
      const texts = open.map(i => ({ ...now[i], letters: moved(now[i].letters, clip) })), groups = apart(texts), shots = [];
      for (const group of groups) {
        await page.evaluate(ids => document.querySelectorAll('[data-lint-read]').forEach(e => e.toggleAttribute('data-lint-now', ids.includes(Number(e.dataset.lintRead)))), group.map(k => open[k]));
        shots.push([await drawn('transparent', clip), await drawn('#fff', clip), await drawn('#000', clip)]);
      }
      const again = await shot(clip), results = [];
      for (const [g, group] of groups.entries()) {
        const read = await lab.evaluate(compare, { shots: [on, ...shots[g], again], texts: group.map(k => texts[k]), share: FAINT_SHARE });
        group.forEach((k, at) => { results[k] = read[at]; });
      }
      moving = [];
      results.forEach((r, k) => {
        const s = state[open[k]];
        if (r.moving) { moving.push(open[k]); return; }
        if (r.reason) { s.reason = r.reason; return; }
        for (const id of r.done) s.seen.add(id);
        if (r.worst && (!s.worst || r.worst.ratio < s.worst.ratio)) s.worst = r.worst;
      });
      open = moving;
    }
    for (const i of open) state[i].reason ??= 'the page keeps moving behind it';
  };

  // Where the page opens, twice: words and pictures can arrive late.
  await look();
  await page.waitForTimeout(AGAIN);
  await look();
  // Then down the page, and down every panel that scrolls by itself.
  const panels = await page.evaluate(max => {
    const own = [...document.querySelectorAll('body *')].filter(e => e.scrollHeight > e.clientHeight + 8 && e.clientHeight > 40 && /auto|scroll/.test(getComputedStyle(e).overflowY)).slice(0, max);
    return [document.scrollingElement, ...own].map((e, i) => { e.setAttribute('data-lint-panel', i); return { from: e.scrollTop, range: e.scrollHeight - e.clientHeight }; });
  }, PANELS);
  const go = (i, y) => page.evaluate(({ i, y }) => document.querySelector(`[data-lint-panel="${i}"]`)?.scrollTo({ top: y, behavior: 'instant' }), { i, y });
  for (let i = 0; i < panels.length; i++) {
    const { from, range } = panels[i], places = Math.min(PLACES, Math.ceil(range / STEP));
    for (let k = 0; k <= places && range > 0 && !all.every(settled); k++) { await go(i, range * k / places); await look(); }
    if (range > 0) await go(i, from);
  }
  // Letters that none of those places had on the screen.
  for (const i of all) {
    while (!settled(i) && state[i].seen.size < state[i].total) {
      const before = state[i].seen.size;
      await page.evaluate(({ i, seen }) => {
        const e = document.querySelector(`[data-lint-read="${i}"]`);
        let at = 0;
        for (const node of e?.childNodes ?? []) if (node.nodeType === 3) for (let k = 0; k < node.data.length; k++) if (node.data[k].trim() && !seen.includes(at++)) {
          const r = document.createRange(); r.setStart(node, k); r.setEnd(node, k + 1);
          e.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'instant' });
          scrollBy({ top: r.getBoundingClientRect().top - innerHeight / 2, behavior: 'instant' });
          return;
        }
      }, { i, seen: [...state[i].seen] });
      await look();
      if (state[i].seen.size === before) break;
    }
    if (!settled(i) && (!state[i].worst || state[i].seen.size < state[i].total)) state[i].reason = 'some letters never came onto the screen';
  }
  await go(0, panels[0].from);
  await still.remove();
  await page.evaluate(() => { for (const a of ['read', 'clip', 'panel', 'now']) for (const e of document.querySelectorAll(`[data-lint-${a}]`)) e.removeAttribute(`data-lint-${a}`); });
  return state;
}

// The size findings that are on the list once <html> is back at 16px. The page is measured again, so a size that never grew stays a finding.
async function fitting(page, sizes, policy) {
  await mark(page, 'data-lint-size', sizes);
  const still = await style(page, STILL);
  const fits = await page.evaluate(({ count, rules, all }) => {
    const root = document.documentElement, had = root.getAttribute('style'), grown = parseFloat(getComputedStyle(root).fontSize) > 16;
    root.style.setProperty('transition', 'none', 'important');
    root.style.setProperty('font-size', '16px', 'important');
    const fits = Array.from({ length: count }, (_, i) => {
      const e = document.querySelector(`[data-lint-size="${i}"]`);
      return grown && (rules.find(r => e.closest(r.selector))?.sizes ?? all).some(s => Math.abs(parseFloat(getComputedStyle(e).fontSize) - s) < 0.05);
    });
    if (had === null) root.removeAttribute('style'); else root.setAttribute('style', had);
    for (const e of document.querySelectorAll('[data-lint-size]')) e.removeAttribute('data-lint-size');
    return fits;
  }, { count: sizes.length, rules: policy.typeRules, all: policy.fontSizes });
  await still.remove();
  return new Set(sizes.filter((_, i) => fits[i]));
}

// lintapple's findings, with the ones it guessed at settled. `lab` is an empty page of the same browser.
export async function settle(page, lab, findings, policy) {
  const tally = { passed: 0, failed: 0, unread: 0, grown: 0 }, out = [];
  const sizes = findings.filter(f => f.rule === 'font-size'), fits = sizes.length ? await fitting(page, sizes, policy) : new Set();
  const open = findings.filter(unmeasured), readings = open.length ? await read(page, lab, open) : [];
  for (const f of findings) {
    if (fits.has(f)) { tally.grown++; continue; }
    if (!unmeasured(f)) { out.push(f); continue; }
    const { reason, worst } = readings[open.indexOf(f)];
    if (reason) { tally.unread++; out.push({ ...f, message: `${f.message} The drawn page could not settle it: ${reason}.` }); continue; }
    if (!worst.fails) { tally.passed++; continue; }
    tally.failed++;
    const found = `${Math.floor(worst.ratio * 100) / 100}:1 text contrast at its faintest letter, read from the drawn page`;
    out.push({ ...f, status: 'failed', actual: found, message: `Expected ${f.expected}. Found ${found}.`, fix: 'Increase the contrast between the text and what is drawn behind it.' });
  }
  return { findings: out, tally };
}

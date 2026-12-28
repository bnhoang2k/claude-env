// lintapple's page check, with the findings it can only guess at settled on the drawn page (drawn.mjs).
// ui-check.mjs and story-gate.mjs run this in place of the lintapple command; the report looks the same.
//   npx -y -p lintapple@0.1.20 node ${CLAUDE_PLUGIN_ROOT}/skills/lint-ui/lint-run.mjs <url> [--config path] [--ready selector]
// Exit 0 = pass. 1 = findings. 2 = the check did not finish.
import { readFileSync, realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { settle, unmeasured } from './drawn.mjs';
import { findLintapple, findPlaywright } from './shared.mjs';

const TIMEOUT = 15_000;  // lintapple's own limit for one page check
const SIDE_BY_SIDE = 2;  // views at once

// The same page setup as lintapple's checkUrl (src/index.js), which closes the page before it returns.
export async function lint(browser, { checkPage, validatePolicy }, url, { policy: input = {}, ready } = {}) {
  const policy = validatePolicy(input);
  const view = async (viewport, colorScheme) => {
    const context = await browser.newContext({ viewport, colorScheme, reducedMotion: 'reduce', locale: 'en-US', timezoneId: 'UTC', deviceScaleFactor: 1 });
    const labs = await browser.newContext();
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(TIMEOUT);
      const response = await page.goto(url, { waitUntil: 'load', timeout: TIMEOUT });
      if (response && !response.ok()) throw new Error(`Page returned HTTP ${response.status()} at ${response.url()}.`);
      if (ready) await page.locator(ready).waitFor({ state: 'visible' });
      let timer;
      const late = new Promise((_, no) => { timer = setTimeout(() => no(new Error('Page checks exceeded the time limit.')), TIMEOUT); });
      const { findings, suppressed } = await Promise.race([checkPage(page, policy), late]).finally(() => clearTimeout(timer));
      // When the drawn page cannot be read at all, lintapple's own findings stand.
      const settled = await settle(page, await labs.newPage(), findings, policy).catch(error => ({ findings, tally: { passed: 0, failed: 0, unread: findings.filter(unmeasured).length, grown: 0 }, stopped: error.message.split('\n')[0] }));
      return { viewport, colorScheme, suppressed, ...settled };
    } finally { await context.close(); await labs.close(); }
  };
  const todo = policy.viewports.flatMap(viewport => policy.colorSchemes.map(scheme => [viewport, scheme])), views = [];
  const next = async () => { for (let i; (i = views.length) < todo.length;) { views.push(null); views[i] = await view(...todo[i]); } };
  await Promise.all(Array.from({ length: SIDE_BY_SIDE }, next));
  return views;
}

// A Mac draws with its real graphics chip: a 3D page is ready in time, and looks as it does to a visitor.
export async function openBrowser({ launchBrowser }) {
  const chromium = process.platform === 'darwin' ? findPlaywright()?.chromium : null;
  try { if (chromium) return await chromium.launch({ args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] }); }
  catch { /* not downloaded yet: lintapple's starter does that */ }
  return launchBrowser();
}

async function main(args) {
  const flag = name => { const i = args.indexOf(name); return i >= 0 ? args.splice(i, 2)[1] : undefined; };
  const config = flag('--config'), ready = flag('--ready');
  if (args.length !== 1 || args[0].startsWith('--')) throw new Error('Usage: lint-run.mjs <url> [--config path] [--ready selector]');
  const lintapple = await findLintapple(), browser = await openBrowser(lintapple);
  let views;
  try { views = await lint(browser, lintapple, args[0], { policy: config ? JSON.parse(readFileSync(config, 'utf8')) : {}, ready }); }
  finally { await browser.close(); }
  const sum = get => views.reduce((n, v) => n + get(v), 0), total = sum(v => v.findings.length);
  console.log(`${total ? 'Failed' : 'Passed'}: ${total} UI findings across ${views.length} page checks.`);
  const [passed, failed, unread, grown] = ['passed', 'failed', 'unread', 'grown'].map(k => sum(v => v.tally[k]));
  if (passed + failed + unread) console.log(`Contrast read from the drawn page: ${passed} passed, ${failed} failed, ${unread} not read (they stay findings).`);
  for (const why of new Set(views.map(v => v.stopped).filter(Boolean))) console.log(`The drawn page could not be read, so lintapple's own findings stand: ${why}`);
  if (grown) console.log(`Sizes on the scale before the whole page grew: ${grown}`);
  for (const v of views) for (const f of v.findings) console.log(`\n${f.rule} (${v.viewport.width}px, ${v.colorScheme}, initial)\n${f.selector}\n${f.message}\nFix: ${f.fix}`);
  const left = sum(v => v.suppressed.length);
  if (left) console.log(`\n${left} findings excluded by policy.`);
  return total ? 1 : 0;
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { process.exitCode = await main(process.argv.slice(2)); }
  catch (error) { console.error(`UI check could not finish: ${error.message}`); process.exitCode = 2; }
}

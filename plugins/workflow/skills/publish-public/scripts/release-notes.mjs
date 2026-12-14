// Release notes for one version, read from the repo's CHANGELOG.md, plain words first.
//
// Usage: node release-notes.mjs <repo> <version>   prints the notes; exits 1 when they are missing
//
// Why: a tag on GitHub shows only a commit. People who click it need to know what changed
// without reading code. So every version's CHANGELOG section starts with an
// "### In plain words" list: short sentences a non-programmer can follow. The GitHub release
// shows that list first, then the full notes.
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

export const PLAIN = "### In plain words";

/** The notes for `version` as { plain, details }, or throws with what to add. */
export function releaseNotes(changelog, version) {
  const v = String(version).replace(/^v/, "");
  const lines = changelog.split("\n");
  const start = lines.findIndex((l) => new RegExp(`^## v?${v.replace(/\./g, "\\.")}\\s*$`).test(l));
  if (start < 0) throw new Error(`CHANGELOG.md has no "## ${v}" section. Add one before the release.`);
  let end = lines.findIndex((l, i) => i > start && /^## /.test(l));
  if (end < 0) end = lines.length;
  const body = lines.slice(start + 1, end);
  const p = body.findIndex((l) => l.trim() === PLAIN);
  if (p < 0) throw new Error(`The "## ${v}" section has no "${PLAIN}" list. Add 2-5 short bullets that say what changed for the person using it.`);
  // The list ends at the first line that is not blank, a bullet, or a bullet's indented
  // continuation; a paragraph or heading after it belongs to the details.
  let q = body.findIndex((l, i) => i > p && l.trim() !== "" && !/^\s*[-*] /.test(l) && !/^\s{2,}\S/.test(l));
  if (q < 0) q = body.length;
  const plain = body.slice(p + 1, q).join("\n").trim();
  if (!/^\s*[-*] \S/m.test(plain)) throw new Error(`The "${PLAIN}" list for ${v} is empty. Add 2-5 short bullets.`);
  const details = [...body.slice(0, p), ...body.slice(q)].join("\n").trim()
    .replace(/^### Details\s*\n/, "").trim();  // the release body adds its own Details heading
  return { plain, details };
}

/** Markdown for the GitHub release body. */
export function releaseBody({ plain, details }) {
  return `## In plain words\n\n${plain}\n` + (details ? `\n## Details\n\n${details}\n` : "");
}

if (import.meta.url === pathToFileURL(process.argv[1] || "").href) {
  const [repo, version] = process.argv.slice(2);
  try {
    if (!repo || !version) throw new Error("usage: node release-notes.mjs <repo> <version>");
    const file = join(repo, "CHANGELOG.md");
    if (!existsSync(file)) throw new Error(`${file} does not exist. Add it with a "## ${version}" section that starts with "${PLAIN}".`);
    process.stdout.write(releaseBody(releaseNotes(readFileSync(file, "utf8"), version)));
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
}

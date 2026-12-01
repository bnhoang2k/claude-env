#!/usr/bin/env python3
"""Find and register a repo's live dashboards.

A repo can hold many dashboards, one per project. The registry is `.claude-dashboards.json`
at the repo root, committed:

    {"schema": 2, "dashboards": [
      {"project": "<slug>", "dashboard": "<https Artifact link>", "purpose": "<one sentence>",
       "paths": ["<repo-relative folder or glob>", ...], "status": "active" | "archived"}
    ]}

The older single link file `.claude-dashboard.json` (schema 1) still counts, as one dashboard
that covers the whole repo.

Commands:
  find [--project NAME] [--path P] [--hint]
      Exit 0: one dashboard fits. Prints its entry as one JSON line.
      Exit 3: the repo has no dashboard. Prints "no dashboard".
      Exit 4: the repo has dashboards, but none or several fit. Prints
              {"schema": 2, "dashboards": [...active entries...]}; run again with --project.
      Exit 2: bad input.
      --path is repo-relative (default: the current folder). --project picks by name.
      --hint prints the session-start hint line instead, and always exits 0.
  add --project NAME --dashboard URL --purpose TEXT --path P [--path P ...]
      Appends one entry to the registry in the checkout (creating it, and folding in a legacy
      link file). Prints the files to commit.
  archive --project NAME
      Marks an entry archived. A dashboard leaves the registry only this way, so an older
      branch cannot bring a deleted entry back.

Sources, merged: the checkout, then origin's default branch (local remote-tracking ref, no
network), then the local default branch. A registry entry from an earlier source wins for the
same project, so a worktree on an old branch still finds dashboards added on the default
branch since. The legacy file is taken from the first source that has one. Nothing is ever
read from inside the git directory.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

REGISTRY = ".claude-dashboards.json"
LEGACY = ".claude-dashboard.json"
LINK_RE = re.compile(r"^https://[A-Za-z0-9._~:/?#@=%+-]+$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
GLOB_CHARS = set("*?[")
HINT_MAX = 8


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def repo_top():
    out = git("rev-parse", "--show-toplevel")
    return out.strip() if out else None


def default_branches():
    """Origin's default branch name (or None), and the local default branch name."""
    default = None
    ref = git("symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    if ref:
        default = ref.strip()[len("refs/remotes/origin/"):]
    else:
        for name in ("main", "master"):
            if git("rev-parse", "-q", "--verify", f"refs/remotes/origin/{name}") is not None:
                default = name
                break
    return default, default or "main"


def parse(text):
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def sources(top):
    """Yield (registry dict or None, legacy dict or None) per source, in precedence order."""
    def read_file(name):
        path = os.path.join(top, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                return parse(fh.read())
        return None

    yield read_file(REGISTRY), read_file(LEGACY)
    origin, local = default_branches()
    refs = ([f"origin/{origin}"] if origin else []) + [local]
    for ref in refs:
        yield parse(git("show", f"{ref}:{REGISTRY}")), parse(git("show", f"{ref}:{LEGACY}"))


def norm_entry(raw):
    if not isinstance(raw, dict):
        return None
    project, link = raw.get("project"), raw.get("dashboard")
    if not isinstance(project, str) or not project or not isinstance(link, str) or not link:
        return None
    paths = raw.get("paths")
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths) or not paths:
        paths = ["."]
    status = raw.get("status") if raw.get("status") in ("active", "archived") else "active"
    purpose = raw.get("purpose") if isinstance(raw.get("purpose"), str) else ""
    return {"schema": 2, "project": project, "dashboard": link, "purpose": purpose,
            "paths": paths, "status": status}


def load(top):
    entries, legacy = {}, None
    for reg, leg in sources(top):
        if reg and isinstance(reg.get("dashboards"), list):
            for raw in reg["dashboards"]:
                e = norm_entry(raw)
                if e and e["project"] not in entries:
                    entries[e["project"]] = e
        if leg and legacy is None:
            e = norm_entry(leg)
            if e:
                e = dict(leg, paths=["."], status="active", legacy=True)
                legacy = e
    out = list(entries.values())
    if legacy and not any(e["dashboard"] == legacy["dashboard"] or e["project"] == legacy.get("project")
                          for e in out):
        out.append(legacy)
    return out


def clean_path(p):
    p = p.replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    p = p.rstrip("/")
    return "" if p in (".", "") else p


def score(rel, pattern):
    """How specifically `pattern` covers repo-relative `rel`: -1 for no, else a length."""
    p = clean_path(pattern)
    if p == "":
        return 0
    if any(c in GLOB_CHARS for c in p):
        if fnmatch.fnmatchcase(rel, p) or fnmatch.fnmatchcase(rel, p + "/*"):
            literal = re.split(r"[*?\[]", p, maxsplit=1)[0]
            return len(literal) + 1
        return -1
    return len(p) + 1 if rel == p or rel.startswith(p + "/") else -1


def choose(active, rel, project):
    if project is not None:
        hits = [e for e in active if e["project"] == project]
        return hits[0] if len(hits) == 1 else None
    best, best_score = [], -1
    for e in active:
        s = max(score(rel, p) for p in e["paths"])
        if s > best_score:
            best, best_score = [e], s
        elif s == best_score and s >= 0:
            best.append(e)
    return best[0] if best_score >= 0 and len(best) == 1 else None


def public(e):
    return {k: v for k, v in e.items() if k != "legacy"}


def safe_project(name):
    return name if isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,64}", name) else None


def hint(found, active):
    tail = "Report through workflow:project-dashboard."
    if found is not None:
        link = found["dashboard"] if LINK_RE.match(found["dashboard"]) else None
        name = safe_project(found.get("project"))
        if found.get("legacy") or not name:
            return f"This project has a live dashboard: {link}. {tail}" if link else f"This project has a live dashboard. {tail}"
        return f"Project {name} has a live dashboard: {link}. {tail}" if link else f"Project {name} has a live dashboard. {tail}"
    if not active:
        return ""
    parts = []
    for e in active[:HINT_MAX]:
        name = safe_project(e.get("project")) or "unnamed"
        link = e["dashboard"] if LINK_RE.match(e["dashboard"]) else "(link withheld)"
        parts.append(f"{name} {link}")
    more = f" and {len(active) - HINT_MAX} more" if len(active) > HINT_MAX else ""
    return (f"This repo has {len(active)} live dashboards: {'; '.join(parts)}{more}. "
            f"Run find_dashboard.sh --project <name> for the one your task belongs to, then {tail[0].lower()}{tail[1:]}")


def cmd_find(args):
    project, path, want_hint = None, None, False
    it = iter(args)
    for a in it:
        if a == "--project":
            project = next(it, None)
        elif a == "--path":
            path = next(it, None)
        elif a == "--hint":
            want_hint = True
        else:
            if want_hint:
                return 0
            print(f"unknown argument: {a}", file=sys.stderr)
            return 2
    top = repo_top()
    if not top:
        if not want_hint:
            print("no dashboard")
        return 0 if want_hint else 3
    if path is None:
        rel = clean_path(os.path.relpath(os.path.realpath(os.getcwd()), os.path.realpath(top)))
    else:
        rel = clean_path(path)
    if rel.startswith("..") or os.path.isabs(rel):
        rel = ""
    active = [e for e in load(top) if e["status"] == "active"]
    found = choose(active, rel, project) if active else None
    if want_hint:
        line = hint(found, active)
        if line:
            print(line)
        return 0
    if not active:
        print("no dashboard")
        return 3
    if found is not None:
        print(json.dumps(public(found)))
        return 0
    print(json.dumps({"schema": 2, "dashboards": [public(e) for e in active]}))
    return 4


def fail(msg):
    print(msg, file=sys.stderr)
    return 2


def read_checkout(top):
    path = os.path.join(top, REGISTRY)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            data = parse(fh.read())
        if not data or not isinstance(data.get("dashboards"), list):
            return None, path
        return data, path
    return {"schema": 2, "dashboards": []}, path


def write_registry(path, data):
    data["dashboards"].sort(key=lambda e: e.get("project", ""))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


def cmd_add(args):
    opts, paths = {}, []
    it = iter(args)
    for a in it:
        if a in ("--project", "--dashboard", "--purpose"):
            opts[a[2:]] = next(it, None)
        elif a == "--path":
            paths.append(next(it, None))
        else:
            return fail(f"unknown argument: {a}")
    project, link, purpose = opts.get("project"), opts.get("dashboard"), opts.get("purpose")
    if not project or not SLUG_RE.match(project):
        return fail("--project must be a lowercase slug: letters, digits and dashes, at most 48")
    if not link or not LINK_RE.match(link):
        return fail("--dashboard must be a plain https link")
    if not purpose or "\n" in purpose or len(purpose) > 200:
        return fail("--purpose must be one sentence on one line, at most 200 characters")
    if not paths or any(p is None for p in paths):
        return fail("give at least one --path: a repo-relative folder or glob the dashboard covers")
    cleaned = []
    for p in paths:
        c = clean_path(p)
        parts = c.split("/")
        if os.path.isabs(p) or ".." in parts or parts[0] == ".git":
            return fail(f"--path must stay inside the repo and outside .git: {p}")
        cleaned.append(c or ".")
    top = repo_top()
    if not top:
        return fail("not inside a git repo")
    data, path = read_checkout(top)
    if data is None:
        return fail(f"{REGISTRY} is not a valid registry; fix it by hand first")
    commit = [REGISTRY]
    legacy_path = os.path.join(top, LEGACY)
    if os.path.isfile(legacy_path):
        with open(legacy_path, encoding="utf-8") as fh:
            leg = norm_entry(parse(fh.read()) or {})
        if leg and not any(e.get("dashboard") == leg["dashboard"] for e in data["dashboards"]):
            leg = {k: leg[k] for k in ("project", "dashboard", "purpose")} | {"paths": ["."], "status": "active"}
            data["dashboards"].append(leg)
        os.remove(legacy_path)
        commit.append(LEGACY)
    taken = {e.get("project") for e in data["dashboards"]}
    for e in load(top):
        taken.add(e["project"])
    if project in taken:
        return fail(f"project {project} already has a dashboard; pick another name or archive it first")
    entry = {"project": project, "dashboard": link, "purpose": purpose, "paths": cleaned, "status": "active"}
    data["schema"] = 2
    data["dashboards"].append(entry)
    write_registry(path, data)
    print(json.dumps({"registry": path, "added": entry, "commit": commit}))
    return 0


def cmd_archive(args):
    if len(args) != 2 or args[0] != "--project":
        return fail("usage: archive --project NAME")
    top = repo_top()
    if not top:
        return fail("not inside a git repo")
    data, path = read_checkout(top)
    if data is None:
        return fail(f"{REGISTRY} is not a valid registry; fix it by hand first")
    hits = [e for e in data["dashboards"] if e.get("project") == args[1]]
    if not hits:
        return fail(f"no entry for {args[1]} in this checkout's {REGISTRY}")
    hits[0]["status"] = "archived"
    write_registry(path, data)
    print(json.dumps({"registry": path, "archived": args[1], "commit": [REGISTRY]}))
    return 0


def main(argv):
    if not argv:
        return cmd_find([])
    cmd, rest = argv[0], argv[1:]
    if cmd == "find":
        return cmd_find(rest)
    if cmd == "add":
        return cmd_add(rest)
    if cmd == "archive":
        return cmd_archive(rest)
    if cmd.startswith("--"):
        return cmd_find(argv)
    return fail(f"unknown command: {cmd}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

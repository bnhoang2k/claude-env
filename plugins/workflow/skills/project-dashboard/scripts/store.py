#!/usr/bin/env python3
"""Local dashboard store: one set of data files that every account on this machine shares.

Root: $DASHBOARD_HOME, default ~/.claude/dashboards. One folder per project:
  <project>/data/<collection>/<doc_id>.json = {"id", "version", "updatedAt", "data"}
  <project>/files/  pictures and write-ups that records name as "files/<name>"

Same rules as the Artifact database: a write to an existing document must pin the version it
read, and a batch is all or nothing. A file lock makes a batch atomic between sessions.

  store.py get   PROJECT COLLECTION ID
  store.py list  PROJECT COLLECTION
  store.py batch PROJECT WRITES.json   [{"op": "set|update|delete", "collection", "doc_id",
                                         "data"?, "if_version"?}]
  store.py file  PROJECT PATH          copy a file in; prints the "files/<name>" to record
  store.py backup PROJECT              save a snapshot now (batch and file do it by themselves)
  store.py now                         the UTC time, for `at` and `lease_until`
Every batch and file is followed by a commit to <root>-backup/repo.git, a local git repo outside
the stores. A failed backup warns on stderr and never fails the write.
Exit 2: bad input. Exit 3: not found. Exit 4: stale or missing pin, nothing written.
"""
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SEG = re.compile(r"^(?!\.\.?$)[A-Za-z0-9_\-.~:@+]{1,200}$")


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def seg(s):
    if not isinstance(s, str) or not SEG.match(s):
        raise Fail(2, f"bad name: {s!r}")
    return s


def root(project):
    home = os.environ.get("DASHBOARD_HOME") or os.path.expanduser("~/.claude/dashboards")
    return Path(home) / seg(project)


def doc_path(project, c, i):
    return root(project) / "data" / seg(c) / (seg(i) + ".json")


def read(p):
    return json.loads(p.read_text()) if p.exists() else None


def merge(a, b):
    out = dict(a)
    for k, v in b.items():
        if isinstance(v, dict) and v.get("__delete__") is True:
            out.pop(k, None)
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def put(p, body):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-")
    with os.fdopen(fd, "w") as f:
        json.dump(body, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)


PICTURE_KINDS = ("target", "owner", "diagram", "inspiration", "agent")


def check_picture(doc_id, data):
    """A picture record must say which plan stage it belongs to and what kind it is,
    so the Pictures tab can file it. Without these it lands in an unsorted pile."""
    if not isinstance(data.get("phase"), str) or not data["phase"]:
        raise Fail(2, f"pictures/{doc_id}: needs phase (a plan phase id)")
    if data.get("kind") not in PICTURE_KINDS:
        raise Fail(2, f"pictures/{doc_id}: kind must be one of {', '.join(PICTURE_KINDS)}")


def batch(project, writes):
    if not isinstance(writes, list) or not writes:
        raise Fail(2, "writes must be a non-empty list")
    base = root(project)
    base.mkdir(parents=True, exist_ok=True)
    with open(base / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        plan, seen = [], set()
        for w in writes:
            if not isinstance(w, dict) or w.get("op") not in ("set", "update", "delete"):
                raise Fail(2, "each write needs op set, update or delete")
            p = doc_path(project, w.get("collection"), w.get("doc_id"))
            if p in seen:
                raise Fail(2, f"document named twice: {p.stem}")
            seen.add(p)
            if w["op"] != "delete" and not isinstance(w.get("data"), dict):
                raise Fail(2, f"{p.stem}: data must be an object")
            cur = read(p)
            have = cur["version"] if cur else None
            if w.get("if_version") != have:
                raise Fail(4, f"version_mismatch on {p.parent.name}/{p.stem}: current {have}, nothing was written")
            if cur is None and w["op"] != "set":
                raise Fail(3, f"no document {p.parent.name}/{p.stem}")
            data = w.get("data")
            if w["op"] == "update":
                data = merge(cur["data"], data)
            if w["op"] != "delete" and p.parent.name == "pictures":
                check_picture(p.stem, data)
            plan.append((p, cur, w["op"], data))
        at, done, out = now(), [], []
        try:
            for p, cur, op, data in plan:
                done.append((p, cur))
                if op == "delete":
                    p.unlink()
                else:
                    v = (cur["version"] if cur else 0) + 1
                    put(p, {"id": p.stem, "version": v, "updatedAt": at, "data": data})
                    out.append({"doc_id": p.stem, "version": v})
        except BaseException:
            for p, cur in done:
                if cur is None:
                    p.unlink(missing_ok=True)
                else:
                    put(p, cur)
            raise
    return {"written": len(plan), "at": at, "docs": out}


def add_file(project, path):
    src = Path(path)
    if not src.is_file():
        raise Fail(3, f"no file: {path}")
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", src.stem).strip("-")[:60] or "file"
    ext = re.sub(r"[^a-z0-9.]", "", src.suffix.lower())
    name = f"{stem}-{digest[:12]}{ext}"
    dst = root(project) / "files" / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copyfile(src, dst)
    return {"asset_url": "files/" + name, "sha256": digest}


def backup(project):
    """Commit this project's folder. Both locks are held, so a commit never splits a batch."""
    base = root(project)
    if not base.is_dir():
        raise Fail(3, f"no store: {project}")
    stores = base.parent
    home = stores.with_name(stores.name + "-backup")
    repo = home / "repo.git"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args, ok=(0,)):
        r = subprocess.run(
            ["git", "-c", "core.bare=false", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
             "-c", "user.name=dashboard", "-c", "user.email=dashboard@localhost",
             f"--git-dir={repo}", f"--work-tree={stores}", *args],
            cwd=stores, env=env, capture_output=True, text=True, timeout=30)
        if r.returncode not in ok:
            raise OSError((r.stderr or r.stdout).strip() or f"git {args[0]} failed")
        return r.returncode

    home.mkdir(parents=True, exist_ok=True)
    with open(base / ".lock", "a") as a, open(home / ".lock", "a") as b:
        fcntl.flock(a, fcntl.LOCK_EX)
        fcntl.flock(b, fcntl.LOCK_EX)
        if not (repo / "HEAD").exists():
            subprocess.run(["git", "init", "-q", "--bare", str(repo)], env=env, check=True, capture_output=True, timeout=30)
        (repo / "index.lock").unlink(missing_ok=True)  # left by a killed run; we hold the only writer lock
        git("add", "-A", "-f", "--", project, f":(exclude){project}/.lock")
        if git("diff", "--cached", "--quiet", ok=(0, 1)) == 0:
            return {"saved": False}
        git("commit", "-q", "-m", f"{project} {now()}")
    return {"saved": True}


def save(project):
    try:
        backup(project)
    except Exception as e:  # the write already succeeded; a backup must not undo that
        print(f"warning: written, but the backup failed: {e}", file=sys.stderr)


def main(a):
    try:
        if a[:1] == ["now"] and len(a) == 1:
            print(now())
            return 0
        if a[:1] == ["get"] and len(a) == 4:
            out = read(doc_path(*a[1:]))
            if out is None:
                raise Fail(3, "not found")
        elif a[:1] == ["list"] and len(a) == 3:
            d = root(a[1]) / "data" / seg(a[2])
            out = [read(p) for p in sorted(d.glob("*.json"))] if d.is_dir() else []
        elif a[:1] == ["batch"] and len(a) == 3:
            out = batch(a[1], json.loads(Path(a[2]).read_text()))
            save(a[1])
        elif a[:1] == ["file"] and len(a) == 3:
            out = add_file(a[1], a[2])
            save(a[1])
        elif a[:1] == ["backup"] and len(a) == 2:
            out = backup(a[1])
        else:
            raise Fail(2, __doc__)
    except Fail as e:
        print(json.dumps({"error": str(e)}))
        return e.code
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

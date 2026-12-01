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
  store.py now                         the UTC time, for `at` and `lease_until`
Exit 2: bad input. Exit 3: not found. Exit 4: stale or missing pin, nothing written.
"""
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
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
        elif a[:1] == ["file"] and len(a) == 3:
            out = add_file(a[1], a[2])
        else:
            raise Fail(2, __doc__)
    except Fail as e:
        print(json.dumps({"error": str(e)}))
        return e.code
    except (OSError, ValueError) as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

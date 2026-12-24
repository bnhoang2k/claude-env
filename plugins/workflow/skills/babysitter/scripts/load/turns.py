"""Heavy jobs take turns, so they do not overload the Mac. This reads who has a turn and who waits.

Three turns exist for each kind of job. A turn is taken by making a lock, and the line is a
folder of tickets, oldest first:

  <root>/claude-heavy-job.lock, -2.lock, -3.lock            graphics turns
  <root>/claude-heavy-job-code.lock, -code-2.lock, ...      test and code turns
  <root>/claude-heavy-queue, <root>/claude-heavy-queue-code  the lines

A lock is a folder with an `owner` file, or one plain file. A ticket is named by the time its job
began to wait, with `-x` at the end when the job needs every turn. All of them hold a process id.
`turn.py` writes these. Sessions also write their own by hand, so reading allows for both.
"""
import os
import re

ROOT = os.environ.get("CLAUDE_TURNS_DIR") or "/tmp"
TURNS = 3
KINDS = {"graphics": "", "code": "-code"}


def lock_paths(kind, root=ROOT):
    base = os.path.join(root, "claude-heavy-job" + KINDS[kind])
    return [base + ("" if n == 1 else "-%d" % n) + ".lock" for n in range(1, TURNS + 1)]


def line_path(kind, root=ROOT):
    return os.path.join(root, "claude-heavy-queue" + KINDS[kind])


def _text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(500)
    except OSError:
        return ""


def pid_in(text, alive):
    """The process id in a hand-written note such as "session x pid 12" or "12 glass".
    A living one wins, because a session's name can hold a number too."""
    found = [int(n) for n in re.findall(r"(?<![\w-])\d{1,7}(?![\w-])", text)]
    named = re.search(r"pid\D{0,3}(\d{1,7})(?!\d)", text, re.I)
    if named:
        return int(named.group(1))
    return next((n for n in found if alive(n)), found[-1] if found else None)


def read(alive, root=ROOT):
    """{kind: {"held": [...], "line": [...]}}. alive(pid) says whether a program still runs."""
    out = {}
    for kind in KINDS:
        held, line = [], []
        for n, path in enumerate(lock_paths(kind, root), 1):
            try:
                since = os.stat(path).st_mtime
            except OSError:
                continue
            text = _text(os.path.join(path, "owner") if os.path.isdir(path) else path)
            pid = pid_in(text, alive)
            held.append({"turn": n, "pid": pid, "since": since,
                         "ended": pid is not None and not alive(pid)})
        folder = line_path(kind, root)
        try:
            tickets = os.listdir(folder)
        except OSError:
            tickets = []
        for name in tickets:
            m = re.fullmatch(r"(\d+)(-x)?", name)
            path = os.path.join(folder, name)
            if not m:
                continue
            pid = pid_in(_text(path), alive)
            if pid is None or not alive(pid):
                continue                    # its job is gone, so it holds nobody up
            order = int(m.group(1))
            try:
                since = order if order > 10 ** 9 else os.stat(path).st_mtime
            except OSError:
                continue
            line.append({"pid": pid, "since": since, "order": order, "all": bool(m.group(2))})
        line.sort(key=lambda t: t["order"])
        out[kind] = {"held": held, "line": line}
    return out


def why(place, line, held):
    """Why the job at this place in the line has not started, as one code word."""
    free = TURNS - len(held)
    me = line[place]
    if me["all"]:
        return "needs-all"
    if any(t["all"] for t in line[:place]):
        return "behind-all"
    if place < free:
        return "free"
    return "behind-ended" if any(h["ended"] for h in held) else "taken"

#!/usr/bin/env python3
"""Run a heavy command when it is its turn, longest wait first.

  turn.py graphics -- node render.mjs        a browser, Blender or video job
  turn.py code -- npm test                   a test suite or a build
  turn.py graphics --all -- node bench.mjs   a timing run: waits for every turn, runs alone

It waits in line, runs the command, gives the turn back, and exits with the command's own code.
Every session on this computer shares the line. The babysitter's load page shows it.
"""
import argparse
import contextlib
import os
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "load"))

import turns  # noqa: E402


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OverflowError):
        return True
    return True


@contextlib.contextmanager
def one_at_a_time(root):
    """Only one job decides at a time, so two cannot clear or take the same turn."""
    import fcntl
    with open(os.path.join(root, "claude-heavy-turns.mutex"), "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def join_line(kind, everything, root):
    folder = turns.line_path(kind, root)
    os.makedirs(folder, exist_ok=True)
    order = int(time.time())
    while True:
        taken = any(os.path.exists(os.path.join(folder, "%d%s" % (order, x))) for x in ("", "-x"))
        path = os.path.join(folder, "%d%s" % (order, "-x" if everything else ""))
        if not taken:
            try:
                with open(path, "x") as f:
                    f.write("%d\n" % os.getpid())
                return path, order
            except FileExistsError:
                pass
        order += 1


def try_to_take(kind, everything, order, root, session):
    """The locks taken, or an empty list when it is not this job's turn yet."""
    now = turns.read(alive, root)[kind]
    paths = turns.lock_paths(kind, root)
    for h in now["held"]:
        if h["ended"]:                          # its job stopped without giving the turn back
            path = paths[h["turn"] - 1]
            shutil.rmtree(path) if os.path.isdir(path) else os.unlink(path)
    ahead = [t for t in now["line"] if t["order"] < order]
    free = [p for p in paths if not os.path.exists(p)]
    if any(t["all"] for t in ahead):
        return []
    if (ahead or len(free) < turns.TURNS) if everything else len(ahead) >= len(free):
        return []
    held = []
    for path in free:
        try:
            os.mkdir(path)
        except FileExistsError:
            continue
        held.append(path)
        with open(os.path.join(path, "owner"), "w") as f:
            f.write("session %s pid %d\n" % (session, os.getpid()))
        if not everything:
            break
    if everything and len(held) < turns.TURNS:
        give_back(held)
        return []
    return held


def give_back(held):
    while held:
        shutil.rmtree(held.pop(), ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=sorted(turns.KINDS))
    ap.add_argument("--all", action="store_true", dest="everything")
    given = sys.argv[1:]
    cut = given.index("--") if "--" in given else len(given)
    a, command = ap.parse_args(given[:cut]), given[cut + 1:]
    if not command:
        ap.error("give the command after --")
    root, session = turns.ROOT, os.environ.get("CLAUDE_CODE_SESSION_ID") or "unknown"

    def leave(signum, _frame):
        raise SystemExit(128 + signum)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, leave)

    ticket, held, child = None, [], None
    try:
        ticket, order = join_line(a.kind, a.everything, root)
        said = time.time()
        while not held:
            with one_at_a_time(root):
                held = try_to_take(a.kind, a.everything, order, root, session)
            if not held:
                if time.time() - said > 60:
                    said = time.time()
                    print("turn.py: waiting for a %s turn, %d min so far"
                          % (a.kind, (said - order) // 60), file=sys.stderr, flush=True)
                time.sleep(1)
        os.unlink(ticket)
        ticket = None
        child = subprocess.Popen(command)
        code = child.wait()
        return code if code >= 0 else 128 - code
    except FileNotFoundError as e:
        print("turn.py: %s" % e, file=sys.stderr)
        return 127
    finally:
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(10)
            except subprocess.TimeoutExpired:
                child.kill()
        give_back(held)
        if ticket:
            with contextlib.suppress(OSError):
                os.unlink(ticket)


if __name__ == "__main__":
    sys.exit(main())

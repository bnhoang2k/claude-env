#!/usr/bin/env python3
"""The babysitter's load page: which agent is using the CPU, the GPU and the memory.

  serve.py start    start it in the background (or find the running one) and print its address
  serve.py stop     stop it
  serve.py run      run it in this terminal
  serve.py once     print one reading as JSON

It only reads. It listens on this Mac alone, and stops itself after an hour with no page open.
"""
import argparse
import collections
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import tally  # noqa: E402
import turns  # noqa: E402

PORT = int(os.environ.get("LOAD_PAGE_PORT") or 7311)
WATCHED, UNWATCHED = 2.0, 10.0     # seconds between readings, with and without a page open
KEEP = 3600                        # seconds of history
FINE, COARSE = 600, 10             # older than FINE seconds, keep one reading in COARSE seconds
QUIT_AFTER = 3600                  # seconds with no page open before it stops itself
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
NAME = "claude-load-page"
COPY = hashlib.sha1(HERE.encode()).hexdigest()[:12]     # tells this copy from another version's


class Monitor:
    def __init__(self):
        import mac
        import sessions
        self.mac, self.sessions = mac, sessions.Sessions()
        self.host = mac.host()
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.history = collections.deque()
        self.names, self.args, self.tasks, self.scripts = {}, {}, {}, {}
        self.spans = []                     # which jobs ran and waited, and when
        self.seen = time.time()
        self.state, self.before = None, None

    # One reading

    def snapshot(self):
        procs = self.mac.processes()
        now = time.monotonic()
        busy, ticks = self.mac.cpu_ticks()
        clients, gpu_busy = self.mac.gpu()
        return {"t": now, "procs": procs, "busy": busy, "ticks": ticks,
                "clients": clients, "gpu_busy": gpu_busy}

    def argv(self, pid, proc):
        key = (pid, proc["born"], proc["path"])
        if key not in self.args:
            self.args[key] = self.mac.arguments(pid)
        return self.args[key]

    def read(self):
        after = self.snapshot()
        procs = after["procs"]
        agents = self.sessions.live(procs)
        by_session = {a["session"]: a["id"] for a in agents.values()}
        roots = {pid: a["id"] for pid, a in agents.items()}
        tags, ended = {}, {}
        for pid, p in procs.items():
            session = self.argv(pid, p)[1]
            if session:
                tags[pid] = by_session.get(session, tally.LEFT)
                if tags[pid] == tally.LEFT:
                    ended[pid] = session
        after["own"] = own = tally.owners(procs, roots, tags)
        self.args = {k: v for k, v in self.args.items() if k[0] in procs}
        before, self.before = self.before, after
        if before is None:
            return
        self.publish(before, after, agents, own, ended)

    def publish(self, before, after, agents, own, ended):
        procs, seconds = after["procs"], max(0.05, after["t"] - before["t"])
        ticks = after["ticks"] - before["ticks"]
        cores = self.host["cores"]
        cpu_total = cores * (after["busy"] - before["busy"]) / ticks if ticks > 0 else 0.0
        spent = tally.cpu_seconds(before["procs"], procs, before["own"], own)
        cpu = tally.fit({k: v / seconds for k, v in spent.items()}, cpu_total)

        share = tally.gpu_share(before["clients"], after["clients"], seconds)
        gpu, memory = {}, {}
        for pid, used in share.items():
            who = own.get(pid, tally.OTHER)
            gpu[who] = gpu.get(who, 0) + used
        gpu_total = min(100.0, max(sum(share.values()), after["gpu_busy"] or 0))
        gpu = tally.fit(gpu, gpu_total)
        for pid, p in procs.items():
            who = own.get(pid, tally.OTHER)
            memory[who] = memory.get(who, 0) + p["memory"]
        memory_total = self.mac.memory_used()
        # Programs can ask for more than fits: macOS squeezes the rest or moves it to disk.
        # The page draws each share to scale inside what is really in use.
        spare = memory_total - sum(memory.values())
        if spare > 0:
            memory[tally.OTHER] = memory.get(tally.OTHER, 0) + spare

        programs = self.programs(before, procs, own, share, seconds, ended)
        rows = self.rows(agents, programs, own)
        stamp = time.time()
        jobs = self.jobs(procs, agents, own, before, share, seconds)
        line = self.turns(procs, own, jobs, stamp)
        # An open question is a wait too: for the user, not for a turn.
        self.remember("you", [{"pid": pid, "since": a["asked"] or stamp, "agent": own.get(pid, a["id"]),
                               "text": a["ask"]} for pid, a in agents.items() if a["ask"]], stamp)
        for row in rows:
            row["tasks"] = sorted((j for j in jobs.values() if j["agent"] == row["id"]),
                                  key=lambda j: j["since"])[-8:]
            # A finished turn can leave a render going, and that is the one worth finding.
            if row["state"] == "idle" and (cpu.get(row["id"], 0) >= 0.1
                                           or gpu.get(row["id"], 0) >= 1):
                row["state"] = "background"
        point = {"t": round(stamp, 2)}
        for name, parts, total, digits in (("cpu", cpu, cpu_total, 3), ("gpu", gpu, gpu_total, 1),
                                           ("memory", memory, memory_total, 0)):
            point[name] = {k: round(v, digits) for k, v in parts.items() if v > 0}
            point[name + "_total"] = round(total, digits)
        point["swapped"] = self.mac.swapped()
        with self.lock:
            self.names.update({r["id"]: r["title"] for r in rows})
            self.history.append(point)
            self.thin(stamp)
            alive = {k for p in self.history for k in p["cpu"]} | {r["id"] for r in rows}
            alive |= {s["agent"] for s in self.spans}
            self.names = {k: v for k, v in self.names.items() if k in alive}
            self.state = {"host": self.host, "agents": rows, "now": point,
                          "turns": line, "spans": self.spans,
                          "every": self.every(), "keep": KEEP}

    def programs(self, before, procs, own, share, seconds, ended):
        """{agent id: its programs, biggest first}, grouped by name."""
        groups = {}
        for pid, p in procs.items():
            who = own.get(pid, tally.OTHER)
            old = before["procs"].get(pid)
            same = old and old["born"] == p["born"]
            cores = max(0.0, p["cpu"] - (old["cpu"] if same else 0)) / seconds
            name = tally.program_name(p["path"], self.argv(pid, p)[0])
            origin = self.sessions.ended_title(ended[pid]) if pid in ended else ""
            g = groups.setdefault(who, {}).setdefault(
                (name, origin), {"name": name, "from": origin, "count": 0,
                                 "cpu": 0.0, "gpu": 0.0, "memory": 0})
            g["count"] += 1
            g["cpu"] += cores
            g["gpu"] += share.get(pid, 0)
            g["memory"] += p["memory"]
        out = {}
        for who, found in groups.items():
            ranked = sorted(found.values(), key=lambda g: (
                -(g["cpu"] / self.host["cores"] + g["gpu"] / 100), -g["memory"]))
            out[who] = [dict(g, cpu=round(g["cpu"], 2), gpu=round(g["gpu"], 1))
                        for g in ranked[:6]]
        return out

    def rows(self, agents, programs, own):
        """Every agent once, each babysitter followed by the sessions nested under it."""
        found, helpers = {}, collections.defaultdict(list)
        for pid, a in sorted(agents.items(), key=lambda pair: pair[1]["started"]):
            if own.get(pid, a["id"]) != a["id"]:       # a Claude that another agent runs
                helpers[own[pid]].append(a["doing"] or a["title"])
                continue
            found[a["id"]] = dict(a, programs=programs.get(a["id"], []))
        for key, doing in helpers.items():
            if key in found:
                found[key]["helpers"] = doing
        children = collections.defaultdict(list)
        for a in found.values():
            up, seen = a["parent"], {a["id"]}
            while up and up not in found and up not in seen:     # a closed one in between
                seen.add(up)
                up = self.sessions_parent(up)
            a["parent"] = up if up in found and up not in seen else None
            children[a["parent"]].append(a["id"])
        ordered, seen = [], set()

        def walk(key, depth):
            for child in children.get(key, []):
                if child not in seen:
                    seen.add(child)
                    ordered.append(dict(found[child], depth=depth))
                    walk(child, depth + 1)
        walk(None, 0)
        ordered += [dict(a, depth=0, parent=None) for k, a in found.items() if k not in seen]
        for r in ordered:
            r.pop("session", None)
            r.pop("started", None)
        if any(who == tally.LEFT for who in own.values()):
            ordered.append({"id": tally.LEFT, "title": "Left running by ended sessions",
                            "depth": 0, "parent": None, "state": "left",
                            "programs": programs.get(tally.LEFT, [])})
        ordered.append({"id": tally.OTHER, "title": "Your apps and macOS", "depth": 0,
                        "parent": None, "state": "other",
                        "programs": programs.get(tally.OTHER, [])})
        return ordered

    def sessions_parent(self, host_id):
        import sessions
        return sessions.parent_of(self.sessions.app_record(host_id))

    # Tasks and turns

    def jobs(self, procs, agents, own, before, share, seconds):
        """{pid of the shell: one command an agent runs now, in the agent's own words}."""
        found, root = {}, {}
        for pid, p in procs.items():
            a = agents.get(p["ppid"])
            if not a or own.get(pid) is None or pid in agents:
                continue
            argv = self.argv(pid, p)[0]
            if "/shell-snapshots/" not in " ".join(argv[1:3]):
                continue                        # Claude's own upkeep, not a command it was asked
            key = (pid, p["born"])
            if not self.tasks.get(key):
                self.tasks[key] = self.sessions.purpose(a["session"], " ".join(argv[1:]))
            found[pid] = {"agent": own[pid], "text": self.tasks[key], "since": born(p),
                          "cpu": 0.0, "gpu": 0.0, "wait": None}
        self.tasks = {k: v for k, v in self.tasks.items() if k[0] in found}
        busiest = {}
        for pid, p in procs.items():
            top = self.job_of(pid, procs, found)
            if top is None:
                continue
            old = before["procs"].get(pid)
            was = old["cpu"] if old and old["born"] == p["born"] else 0
            spent = max(0.0, p["cpu"] - was)
            found[top]["cpu"] += spent / seconds
            name = tally.program_name(p["path"], self.argv(pid, p)[0])
            plain = name in tally.SHELLS or name == "sleep"
            busiest[top] = max(busiest.get(top, (False, 0, "")), (not plain, spent, name))
            found[top]["gpu"] += share.get(pid, 0)
        for pid, j in found.items():
            j["text"] = j["text"] or busiest[pid][2]       # not every agent says what for
            j["cpu"], j["gpu"] = round(j["cpu"], 2), round(j["gpu"], 1)
        return found

    @staticmethod
    def job_of(pid, procs, jobs):
        seen = set()
        while pid in procs and pid > 1 and pid not in seen:
            if pid in jobs:
                return pid
            seen.add(pid)
            pid = procs[pid]["ppid"]
        return None

    def label(self, pid, procs, jobs):
        """What a job with a turn or a ticket is for."""
        top = self.job_of(pid, procs, jobs)
        if top is not None and self.tasks.get((top, procs[top]["born"])):
            return jobs[top]["text"]
        if pid not in procs:
            return ""
        argv = self.argv(pid, procs[pid])[0]
        for n, arg in enumerate(argv):          # the command after the words that ask for a turn
            if n and arg in ("--", "gfx", "gfx-all", "code", "speed", "graphics") and argv[n + 1:]:
                rest = argv[n + 1:]
                if rest[0] not in ("--", "--all") and rest[1:2] != ["--"]:
                    return tally.program_name(rest[0], rest)
        return tally.program_name(procs[pid]["path"], argv)

    def turns(self, procs, own, jobs, stamp):
        """The heavy jobs that run and the ones that wait, oldest first."""
        now = turns.heavy(procs.__contains__)
        known = {t["pid"] for t in now["held"] + now["line"]}
        for pid in self.outside(procs, own, jobs, known):
            now["line"].append({"pid": pid, "since": born(procs[pid]), "name": "",
                                "speed": False, "why": "no-ticket"})
        for t in now["held"] + now["line"]:
            t["agent"] = own.get(t["pid"], tally.OTHER)
            t["text"] = self.label(t["pid"], procs, jobs)
            t["name"] = t["name"] or self.session_name(t["pid"], procs)
        self.remember("heavy", [dict(t, turn=1) for t in now["held"]] + now["line"], stamp)
        for n, t in enumerate(now["line"]):
            top = self.job_of(t["pid"], procs, jobs)
            if top is not None:
                jobs[top]["wait"] = {"place": n + 1, "since": t["since"]}
        return {k: [{f: v for f, v in t.items() if f != "pid"} for t in ts]
                for k, ts in now.items()}

    def session_name(self, pid, procs):
        """The name a waiting job gave: <script> run|speed <name> [options] -- <command>."""
        argv = self.argv(pid, procs[pid])[0] if pid in procs else []
        for n, arg in enumerate(argv[:-2]):
            if arg in ("run", "speed") and "--" in argv[n + 2:]:
                return argv[n + 1]
        return ""

    def outside(self, procs, own, jobs, known):
        """Hand-written scripts that wait for a turn but took no ticket.

        They show as a script that names the locks and has nothing but `sleep` under it."""
        children = collections.defaultdict(list)
        for pid, p in procs.items():
            children[p["ppid"]].append(pid)
        family = set()
        for pid in known:
            while pid in procs and pid not in family and pid > 1:
                family.add(pid)
                pid = procs[pid]["ppid"]
        for pid, p in procs.items():
            if pid in family or pid not in own or self.job_of(pid, procs, jobs) is None:
                continue
            argv = self.argv(pid, p)[0]
            script = next((x for x in argv[1:3] if x.startswith("/")
                           and tally.SCRIPT.search(x)), None)
            if not script or not self.asks_for_turns(script):
                continue
            if any(os.path.basename(procs[c]["path"]) != "sleep" for c in children[pid]):
                continue
            yield pid

    def asks_for_turns(self, script):
        if script not in self.scripts:
            try:
                with open(script, encoding="utf-8", errors="replace") as f:
                    self.scripts[script] = "claude-heavy-job" in f.read(65536)
            except OSError:
                self.scripts[script] = False
        return self.scripts[script]

    def remember(self, kind, jobs, stamp):
        """Keep the history: one span for each time a job ran (turn 1), or waited (turn 0)."""
        now = {(kind, h.get("turn", 0), round(h["since"], 1), h["pid"]): h for h in jobs}
        spans = {(s["kind"], s["turn"], s["from"], s["pid"]): s for s in self.spans}
        for key, h in now.items():
            if key not in spans or spans[key]["to"] is not None:
                self.spans.append({"kind": kind, "turn": key[1], "from": key[2], "to": None,
                                   "pid": h["pid"], "agent": h["agent"], "text": h["text"],
                                   "name": h.get("name", ""), "speed": h.get("speed", False)})
            elif not spans[key]["text"] or spans[key]["agent"] == tally.OTHER:
                spans[key].update(agent=h["agent"], text=h["text"])
        for key, s in spans.items():
            if key[0] == kind and s["to"] is None and key not in now:
                s["to"] = round(stamp, 1)
        self.spans = [s for s in self.spans if (s["to"] or stamp) > stamp - KEEP]

    def thin(self, stamp):
        """Drop old readings, and keep fewer of the ones past the last ten minutes."""
        kept, last = [], 0
        for p in self.history:
            if p["t"] < stamp - KEEP:
                continue
            if p["t"] < stamp - FINE and p["t"] - last < COARSE:
                continue
            kept.append(p)
            last = p["t"]
        self.history = collections.deque(kept)

    # Keeping time

    def every(self):
        return WATCHED if time.time() - self.seen < 15 else UNWATCHED

    def look(self):
        """A page asked for data, so go back to the quick pace."""
        slow = self.every() == UNWATCHED
        self.seen = time.time()
        if slow:
            self.wake.set()

    def loop(self, stop):
        failed = 0
        while time.time() - self.seen < QUIT_AFTER:
            began = time.monotonic()
            try:
                self.read()
                failed = 0
            except Exception as e:  # one bad reading must not end the page
                failed += 1
                print("reading failed: %r" % e, file=sys.stderr, flush=True)
                if failed >= 30:
                    break
            first = self.state is None
            self.wake.clear()
            self.wake.wait(0.5 if first else max(0.2, self.every() - (time.monotonic() - began)))
        stop()


def born(proc):
    try:
        return time.mktime(time.strptime(proc["born"], "%a %b %d %H:%M:%S %Y"))
    except ValueError:
        return time.time()


def handler(monitor, port):
    allowed = {"127.0.0.1:%d" % port, "localhost:%d" % port}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # Another website must not read this page through a made-up name for this Mac.
            if self.headers.get("Host") not in allowed:
                return self.reply(403, b"", "text/plain")
            path = self.path.split("?")[0]
            if path == "/api/name":
                return self.json({"name": NAME, "pid": os.getpid(), "copy": COPY})
            if path in ("/api/now", "/api/history"):
                monitor.look()
                with monitor.lock:
                    body = dict(monitor.state or {}, names=monitor.names)
                    if path == "/api/history":
                        body["history"] = list(monitor.history)
                    return self.json(body)
            name = "index.html" if path == "/" else path[1:]
            kind = TYPES.get(os.path.splitext(name)[1])
            if kind and name in os.listdir(os.path.join(HERE, "page")):
                with open(os.path.join(HERE, "page", name), "rb") as f:
                    return self.reply(200, f.read(), kind + "; charset=utf-8")
            self.reply(404, b"", "text/plain")

        def json(self, body):
            self.reply(200, json.dumps(body, separators=(",", ":")).encode(), "application/json")

        def reply(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def log_message(self, *args):
            pass

    return Handler


def running(port, copy=None):
    """The pid of a load page already on this port, or None. With `copy`, only that copy's."""
    try:
        with urlopen("http://127.0.0.1:%d/api/name" % port, timeout=2) as r:
            found = json.load(r)
        if found.get("name") != NAME or (copy and found.get("copy") != copy):
            return None
        return found["pid"]
    except (OSError, ValueError, KeyError):
        return None


def run(port):
    monitor = Monitor()
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(monitor, port))
    server.daemon_threads = True
    threading.Thread(target=monitor.loop, args=(server.shutdown,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def start(port):
    address = "http://localhost:%d" % port
    if running(port, COPY):
        print(address)
        return 0
    # An older version's page may still be up, and an update removes its files. Take its place.
    old = running(port)
    if old:
        os.kill(old, signal.SIGTERM)
        for _ in range(40):
            if not running(port):
                break
            time.sleep(0.1)
    # Without this tag removed, the page would list itself as left behind by the session.
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_")}
    log = os.path.join(tempfile.gettempdir(), NAME + ".log")
    with open(log, "ab") as out:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "run", "--port", str(port)],
                         stdin=subprocess.DEVNULL, stdout=out, stderr=out, env=env, cwd=HERE,
                         start_new_session=True)
    for _ in range(40):
        time.sleep(0.1)
        if running(port, COPY):
            print(address)
            return 0
    print("The load page did not start. Its log is %s" % log, file=sys.stderr)
    return 1


def stop(port):
    pid = running(port)
    if pid:
        os.kill(pid, signal.SIGTERM)
    print("stopped" if pid else "not running")
    return 0


def once():
    monitor = Monitor()
    monitor.read()
    time.sleep(1)
    monitor.read()
    print(json.dumps(dict(monitor.state, names=monitor.names), indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=["start", "stop", "run", "once"])
    ap.add_argument("--port", type=int, default=PORT)
    a = ap.parse_args()
    if a.do == "stop":
        return stop(a.port)
    if sys.platform != "darwin":
        print("The load page reads macOS counters, so it runs only on a Mac.", file=sys.stderr)
        return 2
    if a.do == "once":
        return once()
    return start(a.port) if a.do == "start" else run(a.port)


if __name__ == "__main__":
    sys.exit(main())

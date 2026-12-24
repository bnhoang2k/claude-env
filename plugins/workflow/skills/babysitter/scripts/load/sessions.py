"""Who the agents are: names, nesting and current work, read from Claude's own files.

These files are not a published format. Every read falls back to something plainer, so a
changed file costs a name or a line of detail, never the page.
"""
import collections
import datetime
import glob
import json
import os
import re

HOME = os.path.expanduser("~")
CLAUDE = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")
APP = os.path.join(HOME, "Library", "Application Support", "Claude", "claude-code-sessions")
FIRST_READ = 8 * 1024 * 1024  # how far back to look in a long conversation
HELPER_READ = 1024 * 1024     # and in a subagent's
HELPERS = 40                  # newest subagent conversations to read


def squeeze(command):
    """A command without quotes and spaces, so two ways of quoting it compare as equal."""
    return re.sub(r"[\s'\"\\\\]+", "", command)


def stamp(row):
    """When a line of a conversation was written, in seconds, or 0."""
    try:
        return datetime.datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError, AttributeError):
        return 0


def closing_question(text):
    """The question a reply ends with, or "". A last line with no words, such as a mark, is skipped."""
    lines = [x.replace("**", "").replace("`", "").strip("*_# \t") for x in text.splitlines() if any(c.isalpha() for c in x)]
    return lines[-1][:300] if lines and lines[-1].endswith(("?", "\uff1f")) else ""


class _Cached:
    """Parse a JSON file again only when it changed."""

    def __init__(self):
        self.seen = {}

    def read(self, path):
        try:
            stamp = os.stat(path)
            key = (stamp.st_mtime_ns, stamp.st_size)
            old = self.seen.get(path)
            if old and old[0] == key:
                return old[1]
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            # A file caught in the middle of a write keeps its last good reading.
            old = self.seen.get(path)
            return old[1] if old and os.path.exists(path) else None
        if not isinstance(data, dict):
            return None
        self.seen[path] = (key, data)
        return data


def parent_of(app):
    """The session this one is nested under in the sidebar, or None."""
    if app.get("displayParentSessionId"):
        return app["displayParentSessionId"]     # the user moved it there by hand
    if app.get("lineageDetached"):
        return None
    source = app.get("spawnedFrom")
    return source.get("sessionId") if isinstance(source, dict) else None


class Activity:
    """What one conversation is doing now. Reads only what was added since the last look."""

    def __init__(self, path, back=FIRST_READ, helper=False):
        self.path, self.back, self.helper = path, back, helper
        self.at, self.rest = None, b""
        self.commands = collections.OrderedDict()      # squeezed command: what it is for
        self.steps, self.doing = [], ""
        self.ask = ("", 0)                             # a question at the end of a turn, and when
        self.pending = {}                              # questions that hold a turn up

    def refresh(self):
        try:
            size = os.path.getsize(self.path)
            if self.at is None or size < self.at:
                self.at, self.rest = max(0, size - self.back), b""
                skip = self.at > 0
            else:
                skip = False
            if size == self.at:
                return
            with open(self.path, "rb") as f:
                f.seek(self.at)
                data = self.rest + f.read(size - self.at)
            self.at = size
        except OSError:
            return
        lines = data.split(b"\n")
        self.rest = lines.pop()
        for line in lines[1:] if skip else lines:
            if (b'"tool_use"' in line or b'"tool_result"' in line or b'"role":"user"' in line
                    or b'"end_turn"' in line
                    or b'"role": "user"' in line):
                try:
                    self.take(json.loads(line))
                except (ValueError, AttributeError, TypeError, KeyError, IndexError):
                    continue

    def take(self, row):
        if row.get("type") not in ("assistant", "user"):
            return
        if row.get("isSidechain") and not self.helper:
            return
        content = (row.get("message") or {}).get("content")
        if row["type"] == "user":
            blocks = content if isinstance(content, list) else []
            results = [b for b in blocks if b.get("type") == "tool_result"]
            for b in results:
                self.pending.pop(b.get("tool_use_id"), None)
            origin = row.get("origin")
            by_app = isinstance(origin, dict) and origin.get("kind") == "task-notification"
            if not (results or by_app or row.get("isMeta") or row.get("isCompactSummary")):
                self.ask, self.doing, self.steps = ("", 0), "", []      # a new request
            return
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                self.tool(block.get("name", ""), block.get("input") or {}, block.get("id"), stamp(row))
            elif block.get("type") == "text" and row["message"].get("stop_reason") == "end_turn":
                asked = closing_question(block.get("text") or "")
                if asked:
                    self.ask = (asked, stamp(row))

    def tool(self, name, given, use_id, at=0):
        if name == "Bash" and given.get("command") and given.get("description"):
            self.commands[squeeze(given["command"])] = given["description"]
            while len(self.commands) > 300:
                self.commands.popitem(last=False)
        if name.endswith("__update_plan"):
            self.plan(given)
        elif name.endswith("__wrap_up"):
            if given.get("ask"):
                self.ask = (str(given["ask"]), at)
        elif name == "AskUserQuestion":
            first = (given.get("questions") or [{}])[0]
            self.pending[use_id] = (str(first.get("question") or "A question for you"), at)
        elif isinstance(given.get("description"), str) and given["description"]:
            self.doing = given["description"]
        elif name in ("Edit", "Write", "Read", "NotebookEdit"):
            verb = "Reading" if name == "Read" else "Editing"
            path = given.get("file_path") or given.get("notebook_path") or ""
            self.doing = "%s %s" % (verb, os.path.basename(path))

    def plan(self, given):
        if isinstance(given.get("items"), list):
            self.steps = [[str(i.get("content", "")), i.get("status")] for i in given["items"]]
            return
        now = next((n for n, s in enumerate(self.steps) if s[1] == "in_progress"), None)
        if given.get("advance"):
            if now is not None:
                self.steps[now][1] = "completed"
            for s in self.steps:
                if s[1] == "pending":
                    s[1] = "in_progress"
                    break
        for n in given.get("done") or []:
            self.steps[int(n) - 1][1] = "completed"
        if given.get("start"):
            for s in self.steps:
                if s[1] == "in_progress":
                    s[1] = "pending"
            self.steps[int(given["start"]) - 1][1] = "in_progress"

    @property
    def step(self):
        for n, (text, status) in enumerate(self.steps):
            if status == "in_progress":
                return {"text": text, "at": n + 1, "of": len(self.steps)}
        return None

    @property
    def question(self):
        return next(iter(self.pending.values()), ("", 0))


class Sessions:
    def __init__(self, claude=CLAUDE, app=APP):
        self.claude, self.app = claude, app
        self.files, self.activity = _Cached(), {}
        self.app_paths, self.titles = {}, {}

    def app_record(self, host_id):
        if not host_id or not re.fullmatch(r"[\w-]+", host_id):
            return {}
        path = self.app_paths.get(host_id)
        if not path or not os.path.exists(path):
            hits = glob.glob(os.path.join(glob.escape(self.app), "*", "*", host_id + ".json"))
            if not hits:
                return {}
            path = self.app_paths[host_id] = max(hits, key=os.path.getmtime)
        return self.files.read(path) or {}

    def _activity(self, session_id):
        if session_id not in self.activity:
            hits = glob.glob(os.path.join(glob.escape(self.claude), "projects", "*",
                                          session_id + ".jsonl"))
            if not hits:
                return None
            self.activity[session_id] = Activity(max(hits, key=os.path.getmtime))
        found = self.activity[session_id]
        found.refresh()
        return found

    def purpose(self, session_id, shell):
        """What the agent said a running shell command is for, or ""."""
        work = self.activity.get(session_id)
        if not work:
            return ""
        shell = squeeze(shell)
        for source in [work] + self._helpers(work.path):
            for command, purpose in reversed(source.commands.items()):
                if command in shell:
                    return purpose
        return ""

    def _helpers(self, path):
        files = []
        for f in glob.glob(glob.escape(path[:-6]) + "/subagents/**/*.jsonl", recursive=True):
            try:
                files.append((os.path.getmtime(f), f))
            except OSError:
                continue
        out = []
        for _, f in sorted(files, reverse=True)[:HELPERS]:
            if f not in self.activity:
                self.activity[f] = Activity(f, HELPER_READ, helper=True)
            self.activity[f].refresh()
            out.append(self.activity[f])
        return out

    def live(self, pids):
        """{pid: agent} for each Claude session with a running process."""
        agents = {}
        for path in glob.glob(os.path.join(glob.escape(self.claude), "sessions", "*.json")):
            name = os.path.basename(path)[:-5]
            if not name.isdigit() or int(name) not in pids:
                continue
            row = self.files.read(path)
            if not row or not re.fullmatch(r"[\w-]+", str(row.get("sessionId") or "")):
                continue
            agents[int(name)] = self.describe(row)
        return agents

    def describe(self, row):
        host_id = row.get("hostSessionId")
        app = self.app_record(host_id)
        cwd = app.get("cwd") or row.get("cwd") or ""
        origin = app.get("originCwd") or cwd
        folder = os.path.basename((origin.split("/.claude/worktrees/")[0]).rstrip("/"))
        work = self._activity(row["sessionId"])
        busy = row.get("status") == "busy"
        ask, asked = work.question if work else ("", 0)
        if work and not ask and not busy:
            ask, asked = work.ask
        state = "asking" if ask else "working" if busy else "idle"
        return {
            "id": host_id or row["sessionId"],
            "session": row["sessionId"],
            "title": app.get("title") or row.get("name") or folder or "Claude session",
            "parent": parent_of(app),
            "started": row.get("startedAt") or 0,
            "state": state,
            "ask": ask,
            "asked": asked or (row.get("statusUpdatedAt") or 0) / 1000,
            "step": work.step if work and busy else None,
            "doing": work.doing if work else "",
            "folder": folder,
            "branch": app.get("branch") or "",
            "link": "claude://claude.ai/epitaxy/" + host_id if host_id else "",
        }

    def ended_title(self, session_id):
        """The name of a session that is no longer running, for the programs it left behind."""
        if session_id not in self.titles:
            self.titles[session_id] = ""
            needle = session_id.encode()
            for path in glob.glob(os.path.join(glob.escape(self.app), "*", "*", "local_*.json")):
                try:
                    with open(path, "rb") as f:
                        if needle not in f.read(4096):    # the id sits at the top
                            continue
                except OSError:
                    continue
                row = self.files.read(path) or {}
                if row.get("cliSessionId") == session_id:
                    self.titles[session_id] = row.get("title") or ""
                    break
        return self.titles[session_id]

#!/usr/bin/env python3
"""threeway helper: session state for a user + ChatGPT + Claude collaboration.

Mechanical steps only. Every command prints one JSON object on stdout.
Exit 0 on success, 2 on bad input.

Session data lives in $THREEWAY_HOME (default ~/.claude/threeway), never in a repo:
    <home>/<repo-slug>/<YYYY-MM-DD>-<task-slug>/state.json
    <home>/projects.json   which ChatGPT project each repo's chats open in
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

PROTOCOL = "threeway/1.0"
MODES = ("blind", "informed", "staged")
REQUEST_STATUSES = ("new", "approved", "done", "ignored")
# The only status changes mark allows, so a finished request cannot be approved again.
TRANSITIONS = {("new", "approved"), ("new", "ignored"), ("approved", "done"),
               ("approved", "ignored")}
LOG_FIELDS = {
    "decision": ("text", "confirmed_by_user", "source"),
    "evidence": ("label", "path", "shows"),
    "experiment": ("id", "variants", "location", "result"),
}


TYPES = ("SESSION_KICKOFF", "CLAUDE_REQUEST", "CLAUDE_RESPONSE", "CLAUDE_PROPOSAL",
         "CLAUDE_ACTION", "SESSION_HANDOFF", "SESSION_STATUS")
# What ChatGPT may send. The other types are Claude's own; one in an assistant turn is ignored.
CHATGPT_TYPES = ("CLAUDE_REQUEST", "SESSION_HANDOFF")
ENVELOPE = ("protocol", "type", "session_id", "message_id")
ID_PATTERNS = {
    "CLAUDE_REQUEST": r"REQ-\d{3,}",
    "CLAUDE_RESPONSE": r"RES-\d{3,}",
    "CLAUDE_PROPOSAL": r"PRO-\d{3,}",
    "CLAUDE_ACTION": r"ACT-\d{3,}",
}
HANDOFF_SECTIONS = (
    "objective", "current_state", "diagnosis", "evidence_and_reasoning", "decisions",
    "rejected_approaches", "preserve", "implementation_direction",
    "prescriptive_requirements", "implementation_freedom", "acceptance_criteria",
    "visual_references", "open_questions", "disagreements", "validation_plan",
)
DISPOSITIONS = ("implementation_ready", "experiment_ready", "direction_only", "blocked",
                "finalized")
DECISION_STATUSES = ("confirmed", "recommended", "exploratory")
# Per type: field -> allowed values (tuple), or a Python type the value must be.
TYPE_FIELDS = {
    "SESSION_KICKOFF": {"repo": str, "task": str, "mode": MODES, "objective": str,
                        "open_question": str},
    "CLAUDE_REQUEST": {"operation": ("investigate", "experiment", "evidence"),
                       "objective": str, "questions": list, "deliverables": list,
                       "permission": ("read_only", "isolated_experiment"),
                       "priority": ("blocking", "parallel", "optional")},
    "CLAUDE_RESPONSE": {"reply_to": str, "status": ("done", "partial", "refused", "failed"),
                        "answers": list, "evidence": list, "limits": list},
    "CLAUDE_PROPOSAL": {"proposal": str, "rationale": str, "evidence": list},
    "CLAUDE_ACTION": {"action": str, "changes": list, "evidence": list},
    "SESSION_STATUS": {"iteration": int, "status": ("open", "closed"), "open": list,
                       "done": list},
    "SESSION_HANDOFF": {"handoff_id": str, "iteration": int, "disposition": DISPOSITIONS},
}
# Optional kickoff fields for a chat that continues an older one (a rollover). ChatGPT numbers
# requests from REQ-001 in a new chat unless told otherwise, and ingest drops a repeated ID as a
# duplicate, so a rollover kickoff must say where the numbering resumes.
KICKOFF_OPTIONAL = {"continues_from": "the old chat's URL and the handoff that seeds this chat",
                    "next_ids": "{REQ: next request ID, iteration: current iteration}"}
# A chat's size, in characters of captured chat text, past which Claude recommends a rollover.
# Measured, not chosen: transport-chrome.md ("Known limits") gives the run and the margin.
CHAT_CHAR_LIMIT = 480_000  # three quarters of 643,050, the last size the first turn was seen


class BadInput(Exception):
    """Input the user or the page gave us is wrong. Exit 2. Keyword fields go into the JSON."""

    def __init__(self, message: str, **extra):
        super().__init__(message)
        self.extra = extra


# ---------- validation ----------

def _check_field(payload: dict, name: str, rule) -> str | None:
    if name not in payload:
        return f"missing field: {name}"
    value = payload[name]
    if isinstance(rule, tuple):
        return None if value in rule else f"bad value: {name}"
    if rule is int:
        ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
        return None if ok else f"bad value: {name}"
    if rule is str:
        return None if isinstance(value, str) and value.strip() else f"bad value: {name}"
    return None if isinstance(value, rule) else f"bad value: {name}"


def validate(payload) -> list[str]:
    """Return the payload's errors, in a stable order. Empty list means valid."""
    if not isinstance(payload, dict):
        return ["bad value: payload"]
    errors = [f"missing field: {f}" for f in ENVELOPE if f not in payload]
    if errors:
        return errors
    if payload["protocol"] != PROTOCOL:
        return ["wrong protocol"]
    kind = payload["type"]
    if kind not in TYPES:
        return ["bad value: type"]
    if not isinstance(payload["message_id"], str) or not payload["message_id"].strip():
        return ["bad value: message_id"]
    pattern = ID_PATTERNS.get(kind)
    if pattern and not re.fullmatch(pattern, payload["message_id"]):
        errors.append("bad value: message_id")
    for name, rule in TYPE_FIELDS[kind].items():
        err = _check_field(payload, name, rule)
        if err:
            errors.append(err)
    if kind == "SESSION_HANDOFF":
        errors += _validate_handoff(payload)
    if kind == "SESSION_KICKOFF":
        errors += _validate_kickoff_extras(payload)
    return errors


def _validate_kickoff_extras(p: dict) -> list[str]:
    errors = []
    if "continues_from" in p:
        value = p["continues_from"]
        if not (isinstance(value, str) and value.strip()):
            errors.append("bad value: continues_from")
        if "next_ids" not in p:
            errors.append("missing field: next_ids")
    if "next_ids" in p:
        ids = p["next_ids"]
        it = ids.get("iteration") if isinstance(ids, dict) else None
        ok = (isinstance(ids, dict) and isinstance(ids.get("REQ"), str)
              and re.fullmatch(r"REQ-\d{3,}", ids["REQ"]) is not None
              and isinstance(it, int) and not isinstance(it, bool) and it >= 0)
        if not ok:
            errors.append("bad value: next_ids")
    return errors


def _validate_handoff(p: dict) -> list[str]:
    errors = []
    if isinstance(p.get("iteration"), int) and p.get("handoff_id") != f"HO-{p['iteration']}":
        errors.append("bad value: handoff_id")
    for section in HANDOFF_SECTIONS:
        if section not in p:
            errors.append(f"missing field: {section}")
        elif not isinstance(p[section], (str, list)):
            errors.append(f"bad value: {section}")
    decisions = p.get("decisions")
    if isinstance(decisions, list):
        for i, d in enumerate(decisions):
            where = f"decisions[{i}]"
            if not isinstance(d, dict):
                errors.append(f"bad value: {where}")
                continue
            for f in ("text", "status", "confirmed_by_user", "source"):
                if f not in d:
                    errors.append(f"missing field: {where}.{f}")
            if "status" in d and d["status"] not in DECISION_STATUSES:
                errors.append(f"bad value: {where}.status")
            if "confirmed_by_user" in d and not isinstance(d["confirmed_by_user"], bool):
                errors.append(f"bad value: {where}.confirmed_by_user")
            elif d.get("status") == "confirmed" and d.get("confirmed_by_user") is not True:
                errors.append(f"bad value: {where}.confirmed_by_user")
    elif isinstance(decisions, str) and decisions.strip():
        errors.append("bad value: decisions")
    return errors


# ---------- paths and state ----------

def home() -> Path:
    return Path(os.environ.get("THREEWAY_HOME") or Path.home() / ".claude" / "threeway")


def slug(text: str) -> str:
    """A safe folder name: lowercase ASCII letters and digits joined by single hyphens."""
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "untitled"


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def same_session(a, b) -> bool:
    """Session IDs match ignoring case: ChatGPT may copy a capital from the repo name."""
    return isinstance(a, str) and isinstance(b, str) and a.casefold() == b.casefold()


def session_dir(session_id: str) -> Path:
    """Find a session's folder by scanning state files (no index to go stale)."""
    root = home()
    for state_file in sorted(root.glob("*/*/state.json")):
        try:
            if json.loads(state_file.read_text()).get("session_id") == session_id:
                return state_file.parent
        except (OSError, ValueError):
            continue
    raise BadInput(f"unknown session: {session_id}")


def load_state(session_id: str) -> dict:
    return json.loads((session_dir(session_id) / "state.json").read_text())


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def save_state(session_id: str, state: dict, folder: Path | None = None) -> None:
    folder = folder or session_dir(session_id)
    _atomic_write(folder / "state.json", json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def _sessions(repo_slug: str | None = None) -> list[tuple[Path, dict]]:
    """Every readable session, optionally for one repo slug: (folder, state)."""
    pattern = f"{repo_slug}/*/state.json" if repo_slug else "*/*/state.json"
    out = []
    for state_file in home().glob(pattern):
        try:
            out.append((state_file.parent, json.loads(state_file.read_text())))
        except (OSError, ValueError):
            continue
    return out


def _date_of(folder: Path) -> str:
    """A session folder is named <YYYY-MM-DD>-<task-slug>."""
    return folder.name[:10]


def _newest_first(rows: list[tuple[Path, dict]]) -> list[tuple[Path, dict]]:
    return sorted(rows, key=lambda r: (_date_of(r[0]), r[1].get("created") or ""), reverse=True)


# ---------- ChatGPT projects (one per repo) ----------
# The map lives beside the session folders, not in a repo: project URLs belong to one
# ChatGPT account, and a repo may be public or shared by people with other accounts.

PROJECT_URL = re.compile(r"https://chatgpt\.com/g/g-p-[A-Za-z0-9-]+(/project)?/?")
MEMORY_MODES = ("project-only", "default", "unknown")


def projects_file() -> Path:
    return home() / "projects.json"


def load_projects() -> dict:
    """The repo-slug -> project map. A missing file is an empty map; a broken one is bad input."""
    path = projects_file()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except ValueError:
        raise BadInput(f"broken JSON: {path}")
    repos = data.get("repos") if isinstance(data, dict) else None
    if not isinstance(repos, dict):
        raise BadInput(f"bad value: {path} needs a 'repos' object")
    return repos


def project_for(repo_slug: str) -> dict | None:
    entry = load_projects().get(repo_slug)
    return entry if isinstance(entry, dict) and entry.get("url") else None


def _unmapped(repo: str) -> BadInput:
    repo_s = slug(repo)
    return BadInput(
        f"unmapped repo: {repo_s}. Ask the user: create a new ChatGPT project for this repo, "
        "or name an existing one. Then record it with: threeway.py project --repo "
        f"{repo_s} --name <name> --url <project url>",
        unmapped=True, repo=repo_s)


def cmd_project(a) -> dict:
    """Show or record which ChatGPT project a repo's chats open in."""
    repos = load_projects()
    if a.repo is None:
        if a.name or a.url or a.memory:
            raise BadInput("--name, --url and --memory need --repo")
        return {"file": str(projects_file()), "repos": repos}
    repo_s = slug(a.repo)
    if a.name is None and a.url is None and a.memory is None:
        entry = project_for(repo_s)
        if entry is None:
            raise _unmapped(a.repo)
        return {"repo": repo_s, **entry}
    old = repos.get(repo_s) if isinstance(repos.get(repo_s), dict) else {}
    name = a.name if a.name is not None else old.get("name")
    url = a.url if a.url is not None else old.get("url")
    if not name or not str(name).strip():
        raise BadInput("missing field: name")
    if not url or not PROJECT_URL.fullmatch(url):
        raise BadInput("bad value: url (a ChatGPT project URL, https://chatgpt.com/g/g-p-...)")
    entry = {"name": name.strip(), "url": url,
             "memory": a.memory or old.get("memory") or "unknown",
             "added": old.get("added") or now(), "updated": now()}
    repos[repo_s] = entry
    _atomic_write(projects_file(),
                  json.dumps({"repos": repos}, indent=2, ensure_ascii=False) + "\n")
    shared = sorted(r for r, e in repos.items()
                    if r != repo_s and isinstance(e, dict) and e.get("url") == url)
    return {"repo": repo_s, **entry, "shared_with": shared}


# ---------- chats (one session can span several ChatGPT chats) ----------

def _chat_entry(url: str, seed: str | None = None) -> dict:
    return {"url": url, "opened": now(), "closed": None, "reason": None,
            "seed_handoff": seed, "chars": 0}


def _chats(state: dict) -> list[dict]:
    """The session's chats, oldest first. A state from before chats existed gets one entry."""
    chats = state.setdefault("chats", [])
    if not chats and state.get("chat_url"):
        chats.append(_chat_entry(state["chat_url"]))
    return chats


def _current_chat(state: dict) -> dict | None:
    chats = _chats(state)
    return chats[-1] if chats and chats[-1]["closed"] is None else None


def _next_ids(state: dict) -> dict:
    """Where ChatGPT's numbering resumes: the next free REQ number and the iteration."""
    nums = [int(m.group(1)) for mid in [*state["requests"], *state["seen_ids"]]
            if (m := re.fullmatch(r"REQ-(\d+)", mid))]
    return {"REQ": f"REQ-{max(nums, default=0) + 1:03d}", "iteration": state["iteration"]}


# ---------- commands ----------

def cmd_init(a) -> dict:
    date = a.date or _dt.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise BadInput("bad value: date")
    repo_s, task_s = slug(a.repo), slug(a.task)
    # A slug never holds "--", so the repo/task boundary stays visible in the ID.
    session_id = f"{repo_s}--{task_s}-{date}"
    folder = home() / repo_s / f"{date}-{task_s}"
    title = f"{a.repo} · {a.task} · {date}"
    if (folder / "state.json").exists():
        if a.new:
            raise BadInput(f"a session for this task already exists on {date}; "
                           "--new needs another date")
        state = json.loads((folder / "state.json").read_text())
        return {"session_id": state["session_id"], "dir": str(folder),
                "title": state["title"], "chat_url": state.get("chat_url"), "existing": True,
                "project": state.get("project") or project_for(repo_s)}
    if not a.new:
        # The same problem on another day: reopen its newest open session, so it keeps its chat.
        open_same = [r for r in _sessions(repo_s)
                     if r[1].get("status") == "open" and slug(r[1].get("task", "")) == task_s]
        if open_same:
            old_folder, state = _newest_first(open_same)[0]
            return {"session_id": state["session_id"], "dir": str(old_folder),
                    "title": state["title"], "chat_url": state.get("chat_url"),
                    "existing": True, "reused_from_date": _date_of(old_folder),
                    "project": state.get("project") or project_for(repo_s)}
    try:
        other = session_dir(session_id)
    except BadInput:
        other = None
    if other is not None:
        raise BadInput(f"session id taken by another folder: {other}")
    project = project_for(repo_s)
    if project is None:
        raise _unmapped(a.repo)  # never fall back to a shared project
    project = {"name": project["name"], "url": project["url"]}
    if a.dry_run:
        return {"dry_run": True, "session_id": session_id, "dir": str(folder), "title": title,
                "existing": False, "project": project}
    for sub in ("evidence", "figures", "handoffs"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    state = {
        "session_id": session_id,
        "repo": a.repo,
        "task": a.task,
        "branch": a.branch,
        "mode": a.mode,
        "revealed": a.mode == "informed",
        "title": title,
        "project": project,
        "chat_url": None,
        "chats": [],
        "iteration": 0,
        "status": "open",
        "last_handoff": None,
        "created": now(),
        "requests": {},
        "seen_ids": [],
        "reported_ignored": [],
        "pending_handoffs": [],
    }
    save_state(session_id, state, folder)
    return {"session_id": session_id, "dir": str(folder), "title": title, "existing": False,
            "project": project}


def cmd_status(a) -> dict:
    state = load_state(a.session)
    _chats(state)
    return {**state, "next_ids": _next_ids(state)}  # next_ids is printed, never stored


def cmd_list(a) -> list:
    rows = _sessions(slug(a.repo) if a.repo else None)
    if a.open:
        rows = [r for r in rows if r[1].get("status") == "open"]
    return [{"session_id": s["session_id"], "task": s.get("task"), "date": _date_of(f),
             "status": s.get("status"), "chat_url": s.get("chat_url"),
             "iteration": s.get("iteration")} for f, s in _newest_first(rows)]


def cmd_size(a) -> dict:
    """The current chat's size. --add counts what Claude posted (the line and every attached
    file), which the page never shows in full; ingest counts the turns it reads."""
    state = load_state(a.session)
    chat = _current_chat(state)
    if chat is None:
        raise BadInput("no chat yet: set --chat-url")
    if a.add is not None:
        if a.add < 0:
            raise BadInput("bad value: add")
        chat["chars"] += a.add
        save_state(a.session, state)
    return {"chat_url": chat["url"], "chars": chat["chars"], "limit": CHAT_CHAR_LIMIT,
            "over": chat["chars"] > CHAT_CHAR_LIMIT}


def cmd_mark(a) -> dict:
    state = load_state(a.session)
    entry = state["requests"].get(a.id)
    if entry is None:
        raise BadInput(f"unknown request: {a.id}")
    if (entry["status"], a.status) not in TRANSITIONS:
        raise BadInput(f"cannot go from {entry['status']} to {a.status}: {a.id}")
    entry["status"] = a.status
    if a.note is not None:
        entry["note"] = a.note
    entry["updated"] = now()
    save_state(a.session, state)
    return {"id": a.id, **entry}


def cmd_log(a) -> dict:
    try:
        obj = json.loads(a.json)
    except ValueError:
        raise BadInput("invalid JSON")
    if not isinstance(obj, dict):
        raise BadInput("bad value: entry")
    for field in LOG_FIELDS[a.kind]:
        if field not in obj:
            raise BadInput(f"missing field: {field}")
    if a.kind == "decision" and not isinstance(obj["confirmed_by_user"], bool):
        raise BadInput("bad value: confirmed_by_user")
    folder = session_dir(a.session)
    entry = {"at": now(), "kind": a.kind, **obj}
    with open(folder / "log.jsonl", "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def _bool(text: str) -> bool:
    if text not in ("true", "false"):
        raise BadInput("bad value: revealed")
    return text == "true"


def cmd_set(a) -> dict:
    state = load_state(a.session)
    if a.chat_url is not None and a.rollover is not None:
        raise BadInput("give --chat-url or --rollover, not both")
    if a.chat_url is not None:
        chat = _current_chat(state)
        if chat is None:
            _chats(state).append(_chat_entry(a.chat_url))
        else:
            chat["url"] = a.chat_url  # a fix to the current chat, not a new one
        state["chat_url"] = a.chat_url
    if a.rollover is not None:
        chat = _current_chat(state)
        if chat is None:
            raise BadInput("no chat yet: set --chat-url")
        if not a.seed:
            raise BadInput("--rollover needs --seed HO-n (the handoff that seeds the new chat)")
        if not (session_dir(a.session) / "handoffs" / f"{a.seed}.json").exists():
            raise BadInput(f"no saved handoff: {a.seed}")
        chat["closed"], chat["reason"] = now(), "length"
        state["chats"].append(_chat_entry(a.rollover, a.seed))
        state["chat_url"] = a.rollover
    if a.project_from_map:
        entry = project_for(slug(state["repo"]))
        if entry is None:
            raise _unmapped(state["repo"])
        state["project"] = {"name": entry["name"], "url": entry["url"]}
    if a.revealed is not None:
        state["revealed"] = _bool(a.revealed)
    if a.status is not None:
        state["status"] = a.status
    if a.title is not None:
        state["title"] = a.title
    if a.bump_iteration:
        state["iteration"] += 1
    if a.keep_kinds is not None:
        if a.keep_kinds == "all":
            state["keep_kinds"] = None
        else:
            kinds = [k.strip() for k in a.keep_kinds.split(",") if k.strip()]
            bad = [k for k in kinds if k not in FIGURE_KINDS]
            if bad or not kinds:
                raise BadInput(f"bad value: keep-kinds ({', '.join(bad) or 'empty'})")
            state["keep_kinds"] = kinds
    save_state(a.session, state)
    return state


# ---------- ingest ----------

def extract(turns, state: dict) -> dict:
    """Pull new valid payloads out of page turns. Updates `state` in place.

    turns: [{"role", "message_id", "state", "blocks": [{"lang", "text", "in_quote"}]}]
    Only blocks tagged `threeway` count. A turn not yet `complete` is reported as incomplete
    and left unseen, so the next read picks it up. Each ignored block is reported once.
    """
    if not isinstance(turns, list):
        raise BadInput("bad value: turns")
    seen = set(state["seen_ids"])
    reported = set(state.get("reported_ignored", []))
    new, ignored, incomplete = [], [], []
    # Chat size: each complete turn's text length counts once toward the current chat.
    chat = _current_chat(state)
    counted = set(chat.setdefault("counted_turns", [])) if chat else set()

    rejected_handoffs = []

    def ignore(turn_id, index, reason) -> bool:
        """Report a block once. True when this is the first report."""
        key = f"{turn_id}#{index}"
        if key in reported:
            return False
        reported.add(key)
        ignored.append({"message_id": turn_id, "block": index, "reason": reason})
        return True

    for turn in turns:
        if not isinstance(turn, dict):
            raise BadInput("bad value: turn")
        turn_id = turn.get("message_id")
        if not isinstance(turn_id, str) or not turn_id.strip():
            raise BadInput("bad value: turn message_id (page selectors may have changed)")
        raw_blocks = turn.get("blocks") or []
        if not isinstance(raw_blocks, list):
            raise BadInput("bad value: turn blocks")
        blocks = [(i, b) for i, b in enumerate(raw_blocks)
                  if isinstance(b, dict) and b.get("lang") == "threeway"]
        size = turn.get("chars")
        if chat is not None and turn.get("state") == "complete" and turn_id not in counted \
                and isinstance(size, int) and not isinstance(size, bool) and size >= 0:
            counted.add(turn_id)
            chat["counted_turns"].append(turn_id)
            chat["chars"] += size
        if turn.get("role") != "assistant":
            for i, _ in blocks:
                ignore(turn_id, i, "user turn")
            continue
        if turn.get("state") != "complete":
            incomplete.append(turn_id)
            continue
        for i, block in blocks:
            if block.get("in_quote"):
                ignore(turn_id, i, "quoted")
                continue
            text = block.get("text")
            try:
                payload = json.loads(text) if isinstance(text, str) else None
            except ValueError:
                payload = None
            if payload is None:
                ignore(turn_id, i, "invalid JSON")
                continue
            errors = validate(payload)
            if errors and errors[0] == "wrong protocol":
                ignore(turn_id, i, "wrong protocol")
                continue
            if isinstance(payload, dict) and "session_id" in payload \
                    and not same_session(payload["session_id"], state["session_id"]):
                ignore(turn_id, i, "wrong session")
                continue
            if errors:
                first = ignore(turn_id, i, errors[0])
                if first and payload.get("type") == "SESSION_HANDOFF":
                    # Keep a malformed handoff raw, with its errors, instead of dropping it.
                    rejected_handoffs.append({"turn": turn_id, "raw": text, "errors": errors})
                continue
            if payload["type"] not in CHATGPT_TYPES:
                ignore(turn_id, i, "bad value: type")
                continue
            mid = payload["message_id"]
            if mid in seen or mid in state["requests"]:
                ignore(turn_id, i, "duplicate")
                continue
            seen.add(mid)
            state["seen_ids"].append(mid)
            new.append({**payload, "_turn": turn_id})
            if payload["type"] == "CLAUDE_REQUEST":
                # The whole payload is kept, so a later session can run it from state.
                state["requests"][mid] = {
                    "status": "new", "type": payload["operation"], "note": None,
                    "priority": payload["priority"], "permission": payload["permission"],
                    "objective": payload["objective"], "turn": turn_id, "found": now(),
                    "payload": payload,
                }
            else:  # SESSION_HANDOFF: waits in state until `handoff` saves it
                state.setdefault("pending_handoffs", []).append({**payload, "_turn": turn_id})
    state["reported_ignored"] = sorted(reported)
    return {"new": new, "ignored": ignored, "incomplete": incomplete,
            "rejected_handoffs": rejected_handoffs}


def _read_json_file(path: str):
    try:
        return json.loads(Path(path).read_text())
    except OSError:
        raise BadInput(f"cannot read: {path}")
    except ValueError:
        raise BadInput("invalid JSON")


def cmd_ingest(a) -> dict:
    state = load_state(a.session)
    out = extract(_read_json_file(a.turns), state)
    folder = session_dir(a.session)
    saved = []
    for item in out.pop("rejected_handoffs"):
        saved.append(str(_save_invalid(folder, item["errors"], None, item["raw"])))
    out["rejected_handoffs_saved"] = saved
    out["pending_requests"] = sorted(k for k, v in state["requests"].items()
                                     if v["status"] == "new")
    out["pending_handoffs"] = [h["handoff_id"] for h in state.get("pending_handoffs", [])]
    save_state(a.session, state)
    return out


# ---------- handoff, figures, transcript ----------

def _render_item(item) -> str:
    if isinstance(item, dict):
        if {"text", "status"} <= item.keys():
            who = "confirmed by the user" if item.get("confirmed_by_user") else "not confirmed"
            return f"{item['text']} ({item['status']}, {who}; source {item.get('source')})"
        return "; ".join(f"{k}: {v}" for k, v in item.items())
    return str(item)


def render_handoff_md(p: dict) -> str:
    lines = [f"# {p['handoff_id']} — {p['disposition']}", "",
             f"Session `{p['session_id']}`, iteration {p['iteration']}.", ""]
    for section in HANDOFF_SECTIONS:
        lines.append(f"## {section}")
        value = p[section]
        if isinstance(value, list):
            lines += [f"- {_render_item(v)}" for v in value] or ["(none)"]
        else:
            lines.append(value.strip() or "(none)")
        lines.append("")
    return "\n".join(lines)


def _figure_ids(p: dict) -> list[str]:
    """Every VIS-nnn named in visual_references, whether it is a string or a list."""
    text = json.dumps(p.get("visual_references") or [], ensure_ascii=False)
    return list(dict.fromkeys(re.findall(r"VIS-\d{3,}", text)))


FIGURE_VERDICTS = ("approved", "current", "superseded", "rejected")
FIGURE_KINDS = ("diagram", "generated", "web_photo", "user_upload", "render")
KEEP_VERDICTS = ("approved", "current")


def _figure_meta(p: dict) -> dict:
    """VIS id -> {verdict, kind} from visual_references entries that are objects.

    ChatGPT's verdict and kind are claims on the page (data); they only decide what to
    capture, never what the user approved.
    """
    meta = {}
    refs = p.get("visual_references") or []
    if not isinstance(refs, list):
        return meta
    for r in refs:
        if not isinstance(r, dict):
            continue
        v = str(r.get("verdict") or "").lower() or None
        k = str(r.get("kind") or "").lower() or None
        for fid in re.findall(r"VIS-\d{3,}", str(r.get("id") or "")):
            meta[fid] = {"verdict": v if v in FIGURE_VERDICTS else None,
                         "kind": k if k in FIGURE_KINDS else None}
    return meta


def _sort_figures(ids: list[str], meta: dict, keep_kinds) -> tuple[list, list, list]:
    """Split figure ids into (capture, skipped, unclassified) by verdict and keep_kinds."""
    capture, skipped, unclassified = [], [], []
    for fid in ids:
        m = meta.get(fid) or {"verdict": None, "kind": None}
        if m["verdict"] is None or (keep_kinds is not None and m["kind"] is None):
            unclassified.append({"id": fid, **m})
        elif m["verdict"] not in KEEP_VERDICTS:
            skipped.append({"id": fid, **m, "reason": f"verdict: {m['verdict']}"})
        elif keep_kinds is not None and m["kind"] not in keep_kinds:
            skipped.append({"id": fid, **m, "reason": f"kind not kept: {m['kind']}"})
        else:
            capture.append(fid)
    return capture, skipped, unclassified


def _save_invalid(folder: Path, errors, payload, raw) -> Path:
    stamp = _dt.datetime.now().strftime("%Y%m%dT%H%M%S%f")
    bad = folder / "handoffs" / f"invalid-{stamp}.json"
    _atomic_write(bad, json.dumps({"errors": errors, "payload": payload, "raw": raw},
                                  indent=2, ensure_ascii=False) + "\n")
    return bad


def _figures(folder: Path) -> dict:
    path = folder / "figures" / "figures.json"
    return json.loads(path.read_text()) if path.exists() else {}


def cmd_handoff(a) -> dict:
    """Save a handoff from a file, or (no file) the newest one ingest left pending.

    A second handoff for the same iteration (a correction, or more talk before review)
    replaces the saved one; the old files are kept as HO-n.rK.json and .md.
    """
    state = load_state(a.session)
    folder = session_dir(a.session)
    from_pending = a.payload is None
    if from_pending:
        pending = state.get("pending_handoffs") or []
        if not pending:
            raise BadInput("no pending handoff: ingest found none")
        payload = {k: v for k, v in pending[-1].items() if k != "_turn"}
        raw = json.dumps(payload, ensure_ascii=False)
        errors = validate(payload)
    else:
        try:
            raw = Path(a.payload).read_text()
        except (OSError, UnicodeDecodeError):
            raise BadInput(f"cannot read: {a.payload}")
        try:
            payload = json.loads(raw)
            errors = validate(payload)
        except ValueError:
            payload, errors = None, ["invalid JSON"]
    if not errors and payload["type"] != "SESSION_HANDOFF":
        errors = ["bad value: type"]
    if not errors and not same_session(payload["session_id"], state["session_id"]):
        errors = ["wrong session"]
    if not errors and payload["iteration"] < state["iteration"]:
        errors = ["bad value: iteration"]
    if errors:
        bad = _save_invalid(folder, errors, payload, raw)
        print(json.dumps({"error": "invalid handoff", "errors": errors, "saved": str(bad)}))
        sys.exit(2)
    hid = payload["handoff_id"]
    have = _figures(folder)
    needed, skipped, unclassified = _sort_figures(
        [f for f in _figure_ids(payload) if f not in have],
        _figure_meta(payload), state.get("keep_kinds"))
    target = folder / "handoffs" / f"{hid}.json"
    md = folder / "handoffs" / f"{hid}.md"
    replaced = None
    if target.exists() and json.loads(target.read_text()) != payload:
        k = 1
        while (folder / "handoffs" / f"{hid}.r{k}.json").exists():
            k += 1
        replaced = f"{hid}.r{k}"
        os.replace(target, folder / "handoffs" / f"{replaced}.json")
        if md.exists():
            os.replace(md, folder / "handoffs" / f"{replaced}.md")
    _atomic_write(target, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    _atomic_write(md, render_handoff_md(payload))
    state["iteration"] = max(state["iteration"], payload["iteration"])
    state["last_handoff"] = hid
    if from_pending:
        state["pending_handoffs"] = state["pending_handoffs"][:-1]
    else:
        state["pending_handoffs"] = [h for h in state.get("pending_handoffs", [])
                                     if h.get("message_id") != payload["message_id"]]
    save_state(a.session, state)
    return {"handoff_id": hid, "iteration": state["iteration"], "json": str(target),
            "md": str(md), "replaced": replaced, "figures_needed": needed,
            "figures_skipped": skipped, "figures_unclassified": unclassified,
            "keep_kinds": state.get("keep_kinds")}


def cmd_figure(a) -> dict:
    if not re.fullmatch(r"VIS-\d{3,}", a.id):
        raise BadInput("bad value: id")
    if sum(bool(x) for x in (a.path, a.failed, a.skipped)) != 1:
        raise BadInput("give exactly one of --path, --failed or --skipped")
    folder = session_dir(a.session)
    figures = _figures(folder)
    figures[a.id] = {"caption": a.caption, "text_equivalent": a.text_equivalent,
                     "source": a.source, "path": a.path,
                     "status": "failed" if a.failed else "skipped" if a.skipped else "saved",
                     "failure": a.failed, "skip_reason": a.skipped, "at": now()}
    _atomic_write(folder / "figures" / "figures.json",
                  json.dumps(figures, indent=2, ensure_ascii=False) + "\n")
    return {"id": a.id, **figures[a.id]}


def cmd_transcript(a) -> dict:
    folder = session_dir(a.session)
    try:
        text = Path(a.file).read_text()
    except (OSError, UnicodeDecodeError):
        raise BadInput(f"cannot read: {a.file}")
    with open(folder / "transcript.md", "a") as f:
        f.write(f"\n\n## Capture {now()}\n\n{text.rstrip()}\n")
    return {"transcript": str(folder / "transcript.md"), "chars": len(text)}


# ---------- CLI ----------

class _Parser(argparse.ArgumentParser):
    def error(self, message):  # argparse errors are bad input too: JSON on stdout, exit 2
        print(json.dumps({"error": message}))
        sys.exit(2)


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="threeway.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=_Parser)

    s = sub.add_parser("init", help="create a session folder and state.json")
    s.add_argument("--repo", required=True)
    s.add_argument("--task", required=True)
    s.add_argument("--mode", choices=MODES, default="blind")
    s.add_argument("--branch")
    s.add_argument("--date", help="YYYY-MM-DD, default today")
    s.add_argument("--new", action="store_true",
                   help="start a fresh session even if this task has an open one on another day")
    s.add_argument("--dry-run", action="store_true",
                   help="print the session and project init would use; write nothing")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("project", help="show or record the ChatGPT project for a repo")
    s.add_argument("--repo", help="omit to list every mapped repo")
    s.add_argument("--name", help="the project's name as ChatGPT shows it")
    s.add_argument("--url", help="the project's URL (https://chatgpt.com/g/g-p-...)")
    s.add_argument("--memory", choices=MEMORY_MODES,
                   help="the project's memory setting, as last seen on its page")
    s.set_defaults(fn=cmd_project)

    s = sub.add_parser("status", help="print state.json plus next_ids")
    s.add_argument("session")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("list", help="list sessions, newest first")
    s.add_argument("--repo")
    s.add_argument("--open", action="store_true", help="only open sessions")
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("size", help="the current chat's size against the rollover limit")
    s.add_argument("session")
    s.add_argument("--add", type=int,
                   help="characters Claude just posted (its line plus every attached file)")
    s.set_defaults(fn=cmd_size)

    s = sub.add_parser("mark", help="set a request's status")
    s.add_argument("session")
    s.add_argument("id")
    s.add_argument("--status", required=True, choices=REQUEST_STATUSES)
    s.add_argument("--note")
    s.set_defaults(fn=cmd_mark)

    s = sub.add_parser("log", help="append a decision, evidence or experiment entry")
    s.add_argument("session")
    s.add_argument("kind", choices=tuple(LOG_FIELDS))
    s.add_argument("--json", required=True)
    s.set_defaults(fn=cmd_log)

    s = sub.add_parser("set", help="change session fields")
    s.add_argument("session")
    s.add_argument("--chat-url")
    s.add_argument("--revealed", help="true or false")
    s.add_argument("--status", choices=("open", "closed"))
    s.add_argument("--title")
    s.add_argument("--bump-iteration", action="store_true",
                   help="add one to the iteration (a review round)")
    s.add_argument("--rollover", metavar="URL",
                   help="close the current chat (too long) and continue in this new one")
    s.add_argument("--seed", metavar="HO-n", help="with --rollover: the handoff that seeds it")
    s.add_argument("--project-from-map", action="store_true",
                   help="copy the repo's project from projects.json (after moving the chat)")
    s.add_argument("--keep-kinds", metavar="KINDS",
                   help="figure kinds to capture, comma-separated (diagram, generated, "
                        "web_photo, user_upload, render), or 'all'")
    s.set_defaults(fn=cmd_set)

    s = sub.add_parser("ingest", help="extract new payloads from turns read off the page")
    s.add_argument("session")
    s.add_argument("turns", help="JSON file: list of turns")
    s.set_defaults(fn=cmd_ingest)

    s = sub.add_parser("handoff", help="validate and save a SESSION_HANDOFF payload")
    s.add_argument("session")
    s.add_argument("payload", nargs="?",
                   help="JSON file holding the payload; omit to save the newest pending one")
    s.set_defaults(fn=cmd_handoff)

    s = sub.add_parser("figure", help="record a captured figure or a capture failure")
    s.add_argument("session")
    s.add_argument("id", help="VIS-nnn")
    s.add_argument("--caption", required=True)
    s.add_argument("--text-equivalent", required=True)
    s.add_argument("--source", required=True, help="page message id the figure came from")
    s.add_argument("--path", help="saved image")
    s.add_argument("--failed", help="why the capture failed")
    s.add_argument("--skipped", help="why the figure is deliberately not kept")
    s.set_defaults(fn=cmd_figure)

    s = sub.add_parser("transcript", help="append a captured text file to transcript.md")
    s.add_argument("session")
    s.add_argument("file")
    s.set_defaults(fn=cmd_transcript)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        out = args.fn(args)
    except BadInput as e:
        print(json.dumps({"error": str(e), **e.extra}))
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""PostToolUse hook: say what "done" needs right after the first UI or 3D change of a turn.

The lint and break Stop gates hold a reply that is already on screen, so every hold makes
Claude send a second message. This hook gives the same checklist when the work changes,
before any reply is written, so the checks run first and the reply goes out once. The Stop
gates stay as they are: they catch a turn that ignores the reminder.

It counts a change the way the gates do: break-gate's ui_paths (production web UI only,
lib/ui_scope.py) and is_model_change (a model file or a Blender change). Bash writes are
read from the command alone (redirects and writer targets); the modified-time check needs
the call's start and end, which PostToolUse does not carry, so a page a script writes
without naming it is left to the Stop gate.

It names only what is still owed: break-ui (or break-models and break-scene) when it has not
run since the session's first change of that kind, and lint for a UI change. A "skip lint"
or "skip break" still in force drops that part. Once per turn: it looks for its own marker
in the turn so far. Any error exits 0 silently.
"""
import importlib.util
import json
import os
import sys

sys.dont_write_bytecode = True  # a .pyc in hooks/ would embed the home path

MARKER = "Checks before the reply"


def _load(name, alias):
    here = os.path.dirname(os.path.abspath(__file__))
    for fname in (name, "executable_" + name):
        path = os.path.join(here, fname)
        if os.path.isfile(path):
            spec = importlib.util.spec_from_file_location(alias, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise FileNotFoundError(name)


brk = _load("break-gate.py", "break_gate")
lint = brk.lint


def change_kind(name, inp, cwd=""):
    """'ui', 'model' or None for this one call."""
    if brk.ui_paths(name, inp, cwd)[0]:
        return "ui"
    if brk.is_model_change(name, inp, cwd):
        return "model"
    return None


def note_for(kind, session, turn, name, inp, cwd="", lint_skipped=False):
    """The reminder text, or None. session: the whole session's entries; turn: entries since
    the last real user message."""
    if kind is None or any(MARKER in json.dumps(e) for e in turn):
        return None
    last = lint.user_text(turn[0]) if turn and lint.is_real_user(turn[0]) else ""
    now = {"type": "assistant", "cwd": cwd,
           "message": {"content": [{"type": "tool_use", "id": "now", "name": name, "input": inp}]}}
    owed = []
    if not (brk.SKIP_SAID.search(last) or brk.skip_holds(session)):
        wanted = brk.UI_SKILLS if kind == "ui" else brk.MODEL_SKILLS
        owed = [brk.PLUGIN_NAME[s] for s in brk.missing_skills(session + [now], cwd) if s in wanted]
    do_lint = kind == "ui" and not (lint_skipped or lint.SKIP_SAID.search(last))
    if not owed and not do_lint:
        return None
    steps = []
    if owed:
        steps.append(f"run {' and '.join(owed)} on what changed and fix every break it reports")
    if do_lint:
        steps.append("lint once, after the last change, over every changed page in its demo and "
                     "worst-case states, as ui-suite:lint-ui says")
    what = "production web UI" if kind == "ui" else "a 3D model or scene"
    return (f"{MARKER}: this turn changed {what}. When the work is done, and before you write "
            f"the reply, {', then '.join(steps)}. The reply then goes out once: a Stop hook "
            "holds a reply sent before these pass, which makes the user read it twice. "
            "Mid-iteration edits need nothing yet.")


def main():
    try:
        data = json.load(sys.stdin)
        name, inp = data.get("tool_name") or "", data.get("tool_input") or {}
        cwd = str(data.get("cwd") or "")
        kind = change_kind(name, inp, cwd)
        if kind is None:
            sys.exit(0)
        path = os.path.expanduser(data["transcript_path"])
        turn = lint.tail_entries(path)
        if any(MARKER in json.dumps(e) for e in turn):
            sys.exit(0)  # cheap exit before the whole-session read
        session = brk.merge_by_time(brk.session_entries(path), brk.subagent_calls(path))
        note = note_for(kind, session, turn, name, inp, cwd,
                        lint_skipped=kind == "ui" and lint.skip_holds(path))
    except Exception:  # never break a tool call
        sys.exit(0)
    if note:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "additionalContext": note}}))
    sys.exit(0)


if __name__ == "__main__":
    main()

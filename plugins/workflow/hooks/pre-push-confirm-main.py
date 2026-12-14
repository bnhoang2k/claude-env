#!/usr/bin/env python3
"""PreToolUse (Bash) hook: ask before any push to a default branch (main or master).

Why it exists: a written rule can be overlooked under context pressure; this hook fires on
every push attempt and returns permissionDecision "ask", so the user answers a yes/no prompt.

What counts as a push to a default branch, in any part of a compound command
(`cd repo && git push origin main` is checked like `git push origin main`):
  - a refspec whose destination is main or master (`main`, `HEAD:main`, `+x:refs/heads/main`)
  - `--all` or `--mirror`
  - a push with no refspec (or `HEAD`) while the current branch is main or master; the
    current branch is read in the folder the command runs in (`cd`, `git -C`)
A branch that only contains the word (`feature/main-nav`) does not count.
Any error lets the command through; the harness push confirmation stays as a backstop.
"""
import json
import os
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True

DEFAULT = ("main", "master")
SPLIT = re.compile(r"&&|\|\||[;|\n]")
# git global options that take a value (`git -C dir push`, `git -c k=v push`)
GIT_OPTS_WITH_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
# push options that take a separate value
PUSH_OPTS_WITH_VALUE = ("-o", "--push-option", "--repo", "--receive-pack", "--exec")


def branch_of(ref):
    ref = ref.lstrip("+")
    dst = ref.split(":", 1)[1] if ":" in ref else ref
    return dst[len("refs/heads/"):] if dst.startswith("refs/heads/") else dst


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "-C", cwd, "symbolic-ref", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip()
    except Exception:
        return ""


WRAPPERS = ("env", "command", "sudo", "exec", "nohup", "time")
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def strip_prefix(tokens):
    """Drop subshell brackets, VAR=value assignments and wrapper commands before the program."""
    tokens = [t for t in (tok.strip("(){}") for tok in tokens) if t]
    while tokens and (ASSIGN.match(tokens[0]) or tokens[0] in WRAPPERS):
        tokens = tokens[1:]
    return tokens


def push_target(tokens, cwd):
    """For one simple command: the reason to ask, or None."""
    tokens = strip_prefix(tokens)
    if not tokens or os.path.basename(tokens[0]) != "git":
        return None
    i, here = 1, cwd
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] in GIT_OPTS_WITH_VALUE and i + 1 < len(tokens):
            if tokens[i] == "-C":
                here = os.path.join(here, os.path.expanduser(tokens[i + 1]))
            i += 2
        else:
            i += 1
    if i >= len(tokens) or tokens[i] != "push":
        return None
    args, j = tokens[i + 1:], 0
    positional, has_repo = [], False
    while j < len(args):
        a = args[j]
        if a in ("--all", "--mirror"):
            return f"`git push {a}` includes the default branch"
        if a in PUSH_OPTS_WITH_VALUE:
            has_repo = has_repo or a == "--repo"
            j += 2
            continue
        if a.startswith("--repo="):
            has_repo = True
        elif not a.startswith("-"):
            positional.append(a)
        j += 1
    refspecs = positional if has_repo else positional[1:]  # --repo names the remote
    for ref in refspecs:
        if branch_of(ref) in DEFAULT:
            return f"Push targets the default branch `{branch_of(ref)}`"
    if not refspecs or all(r.lstrip("+") in ("HEAD", "@") for r in refspecs):
        br = current_branch(here)
        if br in DEFAULT:
            return f"Push from the default branch `{br}`"
    return None


def decide(command, cwd):
    here = cwd
    for part in SPLIT.split(command or ""):
        try:
            tokens = shlex.split(part, comments=True)
        except ValueError:
            tokens = part.split()
        tokens = strip_prefix(tokens)
        if not tokens:
            continue
        if tokens[0] == "cd" and len(tokens) > 1:
            here = os.path.join(here, os.path.expanduser(tokens[1]))
            continue
        reason = push_target(tokens, here)
        if reason:
            return reason
    return None


def main():
    try:
        data = json.load(sys.stdin)
        command = str((data.get("tool_input") or {}).get("command") or "")
        if "push" not in command:
            return
        reason = decide(command, str(data.get("cwd") or os.getcwd()))
    except Exception:
        return
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"{reason}. This hook asks before every push to a default branch.",
            "additionalContext": (f"CONFIRM: {reason}. Command: {command}\n\nThis hook asks before every "
                                  "push to a default branch. An earlier approval does not carry forward."),
        }}))


if __name__ == "__main__":
    main()

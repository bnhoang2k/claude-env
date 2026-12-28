#!/usr/bin/env python3
"""The older queue's command. It passes the job to heavy.sh, so all heavy jobs wait in one line.

  turn.py graphics|code -- <command>          heavy.sh run <session> -- <command>
  turn.py graphics|code --all -- <command>    heavy.sh speed <session> -- <command>
"""
import os
import sys

HEAVY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heavy.sh")


def main():
    given = sys.argv[1:]
    cut = given.index("--") if "--" in given else len(given)
    words, command = given[:cut], given[cut + 1:]
    kinds = [w for w in words if w != "--all"]
    if kinds not in (["graphics"], ["code"]) or not command:
        sys.exit("usage: turn.py graphics|code [--all] -- <command>")
    session = "turn-" + (os.environ.get("CLAUDE_CODE_SESSION_ID") or "unknown")[:8]
    os.execv("/bin/bash", ["bash", HEAVY, "speed" if "--all" in words else "run", session, "--", *command])


if __name__ == "__main__":
    main()

#!/bin/sh
# SessionStart (startup): tell the session which live dashboards the repo has, with their
# links, so a worktree whose branch lacks the registry still gets them. One dashboard that fits
# the session's folder prints as one line; several print as a short list.
# Silent, and exit 0, in every other case. Reads only local git data. Only plain https links
# and plain project names are echoed (dashboards.py --hint does the cleaning).
root=${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
find="$root/skills/project-dashboard/scripts/find_dashboard.sh"
[ -f "$find" ] || exit 0
out=$(sh "$find" --hint 2>/dev/null)
[ -n "$out" ] && printf '%s\n' "$out"
exit 0

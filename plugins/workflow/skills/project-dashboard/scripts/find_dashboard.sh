#!/bin/sh
# Find the dashboard for the work at hand. A repo can hold many dashboards, listed in the
# committed registry .claude-dashboards.json (the older single .claude-dashboard.json still
# counts, as one dashboard for the whole repo).
#   exit 0  one dashboard fits the current folder (or --project / --path): prints its entry
#   exit 3  the repo has no dashboard: prints "no dashboard"
#   exit 4  dashboards exist, but none or several fit: prints the list; run again with --project
#   exit 2  bad input
# Sources, merged: the checkout, then origin's default branch (local remote-tracking ref, no
# network), then the local default branch. It never reads a file inside the git directory.
# The logic lives in dashboards.py (see its header).
command -v python3 >/dev/null 2>&1 || { echo "no dashboard"; exit 3; }
exec python3 -I "$(dirname "$0")/dashboards.py" find "$@"

#!/bin/bash
# Run a heavy job when the Mac has room.
#   heavy.sh run   <session-name> [--pages] [--cores N] [--short] -- cmd...   (starts unless overloaded)
#   heavy.sh speed <session-name> -- cmd...   (speed measurement / recording: needs a quiet Mac)
#     --pages    tests that open web pages. They draw on the processor, so one such run goes at a time
#     --cores N  the cores the job needs: $MAX_CORES when left out, and never more
#     --short    done in under 3 minutes: it may start beside one full run, ahead of the line
# Waiting jobs are served oldest first. A speed job may hold others back for at most
# $DRAIN seconds; then it goes to the back of the line.
# A `run` job gives way to the apps the user works in (nice) and is told its number of cores:
# $HEAVY_CORES, the worker limits of Vitest and pytest-xdist, and Blender's --threads. macOS cannot
# hold a program to a number of cores, so a job that reads none of these can still use more; the
# job log shows it. A `speed` job gets no limit.
# Each job that ran leaves one line in $LOG. It exits with the command's own code.
# The babysitter's load page shows who runs and who waits.
usage(){ echo "usage: heavy.sh run <name> [--pages] [--cores N] [--short] -- cmd...
       heavy.sh speed <name> -- cmd..." >&2; exit 2; }
mode=$1; who=$2; cores=; pages=0; short=0
case "$mode" in run|speed) ;; *) usage ;; esac
case "$who" in ''|-*) usage ;; esac
shift 2
while [ $# -gt 0 ] && [ "$1" != -- ]; do
  [ "$mode" = run ] || usage            # a measurement has the Mac to itself
  case "$1" in
    --pages) pages=1 ;;
    --short) short=1 ;;
    --cores) shift; case "$1" in ''|0*|*[!0-9]*) usage ;; esac; cores=$1 ;;
    *) usage ;;
  esac; shift; done
[ $# -ge 2 ] || usage
shift
[ "$(uname)" = Darwin ] || exec "$@"        # the readings below are macOS only
BASE=${HEAVY_BASE:-${CLAUDE_TURNS_DIR:-/tmp}/claude-heavy}
RUN=$BASE-run; SPEED=$BASE-speed; MUTEX=$BASE-admit; WAIT=$BASE-wait; INFO=$BASE-info; T=
LOG=${HEAVY_LOG:-$HOME/.claude/heavy-jobs.tsv}
GFX="$BASE-job.lock $BASE-job-2.lock $BASE-job-3.lock"   # old fixed turns, still honoured
MAX_LOAD=${MAX_LOAD:-12}; MAX_GPU=${MAX_GPU:-85}; GPU_JOBS=${GPU_JOBS:-3}
MIN_MEM=${MIN_MEM:-20}; MAX_HEAT=${MAX_HEAT:-1}
GAP=${GAP:-20}; GAP_IDLE=${GAP_IDLE:-5}
FAIR_JOBS=${FAIR_JOBS:-2}   # a busy Mac still gives each session one job, up to this many sessions at once
PAGES_RE=${PAGES_RE:-'test[-:]pages|vitest\.pages|test:bars|vitest\.bars'}   # page tests that came without --pages
MAX_CORES=${MAX_CORES:-6}; SHORT_MAX=${SHORT_MAX:-180}
LOAD_LAG=${LOAD_LAG:-60}    # the load reading is an average over a minute
DRAIN=${DRAIN:-120}; BACKOFF=${BACKOFF:-20}; QUIET_LOAD=${QUIET_LOAD:-6}
mkdir -p "$RUN" "$WAIT" "$INFO"
[ -n "$cores" ] || cores=$MAX_CORES
[ "$cores" -le "$MAX_CORES" ] || { echo "heavy.sh: $cores cores asked, $MAX_CORES given (the most for one job)" >&2; cores=$MAX_CORES; }
printf '%s\n' "$*" | grep -qE -- "$PAGES_RE" && pages=1
asked=$(date +%s); began=
kit=$(git remote get-url origin 2>/dev/null); kit=${kit%/}; kit=${kit%.git}; kit=${kit##*[/:]}; kit=${kit:-${PWD##*/}}

alive(){ kill -0 "$1" 2>/dev/null; }
mine(){ [ "$(cat "$1/pid" 2>/dev/null)" = "$$" ]; }
# a marker folder only ever holds "pid" and "owner"
unmark(){ rm -f "$1/pid" "$1/owner"; rmdir "$1" 2>/dev/null; }
# what a job said about itself: "<pages 0|1> <short 0|1> <start time, 0 while it waits> <cores>"
tell(){ echo "$pages $short ${began:-0} $cores" > "$INFO/$$"; }
info(){ cat "$INFO/$1" 2>/dev/null; }
sweep(){ local f d; for f in "$RUN"/* "$INFO"/*; do [ -e "$f" ] && ! alive "${f##*/}" && rm -f "$f"; done
  for d in "$SPEED" "$MUTEX"; do [ -f "$d/pid" ] && ! alive "$(cat "$d/pid")" && unmark "$d"
    # a job stopped just after it made the folder leaves it empty: clear that after a minute
    [ -d "$d" ] && [ ! -e "$d/pid" ] && [ -n "$(find "$d" -maxdepth 0 -mmin +1 2>/dev/null)" ] && rmdir "$d" 2>/dev/null; done; }
drop(){ local d; for d in $GFX "$SPEED"; do mine "$d" && unmark "$d"; done; }
# processor seconds of the finished programs this script started. `times` must run in this shell,
# not in $( ), so it goes through the job's own file
spent(){ awk 'NR == 2 { gsub(",", "."); for (i = 1; i <= 2; i++) { split($i, t, "[ms]"); s += t[1] * 60 + t[2] }
  printf "%.1f", s }' "$INFO/$$"; }
# one line for each job that ran; a log that cannot be written never fails the job
note(){ local kind=$mode ran end; times > "$INFO/$$"; end=$(date +%s); ran=$((end - began))
  [ $pages = 1 ] && kind=pages; [ $short = 1 ] && kind=$kind-short; [ "$mode" = speed ] && cores=-
  [ $short = 1 ] && [ $ran -gt $SHORT_MAX ] && echo "heavy.sh: this --short job took $ran s. Leave --short out next time." >&2
  { mkdir -p "$(dirname "$LOG")"
  [ -s "$LOG" ] || printf 'started\tkit\tname\tkind\twait_s\trun_s\tcores\tcores_used\texit\n' >> "$LOG"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date +%Y-%m-%dT%H:%M:%S%z)" "$(clean "$kit")" "$(clean "$who")" $kind \
    $((began - asked)) $ran $cores "$(awk -v a="$spent0" -v b="$(spent)" -v t=$ran 'BEGIN { printf "%.1f", (b - a) / (t > 0 ? t : 1) }')" "$1" >> "$LOG"; } 2>/dev/null; }
starts(){ times > "$INFO/$$"; spent0=$(spent); began=$(date +%s); tell; }
clean(){ printf %s "$1" | tr '\t\n' '  '; }
rel(){ local code=$?; [ -n "$began" ] && note $code; rm -f "$RUN/$$" "$INFO/$$"; [ -n "$T" ] && rm -f "$T"; mine "$MUTEX" && unmark "$MUTEX"; drop; }
trap rel EXIT; trap 'exit 130' INT TERM

load(){ sysctl -n vm.loadavg | awk '{print int($2)}'; }
gpu(){ ioreg -r -d 1 -c IOAccelerator | grep -o '"Device Utilization %"=[0-9]*' | head -1 | grep -o '[0-9]*$'; }
mem(){ memory_pressure | tail -1 | grep -o '[0-9]*%' | tr -d %; }
# macOS heat level: 0 normal, 1 warm, 2 hot (slowing down), 3 critical
heat(){ osascript -l JavaScript -e 'ObjC.import("Foundation"); $.NSProcessInfo.processInfo.thermalState'; }
# Copies of the older queue, turn.py, are still installed, and scripts written by hand use its files:
# their jobs count as running, and one that waits longer than this job goes first.
old_jobs(){ local d o p; for d in "$BASE"-job.lock "$BASE"-job-[23].lock "$BASE"-job-code.lock "$BASE"-job-code-[23].lock; do
    [ -e "$d" ] || continue; o=$(cat "$d/owner" 2>/dev/null || cat "$d" 2>/dev/null)
    p=$(printf '%s\n' "$o" | sed -n 's/.*pid[^0-9]*\([0-9][0-9]*\).*/\1/p' | head -1); [ -n "$p" ] || p=$(printf %s "$o" | grep -oE '[0-9]+' | head -1)
    [ -n "$p" ] && [ "$p" != $$ ] && [ "$p" != "$(cat "$SPEED/pid" 2>/dev/null)" ] && alive "$p" && echo "$p"; done | sort -u; }
# Is this job started from inside a job that has its turn, in this queue or the older one? Then that
# turn covers it: if it waited in line, it could wait for its own parent.
inside(){ local jobs p=$PPID; jobs=$(ls "$RUN"; old_jobs; cat "$SPEED/pid" 2>/dev/null)
  [ -n "$jobs" ] || return 1
  while [ "${p:-0}" -gt 1 ]; do printf '%s\n' "$jobs" | grep -qx "$p" && return 0; p=$(ps -o ppid= -p "$p" | tr -d ' '); done; return 1; }
older_turn(){ local f n p; for f in "$BASE"-queue/* "$BASE"-queue-code/*; do [ -f "$f" ] || continue
    n=${f##*/}; n=${n%-x}; case "$n" in ''|*[!0-9]*) continue ;; esac
    [ "$n" -lt "$at" ] || continue; p=$(grep -oE '[0-9]+' "$f" | head -1); [ -n "$p" ] && alive "$p" && return 0; done; return 1; }
running(){ { ls "$RUN"; old_jobs; } | wc -l | tr -d ' '; }
# why no job may start at all
hard(){ [ "$(heat)" -ge $MAX_HEAT ] 2>/dev/null && { echo "the Mac is warm"; return; }
  [ "$(mem)" -le $MIN_MEM ] && echo "free memory $(mem)%"; }
# the Mac is busy: only a session with nothing running may start (its fair turn)
# the load that jobs started a moment ago will add, which the reading does not show yet
coming(){ local f p s t c now; now=$(date +%s); for f in "$RUN"/*; do [ -e "$f" ] || continue; read -r p s t c <<< "$(info "${f##*/}")"
    [ -n "$c" ] && echo "$((now - t)) $c"; done | awk -v lag=$LOAD_LAG 'lag > 0 { s += $2 * exp(-$1 / lag) } END { print int(s + 0.5) }'; }
# busy [cores]: is there no room for a job of that size (this job's own, when left out)?
busy(){ local l c=${1:-$cores}; l=$(( $(load) + $(coming) )); [ $((l + c)) -gt $MAX_LOAD ] && { echo "CPU load $l, and this job needs $c cores"; return; }
  # one render alone reads 100%, so a busy GPU counts only when several jobs already run
  [ "$(running)" -ge $GPU_JOBS ] && [ "$(gpu)" -ge $MAX_GPU ] 2>/dev/null && echo "GPU $(gpu)%"; }
# Short jobs take no fair turn, neither their own session's nor another's, and only one goes at a time.
has_job(){ local f; for f in "$RUN"/*; do [ -e "$f" ] && ! is_short "${f##*/}" && grep -qxF -- "$1" "$f" 2>/dev/null && return 0; done; return 1; }
short_on(){ local f; for f in "$RUN"/*; do [ -e "$f" ] && is_short "${f##*/}" && return 0; done; return 1; }
sessions(){ local f; { for f in "$RUN"/*; do [ -e "$f" ] && ! is_short "${f##*/}" && cat "$f"; done 2>/dev/null | sort -u; old_jobs; } | wc -l | tr -d ' '; }
fair(){ [ $short = 1 ] && short_on && return 1; [ "$(sessions)" -lt $FAIR_JOBS ] && ! has_job "$1"; }
is_pages(){ local i; i=$(info "$1"); [ -n "$i" ] && { [ "${i%% *}" = 1 ]; return; }
  ps -o command= -p "$1" 2>/dev/null | grep -qE -- "$PAGES_RE"; }
# a job in the short lane, until its 3 minutes are over: then it counts as a full run
is_short(){ local p s t c; read -r p s t c <<< "$(info "$1")"; [ "$s" = 1 ] && [ $(( $(date +%s) - t )) -lt $SHORT_MAX ]; }
pages_on(){ local f; for f in "$RUN"/*; do [ -e "$f" ] && [ "${f##*/}" != $$ ] && is_pages "${f##*/}" && ! is_short "${f##*/}" && return 0; done; return 1; }
# The short lane is open beside at most one full run, with no other short job running and none that
# asked first. With no full run going, a full job that asked first goes first.
lane(){ local f n p s t c; [ $short = 1 ] && ! short_on || return 1
  n=$(running); [ $n -le 1 ] || return 1
  for f in "$WAIT"/*; do [ "$f" = "$T" ] && return 0; alive "${f##*-}" && [ "$(cat "$f" 2>/dev/null)" = run ] || continue
    read -r p s t c <<< "$(info "${f##*-}")"; [ "$s" = 1 ] || [ $n = 0 ] && return 1; done; return 0; }
name_of(){ ps -o command= -p "$1" | sed -n 's/.*heavy[^ ]*\.sh run \([^ ]*\) .*/\1/p'; }
why(){ local h b; h=$(hard); [ -n "$h" ] && { echo "$h"; return; }
  lane && return
  is_pages $$ && pages_on && { echo "another page test run"; return; }
  b=$(busy); [ -z "$b" ] || fair "$who" || echo "$b"; }
# an old-style speed job holds all three slots of a kind under one live owner
all_held(){ local n o p d first=""; for n in "" -2 -3; do d=$BASE-job$1$n.lock; o=$(cat "$d/owner" 2>/dev/null) || return 1
    p=${o##*pid }; alive "${p%% *}" || return 1; [ -z "$first" ] && first=$o; [ "$o" = "$first" ] || return 1; done; }
oldspeed(){ all_held "" || all_held -code; }

# waiting tickets, oldest first: $WAIT/<epoch>-<pid> holds "run" or "speed"
# the babysitter can put one session at the front: its name goes in $BASE-first
ticket(){ tell; [ -n "$T" ] && rm -f "$T"; at=$(date +%s)
  [ "$mode" = run ] && [ "$(cat "$BASE-first" 2>/dev/null)" = "$who" ] && at=1000000000
  T=$WAIT/$at-$$; echo "$mode" > "$T"; }
older_run(){ local f; older_turn && return 0; for f in "$WAIT"/*; do [ "$f" = "$T" ] && return 1
    [ -e "$f" ] || continue; alive "${f##*-}" || { rm -f "$f"; continue; }
    [ "$(cat "$f" 2>/dev/null)" = run ] || continue
    # a page test waiting for another page test does not hold up other work
    is_pages "${f##*-}" && pages_on && continue
    # on a busy Mac, a waiter that has had its fair turn does not hold up the others
    [ -n "$1" ] && has_job "$(name_of "${f##*-}")" && continue
    return 0; done; return 1; }
# quiet enough to measure: nothing running, or only light CPU work and an idle GPU
quiet(){ [ "$(running)" = 0 ] && return 0
  [ "$(load)" -lt $QUIET_LOAD ] && [ "$(gpu)" -lt 30 ] && sleep 2 && [ "$(gpu)" -lt 30 ]; }
last=""
say(){ [ "$1" != "$last" ] && echo "heavy.sh: waiting ($1)" >&2; last=$1; }

nested=0
if inside; then nested=1
  [ "${HEAVY_CORES:-$cores}" -ge "$cores" ] 2>/dev/null || cores=$HEAVY_CORES     # and it gets no more than its parent
elif [ "$mode" = speed ]; then
  ticket
  while :; do sweep
    if older_run; then say "jobs that asked first"; sleep 3; continue; fi
    if ! mkdir "$SPEED" 2>/dev/null; then say "another speed job"; sleep 3; continue; fi
    echo $$ > "$SPEED/pid"; echo "$who" > "$SPEED/owner"; t0=$(date +%s); ready=0
    while [ $(( $(date +%s) - t0 )) -lt $DRAIN ]; do sweep; ok=1
      for d in $GFX; do mine "$d" && continue
        if mkdir "$d" 2>/dev/null; then echo $$ > "$d/pid"; echo "session $who speed pid $$" > "$d/owner"; else ok=0; fi; done
      if [ $ok = 1 ] && quiet; then ready=1; break; fi
      [ $ok = 0 ] && for d in $GFX; do mine "$d" && unmark "$d"; done
      say "other jobs to finish"; sleep 3; done
    [ $ready = 1 ] && break
    drop; ticket; sleep $BACKOFF; done
  rm -f "$T"; T=
elif [ "$mode" = run ]; then
  ticket
  while :; do sweep
    if [ -d "$SPEED" ] || oldspeed; then say "a speed measurement"
    # the same size for every job here, or a light one waits where a heavy one goes
    elif ! lane && older_run "$(busy $MAX_CORES)"; then say "jobs that asked first"
    elif mkdir "$MUTEX" 2>/dev/null; then
      echo $$ > "$MUTEX/pid"; r=$(why)
      # with nothing running, always let one job through
      if [ -z "$r" ] || [ "$(running)" = 0 ]; then starts; echo "$who" > "$RUN/$$"; rm -f "$T"; T=
        # hold the door so the load reading can catch up; shorter while the Mac is half idle
        g=$GAP; [ "$(load)" -lt 6 ] && g=$GAP_IDLE
        ( sleep $g; mine "$MUTEX" && unmark "$MUTEX" ) >/dev/null 2>&1 &
        break; fi
      unmark "$MUTEX"; say "$r"
    fi; sleep 2; done
else echo "usage: heavy.sh run|speed <name> -- cmd" >&2; exit 2; fi
[ "$mode" = speed ] && { [ $nested = 1 ] || starts; "$@"; exit $?; }
# A worker that drives a browser keeps about one and a half cores busy, so page tests get fewer.
workers=$cores; [ $pages = 1 ] && workers=$(( (cores * 2 + 2) / 3 ))
most(){ case "$1" in ''|*[!0-9]*) echo "$2" ;; *) [ "$1" -lt "$2" ] && echo "$1" || echo "$2" ;; esac; }   # a job may ask for less
export HEAVY_CORES=$cores VITEST_MIN_THREADS=1 VITEST_MIN_FORKS=1
export VITEST_MAX_THREADS=$(most "$VITEST_MAX_THREADS" $workers) VITEST_MAX_FORKS=$(most "$VITEST_MAX_FORKS" $workers)
export VITEST_MAX_WORKERS=$(most "$VITEST_MAX_WORKERS" $workers) PYTEST_XDIST_AUTO_NUM_WORKERS=$(most "$PYTEST_XDIST_AUTO_NUM_WORKERS" $workers)
case "${1##*/}" in [Bb]lender)          # its own options end at --; a number that is too high is lowered
  b=("$1"); shift; given=0
  while [ $# -gt 0 ] && [ "$1" != -- ]; do
    case "$1" in -t|--threads) given=1; n=$2; case "$n" in ''|0|*[!0-9]*) n=$cores ;; esac
        b+=("$1" "$(most "$n" "$cores")"); shift; [ $# -gt 0 ] && shift ;;
      *) b+=("$1"); shift ;; esac; done
  [ $given = 1 ] || b=("${b[0]}" --threads "$cores" "${b[@]:1}")
  set -- "${b[@]}" "$@" ;; esac
nice -n 10 "$@"

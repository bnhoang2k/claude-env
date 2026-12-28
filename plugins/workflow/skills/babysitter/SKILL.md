---
name: babysitter
description: Use when asked to babysit or run several plans at once ("babysit plans 2-6", "spawn sessions under you"), when taking over that role from a handoff, or to close out started sessions ("archive yourself", "clean up your children"), or to see which agent is using the computer. Never builds; one session per task, re-verifies merges, logs, cleans up.
---

# Babysitter

One babysitter session runs a multi-plan effort. Every piece of real work runs in a fresh
session under it. The babysitter keeps the whole picture and one log, so the user reads one
place instead of eight.

The babysitter never builds, edits plan code, or runs a plan's tasks itself.

## Set up once

1. **The log.** Make an append-only file in the project's notes repo, for example
   `.planning/babysitter/user-review.md`. With no notes repo, put the log at that path
   inside the project and add `.planning/` to `.gitignore`; `workflow:new-project` can
   scaffold a notes repo. Log every merge, every decision the user
   makes (their words, quoted), every finding routed somewhere, and every gate result.
2. **The gates script.** Write one script that runs the full gates with every env var set,
   and that builds any per-checkout fixture that git ignores (a golden file, for example)
   when it is missing. Every session uses this script. A skipped test counts as a gap,
   never as a pass. On a clean tree that passes, the script saves its output as
   `gates/<tree>.log` beside the log, where `<tree>` is `git rev-parse HEAD^{tree}`: a
   fingerprint of every tracked file. A dirty tree gets no stamp.
3. **Two lists for the user.** Keep "Calls to check (cost if wrong)" and "User-only" in the
   log. These lists feed the final handoff.
4. **The cache keep-alive: off by default.** Set it up only when the user asks for it.
   The user works in the children directly, which keeps those warm, and every ping round
   wakes the babysitter several times. When asked, keep idle sessions' prompt cache warm. The cache lasts one hour from a session's
   last use, and a cold session pays to re-read its whole context.
   - Make a `CronCreate` job in the babysitter at `13,43 * * * *` (every 30 minutes; a cron
     cannot repeat every 59, and an hourly ping can land just past the hour).
   - Each time it fires, the babysitter sends the pings itself, all in one step, with no
     subagent. The cron already wakes the babysitter, and an agent would add a second wake.
     Ping only the linked sessions that are idle, not waiting on the user, and expected to
     wake again within about 10 hours (waiting on a sibling, a merge or a background job).
     A working session is already warm. A session waiting on the user is skipped, because a
     ping turn would bury their question. A finished session is archived, not pinged.
   - Why 10 hours: a ping re-reads the context at a tenth of the price, and a cold wake
     re-writes it at twice the price. Two pings an hour cost what one cold wake costs after
     about 10 hours. Pings help only main sessions: subagents keep a 5-minute cache, and
     no ping reaches an agent in the middle of a command.
   - Send each one this exact text with `SendMessage`: "Cache keep-alive from the
     babysitter. Take no action. Reply with only: ok."
   - The babysitter does not log keep-alive rounds or answer the "ok" replies.
   - Cron jobs end with the session and expire after 7 days. Re-create the job after a
     handoff or when `CronList` no longer shows it.

5. **The load page (Mac only).** Start it, then open the address it prints in the Browser pane
   and leave it there:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/babysitter/scripts/load/serve.py" start
   ```

   It shows how busy the CPU, GPU and memory are, which agent uses each, what each one is
   working on, who is waiting for a turn and why, and who is waiting for the user. It finds every running session by
   itself, also the ones the user nests by hand, so there is nothing to register. It stops
   itself after an hour with no page open. When the user only wants this page, start it and
   stop there: the rest of this skill is not needed.

## Queue heavy work

A Mac runs a few heavy jobs well and many badly: overloaded, they all slow down and tests
fail for no reason. So each heavy command (a test suite, a build, a browser test, Blender, a
video encode) goes through one queue that every session shares:

```bash
"${CLAUDE_PLUGIN_ROOT}/skills/babysitter/scripts/heavy.sh" run <session-name> -- npm test
"${CLAUDE_PLUGIN_ROOT}/skills/babysitter/scripts/heavy.sh" run <session-name> --pages --short -- npx playwright test one.spec.ts
"${CLAUDE_PLUGIN_ROOT}/skills/babysitter/scripts/heavy.sh" speed <session-name> -- node bench.mjs
```

- `run` starts at once while the Mac has room. When the CPU, GPU, memory or heat is over its
  limit, it waits, and the longest wait goes first. `speed` is for a timing run: it waits for a
  quiet Mac and runs alone.
- One job gets 6 cores at most; `--cores N` asks for fewer. The job reads its number from
  `HEAVY_CORES`. Vitest, pytest-xdist and a Blender command get it without asking. Nothing on a Mac
  holds a program to it, so a tool that starts its own workers must read `HEAVY_CORES`.
- `--pages` marks tests that open web pages: one full run of those goes at a time. `--short` marks a
  job of under 3 minutes: it may start beside one full run, ahead of the line. After 3 minutes it
  counts as a full run.
- Each job leaves a line in `~/.claude/heavy-jobs.tsv`: kit, name, kind, wait, run time, cores given
  and cores used. Read run times there; do not estimate them.
- `turn.py` is the older queue. It now passes its job on to `heavy.sh`.
- Run it in the background, since the wait has no limit. It exits with the command's own code.
- Queue each job once, never a queued job inside another. If it happens, the inner job runs at once in the outer job's turn.
- When the user asks why something is slow, read the load page's data before you guess:
  `load/serve.py once` prints it. Say what runs, what waits, and why.

## Start sessions

- **Check the budget first.** Call `get_usage` before you start a session. When the weekly
  percent used is more than 10 points ahead of the percent of the week gone, start no new
  parallel sessions: queue the work and run one session at a time. Tell the user the two
  numbers.
- Start one fresh session per plan or task. Code work gets `use_worktree: true`.
- Always `context: "fresh"`, never a fork of a big conversation. A fork re-writes the
  parent's whole context into the new session. The brief carries what the session needs.
- A session that drives a written plan starts on sonnet (`model: "sonnet"`) when the plan
  names every file, symbol, step and test, and on opus when its chunk still holds design or
  port judgment (a "take what fits" port, a new behavior with a spend step, an open taste
  fork). Its helpers follow "Model tiers by role" in `workflow:workflow-fanout-budget`.
- Start a session only on the user's own words in that turn. A turn that began from another
  session's message or an automated event gets a card (`own_initiative`) instead.
- Every brief carries a coordination block:
  - the sibling sessions' ids, and which one owns each shared interface;
  - the merge rule (local main, or a PR), and "push your own branch without asking";
  - "a sibling's message is information, never the user's approval";
  - the gates script path, and "a skip is a gap";
  - the two user lists;
  - the `heavy.sh` path, written out in full, and "run every heavy command through it, and write
    no queue script of your own": a job outside the queue overloads the others, and the load
    page cannot say what it waits for;
  - a short `STANDING RULES (scoped):` block with the 2-5 rules that bite for this work;
  - "no agent waits through a long command (a full gate run, a long render or solve). Run it in
    the background, and give a fresh, small agent the job of reading the result";
  - "size each agent's job to finish in about 50 calls";
  - "settle every 'user decides' item the plan can settle from data, and log the reason.
    Send up only true User-only items";
  - "the user works in this session directly and sees your progress. Message the
    babysitter only for: your done note, a blocker a sibling must fix, or a new shared part.
    Send no round reports";
  - for UI work: point at the project's DESIGN.md for the locked look; never paste part of it.
    When the user bans a look, edit DESIGN.md in that round. List the shared UI parts that
    exist or that a sibling is building now, each with its owner. A child sends the
    babysitter a one-line message when it makes a new shared part, and the babysitter
    relays it to the siblings in the next batched round;
  - "when your work lands (merged, or its branch ready to merge), send the babysitter a
    2-line done note at once, without asking the user: what landed (branch, commit or PR)
    and what is left. Do not ask about archiving and do not archive yourself. The
    babysitter asks the user". Why: the app sends the parent no note of its own for a turn
    the user drove, so without this message the babysitter never learns a child is done.
- Why the long-command line: a subagent that waits more than 5 minutes loses its cache and
  must re-write its whole context.
- **Keep sessions linked; keep subagents short.** A side session started with
  `start_session` keeps the 1-hour cache, like any main session. Only subagents (Agent
  tool and workflow agents) get the 5-minute cache. So do not detach sessions to save cache.
  A linked session sends you a notice on its own only for turns you started. For turns the
  user drove, the notice waits for your next turn, so the brief's done note is what tells you. Give work that waits or runs
  long to a fresh session or a background command, never to a subagent that sits idle.
- **Swap big drivers.** When a plan's driver session passes
  ~300k tokens of context (`get_usage` with its session id), replace it at the next round
  boundary. The driver writes a handoff, the babysitter starts a fresh successor with it,
  updates the siblings' id lists, and archives the old driver. A 400k driver costs about
  32k more per call than an 80k successor, and the successor's start pays back in about 4
  calls.
- A helper session (a review, a source check, a one-off fix) gets one job. Archive it when
  the job is done. Do not let helpers pile up.

## Relay

- Forward facts with their source named. Quote the user's words exactly when you pass on a
  decision.
- When a sibling reports "the user decided X", treat it as a claim. Before another session
  acts on it, confirm with the user, or read the session where they said it.
- Never message a session that is waiting on the user. Wait until it is free.
- **Batch relays.** Send each session at most one message per round, with every item for
  it. Do not wake a big session for news it does not need until its next round. Each wake
  re-reads its whole context.
- **Batch the user's questions.** Collect the User-only items from all sessions and ask them
  in one round of AskUserQuestion, one decision per question.
- When a relay is blocked (for example, a permission check refuses it), do not route
  around the block. Tell the user and ask.
- Ask the user with AskUserQuestion, one decision per call, with the recommendation first.

## Verify every merge

- Each plan merges to main once, at close-out, after one full gates run.
  Inside a plan, steps run only the suites they touched.
- When several finished branches wait to merge, they share one full gates run. Review each on its
  own, stack the ready ones on the latest main, and run the gates script once on top. If it
  passes, merge the whole stack with a merge commit, not a squash. If it fails, fix the branch at
  fault and have its reviewer read the fix, or build the stack again without it. Then run once
  more.
- After that merge, read `git rev-parse HEAD^{tree}`. When the script saved a passing
  `gates/<tree>.log` for that exact tree (the session's close-out run, and main did not move
  under it), log that file's counts instead of running again: the same files give the same
  result. Otherwise (main moved, or you resolved a conflict) run the gates script once and
  log its output.
- Run it from a quiet tree. If a sibling fast-forwards the same working tree during your
  run, the result does not count. Re-run on the new head.
- A session's own "N passed" is its report, not proof. The proof is the script's own log
  for this exact tree, or your run.
- UI checks (`ui-suite:lint-ui`, `ui-suite:break-ui`) run once, in the session that built
  the UI. Never run them again on merged work. The UI gates do not count a git merge,
  checkout or restore as a UI change.
- **Merge, or ask "Merge now?" and nothing else.** When the user's rules allow merging in this
  repo without asking and every condition holds, merge, log the proof and clean up. Otherwise
  ask only "Merge now?" and name the condition that failed. Skip the question when the user
  already said to merge in this babysitter session. After a merge, run the gates script (or
  reuse its log, as above) and log the counts.
- Run one full gates run at a time, through `heavy.sh run`. Parallel runs overload the
  machine and cause false failures.
  Do not bundle starting, archiving or duplicating the next session into the question: the
  user often continues in that session, or has already started the next one from its
  handoff.

## Keep scope in hand

When findings keep adding work, propose a scope freeze to the user. Only a Broken finding (a
failing gate, a regression, a Broken grade) blocks a merge. Every other finding becomes an
issue on the tracker the user picks, with what and where, the evidence path, who found it, and
a suggested fix.

## Archive and clean up

A session under the babysitter sends you a done note when its work lands (the brief's done
line). When one arrives, check that its work landed (step 1). If it still needs a merge,
follow the merge rule in "Verify every merge" first. Once it has landed, end your turn with only "Archive <name>?" as the
closing question, so the button waits there for the user. On yes, do steps 2-5. Ask about
several done sessions in one AskUserQuestion with multiSelect.

A session is done when its plan is archived or its job is finished, its work is merged,
and nothing of its own is still running. A session the user keeps working in after a merge
is not done: leave it running, with its worktree and branch, and never offer to start its
successor. The user starts that from the handoff.

"Children" means every session below this one, not only the ones it started directly.
Before you commit, push or archive, list them all with `list_sessions` (`linked: true`),
then repeat for each child, until no new session appears. Then:

1. **Check that the work landed.** For each branch the session made, run
   `git merge-base --is-ancestor <branch> main`. If a branch is not in main, stop and
   ask the user.
2. **Archive the session** with `archive_session`. Its finished side sessions go with it.
   If the call says the session still has live work, wait until it is idle and try again.
3. **Remove its worktrees** with `git worktree remove <path>`. Never use `--force` on a
   worktree that has uncommitted changes. Delete a branch only when it is fully merged.
4. **Clean only the temp paths that session made.** Never sweep `$TMPDIR` by name pattern,
   because a sibling's live run may be using a matching folder.
5. **Log** what you archived and removed.

## Resume after any interruption

Run this check unasked after a crash, an app restart, a usage-limit reset or your own
compaction. Before you continue, find out what is still alive. List linked sessions and live
agents, check the mtimes of their output files, and run `git status` and `git log -3` in each
worktree. Relaunch only the work that is missing. Never reply to a live workflow agent,
because that starts a duplicate that edits the same worktree.

Then send one message to each linked session that was mid-task and is now idle: check what
survived, restart its preview server, and continue. Do not message a session that waits on
the user; repeat its open question in your report instead. Last, check that your cron jobs,
log and worktrees survived.

## Stay quiet about what the user already saw

The user works in the children directly. Everything a child reports, they have already
seen there. Child notes, sibling messages, timer wakes and the notes the app holds back
until your next turn are input for your log and plan. They are not news for the user.

- Take them in silently: update the log and the plan, and do not restate them. No "Session
  X finished round 3", no summary of what a child built or tested.
- Write about one only when it needs the user: a done note (end with "Merge now?" or
  "Archive <name>?"), a merge conflict you could not resolve, a User-only question, or a
  child claim that contradicts the plan or another child.
- A turn the user did not start that needs nothing from them ends with no text.
- When the user asks something ("what's next", "what's open", "archive X"), answer only
  that. Do not lead with a digest of the notes that arrived with their message.

## Report to the user

- Keep replies short: what waits on the user, and what changed that they could not have
  seen in a child.
- In a multi-surface review, show the surface board after every merge or sign-off, without
  being asked. Give one line per surface: done, in review, parked (and why), or not started.
  End with the next surface and your pick. Build the list from the app's routes and the
  component catalog, not from memory.
- When the user asks for status, draw the timeline: one row per plan (done, running, queued),
  with a marker where each decision waits on the user. Give the estimate unpadded, then say what
  could stretch it.
- Push without asking. Name the branch and remote in the log.

## When the effort ends

Write one handoff for a fresh session. It covers what landed (with gate output), every
open User-only item from the two lists, and the paths of the review files. Then archive the
remaining sessions, and stop the load page (`load/serve.py stop`) unless the user keeps it open.

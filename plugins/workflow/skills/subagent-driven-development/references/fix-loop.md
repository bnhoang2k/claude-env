# The Fix Pass

Part of workflow:subagent-driven-development. The task review reported
spec ❌, a Critical or Important finding, or a ⚠️ item you confirmed as a real
gap.

Each task gets one full review. After it, fix what is broken, prove each fix
with a test, and move on. There is no review loop.

Before the fix pass, two routes leave it immediately:

- Record Minor findings in the progress ledger as you go
  (`Task <N>: minor (deferred): <one-liner>`), and point the final
  whole-branch review at that list so it can triage which must be fixed
  before merge. A roll-up nobody reads is a silent discard. Minor findings
  never enter the fix pass.
- A finding labeled plan-mandated — or any finding that conflicts with
  what the plan's text requires — is yours to rule on: weigh the finding
  against the plan text, decide with the spec as the binding authority, and
  ledger the ruling before you act on it. Do not dismiss the finding because
  the plan mandates it, and do not dispatch a fix that contradicts the plan
  without a recorded ruling.

**The fix.** Resume the original implementer and send it all open findings
verbatim. Its context is intact: it knows the task, the code, and its own
choices. If your harness cannot send another message to a live subagent,
dispatch a fresh implementer carrying the brief path, the report-file path,
and the findings.

**The proof.** The implementer fixes, runs the tests covering the amended
code, and appends a fix report to the same report file. For each finding the
report names the test that fails without the fix, the command run, and the
output. When a test cannot show the finding (a name, a comment), it quotes the
changed lines. Name the covering test files in the fix message — a one-line fix
does not need the whole suite. Check the report against your findings list. A
finding with no proof is still open.

**One second attempt.** If a finding is still open, dispatch a fresh
implementer on a more capable model (per SKILL.md's Model Selection), with the
brief path, the report-file path, the open findings, and this framing: "A prior
implementer attempted this and it is still open; you own it now. Read the report
file for what was tried."

**Risky work gets one scoped re-review.** Risky means a data migration, money,
sign-in or secrets, concurrency, or a bug that is hard to reproduce. Run
`bash scripts/review-package PLAN_FILE FIX_BASE HEAD` by its absolute path, from
the working tree you're executing in, where FIX_BASE is the head the review saw,
and dispatch [re-review-prompt.md](../re-review-prompt.md) with the findings
list, the brief, the report file, and the printed diff path. Out-of-scope
observations go to the ledger as deferred minors.

**After each attempt,** append to the ledger:
`Task <N>: fix attempt <R>/2 (<X> proven, <Y> open — <finding one-liners>; commits <a7>..<b7>)`

Never fix findings yourself in the controller session — your context stays
clean for coordination.

**The breaker.** When a finding is still open after the second attempt, or a
risky re-review leaves one open, stop dispatching. Adjudicate each open finding
yourself — you hold the plan and the cross-task context the reviewer lacks:

- **The reviewer is wrong, or the point is contestable:** park it —
  `Task <N>: parked — <finding> — Ruling: <why the code stands>`. The final
  review sees both sides.
- **Real, but nothing downstream builds on it:** park it the same way, with
  a ruling that says it's real and deferred.
- **Real and load-bearing** — a later task builds on it, or it reveals a
  plan defect: rule on the smallest change that unblocks the dependent work,
  ledger it as `Task <N>: Ruling: <finding> — <what you decided and why>`,
  and carry it into the next task's dispatch. Parking a structural failure
  silently lets every dependent task build on it. Stop only when the defect
  leaves every path forward a guess.

Never adjudicate a finding to skip its fix: that is pre-judging with a different
name. Every adjudication is a ledger entry —
a silent discard is forbidden.

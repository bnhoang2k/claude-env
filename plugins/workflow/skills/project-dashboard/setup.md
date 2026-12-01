# Set up a new dashboard

Do this only when the owner asks. A repo can hold many dashboards, so a repo that already has some can still get a new one, for a project or for one big plan. Ask three things: the project name (a short lowercase slug, such as `essay-one`), its purpose in one sentence, and the folders its work lives in (repo-relative; a glob works; `.` means the whole repo). Run `sh "${CLAUDE_PLUGIN_ROOT}/skills/project-dashboard/scripts/find_dashboard.sh" --project <name>` first: exit 0 means that project already has a dashboard, so ask before making a second one.

1. Build the page: `node "${CLAUDE_PLUGIN_ROOT}/skills/project-dashboard/scripts/build_page.mjs" publish <out.html>` writes the single HTML file to publish, and prints the capabilities to declare.
2. Publish it with the `Artifact` tool as a new private artifact (load `artifact-capabilities` first). Declare exactly these capabilities (the same JSON `publish` prints):

```json
{
  "db": {
    "rules": [
      {
        "path": "meta",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "claims",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "events",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "plans",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "pointers",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "direction",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "evidence",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "checks",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "archive",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "subplans",
        "read": "view",
        "write": "admin"
      },
      {
        "path": "inspiration",
        "read": "view",
        "write": "admin"
      }
    ]
  },
  "user": {},
  "assets": {}
}
```

   Every collection is then readable by viewers and writable only by the owner and editors. Agents write as the owner's own account, so nothing they do is refused; a viewer with "can use" access cannot overwrite a claim, an event or a pointer. Keep the Artifact link from the result.
3. Write `meta/project` with `ArtifactData`: `{schema: 1, project, purpose}`. Also write `meta/aspects`: `{items: [{id, name}]}`, the project's few aspects (the kinds of work, such as land, water, light), agreed with the owner. The Inspiration view files every source under them.
4. Upload the evidence the owner names as assets, and create an `evidence/<id>` record for each (see "Contextual evidence" in `SKILL.md`). Each record needs a `source`.
5. Write `plans/v1` and `pointers/plan` (`{version: 1}`) in one batch, after the owner approves the plan in chat. Set `reason`, `approved_by`, `approved_at` (the ISO time the owner approved) and `source` (the dated quote of the approval). Without `approved_at` the version sorts to the bottom of History. Write `direction/v1` and `pointers/direction` the same way when the owner has a direction.
6. Mint your writer id first, as `SKILL.md` Discovery step 5 says: `<worktree folder>-<6 random hex>`. For each open question the owner needs to answer, send one batch with two writes, the claim first. Write 1: `set` `claims/<task>` as `{task, phase, name, kind: "waiting", resume_kind: "quick", gen: 1, owner: <writer>, start: 0, counter: 1, status: "held", gens: []}`, with no `lease_until`. Write 2: `set` `events/<task>-g1-n1` as `{rid: <fresh random id>, task, phase, gen: 1, n: 1, writer: <writer>, at, kind: "needs_you", text, decision: {question, holds_up, options, category}, source}`. `category` is one of `direction`, `scope`, `roadmap`, `creative`, `approval`. Without this event the question never shows under Needs you. `resume_kind` (default `quick`) is the kind the claim returns to when the `answered` event arrives, so it gets a real lease. The claim is free to take with an answer.
7. Register it: `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/project-dashboard/scripts/dashboards.py" add --project <name> --dashboard <the Artifact link> --purpose "<one sentence>" --path <folder> [--path <folder> ...]`. It appends one entry to `.claude-dashboards.json` at the repo root (creating it, and folding in an old `.claude-dashboard.json` as a whole-repo entry), refuses a name already taken, and prints the files to commit. Commit exactly those files on the default branch, so every worktree finds the dashboard. Never edit the registry by hand, and never delete an entry: `dashboards.py archive --project <name>` retires one, so an older branch cannot bring it back.
8. Add `.claude/dashboard-outbox/` to the project's `.gitignore`.
9. Show the owner the allow rule meant to remove the first-write prompt (not yet confirmed to remove it in the desktop app). Add it to the project's `.claude/settings.json` only after the owner agrees:

```json
{ "permissions": { "allow": ["ArtifactData"] } }
```

10. Check it. From a second worktree of the repo, run `sh "${CLAUDE_PLUGIN_ROOT}/skills/project-dashboard/scripts/find_dashboard.sh" --project <name>`: it exits 0 and prints the new entry. Open the page: it reads Connected, the plan shows every phase, and Needs you lists each open question.
11. Tell the owner the dashboard's Artifact link, and that new sessions get a hint at start: one line with the link when one dashboard fits the session's folder, or the list of the repo's dashboards.

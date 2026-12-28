# Changelog

## 0.2.39

### In plain words

- The design check can now read words that lie over a picture, a 3D scene or a gradient. It also blames fewer pages by mistake, such as a page whose text grows as a whole on a big screen.
- One heavy job on your Mac now uses at most 6 cores, so you can keep working. A job of under 3 minutes no longer waits hours behind a full test run.
- When several finished branches wait to merge, Claude now tests them together once and merges them together, instead of one full test run for each.
- Each task in a plan now gets one full review, and each fix needs proof. Before, the review could repeat up to five times.
- Helper agents now use Opus by default, and cheaper models for routine work. They no longer wait on jobs of over 4 minutes, which saves tokens.

### Details

- **babysitter:** `heavy.sh run` takes `--pages`, `--cores N` and `--short`, and starts a job when the load leaves room for its cores. It passes the number on as `HEAVY_CORES`, to Vitest and pytest-xdist as workers, and to a Blender command as `--threads`. A job that reads none of these can still use more.
- **babysitter:** each heavy job leaves a line in `~/.claude/heavy-jobs.tsv` with its wait, run time and the cores it used.
- **babysitter:** `turn.py` is back as a small script that passes its job to `heavy.sh`, so old briefs that name it join the one line.
- **babysitter, subagent-driven-development:** finished branches that wait to merge are stacked on the latest main and share one full gates run.
- **subagent-driven-development:** the fix loop is now one fix and at most one second attempt, each with a test that fails without it. Only risky work, such as a data migration or sign-in, gets a second review.
- **steal-mechanism, write-article, new-project:** Claude may push its own branch when your git rules allow it. A push to the default branch, or anything that goes live, still needs your yes.
- **workflow-fanout-budget:** Opus replaces Sonnet as the default after a plan, and the launch checklist has a new step on slow jobs.
- **subagent-driven-development, babysitter:** both now take the model for each helper from `workflow-fanout-budget`, so the rule is in one place.
- **lint-ui:** `ui-check.mjs` and `story-gate.mjs` run lintapple's page check through `lint-run.mjs`. `drawn.mjs` then compares each letter with the pixels around it, where the page opens and at places down the page. The faintest letter decides, and text it cannot read stays a finding with the reason. It does not see colors that only show on hover, focus or a click, or a change between two of those places.
- **lint-ui:** sizes are judged before the page grew when the font size on `<html>` is larger than 16px.
- **lint-ui:** the text-edge check goes by the edge of a box you can see, not by the text inside it.
- **lint-ui:** on a Mac the check draws with the real graphics chip.
- **lint-ui:** four faults of the first version are fixed: a fixed size on a page that grew passed as if it had grown too; a label on a big number was not compared with the number; a box with an empty shadow, or one shade off the page, counted as a box you can see; and a page whose security policy forbids inline styles stopped the check. If the drawn page cannot be read, lintapple's own findings now stand.

## 0.2.38

### In plain words

- When you ask for a 3D object, you can now have it built in code from real photos, with no model file to download. Blender is still offered.
- Publishing no longer refuses a picture of baked light because its pixels look like an email address by chance.
- Publishing now waits up to three hours for a kit's own tests, so a slow suite on a busy Mac is not cut off.
- The babysitter's live page now lists the heavy jobs that are really running and waiting. Before, it could say everything was free while jobs were waiting.

### Details

- **build-models:** a new path builds the object in code in five steps: see real photos, list the details, build, compare, check. It stops when no real photo can be seen, and the user decides whether the result looks real.
- **babysitter:** the load page reads the running, waiting and speed-measurement files of a job script with no fixed number of turns, as well as the turns `turn.py` writes. It shows one list of running jobs and one of waiting jobs, oldest first.
- **publish-public:** the limit on each install, build and test command goes from one hour to three, and a command stopped by it says so. A temp folder that cannot be removed no longer hides which check failed; the report names the folder.
- **publish-public:** the deny scan skips the compressed pixels of an EXR picture that is zip-compressed, in one part and not tiled. It still reads the header, the table of blocks, each block's own header, a block that is not compressed pixels, and anything after the last block. Every other EXR is scanned whole.

## 0.2.37

### In plain words

- The babysitter opens a small live page that shows how busy your Mac is and which agent uses what. Point at an agent to see what it works on.
- Each agent has its own row over time, so you can see how long it waited, what it waited for, and what ran.
- Agents that stopped to ask you something show as waiting for you, with the question and how long it has waited.
- Heavy jobs now share one line, and the longest wait goes first, so agents overload the Mac less often.
- Publishing no longer refuses a large picture because its pixels look like an email address by chance.

### Details

- **babysitter: the load page (macOS only).** `scripts/load/serve.py start` serves `localhost:7311`. It shows CPU, GPU and memory by agent, sessions nested by hand, and the last 10 minutes or hour. It uses the Python standard library only, answers this Mac alone, changes nothing in your sessions, and stops after an hour with nobody watching. An agent stuck on a permission prompt still shows as working.
- **babysitter: `scripts/turn.py`.** `turn.py graphics|code [--all] -- <command>` waits for a turn, runs the command and gives the turn back. Every brief now tells sessions to use it.
- **publish-public:** the deny scan skips the compressed pixels of a well-formed PNG. It still reads text notes, camera data, unknown chunks and anything after the image.

## 0.2.36

### In plain words

- When your own rules allow it, the babysitter merges checked work without asking you first.
- When it does ask, it tells you which condition was not met.
- It runs one full set of checks at a time, so an overloaded computer causes fewer false failures.

### Details

- **babysitter:** "Merge now?" is asked only when the user's rules do not allow the merge or a condition fails. Without such a rule, it asks as before.

## 0.2.35

### In plain words

- Claude pushes finished, tested work without stopping to ask you first.
- You are still asked before a push to `main`, and before anything is released to a public repo.

### Details

- **babysitter:** each session pushes its own branch, and the log names the branch and remote.
- **subagent-driven-development:** the finish step pushes and opens a pull request without a question.
- **recall and ui-suite:taste:** the ask-before-push lines are gone.
- **Unchanged:** the `pre-push-confirm-main` hook, `overnight` (it still never pushes) and `publish-public`.

## 0.2.34

### In plain words

- The UI checks remember which folders hold production UI for the whole repo, so a new worktree no longer asks you again.
- Answers you already gave inside a worktree still count.
- The UI checks no longer mistake a shell variable such as `$HOME` for a folder and ask about it.

### Details

- **UI gates: one folder record per repo.** `lib/ui_scope.py` keeps `.claude/ui-gates.json` in the repo's main checkout, and every worktree reads and writes it there. Records that older versions left in worktrees are read too; the main checkout's answer wins.
- **Shell variables:** a path that starts with an unexpanded variable is skipped unless a file or folder really has that name, `$HOME` is expanded, and saved variable names are dropped on the next write.

## 0.2.33

### In plain words

- Asking for inspiration now works for anything you make: an ad, an animation, a 3D object, a figure or a brand look, not only app screens.
- New skill: write an illustrated article from one question, with the author's own words leading and every picture checked.
- The article skill lists the problems the first article ran into, so the next one does not repeat them.

### Details

- **ui-suite:inspo-sweep: any subject.** The description now covers visual references for anything the user makes. A non-UI angle set (portfolios, video, makers' breakdowns, small makers, one sideways angle) joins the UI set; Mobbin is used for UI ideas only. Agents cite only pages they opened, and web images come from the page's Open Graph image or a YouTube thumbnail. README and REFERENCE follow.
- **New skill `figures:write-article`.** Nine steps with gates and seven hard rules, with `process.md`, `preferences.md`, `layout-moves.md`, `questions.md` and `checks.md`. `pitfalls.md` records what broke while building the first article, grouped by step, each with the rule that prevents it and the check that catches it.
- **babysitter:** the keep-alive step is shorter.

## 0.2.32

### In plain words

- The babysitter no longer repeats what you already saw in its child sessions. It speaks up only when it needs you.
- A child session now tells the babysitter when its work is done, so "Archive <name>?" is waiting when you open the babysitter.
- The babysitter no longer pings idle sessions every 30 minutes unless you ask it to.

### Details

- **babysitter: stay quiet.** A new section treats child notes, sibling messages, timer wakes and held notes as input for the log, not the reply. It writes only for a done note, a merge conflict it could not resolve, a User-only question, or a contradiction. A turn that needs nothing from the user ends with no text.
- **Briefs:** no round reports. A child messages the babysitter only for its done note, a blocker a sibling must fix, or a new shared part.
- **Done flow:** a child sends a 2-line done note when its work lands, without asking first, and no longer archives itself. The babysitter checks that the work landed, then ends with "Merge now?" or "Archive <name>?". Why: the app sends the parent no note of its own for a turn the user drove.
- **Cache keep-alive** is off by default and set up only on request.
- Not yet seen: a live babysitter run with the new wording.

## 0.2.31

### In plain words

- New skill: turn an idea or a concept picture into a 3D object, step by step.
- It tells you which parts to make in Meshy, which in Blender and which in code, and asks you before every paid run.
- It comes with ready prompts for Gemini that give you the side views a modeller needs, with every picture drawn in layers.
- When all your models are done, one step makes light copies for the web and refuses any copy with cracks.

### Details

- **New skill `models:concept-to-object`.** `SKILL.md` holds the steps; `layers.md`, `sheets.md`, `routes.md` and `meshy.md` hold the layer prompts, the view-sheet prompts, the Meshy or Blender rule with the objects it was tested on, and the Meshy commands.
- `sheet.py` cuts a view sheet into one picture per view and measures whether the views can be one object. It needs numpy and Pillow. Cast shadows, walls and glow cause false alarms.
- `stand.py` writes a copy of a model that stands on the floor, centred, at its real size.
- `thin.py` joins the points along the texture seams, thins, then reads the written file back. It writes nothing when open edges are left, unless you allow the opening for that model. It is for still models; it refuses bones and shape keys.
- When Gemini's picture limit is used up, ChatGPT may make new concepts and view sheets. Layered work and exact-spot changes wait for Gemini.
- Both checkers are tested with planted faults.
- Not yet seen: `thin.py` on a real Meshy model. It was tested on generated models of up to 1.3 million triangles.

## 0.2.30

### In plain words

- Three-way sessions now open ChatGPT in Work mode inside the repo's project, so ChatGPT answers with its strongest model, GPT-6.3 Astra.
- New ChatGPT projects get Default memory, because ChatGPT turns Work mode off in project-only projects.
- If an older project still has project-only memory, Claude asks you before switching it.

### Details

- **threeway: Work mode.** `SKILL.md` steps for `start` and rollover now open the new chat in the project's "Work" tab and pick the Work model. `transport-chrome.md` gets a "Work mode" section with the page facts (the "Composer mode" switch, the model menu, the first-time Astra dialog) and names the Work model in one line, so a model upgrade is a one-line edit.
- Projects are created with Default memory. A mapped project without the "Chat / Work" switch is project-only: Claude asks before switching it, then records it with `threeway.py project --memory default`.
- Switching an existing project from project-only to Default was tested on 2026-12-13: the Work switch appeared at once, and "Space access" turned on by itself.
- Not yet seen: a Work chat's page. The first Work session checks that the chat URL keeps its project form and that the turn-reading snippet still finds turns.

## 0.2.29

### In plain words

- After Claude changes a page, it now gets the "check it, then lint it" list straight away, so it runs the checks before it replies.
- So you get one reply instead of a reply, then the checks, then a second reply.
- The end-of-turn checks still catch a turn that skips them.

### Details

- **New hook `done-reminder` (ui-suite, PostToolUse on `Edit|Write|MultiEdit|Bash|mcp__blender__.*`).** It fires once per turn, after the first production UI or 3D change, and names only what is still owed: `ui-suite:break-ui` (or `models:break-models` and `models:break-scene`) if not yet run this session, then one lint pass. It reuses the break and lint gates' own rules for production UI, skips and missing skills. A Bash write is read from the command alone. A no-op Bash call costs about 40 ms.
- The Stop gates `lint-ui-gate` and `break-gate` stay as the backstop. Almost all of their holds were correct, but each one cost a second message.

## 0.2.28

### In plain words

- Claude no longer sends the same reply twice when a web page is open.
- Claude can now find every skill again. Before, some skills were hidden because the list was too long.
- Claude stops pushing itself so hard to plan small fixes, so small jobs stay small.
- You are asked before every push to `main`, even when the push is part of a longer command.
- Each release now starts with a short summary like this one.

### Details

A refresh for the Claude 5 models (Opus 5.5, Fable 5.2).

- **No more double replies from the point gate.** `ui-suite`'s point gate held finished replies at Stop, after they were already on screen, so Claude sent the same reply twice. It now reminds Claude to ring page parts when a page of yours opens, before a reply is written. Questions are still checked before you see them.
- **The skill listing fits again.** Every skill description is now about 250-300 characters (about 11,000 in total, down from about 21,000), so no skill shows up as a bare name that cannot trigger.
- **Calmer workflow skills.** `brainstorming`, `systematic-debugging`, `archive-plans` and `writing-plans` drop the all-caps pressure text that made current models over-trigger. `systematic-debugging` stops after 2 failed fixes and writes a plan. `writing-plans` anchors **Files:** blocks on a file name plus a symbol.
- **Fable 5.2 pricing.** `workflow-fanout-budget` prices Fable 5.2 at $8/$40 per million tokens (weight 2), and holds the caps and model tiers in one place.
- **Push hook.** `pre-push-confirm-main` is now Python (no `jq`). It catches a push to `main` or `master` anywhere in a compound command (`cd repo && git push origin main`) and no longer asks on branches such as `feature/main-nav`.
- **`pre-explore-guard` is removed.**
- **`workflow:new-project`** scaffolds path-scoped `.claude/rules` files in place of the flagship hook trio, whose reminders Claude never saw.
- **Plain-words release notes.** `workflow:publish-public` refuses a release whose CHANGELOG section has no `### In plain words` list, and creates a GitHub release that shows that list first, so people who click the tag see what changed.
- **New check `32-model-refresh.sh`.** It fails on a model name not in `tests/fixtures/current-models.txt`, on always-on rules over 20 KB, and on a skill listing over budget or with all-caps emphasis. When a model ships, edit the fixture first.

Update all six plugins to get these.

## 0.2.27

`workflow:project-dashboard` sorts its Pictures tab. Each picture record carries a plan stage, a task, a kind (target look, made for you, diagram, inspiration, agent working shot) and a short plain name. The tab groups pictures by stage and task, filters by stage and kind, and shows a file posted twice once with all its labels. `store.py` refuses a picture record without a stage and kind.

`workflow:threeway` opens each repo's chats in that repo's own ChatGPT project, so one project's memory and Sources no longer mix facts from other repos. A map beside the session folders (`~/.claude/threeway/projects.json`) names each repo's project; `init` stores it in the session and stops on an unmapped repo instead of falling back to a shared project. New commands: `project` (show or record a mapping), `init --dry-run` and `set --project-from-map`. The browser notes cover creating a project with project-only memory, moving a chat between projects, and installing the instructions in each project. Update the workflow plugin to get both; map each repo before its next three-way.

## 0.2.26

`workflow:threeway` saves only the figures the user still wants. Each figure in a handoff carries a verdict (approved, current, superseded, rejected) and a kind (diagram, generated, web photo, upload, render); Claude skips rejected and superseded ones, asks about unsorted ones with one contact sheet, and follows a per-session keep list (`set --keep-kinds diagram`). Skipped figures are recorded and never re-attached to a rollover. Update the workflow plugin and re-install the ChatGPT project instructions to get it.

## 0.2.25

`workflow:project-dashboard` works for an owner with two accounts. A shared store on disk replaces the page's database when a project asks for it, and a new `shared` build publishes a page that either account with edit access can update. A Pictures tab finds pictures by name or label. A repo can hold many dashboards through a registry, and an Inspiration view files sources by plan and aspect. Updates show as one line that opens in place, with full-size pictures. `workflow:threeway` reads ChatGPT's new code-block markup and flags it when the page's structure drifts. The point gate in ui-suite holds replies only for the user's own pages. Update the workflow and ui-suite plugins to get them.

## 0.2.24

`workflow:project-dashboard` keeps the owner's view short. Each finding gets at most two evidence records, a picture and a plain-English write-up; raw data, scripts and profiles are uploaded with no record and listed in the write-up's "For agents" section, so agents still find them. A finding that closes a milestone is one report. Update the workflow plugin to get it.

## 0.2.23

New skill `workflow:project-dashboard`: agents report to a project's live dashboard. It finds the link file `.claude-dashboard.json`, claims a task, reports at meaningful moments in one atomic batch, attaches evidence, takes over a task whose lease ran out, and keeps an offline outbox. A session start hint tells a session when the project has a dashboard. `setup.md` gives a project its own dashboard, and only the owner and editors can write its database. Update the workflow plugin to get it.

## 0.2.22

`workflow:threeway` now works on ChatGPT's current page. The reading snippet finds fenced `threeway` blocks again (ChatGPT stopped using `pre`), and gives a block in your own turn the right language. Session IDs match whatever the capital letters, so a request or handoff is no longer dropped as "wrong session" when ChatGPT copies a capital from the repo name. Figure capture takes image figures from the page source (the exact file) and screenshots only drawn ones; the notes now say how to get long text out of the page. Update the workflow plugin to get it.

## 0.2.21

`workflow:threeway` keeps one problem in one ChatGPT chat across days: `start` reopens an open session with the same repo and task from any date (`--new` starts fresh, and `list` shows open sessions). It also tracks how long the chat has grown, because ChatGPT shows no context gauge: ChatGPT replaced the start of a chat with a summary somewhere between about 640,000 and 800,000 characters. Past 480,000 characters, `check` and `ready` recommend moving to a new chat seeded with the last handoff; the new kickoff tells ChatGPT where request numbering resumes. The ChatGPT project's instructions gain one line for that, so paste the new `chatgpt-instructions.md` into your project. Update the workflow plugin to get it.

## 0.2.20

New skill `workflow:threeway`: you, ChatGPT and Claude work one problem together in a chat inside a ChatGPT project. Claude posts the kickoff, and reads the chat only when you say `check`, `go`, `ready`, `review`, `status` or `close` in Claude's own chat. ChatGPT asks for evidence or experiments in fenced `threeway` blocks; Claude runs one only after your `go`. On `ready`, ChatGPT writes a handoff, which Claude saves and builds from after your yes. It drives ChatGPT through Claude in Chrome, and ships the text for the ChatGPT project's instructions. Update the workflow plugin to get it.

## 0.2.19

New skill `motion:use-motion-kit`: whenever you ask for animation on a web page, web app or Artifact, it installs motion-kit (https://github.com/bnhoang2k/motion-kit) and follows the kit's own `AGENTS.md`, without asking first. The UI taste file no longer has the `data-motion` feel dial (calm, sleek, snappy, whimsical): a page's motion feel is the motion-kit example it copies. A short Kits note in the taste ladder now routes motion to motion-kit, lit surfaces to paint-kit and 3D to model-kit, so every UI session sees it. The taste starter was distilled to fit the hook's payload budget. Update the motion and ui-suite plugins to get them.

## 0.2.18

The lint and break Stop hooks now check only production UI. They skip test and story files, test and fixture folders, files outside a git repo, git-ignored files, and folders with no build manifest. The first time a new top-level folder gets UI edits, the hook asks once whether it is production or a prototype, and records the answer in that repo's `.claude/ui-gates.json`. Set `UI_GATES_SCOPE=all` to check everything, as before. The break gate now runs once per session from the main session, and reads its subagents' work there; it no longer fires on SubagentStop. A `git` command that names a UI file no longer counts as editing it.

New command `ui-check` (`plugins/ui-suite/skills/lint-ui/ui-check.mjs`) runs the lint and text-edge checks on a list of pages in one go, with its own local server. break-ui and lint-ui now say to run break-ui and its fixes first, then lint once. In the workflow plugin, the babysitter stamps each clean gates run with the git tree it checked, and skips re-running the gates on a merge whose tree already passed. Update the ui-suite and workflow plugins to get them.

## 0.2.17

New skill `ui-suite:paint-surface`: when you ask for a page that should look like real paper, cloth, water or glass under light, it asks first whether to paint the surface with paint-kit (https://github.com/bnhoang2k/paint-kit). On yes it clones and builds the kit, uses its `init` command (paint-kit 0.1.2 or newer) and follows the kit's own `AGENTS.md`. `workflow:overnight` is now listed in the README and REFERENCE. Update the ui-suite plugin to get the new skill.

## 0.2.16

The six motion skills and break-ui carry the 2026-11-13 fixes from emilkowalski/skills: stagger recipes with uneven gaps, the right AnimatePresence mode and Motion spring settings, current Vaul selectors, only `transform` and `opacity` counted as compositor-only, modals, drawers, sheets and toasts allowed past the 300ms cap, and a line-clamp recipe that works. `/ui-suite:taste` gains a `harvest` mode that finds the UI corrections from a session you never logged and runs each one you pick through `add`. Update the motion and ui-suite plugins to get them. In the workflow plugin, publish-public's blindness check no longer fails when the reviewer guesses a first name from your own login email.

## 0.2.15

The lint and break Stop hooks now accept a skip you pick on a question card. Before, only a typed "skip lint" or "skip break" counted, so agents kept asking you to type it. No folders or settings change. Update the ui-suite plugin to get the fix.

## 0.2.14

The folders that hold plans and specs now say "Planning", not "Superpowers". Three names change:

- The in-repo folder `docs/superpowers/` is now `docs/planning/`.
- The working folder `.superpowers/` is now `.planning/`.

Subfolder names (`specs`, `plans`, `Archive`) do not change. The name of the Superpowers plugin does not change.

To move an existing project:

1. Run `git mv docs/superpowers docs/planning`. In a brain repo, run `git mv Superpowers Planning`.
2. Run `mv .superpowers .planning`.
3. Update `.gitignore` so it lists `.planning/` in place of `.superpowers/`.

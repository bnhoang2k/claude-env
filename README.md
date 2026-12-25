# claude-env

47 skills for Claude Code: build UI, motion, 3D models and technical figures, and run long
multi-agent jobs without losing the plan or the budget.

<!-- picture: a few things these skills made -->

## Use it

```bash
claude plugin marketplace add bnhoang2k/claude-env
claude plugin install bnhoang2k@claude-env
```

Or install one plugin instead of the bundle: `claude plugin install ui-suite@claude-env` (also `motion`, `models`, `figures`, `workflow`).

Turn on updates: in Claude Code, open `/plugin`, go to Marketplaces, pick `claude-env` and choose Enable auto-update. It covers every plugin you installed from it.

Then work as usual. Each skill loads when the task needs it, and the hooks run on their own. Call one by name, such as `/ui-suite:lint-ui`.

## Design with your taste

Claude builds UI from your principles and references, not its default look.

- `ui-suite:ui-taste`: your taste (principles, a never list, a gallery), read before any UI work.
- `ui-suite:taste`: add to it: "I like this", a screenshot, a link.
- `ui-suite:paint-surface`: when a page should look like real paper, cloth, water or glass under light, ask first whether to paint it with paint-kit.
- Hook `ui-taste-inject`: pastes your taste in whenever a design skill loads or a UI file is edited.

## Check UI before it ships

<!-- picture: a lint-ui report and a break-ui worst-case toggle -->

Find what a screenshot hides: overlaps, bad data, drift between screens, fixes that break something else.

- `ui-suite:lint-ui`: measure a page for overlapping text, tiny buttons and low contrast.
- Tool `ui-check.mjs`: runs lint-ui's two measured checks over several pages in one command, and serves `.html` files itself.
- `ui-suite:inspo-sweep`: search cheaply for visual references for anything you are making (a UI, an ad, motion, a 3D object), and put the cited images on one review page.
- `ui-suite:break-ui`: feed a screen worst-case data (long names, emoji, zero items) and list what broke.
- `ui-suite:unify-ui`: find screens that build the same thing two ways, and merge them.
- `ui-suite:ui-iteration-guardrail`: list what must not break before a fix, and check it after each try.
- Hook `lint-ui-gate`: after an edit to production UI, blocks the end of Claude's turn once if no passing lint-ui run covers the change. Tests, stories, files outside a git repo, git-ignored files and repos with no build manifest (such as `package.json`) never count. The first time UI changes in a new top-level folder of an app repo, Claude asks you on a card whether it holds production UI or prototypes, and the answer is saved in `.claude/ui-gates.json` in that repo's main checkout, where every worktree reads it. To skip it, write `skip lint` in your next message.
- Hook `design-read-gate`: before a UI edit in a repo with a DESIGN.md, blocks the edit until Claude has read that DESIGN.md in full since the last compact. To skip it, write `skip design read` in your message.
- Tool `point.js`: rings parts of the open page with lettered tags, or lists many parts as cards you answer yes or no on the page.
- Hook `point-gate`: holds a reply that describes the open page in words until Claude points at the parts, and holds rings that overlap. To skip it, write `skip point` in your message.
- Hook `break-gate`: after a production UI or 3D edit, blocks the end of Claude's turn until the matching break skills have run once that session. It uses the same production rules as `lint-ui-gate`, and counts edits made by subagents, so break-ui runs once in the main session instead of in each subagent. To skip it, write `skip break` in your next message.
- Hook `done-reminder`: right after the first production UI or 3D change of a turn, tells Claude which break skills and lint still need to run, so they run before the reply and the two gates above rarely have to hold a reply that is already on screen. It follows the same skips.
- Tool `ui-lock`: installs lint rules in a React repo that refuse raw colors, sizes and buttons outside your design tokens and components.

## Explain with pictures

<!-- picture: an anatomy figure next to an explain-as-machine page -->

When prose is not enough, from a quick sketch to a finished figure.

- `ui-suite:show-me`: answer with a picture instead of a wall of text.
- `ui-suite:explain-as-machine`: draw how a system works as a machine you can watch run.
- `figures:anatomy`: a finished isometric figure for docs, a blog or a landing page.
- `figures:anatomy-reveal`: a real object as a page you can turn and take apart, plus a short reveal video.
- `figures:hairline-create`: a thin-line isometric figure that follows the pointer.
- `figures:write-article`: an illustrated article, from one question to a checked page with its own layout.

## Make motion feel right

<!-- picture: an original next to its rebuild -->

Say what feels off in your own words ("it just randomly appears", "it teleports"), on any platform.

- `motion:use-motion-kit`: any animation on a web page or Artifact takes its numbers from motion-kit, with no question asked first.
- `motion:choreograph`: plan one timeline when several things move at once, so they read as one motion.
- `motion:gestures`: make drags, sliders and flings follow the hand and land where they were heading.
- `motion:animation-performance`: find why motion freezes or stutters, and fix the cause.
- `motion:animation-vocabulary`: name the effect you can't describe, then build it.
- `motion:find-animation-opportunities`: show where motion would help a plain screen, and where it would not.
- `motion:remove-animations`: list the motion that gets in the way, before anything is cut.
- `motion:steal-mechanism`: record how a site moves, measure it, and rebuild the motion frame by frame. Studying one reference costs 3.5 units and 4 agents at worst. It needs `ffmpeg`, Playwright or Puppeteer, and Claude Code's Workflow tool; intake also needs a motion-kit clone (see [REFERENCE.md](REFERENCE.md)).

## Check 3D models

<!-- picture: a break-models finding -->

- `models:concept-to-object`: take an idea from a layered Gemini picture to a 3D object: which parts go to Meshy and which to Blender, the prompts for view sheets, and one thinning pass at the end that refuses cracked copies.
- `models:build-models`: when you ask for a 3D model, ask first whether to build it in Blender through model-kit or in code from real photos.
- `models:break-models`: turn a model around and list parts that float, sink, poke through or vanish.
- `models:break-scene`: check that a whole room makes sense: sizes, gaps, what stands where.

## Run many agents without waste

Big jobs fan out to many agents. Keep the cost known up front and the review honest.

- `workflow:workflow-fanout-budget`: cap agents, models and cost before a multi-agent run starts.
- `workflow:babysitter`: run several plans at once, one session each, and check every merge. A live page shows which agent uses the CPU, GPU and memory, and who waits for a turn (Mac).
- `workflow:overnight`: keep a plan running while you are away, write every open question in one morning file, and end with a handoff.
- `workflow:blind-panel`: send reviewers with no context at a plan or change, and compare what they find.
- `workflow:plan-review`: one reviewer reads a spec or plan against the real code before you build it.
- `workflow:llm-pipeline-spike`: test prompt or schema changes on a graded pipeline before trusting them.
- `workflow:prior-art-check`: before building a tool, check whether one already exists.
- `workflow:threeway`: work one problem with ChatGPT in a ChatGPT project chat; Claude carries the evidence, runs ChatGPT's requests after your `go`, and saves its handoffs.
- Hook `agent-model-gate`: denies an Agent call that has no `model` set, so a subagent never inherits the costliest model by accident.
- Hook `workflow-tier-gate`: denies a Workflow script whose `agent()` calls have no `model`.
- Hook `subagent-bg-gate`: denies a test or build command that a subagent starts in the background, because its finish notice may never arrive.

Two switches add stricter checks to the two model gates. Both are off by default; set one to `1` or `true` to turn it on.

- `WORKFLOW_GATE_FABLE`: also deny a Fable-class model pin that has no `FABLE-APPROVED:` line in the prompt.
- `WORKFLOW_GATE_TIERS`: also deny a Workflow script that has no `// TIERS:` comment block.

Three guards trim waste and risk in agent work:

- Hook `big-read-guard`: denies a full Read of a code file over 800 lines. Pass `offset` or `limit` to read part of it.
- Hook `test-edit-gate`: denies a subagent's first edit to an existing test file, so it must retry on purpose.

## Plan and build with checks

Design before code, plan in small tasks, and prove each test can fail.

- `workflow:brainstorming`: turn an idea into a design you have agreed to, before any code.
- `workflow:writing-plans`: turn a spec into small tasks, each with the tests that guard it.
- `workflow:subagent-driven-development`: run a plan one task at a time, each with a fresh subagent and a review.
- `workflow:systematic-debugging`: find the root cause of a bug before you propose a fix.
- `workflow:behavior-tests`: write tests, then plant a fault in the guarded code to prove each one can fail.

## Keep your place across sessions

Long work outlives one session. Pick it back up without re-explaining.

- `workflow:where-are-we`: mid-run status: is it stuck, is it done, what next.
- `workflow:project-dashboard`: report a project's progress to its live dashboard, and take over a task another agent left.
- `workflow:handoff`: write a prompt that moves a task into a fresh session with nothing lost.
- `workflow:recall`: catch up on a project after time away.
- `workflow:writing-project-docs`: keep project docs in one shape: living docs edited in place, logs appended.
- `workflow:archive-plans`: file a finished plan and write what was done.
- `workflow:new-project`: scaffold a new project and its notes repo from templates.

## Publish safely

- `workflow:publish-public`: check a private repo for leaks and stage a public release. It runs the repo's build and tests first, so a failing one stops the run before the paid leak review. It never pushes by itself.
- Hook `name-lint`: warns when your name or email is about to enter a file that gets published. It stays silent until you build the `publish-public` config folder (see "Set up publish-public" in [REFERENCE.md](REFERENCE.md)).
- Hook `hooks-bypass-gate`: in a repo with tracked git hooks (`.githooks/`), denies a command that skips them, such as `--no-verify`.
- Hook `pre-push-confirm-main`: asks you before a `git push` to `main` or `master`, in any part of a compound command (`cd repo && git push origin main`). A branch that only contains the word, such as `feature/main-nav`, does not count.
- Hook `abs-path-lint`: warns when an edit writes a home-folder path into a file; write a repo-relative path instead.

## Reference

Single groups, every skill, requirements and settings: see [REFERENCE.md](REFERENCE.md).

## License

MIT. See `LICENSE`.

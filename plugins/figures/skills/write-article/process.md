# The process, in full

This is how an article is made, written so it can repeat on any subject. Each step names who
does it. "Author" is the person whose article it is. "Image model" paints pictures. "Review model" is a second
chat model that critiques layouts and writes handoffs. Ask the author once which tools they use for each, and
how Claude reaches them (for example a chat model in the browser, through `workflow:threeway` for review).
When the image model's limit runs out, the review model can make new concepts.

## 1. Question (Claude asks, the author writes)

- Read the project's notes for what the author built lately. Ask one concrete question about a real moment,
  plus two backups. Example shape: "Think of one moment where you had to decide what was good and the tool
  could not decide for you. What was it, how did you decide, what would you tell someone else?"
- The author answers in their own words, often with an example paragraph that sets the tone and pace.
  Keep that example: it is the voice reference for every later step.
- Ask the author for their off-limits topics once and record them.
- Gate: the author calls the answer their draft.

## 2. Refine the writing, gather the material (the author and the review model; Claude checks facts)

- The author talks the draft through with the review model: angle, strongest moment, order, length.
  Claude writes the kickoff with the facts and the voice rule ("do not invent claims, events or numbers").
- When the author worries how the piece will read, run a research pass before more editing:
  - read-only sweeps of the record (repos, notes, transcripts) for the timeline, the real obstacles and the
    author's own quotes;
  - three or more blind readers: agents that read only the draft and say what they believe about the author;
  - one adversarial checker that reopens each cited source.
  The report labels each claim verified, observed, inferred or unknown; lists lines a model wrote that sit in
  the author's mouth; lists claims the record does not support; and ranks the strongest anecdotes.
  Load `workflow:workflow-fanout-budget` before the fan-out.
- Mark every line the review model proposed. The author rewrites it or drops it.
- List each thing the text mentions that could be shown. Ask the author which real material exists for it:
  photos, data files, screenshots, old builds, the object itself. Real material is used as it is (`SKILL.md`
  rule 2). When several frames exist, show the author the candidates and let them pick.
- Gate: the author pastes the text they call final. From here, change only HTML entities and markup.
  If the author sends a newer version later, it replaces the old one whole.

## 3. Find the frame (Claude)

- Read the project's blog design doc, its article components (picture, beside row, piece slot, scene art),
  its motion source and its media size budget. Note the column widths and the breakpoints it uses.
- If a component the map will need is missing, it gets built once in step 7 as a shared component.

### A site's first article

When the site has no reading frame yet, design the frame before the article's own look:
- Run a review-model round (with the author's yes): a kickoff with facts, the author's words, constraints and
  screenshots; the review model returns concept figures; the author picks; the review model writes a handoff
  with numbered decisions.
- Prototype two or three directions as real pages in a scratch worktree before the author picks. Pictures
  alone may not settle it.
- Record the frame in a new blog design doc: column, type, surfaces (day and night), the way back, byline,
  tags, related posts, the piece contract and the control grammar. Later articles only read it.

## 4. Set the style (Claude asks, the author decides by seeing)

- Ask the questions in `questions.md`, one per question call, each after a picture.
- The medium samples are a post to the image model: get the author's yes first.
- Record each answer in the design doc under the article's name, with the date and the author's words.
- Gate: all answers recorded.

## 5. Map the rhythm (Claude proposes, the author picks)

- Number the paragraphs (P01, P02, ...). Mark anchors: where the text names a thing that can be shown, where
  the story turns, and where it should breathe.
- Build two or three maps that use the step 4 answers. Maps may differ in where the pieces sit, the sizes and
  the sides, not in the answers already given.
- Check each map against the pacing rules in `layout-moves.md` and list pass or fail per rule.
- Draw the maps as cheap sketches (a column with grey blocks and paragraph numbers). Use `ui-suite:show-me`
  for the options picture.
- Gate: the author picks one map, or names what is wrong. Two rejected maps: run `ui-suite:inspo-sweep` and
  ask the review model for reference figures (with the author's yes).
- Then write the build plan with `workflow:writing-plans` in the project's planning folder.

## 6. Make the pictures (image model paints, the author approves)

- A layer is one part of a picture that is placed, animated or swapped on its own (a background, a moving
  object, a set of washes). Ask for each layer as its own picture on a flat ground: day on pure white, night
  on pure black. The page shows day layers with `multiply` on a white page and night layers with `screen` on a
  black page, so nobody cuts out, masks or blends by hand. Night is a relit version (warm lights, darker
  ambient), not a filter.
- Check the signed-in account before typing in a chat model's page, if the author named one.
- A picture with a sentence set into it: ask for the open space by position and share of the width, then
  measure it on both the day and the night file.
- Charts: draw in code from the author's data with `dataviz`; the medium shows only in the colours and the
  line quality.
- 3D: when the reader turns the object, or it must look the same from several angles, use
  `models:concept-to-object`. A real object the reader would recognize: source a model first.
- Record each file's source in the post's sources list (tool, date, prompt or original file).
- Gate: the author approves each picture, by day and by night.

## 7. Build (Claude, in a worktree)

- Work in a worktree on its own branch. Commit after each logical step.
- Use the project's article components. If a move has no component, build it once as a shared component with
  the piece contract (size reserved before load, poster in the HTML, text alternative, credits, reduced motion).
- Text alternatives, labels and credits are drafts for the author to approve. Numbers in them come only from
  the author's data.
- Every new layout rule gets a test, and every test gets a planted fault that must fail
  (`workflow:behavior-tests`).
- Gate: unit tests, type check, lint and the production build pass, with the planted faults shown failing.

## 8. Check and review (Claude checks; the author and the review model judge)

- Run `checks.md` in order on a local production build. If the project has a preview deploy, repeat the smoke
  walk there.
- Send the author matched screenshots at the reference widths, desktop and phone, day and night. Point at
  parts by letter.
- The author's reactions are short. Read each one as a fix list. Measured defects get fixed without asking;
  questions are only for layout, placement and feel.
- With the author's yes, post a review to the review model: what changed, the evidence pictures, the test
  results, the author's words verbatim. Ask it to catch what Claude missed. Its next handoff is a proposal;
  the author confirms each decision.
- Gate: the author's yes. Then record "layout frozen" in the design doc.

## 9. Name and ship

- Ask for the title and the address last. Rename files and art to match, and rerun the end-to-end tests at
  the new address.
- Push your own branch when the user's git rules allow it, else ask. Always ask before the article goes
  live (the merge or a push to the default branch), naming branch and remote. A yes earlier in the
  session is not a yes now.
- Close the review-model session if one was opened (`workflow:threeway close`). Archive the plan
  (`workflow:archive-plans`).

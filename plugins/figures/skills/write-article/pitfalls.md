# Pitfalls from the first article

Every problem below happened while building a first article: in its commits, its review rounds with the
review model, and its build logs. Each entry says what broke, the rule
that prevents it, and how to catch it. Read the section for a step before starting that step. When a new
problem appears, add it here in the same shape, so the next article's errors are new ones.

## Writing (steps 2 and 7)

- **The build used an old draft.** The page was built from the review model's draft while the author had
  rewritten it. Old lines came back (a cut closing joke, an opening the author had dropped).
  Rule: at the start of step 7, ask the author "is this the newest text?" and diff it paragraph by paragraph.
  Check: a test lists every paragraph's first words, in order, and fails on any stray line.
- **The paragraph test counted the byline.** Rule: bound text tests to the article body, ending at the
  closing piece.
- **Placeholder copy leaked.** An embedded template piece showed its own "lorem ipsum" and "describe about
  yourself". Rule: replace every placeholder in embedded pieces. Check: a test fails on placeholder words.

## Layout (steps 5 and 7)

- **One switch changed everything.** At one breakpoint the column, the art and the rows all jumped at once
  (art 780px to 146px one pixel wider). Rule: fluid sizes between reference widths, and a separate small
  threshold per component. Check: test each threshold at N-1 and N pixels; the difference stays under 2%.
- **A fixed column left huge margins.** 680px at 1920 wide left 620px each side. Rule: the column grows with
  the window up to a cap, through at least three reference widths.
- **Claude drifted back to "text | picture".** A reserved side track for pictures made the page two columns
  all the way down. The author rejected it twice. Floats that wrapped text
  changed a paragraph's width halfway through. Rule: no side track, no floats; a beside row holds only whole
  paragraphs and one piece.
- **Pieces reached into the margin.** Negative margins, page-wide bands and margin drawings broke the hard
  column. Check: a containment audit at seven widths, day and night, plus a unit test that fails on negative
  inline margins, `100vw` art or reach variables.
- **The phone order was wrong.** The beside row always output the piece before its first paragraph, so
  phones and screen readers met the chair before the sentence that introduced it. Rule: keep the author's
  order in the markup; refuse stray children (a heading or list inside a beside row fails the build).
- **Dead space under a piece.** A short piece beside long prose left a tall empty block. Rule: center the
  piece on its paragraphs' height. Check: measure the space above and below.
- **A passage fell apart.** Two paragraphs around one picture sat in separate tall rows, 78 to 145px apart,
  against a 20px ordinary gap. Check: the gap is at most 1.5 times an ordinary paragraph gap.
- **Art grew past the page top on wide screens.** Its size cap was tied to the margin. Rule: cap art in rem
  or as a share of the column, never from the margin.
- **Fluid type drew at fractional sizes** (21.24px), which the type scale lint refused (240 findings).
  Rule: step body text by whole pixels, and add those steps to the type scale.
- **Large text broke the layout.** At 200% text, rem-based icons grew to 34px with 88px targets, the page
  scrolled 6px sideways, and controls covered text. Rule: controls use px tokens; slots grow for wrapped
  controls. Check: every piece at 320px and at 200% text.
- **The slot grew after the piece loaded.** The control row wrapped only once the live piece replaced the
  poster (+32px on a phone). Rule: reserve room for the longest label, using a hidden sizer that holds every
  label the row can show.
- **Labels broke mid-word** in a narrow cell ("ide a", "refere nce"). Rule: on narrow cells show only the
  current label.

## Pictures (step 6)

- **Rendered pictures were boxes on the page.** Stages rendered in a room (wall, floor, rug) read as a grey
  box by day and a bright box by night. Rule: objects on a transparent or page-colour ground.
- **Paint ran to the edge,** so the edge fade cut into it. Rule: ask for an even empty band on every side.
- **Night was painted on white,** and the night version was not an exact relight (the slopes moved in).
  Rule: say "pure black #000000" in the night prompt; measure open space on the union of both files.
- **The sentence did not fit the picture.** The painting had too little open sky, so the sentence wrapped
  to five lines over the cable. Rule: repaint with the open area given by position and share of width;
  keep the old picture as the fallback; build the new one switched off, and let the author pick.
- **Files were over budget,** and the site cannot resize images. Rule: export each width ahead of time.
  Check: a size test per file.
- **Wide files were never checked.** The corner check ran at device scale 1, so the 2x files never loaded.
  Check: run picture checks at device scale 2.
- **A drawing traced the wrong object.** Pencil strokes showed a side-view chair; the page showed a boxy
  armchair from the front. Rule: trace from the real render, and make the joins meet.
- **Small objects vanished on phones.** A gondola's cabin was 14px wide. Rule: give moving objects a
  minimum drawn size.
- **The best frame was not picked.** A stepper frame was off-center and the monitor faced away. Rule: show
  the author the candidate frames from the archive before building on one.

## Colour and contrast (steps 7 and 8)

- **Thin strokes painted yellow.** The accent colour in oklch had a blue channel past the sRGB range, so thin
  strokes at partial opacity rendered yellow. The first fix patched one element. Rule: fix the token, keep
  the accent inside sRGB.
- **The linter read a black page as transparent** (computed rgb(0, 0, 0)). Rule: write night black as
  `oklch(0 0 0)`.
- **Text on pictures could not be measured.** Text over a gradient scrim, and text with a picture's box
  over it (even an empty, clipped box), failed the contrast check. Rule: text sits on the page colour; crop
  art boxes to the painted part.
- **Faint lines failed at night** (pencil strokes at 2.95:1 on black, day lines passing by 0.01). Check:
  stroke contrast in both themes, with a margin.
- **The check measured the hover colour,** because the last press left the pointer on the button. Rule:
  move the pointer away and measure the rest state.

## Pieces and controls (step 7)

- **Controls were heavy, again and again.** A black button, six filled bars, a bordered 44px Back, an
  underlined Replay link, two icons for text and credits. The author asked many times for small, hidden replay
  controls. Rule: follow the control grammar in `layout-moves.md` from the
  first build; never ship a first draft with default buttons.
- **Controls sat in three places.** Question in a band on the picture, dots on a line, Back on a third line.
  Rule: one row under the picture.
- **The hover label named the wrong dot.** Hovering dot 4 showed stage 1's name. Check: hover each dot.
- **Copied numbers drifted.** Dot styles, icon sizes and timings were copied between pieces. Rule: one shared
  style and one motion source.
- **Screen readers lost the alt text.** A picture hidden with `visibility: hidden` under a canvas dropped its
  description. Rule: hide with `opacity: 0`.
- **A failed frame showed a broken-image icon** mid-transition. Rule: drop frames that fail to load.
- **A cross-fade did not read as change.** The author rejected a noise dissolve; they wanted one object
  turning into the next. Rule: morph between stages; ask for the transition's feel before building it.
- **A stage that changed nothing.** The last chair stage was the previous one turned slightly. Rule: every
  stage must show a visible change, or drop it.
- **The opening was never seen whole.** The replay started the moment it was half on screen, so the sketch
  faded before anyone saw it (43% drawn at 1440 by 900). Rule: the opening is drawn at scroll 0 on common
  screens, and the first piece waits a beat. Check at 1440 by 700 and 900, not a tiny viewport.
- **Art blinked on load.** Before hydration the read variable was unset (full strength), then eased down.
  Rule: no transition on the first write.
- **A transform vanished** in a browser without one CSS maths function. Rule: give the transform a fallback.

## Site plumbing (step 7)

- **Fake bold and italic.** The prose asked for weight 600 and italic; the site loaded neither. Rule: load
  every weight and style the prose uses. Check: compare computed fonts with loaded faces.
- **The theme stuck after navigating.** Day or night was set by an inline script, which React does not rerun
  on client navigation. Rule: also set it on mount. Tests that depend on the clock pin it.
- **Shared files broke unrelated tests.** Editing a global stylesheet and the font list changed hashes that
  other pages' snapshot tests watch. Rule: keep article styles in the article's own files; record any hash
  change in its own commit.
- **The minifier dropped a licence notice.** Rule: check the built CSS, not the source.
- **An embedded piece showed an oversized label.** It relied on tokens it did not load. Rule: each piece
  loads its own tokens.

## Tests (steps 7 and 8)

- **Every layout change broke dozens of old checks** (48, then 15, then 11, then 9). Rule: update the tests in
  the same change as the layout. Delete tests of removed features with the feature. Keep layout numbers in one
  place that tests read.
- **A planted fault did not land.** It set `order` on a cell that is `display: contents` when stacked, or a
  selector lost on specificity, so the check passed. Rule: confirm the plant changed the page before trusting
  the red.
- **A test was shrunk to pass.** A viewport was cut to 1440 by 500 to hide a part-drawn opening. Rule: never
  change a test's setup to dodge a failure; fix the page or ask.
- **Fixtures were too kind.** No fixture post had a beside row or a long credit. Rule: one fixture post per
  move at its worst (long titles, long credits, no picture). Gate test pictures behind a fixture flag.
- **Art in the data but off the page failed checks** during an A/B. Rule: an explicit "not on page" list.
- **The full browser suite takes 10 to 15 minutes.** Run it in the background, and run the changed spec first.
- **The design doc lagged the build** several times. Rule: update it in the same commit as the change.
- **Renaming came last and touched everything** (address, file names, art data, picture folders). Rule:
  rename all of them in one commit, then rerun the browser tests at the new address.

## Working with the review model (steps 2, 3 and 8)

- **Claude's own screenshots misled it.** It reported missing dots and a washed-out picture; both came from
  captures taken before the page settled. Rule: capture after the settle, say what moment it shows, and
  resend corrected evidence.
- **Claude drifted from the reference figures:** the build was less inline than the figures. Rule:
  every review shows each reference figure next to a build screenshot at the same width.
- **The figures used another font,** so line wraps differed. Rule: check wraps in the real font.
- **Its numbers are suggestions.** Widths from its studies are a starting point; tune them by eye against
  the figures.
- **Ask what drifted.** After each build, ask it to compare against the original concept and the author's
  past words, and name what drifted.
- **Its decisions are unconfirmed until the author confirms them.** Log both states.
- **The chat has a size limit** (about 480,000 characters). Track the count; seed a new chat from the last
  handoff before the limit.
- **Browser limits:** uploads read only from the scratchpad; page text from a script truncates at about 1,000
  characters (use the page-text tool); copy long code blocks through the clipboard.

## Working with the image model (step 6)

- **The wrong account was signed in.** Check before typing.
- **The limit ran out mid-article.** Use the second chat model for new concepts; keep layer edits with the
  first.
- **One-spot edits.** Ask for one change at a time and the layers by name; start a fresh chat when pictures
  pile up.

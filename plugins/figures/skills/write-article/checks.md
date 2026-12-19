# Checks before "done"

`pitfalls.md` says why many of these exist.

Run these on the production build, in order. Each needs output in the report, not a claim. Use the named
skill where one exists; do not redo its work here.

## Words
- Every paragraph of the author's final text is on the page, in order, unchanged. A test lists them.
- No placeholder text left ("TODO", "lorem", "[ARTIFACT").
- Each piece sits after the paragraph that names it. A test checks the anchors.
- The text on the page is the newest version: the author confirmed it at the start of the build.

## Layout
- One hard column: measure every picture, piece and text box at 390, 768, 1024, 1440, 1920 and 2560 wide.
  None crosses the column edge, and the page never scrolls sideways.
- No jump between neighbouring widths: one pixel wider changes nothing visible (test 1099 against 1100 style
  pairs at every threshold the page has).
- No dead space beside a piece, no paragraph split by a row. Two paragraphs around one picture sit at most
  1.5 ordinary gaps apart.
- Phone and screen-reader order is the author's order.
- Nothing moves when a piece replaces its poster, at 320px and at 200% text.
- Text fits: no clipped or overflowing line at 200% text size.
- `ui-suite:lint-ui` at desktop and phone widths, by day and by night: zero findings and zero text-edge
  near-misses.
- `ui-suite:ui-taste` for the look, and the project's own design-critique skill if it has one.
- `ui-suite:unify-ui` before the plan is called done.

## Pictures
- Sharp at device scale 2: every picture's file is at least twice its shown width, or has a 2x source.
- Day and night files both load and match the theme. Thin strokes pass contrast in both, with a margin.
- No picture is a box on the page: objects sit on a transparent or page-colour ground.
- Each file is under the project's size budget.
- 3D pieces: `models:break-models` before they ship.

## Pieces and motion
- `ui-suite:break-ui` on every piece: fast repeated presses, worst-case text, phones, keyboard only.
- Nothing shifts when a control opens or a piece loads (layout shift measured).
- Every motion has a reduced-motion version; motion numbers come from the project's motion source
  (`motion:use-motion-kit` where it is used).
- Each piece works without JavaScript: poster, title, text alternative and credits are in the HTML.
- Contrast is measured at rest (pointer moved away), not on a hover colour.
- Every font weight and style the prose uses is loaded; none is drawn fake.
- Day or night is right after a link click inside the site, not only on a full load.
- Licence notices survive in the built files.

## Tests
- Every new rule has a test with a planted fault shown failing (`workflow:behavior-tests`). Confirm the plant
  changed the page; never change a test's setup to make it pass.
- Tests of the old layout were updated or deleted in the same change.
- Unit tests, type check, lint, production build and end-to-end tests pass. List known failures by name.

## Looked at
- Screenshots at the reference figures' widths (390, 1440 and 1920 when there are none), day and night,
  sent to the author.
- A smoke walk on the local production build (and the preview deploy, if any): scroll the whole article, use
  every piece by mouse, keyboard and touch.
- The author has read it end to end on the real page.

# Layout moves

A vocabulary for placing pictures and pieces in one article. Pick per anchor; vary across the article. Every
move stays inside the column (`SKILL.md` rule 4). Sizes are shares of the column, so they hold at every width.

**Words used here.** A *piece* is anything visual placed in the text: a still picture, a chart or an
interactive. The *main piece* is the one chosen in question 3; it gets the most room. A piece's *side* is
start, end or center (column-wide and centered moves count as center).

## Placements

| Move | What it is | Use it for |
|---|---|---|
| **Column picture** | A picture the column's full width, in the flow, at its own shape. | A moment that ends a section, a closing picture. |
| **Centered piece** | A piece at about 85% of the column, centered. | The main interactive piece, where the reader should stop and play. |
| **Beside row** | One piece next to whole paragraphs, at the start or end side. It stacks on a narrow column in the text's own order. | A piece the next few paragraphs talk about. |
| **Aside** | A small drawing in part of the beside cell, or at the end of the line under its paragraph on a phone. | A quiet idea, an opening drawing. |
| **Stacked aside** | Two things in one beside cell (a drawing over a piece). | A "before and after" pair in one passage. |
| **Set-in sentence** | One paragraph set into a picture's open space; above the picture on a phone. | The line the article turns on. |
| **Ambient art** | Decoration around prose that develops as you read. Never moves text. Not counted as a piece. | Linking ideas across passages, sparingly. |
| **Quiet stretch** | Several paragraphs with nothing at all. | Breathing room before or after a heavy piece. |

Rejected by the author: a permanent two-column page, full-bleed bands, drawings in the page margin, pinned
(sticky) sections, a progress bar.

## Size steps

| Step | Share of column (desktop) | On a phone |
|---|---|---|
| S | at most 20%, inside a beside cell or at line end | at most about 14rem |
| M | the beside cell, 32%; 36% and at least 17.5rem when it has controls | full column, at most 32rem, centered |
| L | 85%, centered | full column |
| XL | 100% | full column |

A beside row needs paragraphs at least as tall as its piece at desktop width. If they are shorter, use a
centered or column move instead, so no empty space sits under the piece.

## Pieces

| Piece | What the reader does | Fits |
|---|---|---|
| **Replay** | Watches something build itself once when it comes into view; can play it again. | A process, or a "before". |
| **Stepper** | Presses forward to the next picture in a sequence. | A story of escalation, a run of tries. |
| **Stage scrubber** | Drags or taps dots to move through stages of one object. | How a thing was made. |
| **Toggle** | Switches between two states. | One clear comparison (day and night, before and after). |
| **Chart** | Reads, and may hover for values. Drawn in code from real data. | Anything measured. |
| **Ride-along** | Watches a small object move along a path while scrolling. No controls. | A playful link between two ideas. |

Each piece reserves its size before it loads, shows a poster in the HTML (the last stage, or the most telling
one), has a "read as text" alternative and credits, and a reduced-motion version (a still or stepped view).

## Control grammar

- One small info icon on one picture corner. Hover, focus or tap opens a pill with "Read as text" and
  "Credits". Nothing moves when it opens.
- A replay icon sits in another corner and shows on hover only. Keyboard focus and touch show it too.
- A piece's other controls sit in one row under the picture, at one glyph weight, no bordered buttons, touch
  targets 44px drawn small:
  - stepper: back, the progress dots, the forward label;
  - scrubber: the dots on a thin line, with the stage name;
  - toggle: the two state names, the current one marked.
- Labels sit on the page colour under the picture, never in a band over it. Labels are drafts the author
  approves.

## Pacing rules

Judge them at desktop width; a phone stacks everything in the text's order.
1. Anchor each piece to the paragraph that names it.
2. No regular alternation. Between neighbouring pieces, change at least two of: side, size step, piece type.
3. At least one quiet stretch: about a quarter of the paragraphs in a row with no piece.
4. The main piece goes where the story turns. With two turns, the later and bigger one.
5. The opening gets its own moment: the first picture is drawn in while the first paragraph is read, and is
   whole before any piece plays.
6. Close with one picture or one line, not a summary block. Two XL pieces need at least two paragraphs between.
7. Count: about one piece per 400 words, at least one, at most five. More only if the author asks.

## Short articles

Under about 600 words: one main piece and at most one more; prefer centered and column moves over beside rows
(the paragraphs are too short to sit beside a piece); the quiet stretch can be two paragraphs.

## Making the article its own

Vary these per article; keep the reading frame fixed:
- the art medium (pencil and watercolor, cut paper, ink, the author's photos, 3D renders);
- the opening move and the ending;
- the main piece type and where the story turns;
- the sides the pieces favour, and the map's shape.

Write the chosen medium, opening, pieces and map into the blog design doc under the article's name.

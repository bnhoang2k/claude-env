# View sheets: prompts that worked, and how to check them

A view sheet is one picture with the same object drawn from several sides, like a carpenter's plan. These prompts were typed into Gemini with the concept picture attached. Replace the words in `<>`.

## Rules for both sheets

- Send one object in one message. Attach a crop that shows only that object.
- Work in layers ([layers.md](layers.md)): first the sheet of the whole object, then the same sheet with a layer taken away, or with one part alone. Never erase or paste parts yourself.
- Say what to leave out: plants, smoke, inner glow, and every part you will build apart.
- Name each cell. Say "exactly the same object in all four" and what must match (the crystals, the rock shape, the crank).
- Always ask for: camera level, no perspective, plain light grey background, flat even light, no cast shadows, no text, no lines between the cells.
- Give a fixed landmark its place: "the crank stays on the same physical end of the box in every view".
- For the next object in the same chat, "A new object: this ... Make the same kind of four-view sheet" worked. Repeat the full rules anyway.

## Sheet for Meshy: four sides

```text
This object is <a glowing mineral lamp on a round wood base>. Make a clean reference sheet of exactly this object for 3D modelling: one wide picture in a 2 by 2 grid of four equal cells. Top left: front. Top right: left side. Bottom left: back. Bottom right: right side. Same object in all four, <the crystals> must match from view to view, same height, centred, whole object visible with space around it. Camera level with the object, no perspective. Plain light grey background, flat even light, no cast shadows, no table, no inner glow, so that the surface colour and shape are clear. Crisp detail on <the crystal faces and the wood grain>. No text, no lines between the cells.
```

Leave parts out by naming what stays and what goes:

```text
Create a picture: a four-view reference sheet for 3D modelling of this <miniature landscape>, but only the sculpted parts: <the shallow oval cream ceramic tray with its four small feet, the green-grey stone mountains, the low hill on the right and the pale sand>. Leave out <all trees, moss, the little pavilion and the smoke>. <then the grid and the rules, as above>
```

Take a layer off a sheet that is already good. This keeps the shape and is safer than starting again:

```text
This sheet shows one <floating stone island> from four sides. Make the same sheet again, but remove <every plant, flower, leaf and all moss>, so only <the bare rock> is left. Keep <the rock> exactly the same shape, size and place in each of the four cells. Where <the moss> was, show <a slightly uneven, gently domed top of bare stone with shallow hollows and thin cracks>. The four views must match each other. <then the rules, as above>
```

**Why four plain sides and no more:**

- Meshy takes one to four pictures: the front first, then up to three of left, back, right, top and bottom. Corner views are not on its list (its documentation, read 2026-12-14).
- One object was made twice, with four sides and with three sides and the top. The models were nearly the same, so the top gained nothing. That is one object and one run each.
- Gemini's turns are not exact. On a sheet of sixteen views, "front left" was turned far less than 45 degrees, and a "top" came out as a tilted front.

## Sheet for Blender: six cells

Blender is built from measurements, so add the top, a corner and the hardest detail, and give the size.

```text
Make one picture: a model sheet of ONE object for a 3D modeller. Take its design from the attached room picture. Plain light grey background, soft even light, no cast shadows, no wall behind it, no room, no people, no text, no labels, no dimension lines. Draw a grid of 6 equal cells (3 across, 2 down), the very same object in every cell, same size and same details: (1) straight front, (2) straight right side, (3) straight back, (4) straight from above, (5) three-quarter view from the front right and a little above, (6) close-up of the detail named below. Cells 1 to 4 have no perspective. Realistic materials with a slightly painted, warm look, as in the room picture. THE OBJECT: <the walnut drawing chest, 100 cm wide, 60 cm deep, 85 cm tall. One single column of six wide, shallow drawers, each with two small round brass knobs. Solid corner posts that run down as short square legs, framed panel sides, an overhanging top, an open gap under the bottom rail. Nothing stands on it.> Close-up: <one front corner with the top's edge, a drawer and a knob.>
```

"No cast shadows, no wall behind it" was added afterwards and is not tried yet. Without it, eight sheets were drawn this way, for a chest, a lamp, paper rolls, a textile, a wall light, a shelf, two plants and two frames. The session that asked for them found them good enough to model from, after one was drawn again. What they taught:

- **Counts held, some sizes did not.** The chest had its six drawers and right proportions. The shelf's brackets came out about 31 cm tall where 18 cm was needed, and a hanging cord was too long. Check each size against your list.
- **The close-up can disagree with the other cells.** The wall light's arm sat at the middle of the back in one cell and at the top in the close-up. Decide which one is true and write it down before building.
- **"On the wall" makes Gemini draw a wall,** with its corner and shadow. Say "no wall behind it, as if it floats".
- **Ask for a lamp that is off.** "The light is on" put a glow on the background. Ask for the glow as its own layer.
- **One object for each sheet.** Two plants in one cell were drawn small, hid each other from the side, and got a wooden block nobody asked for.

What to name for each kind of object:

| Object | Say in the object line | Close-up |
|---|---|---|
| Lamp | height, foot, stem, number of joints, shade shape, colour inside the shade, cord | the joint, the shade's neck and the bulb from below |
| Wall light | width, depth, height, frame, what holds it on the wall, light off | the corner and how the plate holds the shade |
| Shelf with things | length, depth, thickness, brackets, each thing from left to right, what stays empty | a bracket where it meets shelf and wall |
| Textile | size with fringe, yarn, each colour band, the rod, cord and hook | the lacing on the rod and the weave |
| Loose things (paper rolls) | how many, length, thickness, how they lie | one open end and the knot |

The sizes in the prompt are the truth, and the drawing gives the design. When they disagree, build the size that was written down.

## Get the full-size file

1. Click the picture in Gemini to open it large. Use "Download full size image". The file lands in the browser's download folder as `Gemini_Generated_Image_*`.
2. Check its width: 2720 px for a wide sheet. A screen copy was about 1400 px, which leaves 700 px for each view.
3. Move the file next to the object's notes at once and give it a clear name. Downloads have random names.

The sheets used for the first Meshy models were screen copies, and those models were still accepted. Whether full-size files give a better model was not measured.

## Check that the views agree

**First, measure.** `sheet.py` cuts the sheet and compares outlines:

```bash
S="${CLAUDE_PLUGIN_ROOT}/skills/concept-to-object/scripts/sheet.py"
python3 "$S" SHEET --out DIR
python3 "$S" SHEET --out DIR --grid 3x2 --views front,right,back,top,corner,detail
```

With no perspective, the back is the front's outline in a mirror, and the right is the left's. All sides have one height, and the top is as wide as the front. Six real Meshy sheets scored 78% to 98%. Planted faults (one side drawn twice, a wrong side, a smaller back, another object) were all caught. Each `look:` line needs your eyes. A cast shadow, a drawn wall or a glow counts as part of the object, so such sheets give false alarms. All eight Blender sheets did, because their prompt did not forbid shadows. On those, use the script to cut, and trust your eyes for the rest.

**Then look.** List three or four landmarks (a leg, a crank, a pebble, the tallest tip) and follow each one round:

- Left in the front view means right in the back view.
- In the left side view, the object's front points to the right of the picture. In the right side view it points to the left.
- **Near in the front means far in the back.** One sheet drew a driftwood leg near the camera in both, and Meshy built a third leg. The outline check passes such a sheet.
- Surface marks (a vein, a knot) must not repeat on opposite sides.

**When they disagree,** ask again in the same chat. Name the landmark and the view: "In the back view the short leg must be behind the stone, far from us. Change only that cell." This wording was not tested. After two failed tries, remove the landmark from the sheet and build that part apart.

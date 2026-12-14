# Ask for layers, never splice

Gemini's image model (Nano Banana 3) can paint a picture as separate layers that fit on each other, like sheets of clear film. So ask for every picture in layers from the start, and let Gemini paint each one whole.

**Never make a layer yourself.** Do not cut a thing out of a finished picture, mask it by comparing two pictures, paste one picture into another, or blend two pictures into a halfway one. A cut-out has a wrong edge, and nothing is painted behind it. If you reach for a mask or a paste, write a Gemini request instead.

Two edits are allowed, because they change no painted content:

- making the one flat background colour of a layer see-through;
- cropping a finished sheet along its cells (`sheet.py`).

## Before the first request, list the layers

Write them from back to front, for example: wall and shelf, wooden base, crystal, plants, glow. Give each thing that will be built, moved, lit or changed apart its own layer. These layers become the parts in step 2 of the skill.

## The requests

**Base and change.** The base stays locked, and only one layer changes:

```text
Edit this picture. Change only one spot: <add one chair at the long side of the workbench>. Keep every other pixel the same: same camera, crop, light and shadows. Work in layers: treat the original picture as a locked background layer and <the chair> as a separate layer on top. Give me the full picture with <the chair> in place.
```

**Another version of one layer:**

```text
Now a second version. Go back to the original picture I attached as the locked background layer, and change only the <chair> layer: same spot, same size, same direction. This time <...>.
```

**The layer behind.** Gemini paints what the near things hide:

```text
Create an image: the exact same painting as your last one, same size, same crop, every remaining shape in exactly the same spot, but with the nearest layer taken away: remove <the two big trunks and the ferns>. Paint what lies behind them: <more thin far trunks, drifting mist and the forest floor> running on to the canvas edges. <The far clearing> stays exactly as it is. Same brushwork, same colours, same shape, no border.
```

**The near layer alone,** on one flat colour. Use green, or magenta when the thing itself is green:

```text
Create an image: only the nearest layer of that picture, <the two big trunks and the ferns>, in exactly the same spots and at the same size. Everything else is one flat pure green, with no shadow and no texture on it.
```

**A depth picture,** to give flat layers depth in the page:

```text
Make a technical helper layer for this picture: a smooth greyscale depth map of exactly this picture. Same size, same framing, every shape in exactly the same place. White is nearest to the viewer, black is farthest. <Say what is nearest, middle and farthest.> Only smooth soft greys: no texture, no colour, no text.
```

**A step between two pictures.** Ask for "the same canvas, a little later", with the first picture attached. Do not blend the two.

## For 3D objects

Ask for one view sheet for each layer, all at the same size and place: first the whole object, then the same sheet with a layer taken away (the bare rock without its plants), then each separately built part alone (the stand). Meshy gets the lump's sheet, Blender gets the stand's sheet, and the whole-object sheet shows how they fit.

## Check each layer

Lay it over its base and compare three fixed points. When something moved, ask again for that layer. Do not shift or mend it by hand.

All of these were used on real pictures, except two wordings: the near layer alone on a flat colour, and a separate sheet for the stand. Look at their first results with extra care.

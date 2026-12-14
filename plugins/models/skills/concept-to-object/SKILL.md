---
name: concept-to-object
description: Use when an idea or concept picture must become a 3D object for a page or scene (decor, prop, sculpture), when choosing between Meshy and Blender, when asking Gemini or ChatGPT for view sheets to model from, or to thin finished heavy models. Not for checking a model (use models:break-models).
---

# From a concept picture to a 3D object

Picture, route, view sheet, build, look, then one thinning pass for all objects at the end. Each step here was run on real objects. Where something was never tried, the text says so.

## Hard rules

1. **Every paid run gets its own yes.** Say the price and the credits left, then ask. A yes to a plan or a build order is not a yes to spend.
2. **Ask before Blender through model-kit.** The route question in step 2 counts as that question, so ask it once.
3. **Check the account before typing in an image tool.** Read the account button on the page. If it is not the account the user wants, switch. If it asks for a password, stop and let the user sign in. Never press Upgrade, and never change account to get round a limit.
4. **The user judges the look.** Show the picture or the model and keep their words. "Feels off" goes back to the picture step, not to more polish.
5. **Every picture is asked for in layers, and Gemini paints each layer.** (Step 1 says what ChatGPT may do when Gemini's limit is used up.) Never cut out, paste, mask or blend pictures yourself. Read [layers.md](layers.md) before the first picture request.
6. **Never thin, move or overwrite the original model.** Work on copies.

## 1. Make the picture, in layers

List the layers first, from back to front. Each thing that will be built, moved or lit apart gets its own layer, so these layers are also the parts in step 2.

| Job | Tool | How |
|---|---|---|
| Cheap first ideas, many directions, talk about why something feels wrong | ChatGPT | Ask for several rough versions. Treat its room pictures as mood only: it moved fixed furniture |
| The chosen look, rich effects, layers, small changes to one spot | Gemini | Attach the current picture. Say "keep this as a locked background layer and change only this layer". One layer for each edit |
| View sheets to build from | Gemini first | Step 3. ChatGPT only when Gemini's limit is used up |

- Compare each edit with the picture it started from. Throw it away when anything else moved: with several changes at once, 2 of 5 edits moved fixed furniture.
- When an edit is wrong, say what broke and go back to the last good picture by name ("discard that one, go back to the picture with the green chair"). Do not stack a repair on a broken picture.
- Start a new chat when pictures pile up. Old ideas bleed into new ones.
- Name what it must not look like. Loaded style words pull hard ("psychedelic" and "mandala" gave even patterns every time).
- Picture limits are real: one stopped the work for almost two hours. Ask for the sheets that block other work first.
- **When Gemini's limit is used up,** ChatGPT may make new concepts and view sheets. Layered work and changes to an exact spot wait for Gemini: do not give them to ChatGPT, and do not make the change by hand. ChatGPT's view sheets are untested here, so measure and look at each one as step 3 says.

## 2. Pick the route, part by part

Take the parts from the layers of the picture. Then ask these questions for each part, in order, and stop at the first yes.

1. **Is it a plant, smoke, liquid, light or clear glass?** Code in the page (a plant can also be a ready-made model). Meshy is poor at plants, and its output is solid.
2. **Does it move, open or light up apart from the part it touches?** Blender, as its own piece. Meshy fuses everything into one.
3. **Must its size be exact, or does another part stand on it, hang from it or fit in it?** Blender.
4. **Could you describe it with measurements** (flat, round, turned, straight, repeated)? Blender.
5. **Is it a still, irregular, natural lump that only a picture can describe** (rock, driftwood, crystals)? Meshy.

How complicated it looks is not the test. A mechanical bird is complicated and goes to Blender, because it moves. A bare rock is simple and goes to Meshy, because no list of measurements describes it.

- **Glow does not rule out Meshy.** When the whole lump shines, code makes its own colours shine, from foot to tip. Only a part that lights apart from its neighbour (a window in a small house) needs its own piece.
- **Mixed objects use both.** Meshy makes the lump only. The stand, slab or base is built in Blender to fit it. A base left in the Meshy picture is a gamble: two were accepted and one had to be cut off and rebuilt.
- **Before either,** look for a ready model when the object is an everyday thing or a plant. Check its licence and the credit line it needs.

[routes.md](routes.md) shows this rule against the objects it was tested on.

Then ask the user once, with AskUserQuestion: the parts, the route for each, and the Meshy price if any. Put your recommendation first.

## 3. Get the view sheet

Read [sheets.md](sheets.md) for the prompts. Ask for one sheet for each layer: the whole object, then each part that takes its own route. In short:

- **Meshy:** four plain sides (front, left, back, right) on a 2 by 2 sheet, with plants, smoke, glow and separately built parts left out. Meshy takes four pictures at most.
- **Blender:** six cells: front, right, back, top, a corner view and a close-up of the hardest detail. Give the real size in cm in the prompt.

Download the full-size file, then cut and measure it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/concept-to-object/scripts/sheet.py" SHEET --out DIR
```

Then look at the views yourself as sheets.md says. The script cannot see a leg that is drawn near the camera in two opposite views. Show the sheet to the user before you build or spend.

## 4. Build

- **Meshy:** follow [meshy.md](meshy.md): price, yes, run, download the same day, stand it on the floor.
- **Blender:** run `model-kit guide` and follow it, with the sheet beside you. Without model-kit, say so and ask how to continue (see `models:build-models`).
- **Code:** build glass, smoke, plants and glow in the page. Put surface grain in code too when Meshy's texture looks poor next to the picture. That fixed one object without a new run.

Then run `models:break-models`. Use its quick level for a raw Meshy model and the standard level before shipping.

## 5. Show it

Put the object on a plain test page: the real size, the real background, day and evening light. Show it beside the concept picture. When the look fails, ask for the one thing that is wrong, fix that, and show it again. A poor support, texture or plant is usually a repair in Blender or code, not a new paid run.

## 6. Thin everything, once, at the end

Thin only when every object is approved, all in one batch. Meshy models hold 1.1 to 1.6 million triangles and weigh 55 to 70 MB. Until then, a test page may use a throwaway light copy made with the same script.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/break-models/scripts/preflight.py"   # prints "ok Blender <version> at <path>"
B=<that path>
"$B" --background --factory-startup --python "${CLAUDE_PLUGIN_ROOT}/skills/concept-to-object/scripts/thin.py" -- --batch JOBS.json
```

`JOBS.json` is a list like `[{"in": "rock.glb", "out": "web/rock.glb", "triangles": 60000, "size_cm": 22}]`. The numbers are yours to choose.

- The script joins the texture seams before it thins. Thinning without that leaves hairline cracks: 47,813 open edges on one rock.
- It reads each written file back and fails the copy when an open edge is left. Never ship a failed copy. Use `open_ok` only for an opening you can name.
- **How light?** Lower `triangles` until the printed movement reaches about 0.16 mm for each metre between the eye and the object (0.08 mm at half a metre). The eye cannot see less than about twice that.
- A moving machine, or a model with hidden inner faces, needs its own script. `thin.py` refuses bones and shape keys.
- After it passes, look at each light copy beside its original. The numbers do not see a smeared texture.

## Report

For each object: its route and why, credits spent and left, what was checked and what was not, and where the original and the light copy are. Say when the model files are in no repository or backup.

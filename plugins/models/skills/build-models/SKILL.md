---
name: build-models
description: Use when asked to make, build or generate a 3D model, prop, furniture, character or .glb/.blend asset, or a solid 3D object for a web page. Asks first whether to build it in Blender through model-kit or in code from real photos. Not for 2D art or checking a model (use models:break-models).
---

# Build 3D models: ask first

Any request to make a 3D model starts with one question. Ask it before writing any Blender or three.js code.

## 1. Ask

Use AskUserQuestion, one question. Recommend by where the piece will live, not by how simple it looks:

- **Question:** "Build this in Blender through model-kit?"
- **"Yes, use model-kit":** Blender builds the piece, and model-kit's gate checks it against real-world rules. Put it first, marked (Recommended), when the piece is for a game, needs a rig or must be a model file.
- **"No, build it in code":** the page draws it, with no model file to download. Put it first, marked (Recommended), when the piece is for a web page.
- **"No, another way":** say what way.

Skip the question only when the user already said how to build it in this request ("in Blender", "with model-kit", "in code", "hand-write the three.js"). Do not ask again this session for the same kind of request.

## 2. Blender

1. Run `command -v model-kit`. When it prints nothing, say model-kit is not installed here, name the install repo https://github.com/bnhoang2k/model-kit, and ask how to continue. Do not fall back to another method on your own.
2. Run `model-kit guide` and follow the steps it prints, in order. Do not paraphrase them from memory; the guide changes with the kit.
3. Before showing the finished piece, run `models:break-models` on it (and `models:break-scene` when it sits in a room).

## 3. In code

The method is the same for a tin can and a tree. Do not store finished objects in this skill or in a kit. Keep a short log of steps 1, 2 and 4 beside the piece.

1. **See real photos.** Find 2 or 3 photos of the real object on public pages, open them in a browser tool and look at the pixels. A search result, a caption or your memory is not a photo. Check that the tool can open the site: `clippings-design`'s `inspect.mjs` refuses Wikimedia Commons. Only look; do not download or ship the photos. Find the real sizes too. **When no photo can be seen, stop and say so.** For something that does not exist, use the user's concept picture.
2. **List what makes it look real.** Write 6 to 10 details from the photos: shape, edges, joins, wear, and how light moves over it. Give each a size or proportion.
3. **Build it from the list,** true to the real sizes. Use solid shapes, real light and real shadows. Draw textures in code.
4. **Compare.** Render it at the photo's angle and in similar light, then look at the render and the photo one after the other. First ask: "Would this look real next to the photo?" If not, and the cause is the method (flat shapes, no shadows, one plain color), change the method instead of polishing. Otherwise name the single worst difference, fix it and compare again. Stop after about 6 renders.
5. **Check.** From the front and the side, nothing floats, overlaps or leaves a gap, and the proportions match the real sizes. On a page, measure the download size, the time until it shows and the frame rate, on a phone too when phones will see it. When it is too heavy, compare it with a model file and keep the lighter one. Say what you did not measure.

Then show the user the render next to a link to the photo, and name what is still weak. **The user decides whether it looks real.** Do not call the look done before they answer.

## 4. Another way

Build it the way the user chose.

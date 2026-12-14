# The Meshy run

Meshy turns up to four pictures into one solid textured model. These commands made six models on 2026-12-14. Read `create --help` first when the tool's version has changed. If the `meshy-3d-agent` plugin is installed, its own skill is the better source for sign-in and options.

```bash
M() { npm exec --yes --package=meshy-cli@0.4.0 -- meshy "$@" --output-schema v1 --format json --no-update-check; }
M auth status
M balance
```

1. **Ask.** A model with colour cost 30 credits on 2026-12-14. Read the price again, then ask: "Make the rock in Meshy? 30 credits, 293 left." Each run needs its own yes, a second try too.
2. **Submit**, only after the yes. The front picture comes first. A new `--operation-id` is a new run and a new charge. When a submit seems lost, look for the task before you send it again.

   ```bash
   M multi-image-to-3d create --image-urls "$D/front.png,$D/left.png,$D/back.png,$D/right.png" \
     --should-texture true --enable-pbr true --texture-resolution 4k --target-formats glb \
     --data '{"ai_model":"meshy-7.5"}' --async --operation-id rock-1 | tee submit.json
   ```

3. **Wait and download** in the background. The task id is in `submit.json`.

   ```bash
   M multi-image-to-3d wait TASK_ID --timeout 580 --save-json rock.json --workspace .
   M download --task-json rock.json --model-format glb --output rock.glb --workspace .
   ```

   Download at once: the links in the task file stop working after three days. Keep the task id in the notes. Do not commit the task file, because its links are signed.

4. **Keep the original safe.** The files are 55 to 70 MB, too large for most repositories. Agree on a folder that is backed up.
5. **Stand it up.** Meshy puts the zero point in the middle, so the model sinks halfway into the floor. Make a copy that stands on the floor at its real size:

   ```bash
   "$B" --background --factory-startup --python "${CLAUDE_PLUGIN_ROOT}/skills/concept-to-object/scripts/stand.py" -- rock.glb rock-standing.glb --width-cm 22
   ```

6. **Check it.** Run `models:break-models` at its quick level on the standing copy. Put eight angles beside the sheet. Look for an extra leg, a shape that is softer than the picture, and a texture that looks poor close up.

## What Meshy does not do

- Separate parts: everything is one fused piece.
- See-through material: crystals come out solid.
- Light: a glow is added in code.
- Plants, small trees and smoke.
- Crisp small detail: rock and mountains came out softer and smoother than the pictures.
- A light file: expect 1.1 to 1.6 million triangles.

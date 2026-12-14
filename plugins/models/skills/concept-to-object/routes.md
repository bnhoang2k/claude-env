# The route rule against real objects

The rule in SKILL.md step 2 was checked against the objects of one study-room scene. "Kept" means the owner accepted the look. "Built" means it was made and checked, but the owner's verdict is not recorded here.

| Object | Route used | What the rule says | Result |
|---|---|---|---|
| Crystal cluster | Meshy lump, glow in code, stand and base in Blender | Same (questions 5, 3) | Kept |
| Mineral lamp | Meshy with its wooden base, glow in code | Meshy lump, base in Blender | Kept. The base could stay because nothing fits onto it |
| Floating stone island | Bare rock in Meshy, plants and float in code, base in Blender | Same (5, 1, 4) | Kept |
| Driftwood with stones | All in Meshy at first | Wood and stones in Meshy, slab in Blender, moss in code | The slab was rejected. Rebuilt the way the rule says, then kept |
| Incense landscape | Tray, mountains and sand in Meshy; pavilion in Blender; leaves, moss and smoke in code | Same, but the tray in Blender | Kept, after the stone grain was redone in code |
| Mechanical bird | Blender, many pieces | Same (2) | Built. One fused Meshy piece could not move |
| Vase, clock, woven box, books, picture frames | Blender | Same (4) | Vase, clock, box and books kept; frames still open |
| Sand frame, prism mobile | Blender frame, sand and glass in code | Same (2, 1) | Built; the prism mobile is kept |
| Bottled cloud, aurora lantern, bubble glass | Glass and contents in code, plain parts in Blender | Same (1, 4) | Kept |
| Wind chime, bonsai, trailing plant | Ready-made models | Ready model first | To test |

## What the test changed

A first version of the rule said "a part that must move, glow or be see-through is made apart, in Blender or code". Two things were wrong with it:

- **Glow.** It would have kept the crystal and the mineral lamp out of Meshy, and both were accepted. Glow counts only when a part lights apart from its neighbour.
- **Plants and smoke** had no route.

## Not tested

- Cloth (a woven wall hanging, cushions). It is irregular, but flat or filled, and its size matters, so try Blender first.
- Animals and people in Meshy.
- A second Meshy run on the same pictures. How much two runs differ is unknown.

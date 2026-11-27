# Flowmap Brush for Maya

Comb fur direction and paint fur length straight into a mesh's vertex colors, for a fur shader.

**Maya 2022 / 2023 · Python 3 · no extra libraries**

| Channel | Meaning | Stored value |
| --- | --- | --- |
| Red | Hair direction along U | `du * 0.5 + 0.5` |
| Green | Hair direction along V | `dv * 0.5 + 0.5`, or `-dv * 0.5 + 0.5` with **Flip green** |
| Blue | Fur length | 0–1 |
| Alpha | unused | 1 |

Directions are in the mesh's **UV tangent space** (U = right, V = up in the UV editor), the same encoding as the Warpflow Blender add-on. Colors live in a **per face-vertex** color set named `furFlow`, so corners on either side of a UV seam each get their own correct direction. Everywhere else, all corners of a vertex share one tangent frame (averaged from the faces around it, like the smoothed tangents a shader uses) and one color, so directions blend smoothly across edges.

Decode in the shader: `dir = normalize(rg * 2 - 1)`. `rg = (0.5, 0.5)` means "no direction". Treat the colors as linear data.

## Install

1. Edit `flowmapBrush.mod` if this folder has moved. The path after the version number must point to this folder.
2. Copy `flowmapBrush.mod` into `Documents/maya/modules` (create the folder if needed).
3. Restart Maya, open **Windows → Settings/Preferences → Plug-in Manager**, and load `flowmapBrush.py` (tick Auto load to keep it).
4. A **Flowmap** menu appears in the main menu bar. Choose **Flowmap Brush...**

Without the module file, you can also browse to `plug-ins/flowmapBrush.py` in the Plug-in Manager. The plugin finds its `scripts` folder next to it.

## Use

1. Select a mesh that has UVs.
2. In the Flowmap Brush window, click **Create color set**, or just start painting and it is created for you. New sets start with no direction and the **Default length**.
3. Click **Activate Brush**, then drag on the mesh.

| Control | Comb mode | Length mode |
| --- | --- | --- |
| LMB drag | Turns the hair toward the stroke direction | Add: raises length. Replace: moves length toward **Value** |
| Ctrl + LMB | Same as LMB | Add: lowers length |
| Shift + LMB | Smooths directions | Smooths lengths |
| Ctrl-Z | Undoes the whole stroke | Undoes the whole stroke |

Comb only changes R/G. Length only changes B.

- **Radius** is in world units. The first time the window opens, it starts at 5% of the selected mesh's size.
- **Strength** sets how far each dab turns the hair, or how much each dab changes the length, at the brush center. **Falloff** sets how that fades toward the edge.
- **Front faces only** skips vertices facing away from the camera.
- The brush spreads across the surface from the point you hit. It does not reach through the mesh, so painting one ear doesn't affect the head behind it.
- **Show direction arrows** draws cyan arrows on up to 1,500 faces while the brush is active. The yellow circle is the brush, and the orange line is the current stroke direction.
- **Flip green** stores G as `-V` for shaders that expect it. Toggling it rewrites G on the whole mesh (`G → 1 − G`), so painted directions keep their meaning. It is saved on the shape as the `furFlowFlipGreen` attribute and can be undone.
- **Reset color set...** sets every direction back to neutral and every length to the default.

## Test fur shader

`shaders/furFlowShell.ogsfx` is a shell-fur viewport shader for Maya's **GLSLShader** node. It reads the `furFlow` colors, so you can see the combed fur while you paint. It draws up to 32 shells, and each one is a copy of the surface pushed out along the normal. A stack of up to three noise layers decides where strands grow and how long they are, and each shell leans further along the painted direction.

Setup:

1. Viewport 2.0 with an OpenGL Core Profile renderer (Maya's default on Windows).
2. Load the `glslShader` plugin. Create a **GLSL Shader** material and assign it to the mesh.
3. In its Attribute Editor, set **Shader File** to `shaders/furFlowShell.ogsfx`.
4. In the vertex attributes section, set **Color0** to the `furFlow` color set.
5. Turn on textured display in the viewport (press **6**). Maya draws GLSL shaders only in textured mode; otherwise the mesh shows plain grey.

After editing or regenerating the `.ogsfx` file, click **Reload** next to Shader File, or run `GLSLShader -r yourShader`. Maya caches shaders by path, so setting the same path again keeps the old version.

From Python, steps 2–4 are:

```python
import maya.cmds as cmds
cmds.loadPlugin("glslShader", quiet=True)
sh = cmds.shadingNode("GLSLShader", asShader=True, name="furFlowShell")
sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sh + "SG")
cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader")
cmds.setAttr(sh + ".shader", "D:/_Coding/Maya/VertexColorFlowmap/shaders/furFlowShell.ogsfx", type="string")
cmds.setAttr(sh + ".Color0_Source", "color:furFlow", type="string")
cmds.sets("yourMesh", e=True, forceElement=sg)
```

Parameters:

| Group | Parameter | What it does |
|---|---|---|
| Shape | Shell Count | Number of shells drawn (1–32). More gives smoother strands but is slower. |
| | Fur Length | Fur length in scene units. |
| | Length From Blue | How much the B channel scales the length (0 = ignore B, 1 = B is the length). |
| | Comb Strength | How far strands lean along the painted direction. |
| | Gravity | Pulls strand tips toward world −Y. |
| | Flip Green | Reads G as −V. Leave it off unless the colors were painted with *Flip green*. |
| Strands | Thickness | Strand radius at the root, as a fraction of the noise cell. Used by Strands layers. |
| | Taper | How much strands thin toward the tip. |
| | Jitter | How far strand (and Cells) positions wander from a regular grid. |
| | Length Variation | Random per-strand shortening. |
| Layer 1–3 | Type | Off, Strands (one strand per cell), Fractal (smooth value-noise fBm), Ridged (sharp crests), Cells (distance to the nearest point). |
| | Blend | How the layer combines with the layers above it: Multiply, Add, Subtract, Max, Min, or Replace. The stack starts at 1 (full length). |
| | Scale | Cells per UV unit (strand density for Strands). Rounded to a whole number so the pattern tiles across UV 0–1. Up to 4096. |
| | Octaves, Roughness | Fractal detail: each octave doubles the frequency and multiplies the strength by Roughness. Strands ignore them. |
| | Strength | How much of the layer is blended in. |
| | Levels Low / High | Remaps the layer's value: Low becomes 0 and High becomes 1. Squeeze them together for harder edges or patches. |
| | Invert, Seed | Flip the layer, and pick a different random pattern. |
| Color | Root / Tip Color | Color gradient along the strand. |
| | Color Variation | Random per-strand brightness. |
| | Root Occlusion | Darkens toward the root. |
| Lighting | Light Direction, Ambient | One world-space directional light plus ambient. Maya's scene lights are not used. |
| | Specular, Glossiness | Strand-style (Kajiya-Kay) highlight. |
| Debug | View | Fur, Vertex Color (raw `furFlow` colors), or Noise Pattern (the layer stack as grey: white = full-length strands, black = bare skin). |

The default stack is Strands (Replace) for the strands, then a Fractal layer multiplied at 0.6 to give the fur patchy length variation. For example, to clump strands, add a Cells layer on Multiply at a low scale. For thin streaks, add a Ridged layer on Min.

Every slider has an explicit range; the GLSLShader node otherwise caps any value without one at 1.0, which is why Density used to stop working.

### Bake the noise to a PNG

**Flowmap > Bake Fur Noise...** writes a furFlowShell shader's layer stack to a tileable grayscale PNG over UV 0–1 (256–4096 px, 8- or 16-bit). The image is what the shader's Noise Pattern view shows: white = full-length fur, black = none. It uses the same integer hash as the shader, so the two match pixel for pixel. The default file is `<project>/images/<shader>_noise.png`. Baking is plain Python (Maya 2022/2023 ship no numpy), about 1.5 s at 512 px and 25 s at 2048 px; you can cancel it from the progress bar.

From a script: `from flowmap_brush import fur_bake; fur_bake.bake_node("furFlowShell", "C:/tmp/noise.png", 1024, bits=16)`.

The shader file is generated: ogsfx has no per-pass uniforms, so every shell is its own pass. To change the maximum shell count, edit `MAX_SHELLS` in `tools/make_fur_shader.py` and run `python tools/make_fur_shader.py`.

## Notes and limits

- Faces without UVs, or with collapsed UVs, can't take a direction. A warning shows how many there are.
- The mesh is read once when the brush starts, and read again if its vertex count, UV set or transform changes. If you deform or re-unwrap it in a way that keeps those the same, re-activate the brush.
- Colors are written to the shape directly. On a mesh with construction history (not deformers), Maya can re-evaluate and lose them, and the tool warns about this. Delete non-deformer history before painting. Painting on a skinned mesh has not been tried.
- `furFlow` is set as the current, displayed color set. Maya shows the raw colors; the arrows are easier to read.

## Files

- `plug-ins/flowmapBrush.py`: the plugin, with the viewport display node, the undo command and the menu.
- `scripts/flowmap_brush/frames.py`: UV frame and encoding math in plain Python, with no Maya imports.
- `scripts/flowmap_brush/mesh_cache.py`: reads the mesh and writes the colors.
- `scripts/flowmap_brush/brush.py`: the brush tool (a `draggerContext`).
- `scripts/flowmap_brush/ui.py`: the tool window.
- `scripts/flowmap_brush/fur_noise.py`: the fur noise layers in plain Python. The shader generator and the baker both use it.
- `scripts/flowmap_brush/fur_bake.py`: the Bake Fur Noise window.
- `shaders/furFlowShell.ogsfx`: the test fur shader (generated by `tools/make_fur_shader.py`).
- `tests/test_frames.py`, `tests/test_fur_noise.py`: math and noise tests. Run them with `python tests/test_frames.py` and `python tests/test_fur_noise.py`.

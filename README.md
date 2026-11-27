# Brush Flow

**Comb and paint fur in Maya, and see the fur update while you paint.**

Brush Flow gives you a brush that combs the direction of fur and paints how long it is, straight onto your model. It comes with a fur material, so you see real-looking fur in the viewport as you paint.

![Combing fur with Brush Flow](docs/images/swirl.gif)

Works in **Maya 2022 and 2023**. Nothing else to install.

---

## Contents

1. [Install](#1-install)
2. [Open the brush](#2-open-the-brush)
3. [Add the fur material](#3-add-the-fur-material)
4. [Comb the fur](#4-comb-the-fur)
5. [Smooth](#5-smooth)
6. [Paint fur length](#6-paint-fur-length)
7. [The rest of the brush window](#7-the-rest-of-the-brush-window)
8. [Fur material settings](#8-fur-material-settings)
9. [Debug views](#9-debug-views)
10. [Bake the fur pattern to an image](#10-bake-the-fur-pattern-to-an-image)
11. [Tips and troubleshooting](#11-tips-and-troubleshooting)

---

## 1. Install

1. **Download** Brush Flow. On this page, click the green **Code** button, then **Download ZIP**.
2. **Unzip** it somewhere it can stay, for example `Documents/maya/Brush-Flow`.
   Don't leave it in Downloads: Maya loads the tool from this folder every time it starts.
3. **Open Maya.**
4. **Drag `install.mel`** from the folder into Maya's viewport and let go.
5. A message says **Brush Flow is installed**. Click **OK**.

   ![Install finished](docs/images/install-done.png)

6. A new **Flowmap** menu appears in Maya's top menu bar. It will be there every time you open Maya from now on.

That's it.

> **Moved the folder?** Drag `install.mel` into Maya again from its new place.

<details>
<summary>Install by hand instead</summary>

1. In Maya, open **Windows > Settings/Preferences > Plug-in Manager**.
2. Click **Browse** and pick `plug-ins/flowmapBrush.py` inside the Brush Flow folder.
3. Tick **Loaded** and **Auto load** next to `flowmapBrush.py`.
</details>

---

## 2. Open the brush

Click **Flowmap > Flowmap Brush...**

![The Flowmap menu](docs/images/menu.png)

The brush window opens:

![The brush window](docs/images/window.png)

To paint:

1. **Select your model** (it needs UVs).
2. Click **Activate Brush**.
3. **Drag on the model.**

The yellow circle shows the brush size. To stop painting, pick another tool (for example press **Q**).

---

## 3. Add the fur material

The brush works without it, but the fur material lets you see real fur while you paint. You only set it up once per model.

**Step 1.** Select your model. In the **Rendering** menu set, choose **Lighting/Shading > Assign New Material...**
(You can also right-click and hold on the model and pick **Assign New Material...**)

![Assign New Material](docs/images/mat1-menu.png)

**Step 2.** Type **GLSL** in the search box and click **GLSL Shader**.

![Pick GLSL Shader](docs/images/mat2-assign.png)

**Step 3.** The material's settings open on the right. Click the **folder icon** next to **Shader File**.

![The empty GLSL Shader](docs/images/mat3-ae-empty.png)

**Step 4.** Go into the Brush Flow folder, open the **shaders** folder and pick **furFlowShell.ogsfx**.

![Pick furFlowShell.ogsfx](docs/images/mat4-file.png)

**Step 5.** Scroll down to **Surface Data**. **Right-click** the box next to **Color0** and choose **furFlow**.

![Set Color0 to furFlow](docs/images/mat5-color0.png)

> If **furFlow** isn't in the list yet, click **Create color set** in the brush window first (or paint one stroke), then come back.

**Step 6.** Click in the viewport and press **6** (textured view). The fur appears.

![Fur on the model](docs/images/fur_before.png)

> **The model looks plain grey?** Press **6**. Maya only draws this kind of material in textured view.

---

## 4. Comb the fur

With **Mode** set to **Comb**, drag across the model. The fur turns to point the way you drag.

![Combing](docs/images/comb_fur.gif)

- **Radius**: the brush size. You can also hold **B** and drag left or right in the viewport to resize the brush.
- **Strength**: how strongly each stroke turns the fur. Low strength lets you build up a direction slowly.
- **Falloff**: how softly the brush fades at its edge (Smooth, Linear, or Constant for a hard edge).
- **Ctrl + Z** undoes a whole stroke.

Without the fur material, the model shows the raw colors the brush paints. Turn on **Show direction arrows** to see which way the fur points:

![Combing with direction arrows](docs/images/comb_arrows.gif)

Here's the ball after combing a swirl:

![A combed swirl](docs/images/fur_swirl.png)

---

## 5. Smooth

Hold **Shift** and drag to smooth. It evens out messy or jagged directions where you brush.

![Shift + drag smooths](docs/images/smooth.gif)

In Length mode, Shift + drag smooths the lengths instead.

---

## 6. Paint fur length

Set **Mode** to **Length**. The window shows the length options:

![Length mode](docs/images/window_length.png)

There are three ways to paint length.

### Replace

Drag to set the fur to the length in **Value**. 0 = no fur, 1 = full length. Use a low value to trim fur short, or 0 for a bald patch.

![Replace: trim fur to a set length](docs/images/length_replace.gif)

### Add

Drag to make fur **longer**. Hold **Ctrl** and drag to make it **shorter**. **Flow** sets how fast it grows or shrinks.

![Add mode](docs/images/window_add.png)

![Add: grow fur, Ctrl to shorten](docs/images/length_add.gif)

### Subtract

The opposite of Add: drag to make fur **shorter**. Hold **Ctrl** and drag to make it **longer**. **Flow** works the same way.

Combing never changes length, and painting length never changes the direction.

---

## 7. The rest of the brush window

![The brush window](docs/images/window.png)

| Setting | What it does |
| --- | --- |
| **Symmetry** | Paints both sides at once. Pick **X**, **Y** or **Z** for the axis the model is mirrored across (X for most characters). A second brush circle shows where the mirror side lands, and combing is mirrored too, so fur on the left cheek and the right cheek both point backwards. It uses the model's own axis, so the model's pivot needs to sit on its middle line. |
| **Front faces only** | Only paints the side of the model facing you. Leave it on so you don't paint through to the back. |
| **Default length** | The fur length a model starts with, and what **Reset** goes back to. |
| **Flip green** | Only needed if a game engine or renderer shows your fur pointing the wrong way up or down. Ticking it flips the whole model; the fur in Maya stays the same. Leave it off otherwise. |
| **Show direction arrows** | Draws arrows on the model showing which way the fur points. |
| **Create color set** | Gets the model ready for painting. You can skip it: your first stroke does it for you. |
| **Reset color set...** | Wipes all combing and length on the selected model, after asking first. |

![Reset asks first](docs/images/reset-dialog.png)

---

## 8. Fur material settings

Select the model and open the Attribute Editor (**Ctrl + A**), then click the **GLSLShader** tab. All the fur settings are there. Drag any slider and the fur updates right away.

![Fur settings, top](docs/images/ae-top.png) ![Fur settings, bottom](docs/images/ae-bottom.png)

### Shape

| Setting | What it does |
| --- | --- |
| **Shell Count** | How many layers the fur is drawn with. More looks smoother, fewer is faster. |
| **Fur Length** | How long the fur is overall, in scene units (0.15 = 0.15 cm). A big model needs a bigger number: type it in, the slider only goes to 1. |
| **Length From Blue** | How much your painted length counts. 1 = fully, 0 = ignore it. |
| **Comb Strength** | How far the fur leans the way you combed it. |
| **Gravity** | Makes the fur droop downward. |
| **Flip Green** | Turn on only if you ticked **Flip green** in the brush window. |

| Shell Count | Fur Length |
| --- | --- |
| ![Shell Count](docs/images/p_shells.gif) | ![Fur Length](docs/images/p_furlength.gif) |
| **Comb Strength** | **Gravity** |
| ![Comb Strength](docs/images/p_comb.gif) | ![Gravity](docs/images/p_gravity.gif) |

### Strands

| Setting | What it does |
| --- | --- |
| **Thickness** | How thick each hair is. |
| **Taper** | How much each hair thins toward its tip. |
| **Jitter** | How randomly the hairs are spread out. 0 = a neat grid. |
| **Length Variation** | Makes some hairs randomly shorter than others. |

| Thickness |
| --- |
| ![Thickness](docs/images/p_thickness.gif) |

### Noise Layers 1, 2 and 3

The three noise layers decide **where hair grows and how long each spot is**. Each layer is a pattern, stacked on top of the one before.

| Setting | What it does |
| --- | --- |
| **Type** | The pattern. **Strands**: one hair per spot. **Fractal**: soft cloudy patches. **Ridged**: sharp lines and streaks. **Cells**: round clumps. **Off**: layer not used. |
| **Blend** | How this layer mixes with the layers above it. **Multiply** is the usual choice (it only takes fur away). **Add**, **Subtract**, **Max**, **Min** and **Replace** are there too. |
| **Scale** | How small the pattern is. Higher = more, smaller spots (for Strands: more, finer hairs). |
| **Octaves**, **Roughness** | How much fine detail Fractal and Ridged patterns have. |
| **Strength** | How much this layer shows. 0 = no effect. |
| **Levels Low / High** | Contrast. Move them closer together for harder-edged patches. |
| **Invert** | Flips the pattern. |
| **Seed** | Gives a different random version of the same pattern. |

Out of the box: Layer 1 makes the hairs, Layer 2 makes the fur patchy, Layer 3 is off.

| Noise Layer 2 Strength (patchiness) |
| --- |
| ![Noise Layer 2 Strength](docs/images/p_patchy.gif) |

Ideas: for **clumps**, set Layer 3 to **Cells** on **Multiply** with a low Scale. For **streaks**, set it to **Ridged** on **Min**.

### Color

| Setting | What it does |
| --- | --- |
| **Root Color / Tip Color** | The color at the base and at the end of each hair. |
| **Use Root Map / Use Tip Map** | Tick one to color the base (or the end) of the hairs with an image instead of the flat color. Pick the image in **Root Map** / **Tip Map** just below it. The image follows the model's UVs. |
| **Maps Are sRGB** | Leave this on for normal color images (painted textures, photos). Turn it off only if your map looks too bright and washed out. |
| **Color Variation** | Makes some hairs a little lighter or darker. |
| **Root Occlusion** | Darkens the fur near the skin, for depth. |

### Lighting

| Setting | What it does |
| --- | --- |
| **Light Direction** | Where the fur's light comes from. The fur has its own light; Maya's lights don't affect it. |
| **Ambient** | How bright the fur is in shadow. |
| **Specular**, **Glossiness** | The shine on the hair: how bright, and how tight. |

---

## 9. Debug views

At the bottom of the fur settings, **Debug > View** switches what the model shows:

| **Vertex Color**: the colors you painted | **Noise Pattern**: where hair grows |
| --- | --- |
| ![Vertex Color view](docs/images/debug_vertex.png) | ![Noise Pattern view](docs/images/debug_noise.png) |

In Noise Pattern, white = full-length fur and black = bare skin. Set it back to **Fur** when you're done.

---

## 10. Bake the fur pattern to an image

To use the fur pattern somewhere else (another renderer, a game engine), save it as an image:

1. Click **Flowmap > Bake Fur Noise...**

   ![Bake Fur Noise](docs/images/bake-window.png)

2. **Shader**: pick your fur material.
3. Choose where to save the PNG with the **...** button.
4. **Size**: the image size. Bigger takes longer (about 1 second at 512, about 25 seconds at 2048). Tick **16-bit** for smoother tones.
5. Click **Bake.**

You get a black-and-white image matching the **Noise Pattern** view. It tiles seamlessly:

![A baked noise image](docs/images/baked_noise.png)

---

## 11. Tips and troubleshooting

- **The model is grey, no fur.** Press **6** in the viewport.
- **I see the fur pattern but nothing sticks out.** Your model is big compared to the fur. Fur Length is in scene units, so on a large model the default 0.15 is too short to see. Type a bigger **Fur Length** (try about 5% of the model's size, e.g. 3 for a sphere 60 units across).
- **"Select a mesh to paint."** Click your model to select it, then paint.
- **Nothing happens on some faces.** Those faces have no UVs. Give the model UVs first.
- **My paint vanished.** Delete the model's history before painting (**Edit > Delete by Type > History**). Maya can rebuild a model with history and wipe the colors.
- **Changed the model's shape or UVs?** Click **Activate Brush** again.
- **Moved the Brush Flow folder?** Drag `install.mel` into Maya again.

---

<details>
<summary>For technical readers</summary>

- Colors live in a per face-vertex color set named `furFlow`. Red and green hold the hair direction in UV tangent space (`du * 0.5 + 0.5`, `dv * 0.5 + 0.5`, green = +V up, or −V with Flip green). Blue holds the length (0–1). Decode with `dir = normalize(rg * 2 - 1)` and treat the values as linear.
- The fur material is `shaders/furFlowShell.ogsfx`, generated by `tools/make_fur_shader.py` (one pass per shell, up to 32). After regenerating, click the Reload icon next to Shader File; Maya caches shaders by path.
- The bake uses the same integer hash as the shader (`scripts/flowmap_brush/fur_noise.py`), so they match pixel for pixel. From a script: `from flowmap_brush import fur_bake; fur_bake.bake_node("GLSLShader1", "C:/tmp/noise.png", 1024, bits=16)`.
- `install.mel` runs `tools/install.py`, which writes `Documents/maya/modules/flowmapBrush.mod` pointing at this folder and turns on Auto load.
- Tests: `python tests/test_frames.py` and `python tests/test_fur_noise.py`.
- Not tried yet: painting on skinned meshes.
</details>

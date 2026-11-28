# Brush Flow

**Comb and paint fur in Maya, and see the fur update while you paint.**

Brush Flow gives you a brush that combs the direction of fur and paints how long, how thick and how fine it is, straight onto your model. It comes with a fur material, so you see real-looking fur in the viewport as you paint.

![Combing fur with Brush Flow](docs/images/swirl.gif)

Works in **Maya 2022 and 2023**. Nothing else to install.

---

## Contents

1. [Install](#1-install)
2. [Open the brush](#2-open-the-brush)
3. [Add the fur material](#3-add-the-fur-material)
4. [Comb the fur](#4-comb-the-fur)
5. [Smooth](#5-smooth)
6. [Paint both sides at once](#6-paint-both-sides-at-once)
7. [Paint fur length](#7-paint-fur-length)
8. [Paint fur density](#8-paint-fur-density)
9. [Paint denser, finer fur](#9-paint-denser-finer-fur)
10. [The rest of the brush window](#10-the-rest-of-the-brush-window)
11. [Fur material settings](#11-fur-material-settings)
12. [Debug views](#12-debug-views)
13. [Bake the fur pattern to an image](#13-bake-the-fur-pattern-to-an-image)
14. [Tips and troubleshooting](#14-tips-and-troubleshooting)
15. [Get updates](#15-get-updates)
16. [What's new](#16-whats-new)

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

The window is built top to bottom in the order you use it:

- **The name at the top right** is the model you'll paint. A green dot means it's ready; **Select a mesh** means nothing is selected yet.
- **Start painting** turns the brush on. **Fur material** puts the fur on your model (see [Add the fur material](#3-add-the-fur-material)).
- **The four tiles** pick what you paint: **Comb**, **Length**, **Density** or **Packing**. Each has its own color, and the whole window takes on that color, so you can always tell which one you're in. Only the settings for the chosen tile are shown, with a one-line reminder of what it does.
- **Brush** holds the size, strength, edge and mirror settings.
- **While painting** lists the keys you can hold.
- **Mesh setup** (click it to open) has the rarely needed settings: which color sets to paint into, flipping green, and resetting.

Hover over anything to see what it does. If Maya's window is too short to show it all, scroll the brush window. It remembers its size and place, whether **Mesh setup** is open, and every setting the next time you open it.

To paint:

1. **Select your model** (it needs UVs).
2. Click **Start painting**.
3. **Drag on the model.**

The yellow circle shows the brush size. While the brush is on, its icon shows in Maya's toolbox on the left, in the color of the tile you picked. To stop painting, pick another tool (for example press **Q**).

| While painting | Does |
| --- | --- |
| **Drag** | Paints (comb, length, density or packing, depending on the tile you picked) |
| **Shift + drag** | Smooths |
| **Ctrl + drag** | Swaps Add and Subtract when painting length, density or packing |
| **B + drag** left or right | Makes the brush smaller or bigger |
| **Ctrl + Z** | Undoes a whole stroke |

---

## 3. Add the fur material

The brush works without it, but the fur material lets you see real fur while you paint. You only set it up once per model.

### The quick way

Select your model and click **Fur material** in the brush window. That's it: it creates the fur material, puts it on the model, connects it to your painted colors (and to density and packing, if you've painted any) and switches the viewport to textured view.

Clicking it again on a model that already has the fur material just reconnects it, so it's also the fix when the fur stops following your paint. If you paint density or packing later, click it once more to hook them up.

### By hand

If you'd rather set it up yourself, or you want to know what the button does:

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

> If **furFlow** isn't in the list yet, open **Mesh setup** in the brush window and click **Create flow set** first (or paint one stroke), then come back.
>
> Painting into a different color set (see **Mesh setup** in the brush window)? Pick that set here instead. Changing the **Comb & length**, **Density** or **Packing** set in **Mesh setup** also updates **Color0**, **Color1** or **Color2** on the fur material for you.

**Step 6.** Click in the viewport and press **6** (textured view). The fur appears.

![Fur on the model](docs/images/fur_before.png)

> **The model looks plain grey?** Press **6**. Maya only draws this kind of material in textured view.

---

## 4. Comb the fur

Click the teal **Comb** tile, then drag across the model. The fur turns to point the way you drag.

![Combing](docs/images/comb_fur.gif)

- **Size**: the brush size. You can also hold **B** and drag left or right in the viewport to resize the brush. Type a number in the box for sizes past the end of the slider.
- **Strength**: how strongly each stroke turns the fur. Low strength lets you build up a direction slowly.
- **Falloff**: how softly the brush fades at its edge: **Soft**, **Linear**, or **Hard** for a sharp edge.
- **Ctrl + Z** undoes a whole stroke.

Without the fur material, the model shows the raw colors the brush paints. Turn on **Show direction arrows** to see which way the fur points:

![Combing with direction arrows](docs/images/comb_arrows.gif)

Here's the ball after combing a swirl:

![A combed swirl](docs/images/fur_swirl.png)

---

## 5. Smooth

Hold **Shift** and drag to smooth. It evens out messy or jagged directions where you brush.

![Shift + drag smooths](docs/images/smooth.gif)

In Length mode, Shift + drag smooths the lengths instead. In Density and Packing mode it smooths the density or packing.

---

## 6. Paint both sides at once

Set **Mirror** in the brush window to the axis your model is mirrored across: **X** for most characters and animals (left and right), **Y** for top and bottom, **Z** for front and back.

Now every stroke paints the other side too. A second brush circle shows where the mirror side lands. It works in every mode: Comb, Length, Density, Packing and Shift smoothing.

- **Combing is mirrored.** Comb the left cheek back toward the ear and the right cheek gets combed back toward its ear too.
- **The middle line lies flat.** Where the two brushes meet, like down a spine, the fur points along the middle line instead of to one side.
- **Still one Ctrl + Z.** Undo removes both sides of the stroke.
- **Only one side is painted?** The mirror side only paints where the model actually has surface. On a lopsided model, the parts with no match on the other side only get your side.

Mirror works across the model's own center, not the world's. If the mirror circle lands in the wrong place, see [Tips and troubleshooting](#14-tips-and-troubleshooting).

Set it back to **Off** to paint one side only.

---

## 7. Paint fur length

Click the amber **Length** tile. The window shows the length options:

![Length mode](docs/images/window_length.png)

There are three ways to paint length: click **Add**, **Subtract** or **Replace**.

### Replace

Drag to set the fur to the length in **Target**. 0 = no fur, 1 = full length. Use a low value to trim fur short, or 0 for a bald patch.

![Replace: trim fur to a set length](docs/images/length_replace.gif)

### Add

Drag to make fur **longer**. Hold **Ctrl** and drag to make it **shorter**. **Amount per dab** sets how fast it grows or shrinks.

![Add mode](docs/images/window_add.png)

![Add: grow fur, Ctrl to shorten](docs/images/length_add.gif)

### Subtract

The opposite of Add: drag to make fur **shorter**. Hold **Ctrl** and drag to make it **longer**. **Amount per dab** works the same way.

Combing never changes length, and painting length never changes the direction.

---

## 8. Paint fur density

Density decides **how many hairs grow** in a spot. Length makes every hair shorter; density removes hairs, so the ones that stay keep their full length. Use it for thin fur on the belly, sparse patches, or bald spots.

Click the green **Density** tile. The model turns grey: white = every hair, black = no hair. Your first stroke gets the model ready by itself.

![Density mode](docs/images/window_density.png)

It paints just like length: **Replace** sets the density to **Target** (0 = bare skin, 0.5 = about half the hairs, 1 = all of them). **Add** and **Subtract** grow or thin it by **Amount per dab**, and **Ctrl** flips them. **Shift** smooths, and **Ctrl + Z** undoes a whole stroke.

**Reset to** is what a model starts with. **Reset whole mesh...** sets the whole model back to it, after asking first.

**To see density on the fur**, select the model and click **Fur material** again: it connects density and turns it on. Or do it by hand (once per model):

1. Open the fur material's settings (**Ctrl + A**, **GLSLShader** tab).
2. Under **Surface Data**, **right-click** the box next to **Color1** and choose **furDensity**.
3. Tick **Density > Use Density Map**.

> **Leave Use Density Map off** until Color1 is set, or the fur can disappear.
> **No Color1 in the list?** Click the **Reload** icon next to **Shader File** once, then look again.

![A bald spot, a thin patch and a half-density patch](docs/images/density_fur.png)

Density thins out **Strands** hairs. If none of your noise layers are set to Strands, there are no single hairs to remove, so density fades the fur's height instead.

Combing and length never change density, and painting density never changes them.

---

## 9. Paint denser, finer fur

Packing decides **how fine and tightly packed the hairs are** in a spot. Some places, like the face, need short, dense fur, while one noise setting gives the same hair size everywhere. Where you paint packing, the normal hairs are swapped for a finer grid: with the default **Pack Multiplier** of 2 there are 4 times as many hairs, each half as thick.

Click the violet **Packing** tile. The model turns grey: black = normal hairs, white = fully packed. Your first stroke gets the model ready by itself.

![Packing mode](docs/images/window_packing.png)

It paints just like density: **Replace** sets the packing to **Target** (0 = normal hairs, 0.5 = a mix of both, 1 = only the fine hairs). **Add** and **Subtract** raise or lower it by **Amount per dab**, and **Ctrl** flips them. **Shift** smooths, and **Ctrl + Z** undoes a whole stroke.

**Reset to** is what a model starts with (0 = normal fur everywhere). **Reset whole mesh...** sets the whole model back to it, after asking first.

**To see packing on the fur**, select the model and click **Fur material** again: it connects packing and turns it on. Or do it by hand (once per model):

1. Select the fur material.
2. Under **Surface Data**, **right-click** the box next to **Color2** and choose **furPacking**.
3. Tick **Packing > Use Packing Map**.

**Pack Multiplier** (in the fur material's **Packing** settings) sets how much finer the packed hairs are: 2 = 4 times as many, 3 = 9 times, 4 = 16 times.

Packing only changes **Strands** hairs. Packed fur can still be thinned out with density, and it keeps the length you painted. For short face fur, paint packing and lower the length there too.

---

## 10. The rest of the brush window

![The brush window with Mesh setup open](docs/images/window_setup.png)

| Setting | What it does |
| --- | --- |
| **Comb / Length / Density / Packing** tiles | What a stroke paints. Only the settings for the chosen tile are shown. |
| **Size**, **Strength**, **Falloff** | Brush size, how strong each stroke is, and how soft its edge is. See [Comb the fur](#4-comb-the-fur). |
| **Fur material** | Puts the fur material on the selected model and connects it. See [Add the fur material](#3-add-the-fur-material). |
| **Mirror** | Paints both sides at once (Off, X, Y or Z). See [Paint both sides at once](#6-paint-both-sides-at-once). |
| **Front faces only** | Only paints the side of the model facing you. Leave it on so you don't paint through to the back. |
| **Show direction arrows** (Comb) | Draws arrows on the model showing which way the fur points. |
| **Reset to**, **Reset whole mesh...** (Density, Packing) | What a model starts with for density or packing, and the button that sets the whole model back to it, after asking first. |

Click **Mesh setup** to open the rarely needed settings. The window remembers whether it's open.

| Setting | What it does |
| --- | --- |
| **Comb & length** | Which of the model's color sets Comb and Length paint into. The list shows every color set already on the model. **furFlow (new)** means the set doesn't exist yet and your first stroke creates it. The fur material's **Color0** follows your pick. |
| **Density** | Which color set Density paints into. The fur material's **Color1** follows it. It can't be the same set as Comb & length. |
| **Packing** | Which color set Packing paints into. The fur material's **Color2** follows it. It can't be the same set as the other two. |
| **Default length** | The fur length a model starts with, and what **Reset comb & length...** goes back to. |
| **Flip green channel** | Only needed if a game engine or renderer shows your fur pointing the wrong way up or down. Ticking it flips the whole model; the fur in Maya stays the same. Leave it off otherwise. |
| **Create flow set** | Gets the model ready for painting. You can skip it: your first stroke does it for you. |
| **Reset comb & length...** | Wipes all combing and length on the selected model, after asking first. Density and packing are kept (they have their own **Reset whole mesh...** buttons). |

The window remembers its size and place, and every setting, between Maya sessions.

![Reset asks first](docs/images/reset-dialog.png)

---

## 11. Fur material settings

Select the model and open the Attribute Editor (**Ctrl + A**), then click the **GLSLShader** tab. All the fur settings are there. Drag any slider and the fur updates right away.

![Fur settings, top](docs/images/ae-top.png) ![Fur settings, bottom](docs/images/ae-bottom.png)

### Shape

| Setting | What it does |
| --- | --- |
| **Shell Count** | How many layers the fur is drawn with, from 1 to 128. More looks smoother, fewer is faster. |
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

### Density

| Setting | What it does |
| --- | --- |
| **Use Density Map** | Thins the fur where you painted density (see [Paint fur density](#8-paint-fur-density)). Set **Color1** to **furDensity** first. |

### Packing

| Setting | What it does |
| --- | --- |
| **Use Packing Map** | Swaps in finer, more tightly packed hairs where you painted packing (see [Paint denser, finer fur](#9-paint-denser-finer-fur)). Set **Color2** to **furPacking** first. |
| **Pack Multiplier** | How much finer the packed hairs are: 2 = 4 times as many hairs, 3 = 9 times, 4 = 16 times. |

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

## 12. Debug views

At the bottom of the fur settings, **Debug > View** switches what the model shows:

| **Vertex Color**: the colors you painted | **Noise Pattern**: where hair grows |
| --- | --- |
| ![Vertex Color view](docs/images/debug_vertex.png) | ![Noise Pattern view](docs/images/debug_noise.png) |
| **Density**: the density you painted | **Packing**: the packing you painted |
| ![Density view](docs/images/debug_density.png) | |

In Noise Pattern, white = full-length fur and black = bare skin. Painted density and packing show up here too when **Use Density Map** / **Use Packing Map** are on. **Density** shows just the density you painted (white = every hair). **Packing** shows just the packing you painted (white = fully packed). Set it back to **Fur** when you're done.

---

## 13. Bake the fur pattern to an image

To use the fur pattern somewhere else (another renderer, a game engine), save it as an image:

1. Click **Flowmap > Bake Fur Noise...**

   ![Bake Fur Noise](docs/images/bake-window.png)

2. **Shader**: pick your fur material.
3. **Save to**: choose where the PNG goes with the folder button.
4. **Size**: the image size. Bigger takes longer (about 1 second at 512, about 25 seconds at 2048). Tick **16-bit** for smoother tones.
5. Click **Bake.** A progress bar shows while it works; press **Esc** to cancel.

You get a black-and-white image matching the **Noise Pattern** view. It tiles seamlessly:

![A baked noise image](docs/images/baked_noise.png)

**Use painted density / packing** adds the density and packing you painted to the image: tick it and pick the painted model in **Mesh**. The image then fits that model's UVs only and doesn't tile any more. If the model has overlapping UVs, Maya warns you, and where they overlap one of the faces wins.

---

## 14. Tips and troubleshooting

- **The model is grey, no fur.** Press **6** in the viewport.
- **I see the fur pattern but nothing sticks out.** Your model is big compared to the fur. Fur Length is in scene units, so on a large model the default 0.15 is too short to see. Type a bigger **Fur Length** (try about 5% of the model's size, e.g. 3 for a sphere 60 units across).
- **"Select a mesh to paint."** Click your model to select it, then paint.
- **Nothing happens on some faces.** Those faces have no UVs. Give the model UVs first.
- **My paint vanished.** Delete the model's history before painting (**Edit > Delete by Type > History**). Maya can rebuild a model with history and wipe the colors.
- **Changed the model's shape or UVs?** Click **Start painting** again.
- **The mirror circle lands in the wrong place.** Mirror works across the model's own center, and that center isn't on the model's middle line. Move the model so its middle line sits on the world's center line (X = 0 for X mirror), click **Modify > Freeze Transformations**, then click **Start painting** again. After that you can move the model anywhere.
- **B + drag doesn't resize the brush.** Click in the viewport first so Maya isn't typing into a text box, then hold **B** and drag. While the brush is active it takes over the **B** key, so Maya's own B shortcut does nothing until you switch tools.
- **Moved the Brush Flow folder?** Drag `install.mel` into Maya again.

## 15. Get updates

Click **Flowmap > Check for Updates...** at the top of Maya. Brush Flow asks GitHub whether there's a newer version. If there is, it tells you what changed and asks before updating. Click **Update** and it downloads the new files into your Brush Flow folder and reloads itself, so you don't need to restart Maya. An open brush or bake window closes and opens again with the new version.

- Updating clears Maya's undo history, so finish what you want to undo first.
- If it says **Restart Maya**, the new files are already in place; they start working the next time you open Maya.
- If it can't reach GitHub, check your internet connection, or download Brush Flow again from GitHub and drag `install.mel` into Maya.

---

## 16. What's new

All changes, newest first.

- **New look for the brush and bake windows.** Big, easy-to-read controls with little icons and a color for each paint mode. Only the chosen mode's settings are shown, the rarely needed ones sit under **Mesh setup**, and the keys you can hold are listed right in the window. The Flowmap menu and the brush tool got icons too. Some names changed to plainer words: **Activate Brush** is **Start painting**, **Radius** is **Size**, **Flow** is **Amount per dab**, **Value** is **Target**, **Symmetry** is **Mirror**.
- **Packing brush.** A fourth brush mode paints finer, denser hairs in places like the face. See [Paint denser, finer fur](#9-paint-denser-finer-fur).
- **Up to 128 fur shells** (was 32), for smoother long fur.
- **Pick any color set.** The brush window's color set pickers let you paint into any color set already on the model, and the fur material follows your pick.
- **Assign Fur Material button.** One click puts the fur material on the model and connects it. See [Add the fur material](#3-add-the-fur-material).
- **Check for Updates** in the Flowmap menu. See [Get updates](#15-get-updates).
- **Density brush.** Thins out hairs without making them shorter. See [Paint fur density](#8-paint-fur-density).
- **B + drag** resizes the brush, and length has a **Subtract** operation.
- **Symmetry.** Paint both sides of a model at once; the middle line combs along the mirror plane. See [Paint both sides at once](#6-paint-both-sides-at-once).
- **Root and tip color maps.** Color the hairs from images instead of flat colors.
- **Drag-and-drop installer** (`install.mel`) and this step-by-step guide.
- **Layered fur noise** (Strands, Fractal, Ridged, Cells) and **Bake Fur Noise...** to save the pattern as a PNG. Fixed sliders that were stuck at 1.
- **Fur material** (`furFlowShell.ogsfx`) that shows real fur in the viewport while you paint.
- **Smooth directions across face edges**, so there are no hard steps between faces.
- **Fixes for Maya 2023**: plugin loading and painting on the model.
- **First version**: comb fur direction and paint fur length into vertex colors.

---

<details>
<summary>For technical readers</summary>

- Colors live in a per face-vertex color set, `furFlow` unless another set is picked under **Mesh setup > Comb & length** (stored on the shape as the string attribute `furFlowColorSet`; the density pick is `furFlowDensitySet`, the packing pick `furFlowPackingSet`). Picking a set re-reads the brush's cache from it and sets the mesh's furFlowShell `Color0_Source` / `Color1_Source` / `Color2_Source` to `color:<set>`; a picked set that doesn't exist yet is hooked up when the brush creates it. Red and green hold the hair direction in UV tangent space (`du * 0.5 + 0.5`, `dv * 0.5 + 0.5`, green = +V up, or −V with Flip green). Blue holds the length (0–1). Decode with `dir = normalize(rg * 2 - 1)` and treat the values as linear.
- Density lives in a second per face-vertex set, `furDensity`, stored as grey (r = g = b = density, 0–1). The shader reads it on `TEXCOORD1` (Maya 2023 offers no slot for a `COLOR1` stream; it lists this one as Color1, set to `color:furDensity`). A strand is dropped where `fract(strandSeed * 256) >= density`. Using the seed's low bits keeps thinning independent of Length Variation. With no Strands layer, height is multiplied by density instead.
- Packing lives in a third set, `furPacking` (grey, 0–1; pick stored in `furFlowPackingSet`), read on `TEXCOORD2` (listed as Color2). Each Strands layer also evaluates a second strand grid at `Scale * PackMultiplier` with octave 1's seed. A normal strand is kept where `fract(strandSeed * 65536) >= packing`, a fine one shows where its own rank is `< packing`, and the taller one wins. Those are the seed's lowest 8 bits, so the packing rank is independent of the density rank. Both grids keep a fixed scale, so nothing swims while you paint.
- The fur material is `shaders/furFlowShell.ogsfx`, generated by `tools/make_fur_shader.py` (one pass per shell, up to 128). After regenerating, click the Reload icon next to Shader File; Maya caches shaders by path.
- The bake uses the same integer hash as the shader (`scripts/flowmap_brush/fur_noise.py`), so they match pixel for pixel. From a script: `from flowmap_brush import fur_bake; fur_bake.bake_node("GLSLShader1", "C:/tmp/noise.png", 1024, bits=16)`. Add `density_mesh="|pSphere1|pSphereShape1"` to bake that mesh's density and packing (UVs drawn by `uv_raster.py`, faces fan-triangulated).
- Mirror (symmetry, optionVar `flowmapBrush_symmetry`) works in object space (the shape's local X, Y or Z = 0 plane). The mirror dab is centered on the closest surface point to the mirrored hit (`MMeshIntersector`) and skipped if that point is farther than the brush radius. The stroke direction and the front-faces ray are mirrored with it. Where the two dabs overlap, a vertex takes the larger weight and combs toward the weight-mixed sum of both directions.
- B + drag resize: while the tool is active, a Qt application event filter tracks the B key and swallows it (KeyPress and ShortcutOverride) outside text fields, so Maya's own B hotkey doesn't fire. Starting a drag on the mesh changes the radius by the world size of one pixel at the hit, so the circle's edge follows the cursor. Off the mesh, the radius doubles every 150 px. The new radius is saved to the `flowmapBrush_radius` optionVar.
- Check for Updates (`scripts/flowmap_brush/updater.py`): if the install folder is a git clone it fetches `origin/main` and fast-forwards (refusing when tracked files have uncommitted changes). Otherwise it compares the latest commit from the GitHub API with `.brushflow_commit`, downloads the branch zip and overwrites only the files whose content differs (files removed upstream are left alone). Then it flushes undo, unloads the plugin, drops the `flowmap_brush` modules, loads the plugin again and reloads any `furFlowShell.ogsfx` GLSLShader nodes.
- Fur material button (`scripts/flowmap_brush/fur_material.py`): loads `glslShader`, makes sure `furFlow` exists, creates a GLSLShader + shading group with `.shader` set to this folder's `shaders/furFlowShell.ogsfx` and assigns it (or reuses the furFlowShell node already on the mesh), turns on textured display in every model panel, then sets `Color0_Source` to the mesh's flow set and, if the mesh has its density set, `Color1_Source` to that + Use Density Map, and likewise `Color2_Source` + Use Packing Map for its packing set. GLSLShader only creates the `_Source` attributes after the effect has drawn, so that last step refreshes and retries on idle.
- Windows: the brush window (`ui.py`) and bake window (`fur_bake.py`) are PySide widgets (PySide2 or 6 through `qt.py`), styled by `theme.py` (stylesheet plus Card, SliderRow, Segmented, MeshChip and Collapsible widgets). The line icons are SVGs in `icons/` drawn with `currentColor`; `icons.py` holds the palette (one accent per mode) and writes recolored copies to `%TEMP%/brushflow_icons` for the Flowmap menu items and the tool's toolbox icon (`draggerContext image1`). The window keeps its geometry in the `flowmapBrush_ui_geometry` optionVar and the Mesh setup state in `flowmapBrush_ui_setup_open`. The updater closes and reopens both windows through `ui.close()` / `is_open()` and `fur_bake.close()` / `is_open()`.
- `install.mel` runs `tools/install.py`, which writes `Documents/maya/modules/flowmapBrush.mod` pointing at this folder and turns on Auto load.
- Tests: `python tests/test_frames.py`, `python tests/test_fur_noise.py` and `python tests/test_uv_raster.py`.
- Not tried yet: painting on skinned meshes.
</details>

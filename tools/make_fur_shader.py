"""Write shaders/furFlowShell.ogsfx: a shell-fur viewport shader for Maya's GLSLShader.

ogsfx has no per-pass uniforms, so each shell is its own pass with a constant
SHELL_INDEX block in front of the shared vertex shader. The noise layers, their
names and defaults come from scripts/flowmap_brush/fur_noise.py, which is also the
baker, so the viewport and baked textures match.

    python tools/make_fur_shader.py

Every float/int slider gets an explicit UIMin and UIMax: Maya's GLSLShader sets a
hard maximum of 1.0 on any parameter that has no UIMax.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from flowmap_brush import fur_noise  # noqa: E402

MAX_SHELLS = 128
OUT = os.path.join(ROOT, "shaders", "furFlowShell.ogsfx")

_order = [0]


def _num(x):
    return ("%.6f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def uniform(kind, name, label, group, default, lo=None, hi=None, soft_hi=None, step=None, fields=None, widget=None):
    """One annotated uniform. Numbers always get UIMin and UIMax (see module doc)."""
    _order[0] += 1
    ann = ['string UIName = "%s";' % label, 'string UIGroup = "%s";' % group, "int UIOrder = %d;" % _order[0]]
    if fields:
        ann.append('string UIFieldNames = "%s";' % ":".join(fields))
    if widget:
        ann.append('string UIWidget = "%s";' % widget)
    elif kind in ("float", "int") and not fields:
        ann.append('string UIWidget = "Slider";')
    if lo is not None:
        ann.append("float UIMin = %s;" % _num(float(lo)))
    if hi is not None:
        ann.append("float UIMax = %s;" % _num(float(hi)))
    if soft_hi is not None:
        ann.append("float UISoftMax = %s;" % _num(float(soft_hi)))
    if step is not None:
        ann.append("float UIStep = %s;" % _num(float(step)))
    if kind == "bool":
        value = "true" if default else "false"
    elif kind == "vec3":
        value = "{%s}" % ", ".join(_num(float(c)) for c in default)
    elif kind == "int":
        value = str(int(default))
    else:
        value = _num(float(default)) if "." in _num(float(default)) else _num(float(default)) + ".0"
    return "uniform %s %s\n<\n\t%s\n> = %s;\n" % (kind, name, "\n\t".join(ann), value)


def texture(name, label, group):
    """A 2D texture slot (FilePicker in the Attribute Editor) plus its repeating sampler."""
    _order[0] += 1
    return (
        "uniform texture2D %(n)s\n<\n"
        "\tstring ResourceName = \"\";\n"
        "\tstring ResourceType = \"2D\";\n"
        "\tstring UIName = \"%(l)s\";\n"
        "\tstring UIWidget = \"FilePicker\";\n"
        "\tstring UIGroup = \"%(g)s\";\n"
        "\tint UIOrder = %(o)d;\n>;\n\n"
        "uniform sampler2D %(n)sSampler = sampler_state\n{\n"
        "\tTexture = <%(n)s>;\n"
        "\tTEXTURE_MIN_FILTER = LINEAR;\n"
        "\tTEXTURE_MAG_FILTER = LINEAR;\n"
        "\tTEXTURE_WRAP_S = REPEAT;\n"
        "\tTEXTURE_WRAP_T = REPEAT;\n"
        "};\n" % {"n": name, "l": label, "g": group, "o": _order[0]})


def uniforms():
    s = fur_noise.STRAND_DEFAULTS
    out = ["// ------------------------------------------------------------------ shape\n"]
    out.append(uniform("float", "ShellCount", "Shell Count", "Shape", 24.0, 1, MAX_SHELLS, step=1))
    out.append(uniform("float", "FurLength", "Fur Length", "Shape", 0.15, 0, 1000, soft_hi=1, step=0.01))
    out.append(uniform("float", "LengthFromBlue", "Length From Blue", "Shape", 1.0, 0, 1, step=0.01))
    out.append(uniform("float", "CombStrength", "Comb Strength", "Shape", 1.0, 0, 10, soft_hi=3, step=0.01))
    out.append(uniform("float", "Gravity", "Gravity", "Shape", 0.0, 0, 10, soft_hi=2, step=0.01))
    out.append(uniform("bool", "FlipGreen", "Flip Green", "Shape", False))

    out.append("\n// ------------------------------------------------------------------ density (furDensity on Color1)\n")
    out.append(uniform("bool", "UseDensityMap", "Use Density Map", "Density", False))

    out.append("\n// ------------------------------------------------------------------ packing (furPacking on Color2)\n")
    out.append(uniform("bool", "UsePackingMap", "Use Packing Map", "Packing", False))
    out.append(uniform("int", "PackMultiplier", "Pack Multiplier", "Packing", fur_noise.PACK_DEFAULTS["PackMultiplier"],
                       2, fur_noise.PACK_MULTIPLIER_MAX, step=1))

    out.append("\n// ------------------------------------------------------------------ strands (all Strands/Cells layers)\n")
    out.append(uniform("float", "Thickness", "Thickness", "Strands", s["Thickness"], 0, 1, step=0.01))
    out.append(uniform("float", "Taper", "Taper", "Strands", s["Taper"], 0, 1, step=0.01))
    out.append(uniform("float", "Jitter", "Jitter", "Strands", s["Jitter"], 0, 1, step=0.01))
    out.append(uniform("float", "LengthVariation", "Length Variation", "Strands", s["LengthVariation"], 0, 1, step=0.01))

    for i, d in enumerate(fur_noise.LAYER_DEFAULTS):
        n = i + 1
        g = "Noise Layer %d" % n
        p = "L%d" % n
        out.append("\n// ------------------------------------------------------------------ noise layer %d\n" % n)
        out.append(uniform("int", p + "Type", "Type", g, d["Type"], 0, len(fur_noise.LAYER_TYPES) - 1, fields=fur_noise.LAYER_TYPES))
        out.append(uniform("int", p + "Blend", "Blend", g, d["Blend"], 0, len(fur_noise.BLEND_MODES) - 1, fields=fur_noise.BLEND_MODES))
        out.append(uniform("float", p + "Scale", "Scale (tiles per UV)", g, d["Scale"], 1, 4096, soft_hi=400, step=1))
        out.append(uniform("int", p + "Octaves", "Octaves", g, d["Octaves"], 1, 8, step=1))
        out.append(uniform("float", p + "Roughness", "Roughness", g, d["Roughness"], 0, 1, step=0.01))
        out.append(uniform("float", p + "Strength", "Strength", g, d["Strength"], 0, 1, step=0.01))
        out.append(uniform("float", p + "Low", "Levels Low", g, d["Low"], 0, 1, step=0.01))
        out.append(uniform("float", p + "High", "Levels High", g, d["High"], 0, 1, step=0.01))
        out.append(uniform("bool", p + "Invert", "Invert", g, d["Invert"]))
        out.append(uniform("int", p + "Seed", "Seed", g, d["Seed"], 0, 9999, step=1))

    out.append("\n// ------------------------------------------------------------------ color\n")
    out.append(uniform("vec3", "RootColor", "Root Color", "Color", (0.18, 0.11, 0.06), widget="ColorPicker"))
    out.append(uniform("bool", "UseRootMap", "Use Root Map", "Color", False))
    out.append(texture("RootMap", "Root Map", "Color"))
    out.append(uniform("vec3", "TipColor", "Tip Color", "Color", (0.85, 0.65, 0.42), widget="ColorPicker"))
    out.append(uniform("bool", "UseTipMap", "Use Tip Map", "Color", False))
    out.append(texture("TipMap", "Tip Map", "Color"))
    out.append(uniform("bool", "MapsAreSRGB", "Maps Are sRGB", "Color", True))
    out.append(uniform("float", "ColorVariation", "Color Variation", "Color", 0.25, 0, 1, step=0.01))
    out.append(uniform("float", "RootOcclusion", "Root Occlusion", "Color", 0.6, 0, 1, step=0.01))

    out.append("\n// ------------------------------------------------------------------ lighting\n")
    out.append(uniform("vec3", "LightDirection", "Light Direction", "Lighting", (0.4, 1.0, 0.6)))
    out.append(uniform("float", "Ambient", "Ambient", "Lighting", 0.3, 0, 1, step=0.01))
    out.append(uniform("float", "Specular", "Specular", "Lighting", 0.25, 0, 10, soft_hi=1, step=0.01))
    out.append(uniform("float", "Glossiness", "Glossiness", "Lighting", 60.0, 1, 1000, soft_hi=200, step=1))

    out.append("\n// ------------------------------------------------------------------ debug\n")
    views = ["Fur", "Vertex Color", "Noise Pattern", "Density", "Packing"]
    out.append(uniform("int", "DebugView", "View", "Debug", 0, 0, len(views) - 1, fields=views))
    return "\n".join(out)


HEADER = r"""#version 410
// Fur Flow Shell -- shell fur for Maya Viewport 2.0 (GLSLShader, OpenGL Core Profile).
// Reads the furFlow vertex colors painted with the Flowmap Brush:
//   R, G = hair direction in UV tangent space (0.5 = none), B = fur length (0..1).
// and, optionally, the furDensity set painted in Density mode (1 = every strand,
// 0 = bare skin): set the Color1 stream to "color:furDensity" and tick Use Density Map;
// and the furPacking set painted in Packing mode (1 = Pack Multiplier^2 times as many,
// thinner strands): set the Color2 stream to "color:furPacking" and tick Use Packing Map.
// Hook-up: on the GLSLShader node, set the Color0 vertex stream to the furFlow color set,
// and show the viewport in textured mode (6) -- Maya draws GLSL shaders only there.
// GENERATED by tools/make_fur_shader.py (MAX_SHELLS = %(max)d) -- edit that script, not this file.
// The noise matches scripts/flowmap_brush/fur_noise.py, which bakes it to a PNG.

// ------------------------------------------------------------------ matrices
uniform mat4 gWorld : World < string UIWidget = "None"; >;
uniform mat4 gViewPrj : ViewProjection < string UIWidget = "None"; >;
uniform mat4 gViewI : ViewInverse < string UIWidget = "None"; >;

"""

BODY = r"""
// ------------------------------------------------------------------ streams
attribute APPDATA
{
	vec3 inPosition : POSITION;
	vec3 inNormal : NORMAL;
	vec2 inUV : TEXCOORD0;
	vec3 inTangent : TANGENT;
	vec3 inBinormal : BINORMAL;
	vec4 inColor : COLOR0;
	// TEXCOORD1, not COLOR1: Maya 2023 never offers a stream slot for COLOR1, but shows
	// this one as "Color1" in Surface Data, where it can take a color set.
	vec4 inDensity : TEXCOORD1;
	vec4 inPacking : TEXCOORD2;
};

attribute V2F
{
	vec3 WorldNormal : NORMAL;
	vec3 WorldPos : TEXCOORD0;
	vec2 UV : TEXCOORD1;
	vec3 Comb : TEXCOORD2;
	vec4 Flow : TEXCOORD3;
	vec2 HeightLen : TEXCOORD4;
	float Density : TEXCOORD5;
	float Packing : TEXCOORD6;
};

attribute PIXELOUT
{
	vec4 outColor : COLOR0;
};

// ------------------------------------------------------------------ noise (mirrors fur_noise.py)
GLSLShader Noise
{
	uvec2 pcg2d(uvec2 v)
	{
		v = v * 1664525u + 1013904223u;
		v.x += v.y * 1664525u;
		v.y += v.x * 1664525u;
		v = v ^ (v >> 16u);
		v.x += v.y * 1664525u;
		v.y += v.x * 1664525u;
		v = v ^ (v >> 16u);
		return v;
	}

	float toUnit(uint h)
	{
		return float(h >> 8u) / 16777216.0;
	}

	uvec2 cellHash(ivec2 c, uint seed)
	{
		return pcg2d(uvec2(c) + uvec2(seed * 747796405u, seed * 2891336453u));
	}

	uint layerSeed(int layer, int octave, int seed)
	{
		return uint(seed) * 131u + uint(octave) * 7u + uint(layer) * 1009u;
	}

	ivec2 wrapCell(ivec2 c, int n)
	{
		return ((c % n) + n) % n;
	}

	// Distance to the nearest jittered cell point (tiling with period n).
	float nearestPoint(vec2 x, int n, uint seed, out float strandSeed)
	{
		vec2 i = floor(x);
		vec2 f = x - i;
		ivec2 ic = ivec2(i);
		float best = 10.0;
		strandSeed = 0.0;
		for (int dy = -1; dy <= 1; dy++)
		{
			for (int dx = -1; dx <= 1; dx++)
			{
				uvec2 h = cellHash(wrapCell(ic + ivec2(dx, dy), n), seed);
				vec2 j = 0.5 + (vec2(toUnit(h.x), toUnit(h.y)) - 0.5) * Jitter;
				float d = length(f - (vec2(float(dx), float(dy)) + j));
				if (d < best)
				{
					best = d;
					strandSeed = toUnit(h.x ^ h.y);
				}
			}
		}
		return best;
	}

	float valueNoise(vec2 x, int n, uint seed)
	{
		vec2 i = floor(x);
		vec2 f = x - i;
		ivec2 ic = ivec2(i);
		vec2 u = f * f * (3.0 - 2.0 * f);
		float a = toUnit(cellHash(wrapCell(ic, n), seed).x);
		float b = toUnit(cellHash(wrapCell(ic + ivec2(1, 0), n), seed).x);
		float c = toUnit(cellHash(wrapCell(ic + ivec2(0, 1), n), seed).x);
		float d = toUnit(cellHash(wrapCell(ic + ivec2(1, 1), n), seed).x);
		float top = a + (b - a) * u.x;
		float bottom = c + (d - c) * u.x;
		return top + (bottom - top) * u.y;
	}

	float strandValue(float d, float s)
	{
		float r = max(Thickness, 1e-4);
		float inside = d <= r ? 1.0 : 0.0;
		float cone = clamp(1.0 - d / r, 0.0, 1.0);
		return mix(inside, cone, Taper) * (1.0 - LengthVariation * s);
	}

	// Packing rank: the lowest 8 bits of the seed, unrelated to the density rank.
	float packRank(float s)
	{
		return fract(s * 65536.0);
	}

	// Painted packing fades the normal strands into a grid PackMultiplier times finer
	// (octave 1's seed): a normal strand stays where packRank >= packing, a fine one
	// shows where packRank < packing, and the taller one wins.
	float packStrands(int index, int n0, int seed, float packing, float val, inout float strandSeed, vec2 uv)
	{
		int n = n0 * clamp(PackMultiplier, 1, %(pack_max)d);
		float s;
		float d = nearestPoint(uv * float(n), n, layerSeed(index, 1, seed), s);
		float fine = packRank(s) < packing ? strandValue(d, s) : 0.0;
		if (packRank(strandSeed) < packing)
			val = 0.0;
		if (fine > val)
		{
			strandSeed = s;
			return fine;
		}
		return val;
	}

	// type: 1 Strands, 2 Fractal, 3 Ridged, 4 Cells
	float layerValue(int index, int type, float scale, int octaves, float rough, float low, float high,
	                 bool invert, int seed, float packing, inout float strandSeed, vec2 uv)
	{
		int n0 = max(1, int(floor(scale + 0.5)));
		float val = 0.0;
		if (type == 1)
		{
			float s;
			float d = nearestPoint(uv * float(n0), n0, layerSeed(index, 0, seed), s);
			strandSeed = s;
			val = strandValue(d, s);
			if (packing > 0.0)
				val = packStrands(index, n0, seed, packing, val, strandSeed, uv);
		}
		else
		{
			int count = clamp(octaves, 1, 8);
			float total = 0.0;
			float norm = 0.0;
			float amp = 1.0;
			for (int o = 0; o < 8; o++)
			{
				if (o >= count)
					break;
				int n = n0 << o;
				vec2 x = uv * float(n);
				uint sd = layerSeed(index, o, seed);
				float nv;
				if (type == 4)
				{
					float s;
					nv = clamp(1.0 - nearestPoint(x, n, sd, s), 0.0, 1.0);
				}
				else
				{
					nv = valueNoise(x, n, sd);
					if (type == 3)
					{
						nv = 1.0 - abs(2.0 * nv - 1.0);
						nv *= nv;
					}
				}
				total += amp * nv;
				norm += amp;
				amp *= rough;
			}
			val = norm > 0.0 ? total / norm : 0.0;
		}
		val = clamp((val - low) / max(high - low, 1e-4), 0.0, 1.0);
		if (invert)
			val = 1.0 - val;
		return val;
	}

	// mode: 0 Multiply, 1 Add, 2 Subtract, 3 Max, 4 Min, 5 Replace
	float blendLayer(float acc, float val, int mode, float s)
	{
		if (mode == 0) return acc * (1.0 + (val - 1.0) * s);
		if (mode == 1) return acc + val * s;
		if (mode == 2) return acc - val * s;
		if (mode == 3) return acc + (max(acc, val) - acc) * s;
		if (mode == 4) return acc + (min(acc, val) - acc) * s;
		return acc + (val - acc) * s;
	}

	// Strand length 0..1 at this UV (the fur "height" pattern).
	// Maya treats shader output as linear light and applies the view transform, while
	// image files are decoded from sRGB first. Debug views go through the same decode so
	// they look like the baked PNG / the raw vertex colors would on screen.
	vec3 srgbToLinear(vec3 c)
	{
		c = clamp(c, 0.0, 1.0);
		return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));
	}

	float furHeight(vec2 uv, float packing, out float strandSeed, out bool hasStrands)
	{
		packing = clamp(packing, 0.0, 1.0);
		float acc = 1.0;
		strandSeed = 0.5;
		hasStrands = L1Type == 1 || L2Type == 1 || L3Type == 1;
%(layer_calls)s
		return clamp(acc, 0.0, 1.0);
	}

	// Painted density thins the strands: each strand has a random rank (the low bits of
	// its seed, so it doesn't follow Length Variation) and is dropped where rank >= density.
	// Without a Strands layer there are no strands to drop, so the height fades instead.
	float applyDensity(float height, float strandSeed, bool hasStrands, float density)
	{
		density = clamp(density, 0.0, 1.0);
		if (!hasStrands)
			return height * density;
		return fract(strandSeed * 256.0) < density ? height : 0.0;
	}
}

GLSLShader VS
{
	void main()
	{
		vec3 N = normalize(mat3(gWorld) * inNormal);
		vec3 T = normalize(mat3(gWorld) * inTangent);
		vec3 B = normalize(mat3(gWorld) * inBinormal);

		vec2 duv = inColor.rg * 2.0 - 1.0;
		if (FlipGreen)
			duv.y = -duv.y;
		vec3 comb = T * duv.x + B * duv.y;
		comb -= N * dot(comb, N);

		float len = FurLength * mix(1.0, inColor.b, LengthFromBlue);
		float h = SHELL_INDEX / max(ShellCount, 1.0);

		vec3 P = (gWorld * vec4(inPosition, 1.0)).xyz;
		P += len * (N * h + comb * (CombStrength * h * h) + vec3(0.0, -1.0, 0.0) * (Gravity * h * h));

		VS_OUT.WorldNormal = N;
		VS_OUT.WorldPos = P;
		VS_OUT.UV = inUV;
		VS_OUT.Comb = comb;
		VS_OUT.Flow = inColor;
		VS_OUT.HeightLen = vec2(h, len);
		VS_OUT.Density = UseDensityMap ? inDensity.r : 1.0;
		VS_OUT.Packing = UsePackingMap ? inPacking.r : 0.0;

		bool unused = SHELL_INDEX > ShellCount + 0.5 || (DebugView != 0 && SHELL_INDEX > 0.5);
		if (unused)
			gl_Position = vec4(0.0, 0.0, -2.0, 1.0);   // degenerate: drawn as nothing
		else
			gl_Position = gViewPrj * vec4(P, 1.0);
	}
}

GLSLShader FS
{
	void main()
	{
		if (DebugView == 1)
		{
			outColor = vec4(srgbToLinear(PS_IN.Flow.rgb), 1.0);
			return;
		}

		float h = PS_IN.HeightLen.x;
		float len = PS_IN.HeightLen.y;
		if (DebugView == 3)
		{
			outColor = vec4(srgbToLinear(vec3(clamp(PS_IN.Density, 0.0, 1.0))), 1.0);
			return;
		}
		if (DebugView == 4)
		{
			outColor = vec4(srgbToLinear(vec3(clamp(PS_IN.Packing, 0.0, 1.0))), 1.0);
			return;
		}

		float strandSeed;
		bool hasStrands;
		float height = furHeight(PS_IN.UV, PS_IN.Packing, strandSeed, hasStrands);
		height = applyDensity(height, strandSeed, hasStrands, PS_IN.Density);

		if (DebugView == 2)
		{
			outColor = vec4(srgbToLinear(vec3(height)), 1.0);
			return;
		}

		if (h > 0.0)
		{
			if (len <= 1e-5 || h > height)
				discard;
		}

		// Maps use Maya's UV convention (V flipped, like the Uber shader) and replace their color.
		vec2 mapUV = vec2(PS_IN.UV.x, 1.0 - PS_IN.UV.y);
		vec3 rootColor = RootColor;
		vec3 tipColor = TipColor;
		if (UseRootMap)
		{
			rootColor = texture(RootMapSampler, mapUV).rgb;
			if (MapsAreSRGB)
				rootColor = srgbToLinear(rootColor);
		}
		if (UseTipMap)
		{
			tipColor = texture(TipMapSampler, mapUV).rgb;
			if (MapsAreSRGB)
				tipColor = srgbToLinear(tipColor);
		}
		vec3 color = mix(rootColor, tipColor, h);
		color *= mix(1.0, 0.5 + strandSeed, ColorVariation);
		color *= 1.0 - RootOcclusion * (1.0 - h);

		vec3 N = normalize(PS_IN.WorldNormal);
		vec3 L = normalize(LightDirection);
		vec3 V = normalize(gViewI[3].xyz - PS_IN.WorldPos);
		vec3 strand = normalize(N + PS_IN.Comb * CombStrength * 2.0 * h + 1e-4);
		float diffuse = clamp((dot(N, L) + 0.5) / 1.5, 0.0, 1.0);
		vec3 H = normalize(L + V);
		float th = dot(strand, H);
		float spec = pow(sqrt(max(0.0, 1.0 - th * th)), Glossiness) * Specular * h;

		outColor = vec4(color * (Ambient + (1.0 - Ambient) * diffuse) + vec3(spec), 1.0);
	}
}

// ------------------------------------------------------------------ shells (one pass each)
"""


def layer_calls():
    lines = []
    for i in range(fur_noise.NUM_LAYERS):
        p = "L%d" % (i + 1)
        lines.append(
            "\t\tif ({p}Type != 0)\n"
            "\t\t\tacc = blendLayer(acc, layerValue({i}, {p}Type, {p}Scale, {p}Octaves, {p}Roughness, {p}Low, {p}High,\n"
            "\t\t\t                                 {p}Invert, {p}Seed, packing, strandSeed, uv), {p}Blend, {p}Strength);".format(p=p, i=i))
    return "\n".join(lines)


def main():
    parts = [HEADER % {"max": MAX_SHELLS}, uniforms(), BODY.replace("%(layer_calls)s", layer_calls())
                                    .replace("%(pack_max)d", str(fur_noise.PACK_MULTIPLIER_MAX))]
    for i in range(MAX_SHELLS + 1):
        parts.append("GLSLShader Shell%02d { const float SHELL_INDEX = %d.0; }\n" % (i, i))
    parts.append("\ntechnique Main\n<\n\tstring transparency = \"opaque\";\n>\n{\n")
    for i in range(MAX_SHELLS + 1):
        parts.append(
            "\tpass P%02d\n\t{\n"
            "\t\tVertexShader (in APPDATA, out V2F VS_OUT) = { Shell%02d, VS };\n"
            "\t\tPixelShader (in V2F PS_IN, out PIXELOUT) = { Noise, FS };\n"
            "\t}\n" % (i, i))
    parts.append("}\n")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="\n") as f:
        f.write("".join(parts))
    print("wrote", OUT)


if __name__ == "__main__":
    main()

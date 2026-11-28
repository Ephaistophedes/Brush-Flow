"""Layered fur noise: the same math as the furFlowShell.ogsfx fragment shader, in plain Python.

Used for two things:
  * tools/make_fur_shader.py reads LAYER_TYPES, BLEND_MODES and the defaults below to
    write the shader's parameters, so the shader and the baker can't drift apart;
  * bake() renders the pattern into a tileable grayscale image (write_png()).

The pattern is a "height" in 0..1 per UV point. In the shader a fur shell at height h
(0 = skin, 1 = tip) keeps a pixel only where the pattern is >= h, so the value is
the strand length there.

Painted density (the furDensity color set) thins the strands out: apply_density().
Painted packing (the furPacking color set) swaps strands for a finer grid of smaller,
more tightly packed ones: see _Layer.value().

Hashing uses 32-bit integer math (pcg2d), which gives bit-identical results in GLSL
and Python. Every layer tiles over UV 0..1: scales are rounded to whole numbers and
cell coordinates wrap.

No numpy (Maya 2022/2023 don't ship it) and no Maya imports.
"""

import math
import struct
import zlib

MASK = 0xFFFFFFFF
NUM_LAYERS = 3

LAYER_TYPES = ["Off", "Strands", "Fractal", "Ridged", "Cells"]
OFF, STRANDS, FRACTAL, RIDGED, CELLS = range(5)

BLEND_MODES = ["Multiply", "Add", "Subtract", "Max", "Min", "Replace"]
MULTIPLY, ADD, SUBTRACT, MAX, MIN, REPLACE = range(6)

# Settings shared by every Strands / Cells layer.
STRAND_DEFAULTS = {
    "Thickness": 0.45,
    "Taper": 1.0,
    "Jitter": 0.9,
    "LengthVariation": 0.4,
}

# Packing: a Strands layer's fine grid has PackMultiplier times its scale, so
# PackMultiplier^2 times as many strands, each that much thinner.
PACK_DEFAULTS = {
    "PackMultiplier": 2,
}
PACK_MULTIPLIER_MAX = 4

# Per-layer settings; the shader names them L1Type, L1Scale, ...
LAYER_KEYS = ["Type", "Blend", "Scale", "Octaves", "Roughness", "Strength", "Low", "High", "Invert", "Seed"]

LAYER_DEFAULTS = [
    {"Type": STRANDS, "Blend": REPLACE, "Scale": 120.0, "Octaves": 1, "Roughness": 0.5,
     "Strength": 1.0, "Low": 0.0, "High": 1.0, "Invert": False, "Seed": 0},
    {"Type": FRACTAL, "Blend": MULTIPLY, "Scale": 6.0, "Octaves": 4, "Roughness": 0.5,
     "Strength": 0.6, "Low": 0.2, "High": 0.8, "Invert": False, "Seed": 1},
    {"Type": OFF, "Blend": MULTIPLY, "Scale": 24.0, "Octaves": 3, "Roughness": 0.5,
     "Strength": 0.5, "Low": 0.0, "High": 1.0, "Invert": False, "Seed": 2},
]


def default_params():
    params = dict(STRAND_DEFAULTS)
    params.update(PACK_DEFAULTS)
    for i, layer in enumerate(LAYER_DEFAULTS):
        for key in LAYER_KEYS:
            params["L%d%s" % (i + 1, key)] = layer[key]
    return params


# ------------------------------------------------------------------ hashing


def pcg2d(x, y):
    """pcg2d (Jarzynski & Olano 2020) on two uint32s; mirrors the GLSL version."""
    x = (x * 1664525 + 1013904223) & MASK
    y = (y * 1664525 + 1013904223) & MASK
    x = (x + y * 1664525) & MASK
    y = (y + x * 1664525) & MASK
    x ^= x >> 16
    y ^= y >> 16
    x = (x + y * 1664525) & MASK
    y = (y + x * 1664525) & MASK
    x ^= x >> 16
    y ^= y >> 16
    return x, y


def to_unit(h):
    """uint32 -> float in [0, 1), exact in float32."""
    return (h >> 8) / 16777216.0


def cell_hash(cx, cy, seed):
    return pcg2d((cx + seed * 747796405) & MASK, (cy + seed * 2891336453) & MASK)


def layer_seed(layer_index, octave, seed):
    return (int(seed) * 131 + octave * 7 + layer_index * 1009) & MASK


def period(scale):
    return max(1, int(math.floor(scale + 0.5)))


# ------------------------------------------------------------------ layer evaluators
# Each takes UV and returns (value 0..1, strand seed or None).


class _Layer(object):
    """Pre-computes per-cell data for one layer so baking stays fast in pure Python."""

    TABLE_LIMIT = 1 << 20  # cells; larger lattices are hashed on the fly

    def __init__(self, index, params, strand):
        p = "L%d" % (index + 1)
        self.index = index
        self.type = int(params[p + "Type"])
        self.blend = int(params[p + "Blend"])
        self.period = period(float(params[p + "Scale"]))
        self.octaves = max(1, min(8, int(params[p + "Octaves"])))
        self.roughness = float(params[p + "Roughness"])
        self.strength = float(params[p + "Strength"])
        self.low = float(params[p + "Low"])
        self.high = float(params[p + "High"])
        self.invert = bool(params[p + "Invert"])
        self.seed = int(params[p + "Seed"])
        self.thickness = float(strand["Thickness"])
        self.taper = float(strand["Taper"])
        self.jitter = float(strand["Jitter"])
        self.length_variation = float(strand["LengthVariation"])
        self.pack_multiplier = max(1, min(PACK_MULTIPLIER_MAX, int(strand["PackMultiplier"])))
        self.fine_period = self.period * self.pack_multiplier
        # Strands use octave 0 for the normal grid and octave 1 (its own seed) for the
        # packed fine grid; the other types use one octave per noise octave.
        self.octave_count = 2 if self.type == STRANDS else self.octaves
        self.tables = [None] * self.octave_count
        for o in range(self.octave_count):
            n = self._octave_period(o)
            if n * n <= self.TABLE_LIMIT:
                self.tables[o] = self._build_table(o, n)

    def _octave_period(self, o):
        if self.type == STRANDS:
            return self.fine_period if o == 1 else self.period
        return self.period << o

    def _hash(self, o, cx, cy):
        return cell_hash(cx, cy, layer_seed(self.index, o, self.seed))

    def _cell_data(self, o, cx, cy):
        """Per-cell (value or jitter point and strand seed) for this layer type."""
        hx, hy = self._hash(o, cx, cy)
        if self.type in (FRACTAL, RIDGED):
            return to_unit(hx)
        jx = 0.5 + (to_unit(hx) - 0.5) * self.jitter
        jy = 0.5 + (to_unit(hy) - 0.5) * self.jitter
        return (jx, jy, to_unit(hx ^ hy))

    def _build_table(self, o, n):
        return [[self._cell_data(o, cx, cy) for cx in range(n)] for cy in range(n)]

    def _get(self, o, n, cx, cy):
        cx %= n
        cy %= n
        table = self.tables[o]
        if table is not None:
            return table[cy][cx]
        return self._cell_data(o, cx, cy)

    def _nearest(self, o, n, x, y):
        """Distance to the nearest jittered point, and that cell's strand seed."""
        ix = int(math.floor(x))
        iy = int(math.floor(y))
        fx = x - ix
        fy = y - iy
        best = 10.0
        best_seed = 0.0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                jx, jy, s = self._get(o, n, ix + dx, iy + dy)
                ex = fx - (dx + jx)
                ey = fy - (dy + jy)
                d = math.sqrt(ex * ex + ey * ey)
                if d < best:
                    best = d
                    best_seed = s
        return best, best_seed

    def _value_noise(self, o, n, x, y):
        ix = int(math.floor(x))
        iy = int(math.floor(y))
        fx = x - ix
        fy = y - iy
        ux = fx * fx * (3.0 - 2.0 * fx)
        uy = fy * fy * (3.0 - 2.0 * fy)
        a = self._get(o, n, ix, iy)
        b = self._get(o, n, ix + 1, iy)
        c = self._get(o, n, ix, iy + 1)
        d = self._get(o, n, ix + 1, iy + 1)
        top = a + (b - a) * ux
        bottom = c + (d - c) * ux
        return top + (bottom - top) * uy

    def _strand(self, d, strand_seed):
        r = max(self.thickness, 1e-4)
        inside = 1.0 if d <= r else 0.0
        cone = min(1.0, max(0.0, 1.0 - d / r))
        return (inside + (cone - inside) * self.taper) * (1.0 - self.length_variation * strand_seed)

    def value(self, u, v, packing=0.0):
        strand_seed = None
        if self.type == STRANDS:
            n = self.period
            d, strand_seed = self._nearest(0, n, u * n, v * n)
            val = self._strand(d, strand_seed)
            if packing > 0.0:
                val, strand_seed = self._packed(u, v, packing, val, strand_seed)
        else:
            total = 0.0
            norm = 0.0
            amp = 1.0
            for o in range(self.octave_count):
                n = self.period << o
                x = u * n
                y = v * n
                if self.type == CELLS:
                    d, _s = self._nearest(o, n, x, y)
                    nval = min(1.0, max(0.0, 1.0 - d))
                else:
                    nval = self._value_noise(o, n, x, y)
                    if self.type == RIDGED:
                        nval = 1.0 - abs(2.0 * nval - 1.0)
                        nval *= nval
                total += amp * nval
                norm += amp
                amp *= self.roughness
            val = total / norm if norm > 0.0 else 0.0
        span = max(self.high - self.low, 1e-4)
        val = min(1.0, max(0.0, (val - self.low) / span))
        if self.invert:
            val = 1.0 - val
        return val, strand_seed


    def _packed(self, u, v, packing, val, strand_seed):
        """Fade from the normal strands to the fine grid: a normal strand stays where its
        pack rank >= packing, a fine one shows where its pack rank < packing, and the
        taller of the two wins. Mirrors packStrands() in the shader."""
        n = self.fine_period
        d, fine_seed = self._nearest(1, n, u * n, v * n)
        fine = self._strand(d, fine_seed) if pack_rank(fine_seed) < packing else 0.0
        if pack_rank(strand_seed) < packing:
            val = 0.0
        if fine > val:
            return fine, fine_seed
        return val, strand_seed


def blend(acc, val, mode, strength):
    if mode == MULTIPLY:
        return acc * (1.0 + (val - 1.0) * strength)
    if mode == ADD:
        return acc + val * strength
    if mode == SUBTRACT:
        return acc - val * strength
    if mode == MAX:
        return acc + (max(acc, val) - acc) * strength
    if mode == MIN:
        return acc + (min(acc, val) - acc) * strength
    return acc + (val - acc) * strength  # REPLACE


class Pattern(object):
    """The combined layer stack for one set of parameters."""

    def __init__(self, params):
        merged = default_params()
        merged.update(params)
        strand = dict((k, merged[k]) for k in list(STRAND_DEFAULTS) + list(PACK_DEFAULTS))
        self.layers = [_Layer(i, merged, strand) for i in range(NUM_LAYERS)
                       if int(merged["L%dType" % (i + 1)]) != OFF]
        self.has_strands = any(layer.type == STRANDS for layer in self.layers)

    def evaluate(self, u, v, packing=0.0):
        """(height 0..1, strand seed 0..1) at UV (u, v), with painted packing 0..1."""
        acc = 1.0
        strand_seed = 0.5
        packing = min(1.0, max(0.0, packing))
        for layer in self.layers:
            val, s = layer.value(u, v, packing)
            if s is not None:
                strand_seed = s
            acc = blend(acc, val, layer.blend, layer.strength)
        return min(1.0, max(0.0, acc)), strand_seed


def strand_rank(strand_seed):
    """0..1 rank used to thin strands: the low 16 bits of the seed, so it is unrelated
    to Length Variation (which uses the seed itself). Exact in float32, like GLSL's
    fract(strandSeed * 256.0)."""
    x = strand_seed * 256.0
    return x - math.floor(x)


def pack_rank(strand_seed):
    """0..1 rank used by packing: the lowest 8 bits of the seed, so it is unrelated to
    the density rank (dominated by the 8 bits above) and to Length Variation. Exact in
    float32, like GLSL's fract(strandSeed * 65536.0)."""
    x = strand_seed * 65536.0
    return x - math.floor(x)


def apply_density(height, strand_seed, has_strands, density):
    """Height after painted density: strands with rank >= density are dropped; with no
    Strands layer the height is scaled instead. Mirrors applyDensity() in the shader."""
    density = min(1.0, max(0.0, density))
    if not has_strands:
        return height * density
    return height if strand_rank(strand_seed) < density else 0.0


# ------------------------------------------------------------------ baking


def bake(params, size, progress=None, density=None, packing=None):
    """Rows (top row = V 1) of height values for a size x size texture.

    `density`, if given, is rows of 0..1 in the same layout (see uv_raster.py); it thins
    the strands like the shader does, and the result no longer tiles. `packing` (same
    layout) swaps in the finer packed strands the same way.
    `progress(fraction)` is called after each row; return False from it to cancel
    (bake then returns None).
    """
    pattern = Pattern(params)
    rows = []
    inv = 1.0 / size
    for row in range(size):
        v = 1.0 - (row + 0.5) * inv  # images store the top row first; V runs up
        if density is None and packing is None:
            values = [pattern.evaluate((col + 0.5) * inv, v)[0] for col in range(size)]
        else:
            drow = density[row] if density is not None else None
            prow = packing[row] if packing is not None else None
            values = []
            for col in range(size):
                height, seed = pattern.evaluate((col + 0.5) * inv, v, prow[col] if prow else 0.0)
                if drow is not None:
                    height = apply_density(height, seed, pattern.has_strands, drow[col])
                values.append(height)
        rows.append(values)
        if progress is not None and progress((row + 1.0) / size) is False:
            return None
    return rows


def write_png(path, rows, bits=8):
    """Write grayscale rows (0..1 floats) as an 8- or 16-bit PNG, standard library only."""
    height = len(rows)
    width = len(rows[0]) if height else 0
    raw = bytearray()
    if bits == 16:
        for values in rows:
            raw.append(0)
            raw.extend(struct.pack(">%dH" % width, *[int(round(min(1.0, max(0.0, x)) * 65535.0)) for x in values]))
    else:
        bits = 8
        for values in rows:
            raw.append(0)
            raw.extend(bytes(int(round(min(1.0, max(0.0, x)) * 255.0)) for x in values))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & MASK)

    header = struct.pack(">IIBBBBB", width, height, bits, 0, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", header))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
        f.write(chunk(b"IEND", b""))

"""Tests for the layered fur noise and PNG baker. Run: python tests/test_fur_noise.py"""

import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

from flowmap_brush import fur_noise as fn  # noqa: E402


def all_types_params():
    p = fn.default_params()
    p.update(L1Type=fn.STRANDS, L1Scale=7.4,
             L2Type=fn.FRACTAL, L2Scale=3, L2Octaves=4, L2Blend=fn.MULTIPLY,
             L3Type=fn.CELLS, L3Scale=2, L3Octaves=2, L3Blend=fn.ADD)
    return p


class NoiseTests(unittest.TestCase):
    def test_hash_is_32_bit_and_deterministic(self):
        a = fn.pcg2d(1, 2)
        self.assertEqual(a, fn.pcg2d(1, 2))
        self.assertTrue(all(0 <= x <= 0xFFFFFFFF for x in a))
        self.assertNotEqual(a, fn.pcg2d(2, 1))
        self.assertTrue(0.0 <= fn.to_unit(0xFFFFFFFF) < 1.0)

    def test_tiles_across_uv_edges(self):
        for layer_type in (fn.STRANDS, fn.FRACTAL, fn.RIDGED, fn.CELLS):
            p = fn.default_params()
            p.update(L1Type=layer_type, L1Scale=5.2, L1Octaves=3, L2Type=fn.OFF)
            pattern = fn.Pattern(p)
            for t in (0.13, 0.5, 0.91):
                self.assertAlmostEqual(pattern.evaluate(0.0, t)[0], pattern.evaluate(1.0, t)[0], places=9)
                self.assertAlmostEqual(pattern.evaluate(t, 0.0)[0], pattern.evaluate(t, 1.0)[0], places=9)

    def test_values_in_range(self):
        pattern = fn.Pattern(all_types_params())
        for i in range(200):
            h, s = pattern.evaluate(i * 0.0137 % 1.0, i * 0.0291 % 1.0)
            self.assertTrue(0.0 <= h <= 1.0)
            self.assertTrue(0.0 <= s < 1.0)

    def test_all_off_is_full_length(self):
        p = fn.default_params()
        p.update(L1Type=fn.OFF, L2Type=fn.OFF, L3Type=fn.OFF)
        self.assertEqual(fn.Pattern(p).evaluate(0.3, 0.7)[0], 1.0)

    def test_blend_modes(self):
        self.assertAlmostEqual(fn.blend(0.8, 0.5, fn.MULTIPLY, 1.0), 0.4)
        self.assertAlmostEqual(fn.blend(0.8, 0.5, fn.MULTIPLY, 0.0), 0.8)
        self.assertAlmostEqual(fn.blend(0.2, 0.5, fn.ADD, 0.5), 0.45)
        self.assertAlmostEqual(fn.blend(0.8, 0.5, fn.SUBTRACT, 1.0), 0.3)
        self.assertAlmostEqual(fn.blend(0.2, 0.5, fn.MAX, 1.0), 0.5)
        self.assertAlmostEqual(fn.blend(0.2, 0.5, fn.MIN, 1.0), 0.2)
        self.assertAlmostEqual(fn.blend(0.2, 0.6, fn.REPLACE, 0.5), 0.4)

    def test_levels_and_invert(self):
        p = fn.default_params()
        p.update(L1Type=fn.FRACTAL, L1Low=0.0, L1High=1.0, L2Type=fn.OFF)
        base = fn.Pattern(p).evaluate(0.42, 0.17)[0]
        p.update(L1Invert=True)
        self.assertAlmostEqual(fn.Pattern(p).evaluate(0.42, 0.17)[0], 1.0 - base)

    def test_bake_and_png(self):
        rows = fn.bake(all_types_params(), 16)
        self.assertEqual(len(rows), 16)
        self.assertEqual(len(rows[0]), 16)
        for bits in (8, 16):
            path = os.path.join(tempfile.mkdtemp(), "noise.png")
            fn.write_png(path, rows, bits)
            data = open(path, "rb").read()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            width, height, depth = struct.unpack(">IIB", data[16:25])
            self.assertEqual((width, height, depth), (16, 16, bits))
            idat = data.index(b"IDAT")
            length = struct.unpack(">I", data[idat - 4:idat])[0]
            raw = zlib.decompress(data[idat + 4:idat + 4 + length])
            self.assertEqual(len(raw), 16 * (1 + 16 * bits // 8))

    def test_bake_cancel(self):
        self.assertIsNone(fn.bake({}, 8, lambda f: False))


def strands_params():
    p = fn.default_params()
    p.update(L1Type=fn.STRANDS, L1Scale=40, L2Type=fn.OFF, L3Type=fn.OFF, LengthVariation=0.8)
    return p


class DensityTests(unittest.TestCase):
    SIZE = 64

    def _full(self, value):
        return [[value] * self.SIZE for _ in range(self.SIZE)]

    def test_density_one_changes_nothing(self):
        p = all_types_params()
        self.assertEqual(fn.bake(p, self.SIZE), fn.bake(p, self.SIZE, density=self._full(1.0)))

    def test_density_zero_is_bare(self):
        rows = fn.bake(all_types_params(), self.SIZE, density=self._full(0.0))
        self.assertTrue(all(x == 0.0 for row in rows for x in row))

    def test_half_density_drops_about_half_the_strands(self):
        pattern = fn.Pattern(strands_params())
        n = 40
        kept = 0
        short_dropped = long_dropped = short_total = long_total = 0
        for cy in range(n):
            for cx in range(n):
                # One seed per strand cell, sampled at the cell's own jittered point.
                _jx, _jy, seed = pattern.layers[0]._get(0, n, cx, cy)
                keep = fn.apply_density(1.0, seed, True, 0.5) > 0.0
                kept += keep
                if seed < 0.5:
                    long_total += 1
                    long_dropped += not keep
                else:
                    short_total += 1
                    short_dropped += not keep
        fraction = kept / float(n * n)
        self.assertTrue(0.4 <= fraction <= 0.6, fraction)
        # Thinning must not just remove the short strands (Length Variation uses the seed).
        self.assertLess(abs(short_dropped / float(short_total) - long_dropped / float(long_total)), 0.1)

    def test_kept_strands_keep_their_height(self):
        pattern = fn.Pattern(strands_params())
        for i in range(300):
            u, v = i * 0.0137 % 1.0, i * 0.0291 % 1.0
            h, s = pattern.evaluate(u, v)
            out = fn.apply_density(h, s, pattern.has_strands, 0.5)
            self.assertIn(out, (0.0, h))

    def test_lower_density_keeps_a_subset(self):
        for i in range(500):
            seed = fn.to_unit(fn.pcg2d(i, 7)[0])
            if fn.apply_density(1.0, seed, True, 0.3) > 0.0:
                self.assertGreater(fn.apply_density(1.0, seed, True, 0.7), 0.0)

    def test_no_strands_scales_height(self):
        p = fn.default_params()
        p.update(L1Type=fn.FRACTAL, L2Type=fn.OFF, L3Type=fn.OFF)
        pattern = fn.Pattern(p)
        self.assertFalse(pattern.has_strands)
        h, s = pattern.evaluate(0.3, 0.6)
        self.assertAlmostEqual(fn.apply_density(h, s, False, 0.25), h * 0.25)

    def test_rank_is_float32_exact(self):
        # strandSeed has 24 bits; seed * 256 keeps every bit, so GLSL and Python agree.
        s = fn.to_unit(0xDEADBEEF)
        r = fn.strand_rank(s)
        self.assertEqual(r * 65536.0, float(int(r * 65536.0)))


class PackingTests(unittest.TestCase):
    SIZE = 64

    def _full(self, value):
        return [[value] * self.SIZE for _ in range(self.SIZE)]

    def test_packing_zero_changes_nothing(self):
        p = all_types_params()
        self.assertEqual(fn.bake(p, self.SIZE), fn.bake(p, self.SIZE, packing=self._full(0.0)))

    def _strand_count(self, packing, mult=2):
        p = strands_params()
        p.update(L1Scale=10, PackMultiplier=mult, Thickness=0.2, Taper=0.0, LengthVariation=0.0, Jitter=0.0)
        pattern = fn.Pattern(p)
        seeds = set()
        size = 200
        for row in range(size):
            for col in range(size):
                h, s = pattern.evaluate((col + 0.5) / size, (row + 0.5) / size, packing)
                if h > 0.0:
                    seeds.add(s)
        return len(seeds)

    def test_full_packing_has_multiplier_squared_strands(self):
        self.assertEqual(self._strand_count(0.0), 100)
        self.assertEqual(self._strand_count(1.0), 400)
        self.assertEqual(self._strand_count(1.0, mult=3), 900)

    def test_half_packing_mixes_both_grids(self):
        n = self._strand_count(0.5)
        # About half the normal strands (50) plus half the fine ones (200).
        self.assertTrue(190 <= n <= 310, n)

    def test_fine_strands_are_thinner(self):
        p = strands_params()
        p.update(L1Scale=10, Thickness=0.3, Taper=0.0, LengthVariation=0.0, Jitter=0.0)
        pattern = fn.Pattern(p)
        size = 400
        covered = {0.0: 0, 1.0: 0}
        for packing in covered:
            for row in range(size):
                for col in range(size):
                    covered[packing] += pattern.evaluate((col + 0.5) / size, (row + 0.5) / size, packing)[0] > 0
        # 4x the strands at half the radius covers about the same area.
        self.assertLess(abs(covered[1.0] - covered[0.0]) / float(covered[0.0]), 0.1)

    def test_pack_rank_independent_of_density_rank(self):
        both = 0
        total = 2000
        for i in range(total):
            s = fn.to_unit(fn.pcg2d(i, 3)[0])
            both += fn.strand_rank(s) < 0.5 and fn.pack_rank(s) < 0.5
        self.assertTrue(0.2 <= both / float(total) <= 0.3, both)

    def test_packing_tiles(self):
        pattern = fn.Pattern(strands_params())
        for t in (0.13, 0.5, 0.91):
            self.assertAlmostEqual(pattern.evaluate(0.0, t, 0.6)[0], pattern.evaluate(1.0, t, 0.6)[0], places=9)


if __name__ == "__main__":
    unittest.main()

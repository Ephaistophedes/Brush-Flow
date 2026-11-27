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


if __name__ == "__main__":
    unittest.main()

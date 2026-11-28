"""Tests for drawing per-corner values into UV space. Run: python tests/test_uv_raster.py"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

from flowmap_brush import uv_raster  # noqa: E402


def raster(triangles, size, progress=None):
    """Single-channel rasterize: triangles as (uv0, uv1, uv2, d0, d1, d2)."""
    result = uv_raster.rasterize([t[:3] + ((t[3:],),) for t in triangles], size, progress)
    return None if result is None else (result[0][0], result[1])


def pixel(rows, u, v):
    size = len(rows)
    return rows[int((1.0 - v) * size)][int(u * size)]


class RasterTests(unittest.TestCase):
    def test_empty_is_full_density(self):
        rows, overlapped = raster([], 8)
        self.assertTrue(all(x == 1.0 for row in rows for x in row))
        self.assertEqual(overlapped, 0)

    def test_triangle_interpolates(self):
        tri = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), 0.0, 1.0, 0.5)
        rows, _ = raster([tri], 256)
        # Near each corner the value approaches that corner's density.
        self.assertAlmostEqual(pixel(rows, 0.01, 0.01), 0.0, delta=0.02)
        self.assertAlmostEqual(pixel(rows, 0.97, 0.01), 1.0, delta=0.03)
        self.assertAlmostEqual(pixel(rows, 0.01, 0.97), 0.5, delta=0.03)
        # Centroid = average of the three.
        self.assertAlmostEqual(pixel(rows, 1 / 3.0, 1 / 3.0), 0.5, delta=0.02)
        # The other half of the square is not covered.
        self.assertEqual(pixel(rows, 0.9, 0.9), 1.0)

    def test_quad_of_two_triangles_covers_everything_once(self):
        a = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), 0.2, 0.2, 0.2)
        b = ((0.0, 0.0), (1.0, 1.0), (0.0, 1.0), 0.2, 0.2, 0.2)
        rows, overlapped = raster([a, b], 32)
        self.assertTrue(all(abs(x - 0.2) < 1e-9 for row in rows for x in row))
        self.assertLessEqual(overlapped, 32)  # only pixel centers exactly on the diagonal

    def test_wraps_outside_unit_square(self):
        tri = ((1.0, 0.0), (2.0, 0.0), (1.0, 1.0), 0.0, 0.0, 0.0)
        rows, _ = raster([tri], 64)
        self.assertEqual(pixel(rows, 0.1, 0.1), 0.0)
        self.assertEqual(pixel(rows, 0.9, 0.9), 1.0)

    def test_reports_overlap(self):
        tri = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), 0.5, 0.5, 0.5)
        _rows, overlapped = raster([tri, tri], 32)
        self.assertGreater(overlapped, 32 * 32 * 0.4)

    def test_channels_share_one_pass(self):
        tri = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), ((0.25, 0.25, 0.25), (0.75, 0.75, 0.75)))
        (dens, pack), overlapped = uv_raster.rasterize([tri], 32, empties=(1.0, 0.0))
        self.assertAlmostEqual(pixel(dens, 0.2, 0.2), 0.25)
        self.assertAlmostEqual(pixel(pack, 0.2, 0.2), 0.75)
        self.assertEqual(pixel(dens, 0.9, 0.9), 1.0)
        self.assertEqual(pixel(pack, 0.9, 0.9), 0.0)
        self.assertEqual(overlapped, 0)

    def test_cancel(self):
        tri = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), 0.5, 0.5, 0.5)
        self.assertIsNone(raster([tri], 8, lambda f: False))


if __name__ == "__main__":
    unittest.main()

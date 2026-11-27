"""Plain-Python tests for the brush math. Run: python tests/test_frames.py"""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

from flowmap_brush import frames  # noqa: E402

QUAD = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]


def close(a, b, tol=1e-9):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


class FrameTests(unittest.TestCase):
    def test_plain_uvs(self):
        frame = frames.face_frame(QUAD, [(0, 0), (1, 0), (1, 1), (0, 1)])
        self.assertTrue(close(frame[0], (1, 0, 0)))
        self.assertTrue(close(frame[1], (0, 1, 0)))
        self.assertTrue(close(frame[2], (0, 0, 1)))
        self.assertTrue(close(frames.world_to_uv((1, 0, 0), frame), (1, 0)))
        self.assertTrue(close(frames.world_to_uv((0, 1, 0), frame), (0, 1)))

    def test_mirrored_island_keeps_handedness(self):
        frame = frames.face_frame(QUAD, [(1, 0), (0, 0), (0, 1), (1, 1)])
        self.assertTrue(close(frames.world_to_uv((1, 0, 0), frame), (-1, 0)))
        self.assertTrue(close(frames.world_to_uv((0, 1, 0), frame), (0, 1)))

    def test_rotated_uvs(self):
        # UV island rotated 90 degrees: world +X runs along +V.
        frame = frames.face_frame(QUAD, [(1, 0), (1, 1), (0, 1), (0, 0)])
        self.assertTrue(close(frames.world_to_uv((1, 0, 0), frame), (0, 1)))

    def test_sheared_uvs_round_trip(self):
        frame = frames.face_frame(QUAD, [(0, 0), (2, 0.5), (2.3, 1.7), (0.3, 1.2)])
        for angle in range(0, 360, 30):
            uv = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
            world = frames.uv_to_world(uv, frame)
            self.assertTrue(close(frames.world_to_uv(world, frame), uv, 1e-7))

    def test_normal_drag_has_no_direction(self):
        frame = frames.face_frame(QUAD, [(0, 0), (1, 0), (1, 1), (0, 1)])
        self.assertIsNone(frames.world_to_uv((0, 0, 1), frame))
        # Tilted drags are flattened onto the face.
        self.assertTrue(close(frames.world_to_uv((1, 0, 5), frame), (1, 0)))

    def test_collapsed_uvs(self):
        self.assertIsNone(frames.face_frame(QUAD, [(0, 0)] * 4))
        self.assertIsNone(frames.face_frame(QUAD, None))

    def test_average_frames(self):
        a = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        b = ((0.0, 1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        avg = frames.average_frames([a, b, None])
        self.assertTrue(close(avg[0], (0.5, 0.5, 0.0)))
        self.assertTrue(close(avg[2], (0.0, 0.0, 1.0)))
        self.assertIsNone(frames.average_frames([None]))
        # One shared frame -> one direction encodes to one uv for every corner.
        self.assertTrue(close(frames.world_to_uv((1, 1, 0), avg), (1, 0)))


class EncodingTests(unittest.TestCase):
    def test_encode_decode(self):
        self.assertTrue(close(frames.encode((1, 0)), (1.0, 0.5)))
        self.assertTrue(close(frames.encode((0, 1)), (0.5, 1.0)))
        self.assertTrue(close(frames.encode((0, 1), flip_green=True), (0.5, 0.0)))
        self.assertTrue(close(frames.decode(0.5, 0.0, flip_green=True), (0, 1)))
        self.assertIsNone(frames.decode(0.5, 0.5))

    def test_flip_is_g_inversion(self):
        uv = (0.6, -0.8)
        r1, g1 = frames.encode(uv)
        r2, g2 = frames.encode(uv, flip_green=True)
        self.assertAlmostEqual(r1, r2)
        self.assertAlmostEqual(g2, 1.0 - g1)

    def test_blend(self):
        self.assertTrue(close(frames.blend((1, 0), (0, 1), 0.5), (math.sqrt(0.5), math.sqrt(0.5))))
        self.assertEqual(frames.blend(None, (0, 1), 0.1), (0, 1))
        self.assertEqual(frames.blend((1, 0), (0, 1), 0.0), (1, 0))
        self.assertEqual(frames.blend((1, 0), (-1, 0), 0.5), (-1, 0))

    def test_falloff(self):
        for mode in ("smooth", "linear", "constant"):
            self.assertAlmostEqual(frames.falloff(0.0, mode), 1.0)
        self.assertAlmostEqual(frames.falloff(1.0, "smooth"), 0.0)
        self.assertAlmostEqual(frames.falloff(0.5, "smooth"), 0.5)
        self.assertAlmostEqual(frames.falloff(0.25, "linear"), 0.75)
        self.assertAlmostEqual(frames.falloff(2.0, "linear"), 0.0)


if __name__ == "__main__":
    unittest.main()

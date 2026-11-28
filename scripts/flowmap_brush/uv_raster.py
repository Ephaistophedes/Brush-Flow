"""Draw per-corner values (density, packing) into UV-space images, for baking into the fur PNG.

Each triangle is (uv0, uv1, uv2, channels) with UVs in Maya's convention (V up) and
`channels` one (c0, c1, c2) corner-value triple per image, so several maps share one
pass over the pixels. Pixels covered by a triangle get its barycentric-blended values;
pixels no triangle covers keep that channel's `empty` value (1.0 = full fur for density,
0.0 = normal strands for packing). UVs outside 0..1 wrap into the tile, so a triangle in
the UDIM-style 1..2 range lands on the same image. Where triangles overlap, the last one
drawn wins.

Plain Python, no Maya imports, so it can be tested on its own.
"""

import math


def rasterize(triangles, size, progress=None, empties=(1.0,)):
    """One image per channel: rows (top row = V 1, like fur_noise.bake) of 0..1 values.

    `progress(fraction)` is called every so often; return False to cancel (returns None).
    Returns (images, overlapped) where `overlapped` counts pixels drawn more than once.
    """
    images = [[[empty] * size for _ in range(size)] for empty in empties]
    drawn = [bytearray(size) for _ in range(size)]
    overlapped = 0
    total = len(triangles)
    step = max(1, total // 100)
    for index, tri in enumerate(triangles):
        overlapped += _draw(images, drawn, size, tri)
        if progress is not None and index % step == 0:
            if progress(float(index) / max(1, total)) is False:
                return None
    return images, overlapped


def _draw(images, drawn, size, tri):
    (u0, v0), (u1, v1), (u2, v2), channels = tri
    # Pixel space: x = u * size, y = (1 - v) * size (top row first).
    x0, y0 = u0 * size, (1.0 - v0) * size
    x1, y1 = u1 * size, (1.0 - v1) * size
    x2, y2 = u2 * size, (1.0 - v2) * size
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(area) < 1e-12:
        return 0
    inv_area = 1.0 / area
    min_x = int(math.floor(min(x0, x1, x2)))
    max_x = int(math.ceil(max(x0, x1, x2)))
    min_y = int(math.floor(min(y0, y1, y2)))
    max_y = int(math.ceil(max(y0, y1, y2)))
    layers = list(zip(images, channels))
    overlapped = 0
    eps = -1e-9
    for py in range(min_y, max_y):
        cy = py + 0.5
        mark = drawn[py % size]
        rows = [(image[py % size], c) for image, c in layers]
        for px in range(min_x, max_x):
            cx = px + 0.5
            # Barycentric weights of the pixel center.
            w0 = ((x1 - cx) * (y2 - cy) - (x2 - cx) * (y1 - cy)) * inv_area
            w1 = ((x2 - cx) * (y0 - cy) - (x0 - cx) * (y2 - cy)) * inv_area
            w2 = 1.0 - w0 - w1
            if w0 < eps or w1 < eps or w2 < eps:
                continue
            col = px % size
            if mark[col]:
                overlapped += 1
            mark[col] = 1
            for row, (c0, c1, c2) in rows:
                row[col] = min(1.0, max(0.0, w0 * c0 + w1 * c1 + w2 * c2))
    return overlapped

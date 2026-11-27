"""Pure-Python math for the flowmap brush. No Maya imports, so it can be tested anywhere.

Directions live in each face's UV tangent frame, the same encoding Warpflow uses:

    R = du * 0.5 + 0.5
    G = dv * 0.5 + 0.5      (dv negated when "flip green" is on)

A face frame is T = dP/du and B = dP/dv, solved from the face's actual UVs. Converting
a world direction back to (du, dv) uses the exact inverse of that map (a 2x2 solve),
so sheared UVs and mirrored islands keep the right handedness.
"""

import math

EPS = 1e-12
NEUTRAL_TOLERANCE = 1e-3


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def normalize(a):
    l = length(a)
    if l <= EPS or not math.isfinite(l):
        return None
    return scale(a, 1.0 / l)


def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def triangle_frame(p0, p1, p2, uv0, uv1, uv2):
    """Return (T, B, N2) for one triangle, or None if its UVs or area collapse.

    T = dP/du, B = dP/dv; N2 is the unnormalized normal (length = 2 * area).
    """
    e1 = sub(p1, p0)
    e2 = sub(p2, p0)
    du1 = uv1[0] - uv0[0]
    dv1 = uv1[1] - uv0[1]
    du2 = uv2[0] - uv0[0]
    dv2 = uv2[1] - uv0[1]
    det = du1 * dv2 - du2 * dv1
    n2 = cross(e1, e2)
    if abs(det) <= 1e-20 or length(n2) <= EPS:
        return None
    inv = 1.0 / det
    t = scale(sub(scale(e1, dv2), scale(e2, dv1)), inv)
    b = scale(sub(scale(e2, du1), scale(e1, du2)), inv)
    return t, b, n2


def face_frame(points, uvs):
    """Area-weighted frame (T, B, N) of a polygon from its corner points and UVs.

    Uses a fan triangulation. Returns None when no triangle has usable UVs.
    """
    count = len(points)
    if count < 3 or uvs is None or len(uvs) != count:
        return None
    t_sum = (0.0, 0.0, 0.0)
    b_sum = (0.0, 0.0, 0.0)
    n_sum = (0.0, 0.0, 0.0)
    weight = 0.0
    for k in range(1, count - 1):
        tri = triangle_frame(points[0], points[k], points[k + 1], uvs[0], uvs[k], uvs[k + 1])
        if tri is None:
            continue
        t, b, n2 = tri
        w = length(n2)
        t_sum = add(t_sum, scale(t, w))
        b_sum = add(b_sum, scale(b, w))
        n_sum = add(n_sum, n2)
        weight += w
    if weight <= EPS:
        return None
    n = normalize(n_sum)
    if n is None:
        return None
    return scale(t_sum, 1.0 / weight), scale(b_sum, 1.0 / weight), n


def average_frames(frame_list, weights=None):
    """Weighted average (T, B, N) of several face frames, or None.

    Used to give every corner around a vertex (within one UV island) the same
    frame, so one surface direction encodes to one color and edges blend smoothly.
    """
    t_sum = (0.0, 0.0, 0.0)
    b_sum = (0.0, 0.0, 0.0)
    n_sum = (0.0, 0.0, 0.0)
    total = 0.0
    for i, frame in enumerate(frame_list):
        if frame is None:
            continue
        w = 1.0 if weights is None else weights[i]
        if w <= 0.0:
            continue
        t, b, n = frame
        t_sum = add(t_sum, scale(t, w))
        b_sum = add(b_sum, scale(b, w))
        n_sum = add(n_sum, scale(n, w))
        total += w
    if total <= EPS:
        return None
    n = normalize(n_sum)
    if n is None:
        return None
    return scale(t_sum, 1.0 / total), scale(b_sum, 1.0 / total), n


def project_on_plane(direction, normal):
    return sub(direction, scale(normal, dot(direction, normal)))


def world_to_uv(direction, frame):
    """Express a world direction as a unit (du, dv) in a face frame, or None.

    The direction is first flattened onto the face plane. A drag along the normal
    has no surface direction and returns None.
    """
    t, b, n = frame
    flat = project_on_plane(direction, n)
    full = length(direction)
    if full <= EPS or length(flat) <= full * 1e-6:
        return None
    tt = dot(t, t)
    tb = dot(t, b)
    bb = dot(b, b)
    rt = dot(t, flat)
    rb = dot(b, flat)
    det = tt * bb - tb * tb
    if det <= EPS * EPS:
        return None
    du = (bb * rt - tb * rb) / det
    dv = (tt * rb - tb * rt) / det
    l = math.hypot(du, dv)
    if l <= EPS or not math.isfinite(l):
        return None
    return du / l, dv / l


def uv_to_world(uv, frame):
    """World-space unit vector for a (du, dv) direction in a face frame, or None."""
    t, b, _n = frame
    return normalize(add(scale(t, uv[0]), scale(b, uv[1])))


def encode(uv, flip_green=False):
    """(du, dv) unit direction -> (R, G) in 0..1."""
    dv = -uv[1] if flip_green else uv[1]
    return clamp01(uv[0] * 0.5 + 0.5), clamp01(dv * 0.5 + 0.5)


def decode(r, g, flip_green=False, tolerance=NEUTRAL_TOLERANCE):
    """(R, G) -> unit (du, dv), or None for the neutral (no direction) value."""
    du = r * 2.0 - 1.0
    dv = g * 2.0 - 1.0
    if flip_green:
        dv = -dv
    l = math.hypot(du, dv)
    if l <= tolerance:
        return None
    return du / l, dv / l


def blend(old, new, weight):
    """Turn unit direction `old` toward `new` by `weight` (0..1); result is unit length.

    Works for 2D (uv) and 3D (world) tuples.
    """
    if new is None:
        return old
    if old is None or weight >= 1.0:
        return new
    if weight <= 0.0:
        return old
    mixed = tuple(o * (1.0 - weight) + n * weight for o, n in zip(old, new))
    l = math.sqrt(sum(x * x for x in mixed))
    if l <= 1e-9:
        # Exactly opposite at half strength: no defined midpoint, keep the stronger side.
        return new if weight >= 0.5 else old
    return tuple(x / l for x in mixed)


def falloff(t, mode="smooth"):
    """Brush weight for normalized distance t (0 = center, 1 = edge)."""
    t = clamp01(t)
    if mode == "constant":
        return 1.0
    if mode == "linear":
        return 1.0 - t
    return 1.0 - t * t * (3.0 - 2.0 * t)

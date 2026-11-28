"""One-time read of a mesh for painting: points, corners, UV frames, adjacency, colors.

Colors are per face-vertex ("corner") in the flow color set (`furFlow` unless another
set was picked for the mesh), indexed in the same order Maya uses for
MFnMesh.getVertices(): face by face, corner by corner. Painted fur density lives in a
second set (`furDensity` by default), stored as grey (r = g = b = density), and painted
packing (finer, more tightly packed strands) in a third (`furPacking`), grey the same way.
Plain Python lists only (Maya 2022 has no bundled numpy).
"""

import math

import maya.cmds as cmds
import maya.api.OpenMaya as om

from . import frames

COLOR_SET = "furFlow"
DENSITY_SET = "furDensity"
PACKING_SET = "furPacking"
FLIP_ATTR = "furFlowFlipGreen"
# String attributes on the mesh shape naming the color sets picked in the brush window.
SET_ATTRS = {"flow": "furFlowColorSet", "density": "furFlowDensitySet", "packing": "furFlowPackingSet"}
DEFAULT_SETS = {"flow": COLOR_SET, "density": DENSITY_SET, "packing": PACKING_SET}
SET_KINDS = ("flow", "density", "packing")
# Kinds painted as a grey value (r = g = b) rather than a direction.
SCALAR_KINDS = ("density", "packing")
# What a corner reads as before it is painted (or when its set is missing).
UNSET = {"flow": (0.5, 0.5, 1.0, 1.0), "density": (1.0, 1.0, 1.0, 1.0), "packing": (0.0, 0.0, 0.0, 1.0)}
MAX_ARROWS = 1500


def dag_path(shape):
    sel = om.MSelectionList()
    sel.add(shape)
    return sel.getDagPath(0)


def matrix_key(dag):
    m = dag.inclusiveMatrix()
    return tuple(round(m.getElement(r, c), 9) for r in range(4) for c in range(4))


def chosen_set(shape, kind):
    """The color set `shape` uses for `kind` ("flow", "density" or "packing")."""
    attr = SET_ATTRS[kind]
    if shape and cmds.objExists(shape) and cmds.attributeQuery(attr, node=shape, exists=True):
        value = cmds.getAttr(shape + "." + attr)
        if value:
            return value
    return DEFAULT_SETS[kind]


def flow_set(shape):
    return chosen_set(shape, "flow")


def choose_set(shape, kind, name):
    """Remember on `shape` that `kind` lives in color set `name` (saved with the scene)."""
    attr = SET_ATTRS[kind]
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        if not cmds.attributeQuery(attr, node=shape, exists=True):
            cmds.addAttr(shape, longName=attr, dataType="string")
        cmds.setAttr(shape + "." + attr, name, type="string")
    finally:
        cmds.undoInfo(stateWithoutFlush=True)


def all_color_sets(shape):
    return list(cmds.polyColorSet(shape, query=True, allColorSets=True) or []) if shape else []


def write_face_vertex_colors(shape, faces, verts, colors, color_set=COLOR_SET):
    """Write RGBA colors to (face, vertex) corners of `color_set` on `shape`."""
    fn = om.MFnMesh(dag_path(shape))
    if color_set not in fn.getColorSetNames():
        return False
    # setFaceVertexColors writes to the current set; put the displayed one back after.
    shown = fn.currentColorSetName()
    fn.setCurrentColorSetName(color_set)
    count = len(faces)
    color_array = om.MColorArray()
    color_array.setLength(count)
    face_array = om.MIntArray()
    face_array.setLength(count)
    vert_array = om.MIntArray()
    vert_array.setLength(count)
    for i in range(count):
        c = colors[i]
        color_array[i] = om.MColor((c[0], c[1], c[2], c[3]))
        face_array[i] = faces[i]
        vert_array[i] = verts[i]
    fn.setFaceVertexColors(color_array, face_array, vert_array)
    if shown and shown != color_set and shown in fn.getColorSetNames():
        fn.setCurrentColorSetName(shown)
    # Without this, Viewport 2.0 keeps showing stale vertex colors.
    fn.updateSurface()
    return True


class MeshCache(object):
    def __init__(self, shape):
        self.shape = shape
        self.dag = dag_path(shape)
        fn = om.MFnMesh(self.dag)
        self.matrix = matrix_key(self.dag)
        self.num_verts = fn.numVertices
        self.num_faces = fn.numPolygons
        self.uv_set = fn.currentUVSetName()
        self.flip = False
        self.sets = self._picked_sets()

        self.points = [(p.x, p.y, p.z) for p in fn.getPoints(om.MSpace.kWorld)]
        self.vertex_normals = [(n.x, n.y, n.z) for n in fn.getVertexNormals(False, om.MSpace.kWorld)]

        counts, vert_list = fn.getVertices()
        counts = list(counts)
        self.corner_vert = list(vert_list)
        if self.uv_set:
            us, vs = fn.getUVs(self.uv_set)
            uv_counts, uv_ids = fn.getAssignedUVs(self.uv_set)
            uv_counts = list(uv_counts)
            uv_ids = list(uv_ids)
        else:
            us = vs = []
            uv_counts = [0] * len(counts)
            uv_ids = []

        self.face_start = []
        self.corner_face = []
        self.face_frames = []
        self.face_centers = []
        face_areas = []
        corner_uv_ids = []
        self.vert_corners = [[] for _ in range(self.num_verts)]
        neighbors = [set() for _ in range(self.num_verts)]
        missing_uv_faces = 0
        area_sum = 0.0

        corner = 0
        uv_pos = 0
        for face, n in enumerate(counts):
            self.face_start.append(corner)
            fverts = self.corner_vert[corner:corner + n]
            pts = [self.points[v] for v in fverts]
            if uv_counts[face] == n:
                face_uv_ids = uv_ids[uv_pos:uv_pos + n]
                fuvs = [(us[i], vs[i]) for i in face_uv_ids]
            else:
                face_uv_ids = [-1 - face] * n
                fuvs = None
            corner_uv_ids.extend(face_uv_ids)
            uv_pos += uv_counts[face]
            frame = frames.face_frame(pts, fuvs)
            if frame is None:
                missing_uv_faces += 1
            self.face_frames.append(frame)
            cx = sum(p[0] for p in pts) / n
            cy = sum(p[1] for p in pts) / n
            cz = sum(p[2] for p in pts) / n
            self.face_centers.append((cx, cy, cz))
            for k in range(n):
                v = fverts[k]
                self.corner_face.append(face)
                self.vert_corners[v].append(corner + k)
                neighbors[v].add(fverts[k - 1])
                neighbors[v].add(fverts[(k + 1) % n])
            face_area = 0.0
            if n >= 3:
                for k in range(1, n - 1):
                    face_area += 0.5 * frames.length(frames.cross(
                        frames.sub(pts[k], pts[0]), frames.sub(pts[k + 1], pts[0])))
            face_areas.append(face_area)
            area_sum += face_area
            corner += n
        self.face_start.append(corner)
        self.num_corners = corner
        self.neighbors = [list(s) for s in neighbors]
        self.missing_uv_faces = missing_uv_faces

        # Corners of one vertex that share a UV point (same island) form a group.
        # Each group gets one frame averaged from its faces and always holds one
        # color, so colors blend smoothly across edges. Corners on UV seams fall
        # into different groups and keep their own direction.
        group_of = {}
        self.corner_group = []
        self.group_corners = []
        self.vert_groups = [[] for _ in range(self.num_verts)]
        for c in range(self.num_corners):
            v = self.corner_vert[c]
            key = (v, corner_uv_ids[c])
            g = group_of.get(key)
            if g is None:
                g = len(self.group_corners)
                group_of[key] = g
                self.group_corners.append([])
                self.vert_groups[v].append(g)
            self.group_corners[g].append(c)
            self.corner_group.append(g)
        self.group_frames = []
        for corners in self.group_corners:
            faces = [self.corner_face[c] for c in corners]
            self.group_frames.append(frames.average_frames(
                [self.face_frames[f] for f in faces], [face_areas[f] for f in faces]))

        xs = [p[0] for p in self.points] or [0.0]
        ys = [p[1] for p in self.points] or [0.0]
        zs = [p[2] for p in self.points] or [0.0]
        self.diagonal = math.sqrt((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2 + (max(zs) - min(zs)) ** 2)
        mean_face = math.sqrt(area_sum / max(1, self.num_faces))
        self.arrow_length = mean_face * 0.8 if mean_face > 0 else self.diagonal * 0.01

        stride = max(1, int(math.ceil(self.num_faces / float(MAX_ARROWS))))
        self.arrow_faces = set(range(0, self.num_faces, stride))

        self.accel = om.MFnMesh.autoUniformGridParams()
        self.world_matrix = self.dag.inclusiveMatrix()
        self.inverse_matrix = self.dag.inclusiveMatrixInverse()
        self._intersector = None
        self.colors_by_kind = {}
        self.read_colors()

    # ------------------------------------------------------------------ state

    @property
    def flow_set(self):
        return self.sets["flow"]

    @property
    def colors(self):
        """The cached per-corner RGBA list of the flow set."""
        return self.colors_by_kind["flow"]

    def _picked_sets(self):
        return {kind: chosen_set(self.shape, kind) for kind in SET_KINDS}

    def has_color_set(self, color_set=None):
        return (color_set or self.flow_set) in om.MFnMesh(self.dag).getColorSetNames()

    def colors_for(self, color_set):
        """The cached per-corner RGBA list of `color_set` (the flow set's if it isn't picked)."""
        for kind in SCALAR_KINDS:
            if color_set == self.sets[kind]:
                return self.colors_by_kind[kind]
        return self.colors

    def set_names(self):
        return tuple(self.sets.values())

    def update_set_names(self):
        """Re-read the picked set names; True (and colors re-read) if they changed."""
        sets = self._picked_sets()
        if sets == self.sets:
            return False
        self.sets = sets
        self.read_colors()
        return True

    def is_stale(self):
        try:
            fn = om.MFnMesh(self.dag)
            return (fn.numVertices != self.num_verts or fn.numPolygons != self.num_faces
                    or fn.currentUVSetName() != self.uv_set or matrix_key(self.dag) != self.matrix)
        except Exception:
            return True

    def _read_set(self, fn, existing, kind):
        unset = UNSET[kind]
        color_set = self.sets[kind]
        if color_set in existing:
            colors = [[c.r, c.g, c.b, c.a] for c in fn.getFaceVertexColors(color_set, om.MColor(unset))]
            if len(colors) == self.num_corners:
                return colors
        return [list(unset) for _ in range(self.num_corners)]

    def read_colors(self, kinds=SET_KINDS):
        """Re-read the cached colors of `kinds` (default: every set) from the mesh."""
        fn = om.MFnMesh(self.dag)
        existing = fn.getColorSetNames()
        for kind in kinds:
            self.colors_by_kind[kind] = self._read_set(fn, existing, kind)

    def write_corners(self, corners, color_set=None):
        """Push the cached colors of `corners` in `color_set` to the mesh."""
        if not corners:
            return
        color_set = color_set or self.flow_set
        colors = self.colors_for(color_set)
        write_face_vertex_colors(self.shape,
                                 [self.corner_face[c] for c in corners],
                                 [self.corner_vert[c] for c in corners],
                                 [colors[c] for c in corners], color_set)

    # ------------------------------------------------------------ queries

    def intersect(self, source, direction):
        """Closest ray hit as ((x, y, z), face) in world space, or None."""
        fn = om.MFnMesh(self.dag)
        src = om.MFloatPoint(source[0], source[1], source[2])
        ray = om.MFloatVector(direction[0], direction[1], direction[2])
        try:
            try:
                hit = fn.closestIntersection(src, ray, om.MSpace.kWorld, 1.0e7, False,
                                             accelParams=self.accel)
            except TypeError:
                hit = fn.closestIntersection(src, ray, om.MSpace.kWorld, 1.0e7, False)
        except RuntimeError:
            return None
        if not hit or hit[2] < 0:
            return None
        p = hit[0]
        return (p.x, p.y, p.z), hit[2]

    def mirror_point(self, point, axis):
        """World point mirrored across the object's own plane where `axis` (0/1/2) is 0."""
        p = om.MPoint(point[0], point[1], point[2]) * self.inverse_matrix
        p[axis] = -p[axis]
        p = p * self.world_matrix
        return (p.x, p.y, p.z)

    def mirror_vector(self, vector, axis):
        """World direction mirrored the same way as mirror_point."""
        v = om.MVector(vector[0], vector[1], vector[2]) * self.inverse_matrix
        v[axis] = -v[axis]
        v = v * self.world_matrix
        return (v.x, v.y, v.z)

    def closest_face(self, point):
        """Closest surface point to a world point as ((x, y, z), face), or None."""
        try:
            if self._intersector is None:
                self._intersector = om.MMeshIntersector()
                self._intersector.create(self.dag.node(), om.MMatrix())
            local = om.MPoint(point[0], point[1], point[2]) * self.inverse_matrix
            hit = self._intersector.getClosestPoint(local)
        except RuntimeError:
            return None
        if hit is None or hit.face < 0:
            return None
        p = om.MPoint(hit.point.x, hit.point.y, hit.point.z) * self.world_matrix
        return (p.x, p.y, p.z), hit.face

    def face_verts(self, face):
        return self.corner_vert[self.face_start[face]:self.face_start[face + 1]]

    def corner_uv(self, corner):
        c = self.colors[corner]
        return frames.decode(c[0], c[1], self.flip)

    def corner_frame(self, corner):
        return self.group_frames[self.corner_group[corner]]

    def group_uv(self, group):
        """Average (du, dv) of a group's corners, or None if all are neutral."""
        su = sv = 0.0
        for c in self.group_corners[group]:
            uv = self.corner_uv(c)
            if uv is not None:
                su += uv[0]
                sv += uv[1]
        l = math.hypot(su, sv)
        if l <= 1e-6:
            return None
        return su / l, sv / l

    def corner_world_dir(self, corner):
        frame = self.corner_frame(corner)
        uv = self.corner_uv(corner)
        if frame is None or uv is None:
            return None
        return frames.uv_to_world(uv, frame)

    def face_arrow(self, face):
        """Three line segments (shaft + head) for a face's average direction, or None."""
        frame = self.face_frames[face]
        if frame is None:
            return None
        normal = frame[2]
        total = (0.0, 0.0, 0.0)
        for c in range(self.face_start[face], self.face_start[face + 1]):
            d = self.corner_world_dir(c)
            if d is not None:
                total = frames.add(total, d)
        world = frames.normalize(frames.project_on_plane(total, normal))
        if world is None:
            return None
        size = self.arrow_length
        base = frames.add(self.face_centers[face], frames.scale(normal, size * 0.05))
        base = frames.sub(base, frames.scale(world, size * 0.5))
        tip = frames.add(base, frames.scale(world, size))
        side = frames.normalize(frames.cross(normal, world)) or (0.0, 0.0, 0.0)
        back = frames.sub(tip, frames.scale(world, size * 0.35))
        left = frames.add(back, frames.scale(side, size * 0.2))
        right = frames.sub(back, frames.scale(side, size * 0.2))
        return (base, tip, tip, left, tip, right)

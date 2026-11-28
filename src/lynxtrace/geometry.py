"""Element geometry (spec section 7).

Meshes come from the IfcOpenShell geometry iterator with world coordinates, in metres.
Plan shapes are the union of the projected triangles, snapped to a 0.5 mm grid before the
union. After the union each vertex is replaced by the nearest original vertex within the snap
distance, so that full precision is kept (QUESTIONS.md Q4).
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass

import ifcopenshell
import ifcopenshell.geom
import numpy as np
import shapely
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon
from shapely.geometry.polygon import orient

from . import tolerances as T

# Mesher deflection. The default (1 mm) lets a tessellated 0.5 m circle lose up to 2 mm of
# width; 0.1 mm keeps that error below the 1 mm synthetic tolerance (QUESTIONS.md Q32).
LINEAR_DEFLECTION = 0.0001
ANGULAR_DEFLECTION = 0.1


@dataclass
class Mesh:
    guid: str
    ifc_class: str
    verts: np.ndarray  # (N, 3) world coordinates, metres
    faces: np.ndarray  # (M, 3) vertex indices

    @property
    def zmin(self) -> float:
        return float(self.verts[:, 2].min())

    @property
    def zmax(self) -> float:
        return float(self.verts[:, 2].max())

    @property
    def empty(self) -> bool:
        return len(self.verts) == 0 or len(self.faces) == 0

    def z_hits(self, x: float, y: float, eps: float = 1e-9, return_slope: bool = False):
        """Z values where the vertical line through (x, y) meets the mesh's triangles. With
        return_slope, also the inclination of each hit face from the horizontal, in degrees."""
        if self.empty:
            return (np.zeros(0), np.zeros(0)) if return_slope else np.zeros(0)
        cache = self.__dict__.get("_ray")
        if cache is None:
            tri = self.verts[self.faces]
            a = tri[:, 0]
            e1 = tri[:, 1] - a
            e2 = tri[:, 2] - a
            den = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]
            keep = np.abs(den) > 1e-14
            nrm = np.cross(e1[keep], e2[keep])
            slope = np.degrees(np.arccos(np.clip(np.abs(nrm[:, 2]) / np.linalg.norm(nrm, axis=1), 0.0, 1.0)))
            cache = (a[keep], e1[keep], e2[keep], den[keep], self.verts[:, 0].min(), self.verts[:, 0].max(),
                     self.verts[:, 1].min(), self.verts[:, 1].max(), slope)
            self.__dict__["_ray"] = cache
        a, e1, e2, den, x0, x1, y0, y1, slope = cache
        if x < x0 - eps or x > x1 + eps or y < y0 - eps or y > y1 + eps or len(a) == 0:
            return (np.zeros(0), np.zeros(0)) if return_slope else np.zeros(0)
        px, py = x - a[:, 0], y - a[:, 1]
        u = (px * e2[:, 1] - e2[:, 0] * py) / den
        v = (e1[:, 0] * py - px * e1[:, 1]) / den
        inside = (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps)
        z = a[inside, 2] + u[inside] * e1[inside, 2] + v[inside] * e2[inside, 2]
        return (z, slope[inside]) if return_slope else z


def top_inclined_share(mesh: Mesh, plan_area: float, deg: float) -> float:
    """Share of a plan area whose top surface (the faces seen from above) is inclined by more than deg degrees
    (addendum 2, B1 Shoulds; Q75). Independent of the triangles' winding: a triangle counts when it is inclined by
    more than deg (and is not vertical) and nothing of the same mesh lies above its centroid. Its plan area is half
    the vertical component of its cross product."""
    if mesh.empty or plan_area <= 0:
        return 0.0
    tri = mesh.verts[mesh.faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    nz = np.abs(n[:, 2])
    with np.errstate(invalid="ignore", divide="ignore"):
        slope = np.degrees(np.arccos(np.clip(np.where(ln > 0, nz / np.where(ln > 0, ln, 1.0), 1.0), 0.0, 1.0)))
    plan = nz / 2.0
    cand = (ln > 1e-14) & (slope > deg) & (plan > 1e-12)
    if not cand.any():
        return 0.0
    area = 0.0
    for c, a in zip(tri[cand].mean(axis=1), plan[cand]):
        z = mesh.z_hits(float(c[0]), float(c[1]))
        if len(z) and c[2] >= float(z.max()) - 1e-6:
            area += float(a)
    return min(1.0, area / plan_area)


def plan_area(mesh: Mesh) -> float:
    """Area of a mesh's plan projection (union of its projected triangles)."""
    if mesh is None or mesh.empty:
        return 0.0
    return float(sum(p.area for p in plan_shape([mesh])[0]))


def make_settings():
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    s.set("apply-default-materials", False)
    s.set("mesher-linear-deflection", LINEAR_DEFLECTION)
    s.set("mesher-angular-deflection", ANGULAR_DEFLECTION)
    return s


def thread_count() -> int:
    return max(1, min(8, os.cpu_count() or 1))


def canonical_vertices(raw: np.ndarray) -> np.ndarray:
    """Vertices of the geometry engine rounded to 0.1 micrometre, so that last-bit differences between systems
    cannot decide a later rounding to the snap grid (addendum 3, C4; QUESTIONS.md Q90)."""
    return np.round(raw, T.VERTEX_DECIMALS)


def load_meshes(f, elements, threads: int | None = None) -> dict[str, Mesh]:
    """Triangulate the given elements. Returns meshes keyed by GlobalId.

    Elements without a body, or whose geometry fails, are simply absent from the result; the
    caller reports them. Results are keyed by GlobalId, so the iterator's order does not matter.
    """
    elements = [e for e in elements if e is not None]
    if not elements:
        return {}
    by_id = {e.id(): e for e in elements}
    it = ifcopenshell.geom.iterator(make_settings(), f, num_threads=threads or thread_count(),
                                    include=list(by_id.values()))
    out: dict[str, Mesh] = {}
    if not it.initialize():
        return out
    while True:
        shape = it.get()
        el = f.by_id(shape.id)
        if el.id() in by_id:
            verts = canonical_vertices(np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3))
            faces = np.asarray(shape.geometry.faces, dtype=np.int64).reshape(-1, 3)
            out[el.GlobalId] = Mesh(el.GlobalId, el.is_a(), verts, faces)
        if not it.next():
            break
    return out


# ------------------------------------------------------------------------------------------
# Plan projection
# ------------------------------------------------------------------------------------------
def plan_triangles(meshes) -> np.ndarray:
    tris = [m.verts[m.faces][:, :, :2] for m in meshes if not m.empty]
    if not tris:
        return np.zeros((0, 3, 2))
    t = np.concatenate(tris)
    a = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0])
    return t[np.abs(a) > 1e-12]


def polygons_only(geom) -> list[Polygon]:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(polygons_only(g))
        return out
    return []


class VertexIndex:
    """Original (unsnapped) plan vertices, looked up by snap-grid cell."""

    def __init__(self, xy: np.ndarray):
        self.cells: dict[tuple[int, int], list[tuple[float, float]]] = {}
        if len(xy):
            uniq = np.unique(xy, axis=0)
            keys = np.round(uniq / T.SNAP).astype(np.int64)
            for (kx, ky), (x, y) in zip(keys.tolist(), uniq.tolist()):
                self.cells.setdefault((kx, ky), []).append((x, y))

    def nearest(self, x: float, y: float):
        kx, ky = int(round(x / T.SNAP)), int(round(y / T.SNAP))
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for (ox, oy) in self.cells.get((kx + dx, ky + dy), ()):
                    d = math.hypot(ox - x, oy - y)
                    if d <= T.SNAP and (best is None or (d, ox, oy) < best):
                        best = (d, ox, oy)
        return None if best is None else (best[1], best[2])

    def restore(self, coords):
        out = []
        for x, y in coords:
            n = self.nearest(x, y)
            out.append(n if n is not None else (x, y))
        return out


def restore_polygon(poly: Polygon, index: VertexIndex) -> Polygon:
    shell = index.restore(list(poly.exterior.coords))
    holes = [index.restore(list(r.coords)) for r in poly.interiors]
    return Polygon(shell, holes)


def plan_shape(meshes) -> tuple[list[Polygon], bool]:
    """Union of the plan projections of the meshes.

    Returns (polygons sorted by area, largest first; restored). `restored` is False when
    restoring the original vertices would have made a polygon invalid, in which case the
    snapped polygon is kept for that polygon.
    """
    tris = plan_triangles(meshes)
    if len(tris) == 0:
        return [], True
    rings = np.concatenate([tris, tris[:, :1]], axis=1)
    union = shapely.union_all(shapely.polygons(rings), grid_size=T.SNAP)
    index = VertexIndex(tris.reshape(-1, 2))
    polys, all_ok = [], True
    for p in polygons_only(union):
        r = restore_polygon(p, index)
        if not r.is_valid or r.is_empty:
            r, all_ok = p, False
        polys.append(orient(r, sign=1.0))
    polys.sort(key=lambda p: (-round(p.area, 2), round(p.centroid.x, 3), round(p.centroid.y, 3)))
    return polys, all_ok


# ------------------------------------------------------------------------------------------
# Ring clean-up
# ------------------------------------------------------------------------------------------
def _turn_and_dist(a, b, c):
    ux, uy = b[0] - a[0], b[1] - a[1]
    vx, vy = c[0] - b[0], c[1] - b[1]
    lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
    if lu == 0 or lv == 0:
        return 0.0, 0.0
    ang = math.degrees(math.atan2(ux * vy - uy * vx, ux * vx + uy * vy))
    wx, wy = c[0] - a[0], c[1] - a[1]
    lw = math.hypot(wx, wy)
    dist = abs(wx * (b[1] - a[1]) - wy * (b[0] - a[0])) / lw if lw else math.hypot(ux, uy)
    return abs(ang), dist


def merge_collinear(ring):
    """Remove a vertex when its turning angle is below 0.1 degrees AND its distance from the
    line through its neighbours is below 1 mm (QUESTIONS.md Q30)."""
    pts = [tuple(p) for p in ring]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            ang, dist = _turn_and_dist(a, b, c)
            if (ang < T.COLLINEAR_ANGLE_DEG and dist < T.COLLINEAR_DIST) or a == b:
                del pts[i]
                changed = True
                break
    return pts


def collapse_short_edges(pts):
    """Collapse edges shorter than the minimum facade segment to their midpoint (Q29)."""
    pts = list(pts)
    collapsed = 0
    while len(pts) > 3:
        lens = [math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1])
                for i in range(len(pts))]
        i = min(range(len(pts)), key=lambda k: (lens[k], k))
        if lens[i] >= T.MIN_FACADE_SEGMENT:
            break
        j = (i + 1) % len(pts)
        mid = ((pts[i][0] + pts[j][0]) / 2, (pts[i][1] + pts[j][1]) / 2)
        pts[i] = mid
        del pts[j]
        collapsed += 1
        pts = merge_collinear(pts)
    return pts, collapsed


def start_lowest(pts):
    """Rotate a ring to start at the vertex with the lowest Y, then lowest X (Q19)."""
    k = min(range(len(pts)), key=lambda i: (round(pts[i][1], 3), round(pts[i][0], 3), i))
    return pts[k:] + pts[:k]


def ccw(pts):
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return pts if a > 0 else pts[::-1]


# ------------------------------------------------------------------------------------------
# Rectangles
# ------------------------------------------------------------------------------------------
@dataclass
class Rect:
    long: float
    short: float
    direction: tuple[float, float]  # unit vector along the long side
    ambiguous: bool
    corners: list


def min_rect(geom) -> Rect | None:
    """Minimum-area rotated rectangle (shapely.oriented_envelope, GEOS minimum-area algorithm)."""
    r = shapely.oriented_envelope(geom)
    if not isinstance(r, Polygon) or r.is_empty:
        return None
    c = list(r.exterior.coords)[:4]
    e0 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e1 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    l0, l1 = math.hypot(*e0), math.hypot(*e1)
    if l0 == 0 or l1 == 0:
        return None
    if l0 >= l1:
        long, short, d = l0, l1, (e0[0] / l0, e0[1] / l0)
    else:
        long, short, d = l1, l0, (e1[0] / l1, e1[1] / l1)
    return Rect(long, short, d, abs(l0 - l1) < T.AXIS_AMBIGUITY, c)


def footprint_of(meshes) -> Polygon | MultiPolygon | None:
    polys, _ = plan_shape(meshes)
    if not polys:
        return None
    return polys[0] if len(polys) == 1 else MultiPolygon(polys)


def section_at(mesh: Mesh, z: float, tol: float = 1e-4):
    """Plan polygon of the faces lying flat at height z (bottom or top cap of a prism)."""
    tri = mesh.verts[mesh.faces]
    flat = np.all(np.abs(tri[:, :, 2] - z) < tol, axis=1)
    t = tri[flat][:, :, :2]
    if len(t) == 0:
        return None
    a = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0])
    t = t[np.abs(a) > 1e-12]
    if len(t) == 0:
        return None
    rings = np.concatenate([t, t[:, :1]], axis=1)
    u = shapely.union_all(shapely.polygons(rings), grid_size=T.SNAP)
    polys = polygons_only(u)
    if not polys:
        return None
    index = VertexIndex(t.reshape(-1, 2))
    out = []
    for p in polys:
        r = restore_polygon(p, index)
        out.append(r if r.is_valid else p)
    return out[0] if len(out) == 1 else MultiPolygon(out)

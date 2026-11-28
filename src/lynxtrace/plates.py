"""One floor plate from slab elements and the connections between them (addendum 3, C1, which revises
addendum 2, B2; QUESTIONS.md Q53 to Q56 and Q80 onwards).

Pass 1 decides which slab elements belong together:

1. Elements: each polygon of each floor slab's plan projection, on the 0.5 mm snap grid.
2. Direct connections: two elements overlap, or touch along at least TOUCH_MIN_LENGTH. The contact zone
   is the intersection of the two elements grown by half a millimetre (the overlap plus a thin rim, or a
   thin strip along the line where they touch).
3. Bridges: the joint closing (SLAB_JOINT_MAX) and the wall-gap closing (SLAB_WALL_GAP_MAX) run on the
   union as in B2. A closing piece connects two elements that are not yet connected and lie within the
   stage's gap of each other; the part of the piece within (their distance + 1 mm) of both is the contact
   zone. Wall-gap pieces need wall footprints over WALL_BRIDGE_MIN_COVER of their area.
4. Cut at external walls: a connection is cut when at least CUT_ZONE_SHARE of its contact zone lies within
   WALL_SEARCH_DIST of walls with IsExternal TRUE in the storey's band, and each of the two elements has more
   than SLAB_OUTSIDE_SHARE of its area outside those walls grown by EDGE_STRIP_MARGIN.
5. Groups: the elements that stay connected.

Pass 2 builds each group's polygon with the B2 joining run on that group's elements alone (joints, then
wall gaps covered by walls), skipping a piece that the cut rule would cut. The floor plate is the group
with the largest area; groups within PLATE_TIE_AREA of it are equal and the smaller centroid x, then y,
decides (addendum 3, C2).

All set operations run on the 0.5 mm snap grid; afterwards the original slab vertices are restored (Q4),
so the buffering adds no floating-point noise to the outline.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import ifcopenshell.util.element
import shapely
from shapely.geometry import GeometryCollection, Polygon
from shapely.geometry.polygon import orient

from . import geometry as G
from . import tolerances as T

TOUCH = 1e-6  # a piece touches an element when they are this close (Q53)
MIN_PIECE = 1e-8  # pieces smaller than this (m2) are numerical dust
STRIP = T.SNAP  # elements are grown by this to find where they touch (Q80)


@dataclass
class WallPlan:
    guid: str
    ifc_class: str
    external: object  # True, False or None (no IsExternal property)
    poly: object  # shapely Polygon or MultiPolygon
    zmin: float
    zmax: float
    evidence: list


@dataclass
class Bridge:
    kind: str  # "joint" or "wall"
    poly: Polygon
    width: float
    walls: list = field(default_factory=list)
    unknown: bool = False  # a covering wall has no IsExternal property
    parts: set = field(default_factory=set)


@dataclass
class Rejected:
    reason: str  # "cover": a wall-gap piece that walls do not cover
    poly: Polygon
    walls: list
    parts: set  # element indices it touches


@dataclass
class Connection:
    a: int
    b: int
    kind: str  # "overlap or touch", "joint" or "wall"
    zone: object
    cut: bool = False
    cut_walls: list = field(default_factory=list)


@dataclass
class Element:
    guid: str | None
    poly: Polygon  # snapped
    outside: bool = True  # more than half of it lies outside the external walls grown by EDGE_STRIP_MARGIN


@dataclass
class Group:
    elements: list  # element indices
    polygons: list  # restored polygons, largest first
    bridges: list  # Bridge objects of pass 2
    area: float
    cx: float
    cy: float


@dataclass
class Plate:
    polygons: list  # the floor plate's outline polygon first, then every other polygon
    bridges: list  # bridges inside the floor plate's group (pass 2)
    rejected: list  # wall-gap pieces rejected by the cover rule (pass 1)
    parts: list  # element polygons
    elements: list = field(default_factory=list)
    connections: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    plate_group: int = 0
    poly_group: list = field(default_factory=list)  # group index of each polygon in `polygons`
    rival: int | None = None  # a group with at least PLATE_SIMILAR_SHARE of the plate's area (C2)

    @property
    def cuts(self) -> list:
        """Cut connections, one per pair of elements."""
        seen, out = set(), []
        for c in self.connections:
            k = (min(c.a, c.b), max(c.a, c.b))
            if c.cut and k not in seen:
                seen.add(k)
                out.append(c)
        return out

    def guids_of(self, g: int) -> list:
        return list(dict.fromkeys(self.elements[i].guid for i in self.groups[g].elements
                                  if self.elements[i].guid is not None))


def _is_external(el, pset_name):
    pset = ifcopenshell.util.element.get_pset(el, pset_name)
    if not pset or pset.get("IsExternal") is None:
        return None
    return bool(pset["IsExternal"])


def wall_plans(ctx) -> list[WallPlan]:
    """Plan footprints of every IfcWall and IfcCurtainWall, with their IsExternal value. Cached."""
    cached = getattr(ctx, "_wall_plans", None)
    if cached is not None:
        return cached
    out = []
    for w in ctx.elements["wall"]:
        m = ctx.meshes.get(w.GlobalId)
        if m is None or m.empty:
            continue
        polys, _ = G.plan_shape([m])
        if polys:
            out.append(WallPlan(w.GlobalId, w.is_a(), _is_external(w, "Pset_WallCommon"),
                                shapely.union_all(polys), m.zmin, m.zmax, [w.GlobalId]))
    for cw in ctx.elements["curtain_wall"]:
        own = ctx.meshes.get(cw.GlobalId)
        if own is not None and not own.empty:
            meshes, ev = [own], [cw.GlobalId]
        else:
            parts = ifcopenshell.util.element.get_parts(cw) or []
            meshes = [ctx.meshes[p.GlobalId] for p in parts if p.GlobalId in ctx.meshes and not ctx.meshes[p.GlobalId].empty]
            ev = [cw.GlobalId] + [p.GlobalId for p in parts if p.GlobalId in ctx.meshes]
        if not meshes:
            continue
        polys, _ = G.plan_shape(meshes)
        if polys:
            out.append(WallPlan(cw.GlobalId, cw.is_a(), _is_external(cw, "Pset_CurtainWallCommon"),
                                shapely.union_all(polys), min(m.zmin for m in meshes), max(m.zmax for m in meshes), ev))
    out.sort(key=lambda w: w.guid)
    ctx._wall_plans = out
    return out


def band_walls(ctx, z0, z1) -> list[WallPlan]:
    """Walls whose vertical extent overlaps the band z0..z1 by more than 0.01 m, whatever storey holds them."""
    if z0 is None or z1 is None:
        return []
    return [w for w in wall_plans(ctx) if min(w.zmax, z1) - max(w.zmin, z0) > T.SPAN_TOL]


def _closing_pieces(union, r):
    closed = union.buffer(r, join_style="mitre").buffer(-r, join_style="mitre")
    added = shapely.difference(shapely.set_precision(closed, T.SNAP), shapely.set_precision(union, T.SNAP),
                               grid_size=T.SNAP)
    return [p for p in G.polygons_only(added) if p.area > MIN_PIECE]


def _touching(piece, parts):
    return {i for i, p in enumerate(parts) if piece.distance(p) <= TOUCH}


def _width(piece):
    """Gap width of a bridge: the diameter of the largest circle inside it (Q55)."""
    return 2.0 * shapely.maximum_inscribed_circle(piece, 1e-6).length


def _sort_key(p):
    c = p.centroid
    return (-round(p.area, 2), round(c.x, 3), round(c.y, 3))


class _Walls:
    """Wall footprints of the storey's band, prepared for the cover and cut tests."""

    def __init__(self, walls: list[WallPlan]):
        self.walls = walls
        self.union = shapely.union_all([w.poly for w in walls]) if walls else GeometryCollection()
        self.ext = [w for w in walls if w.external is True]
        if self.ext:
            ext_union = shapely.union_all([w.poly for w in self.ext])
            self.near = ext_union.buffer(T.WALL_SEARCH_DIST)
            self.grown = ext_union.buffer(T.EDGE_STRIP_MARGIN)
        else:
            self.near = self.grown = None

    def outside(self, poly) -> bool:
        if self.grown is None or poly.area <= 0:
            return True
        return poly.difference(self.grown).area > T.SLAB_OUTSIDE_SHARE * poly.area

    def zone_near(self, zone) -> bool:
        """At least CUT_ZONE_SHARE of the zone lies within WALL_SEARCH_DIST of external walls."""
        if self.near is None or zone.area <= 0:
            return False
        return zone.intersection(self.near).area >= T.CUT_ZONE_SHARE * zone.area

    def walls_near(self, zone) -> list:
        return sorted(w.guid for w in self.ext if w.poly.distance(zone) <= T.WALL_SEARCH_DIST)


def _elements(items) -> list[Element]:
    out = []
    for it in items:
        guid, poly = (it if isinstance(it, tuple) else (None, it))
        q = shapely.set_precision(poly, T.SNAP)
        if not q.is_valid:
            q = shapely.make_valid(q)
        for p in G.polygons_only(q):
            if p.area > MIN_PIECE:
                out.append(Element(guid, orient(p, sign=1.0)))
    return out


def _bridge_pairs(piece, touched, connected, els, max_gap):
    """Pairs of elements that this closing piece connects: not yet connected, at most max_gap apart; the zone is
    the part of the piece within their distance plus BRIDGE_ZONE_TOL of both (Q82)."""
    out = []
    for i, a in enumerate(touched):
        for b in touched[i + 1:]:
            if (min(a, b), max(a, b)) in connected:
                continue
            g = els[a].poly.distance(els[b].poly)
            if g > max_gap + T.BRIDGE_ZONE_TOL:
                continue
            r = g + T.BRIDGE_ZONE_TOL
            zone = piece.intersection(els[a].poly.buffer(r)).intersection(els[b].poly.buffer(r))
            if zone.area > MIN_PIECE:
                out.append((a, b, zone))
    return out


def _connections(els: list[Element], walls: _Walls):
    """Pass 1: direct connections, joint and wall-gap bridges, cover rejections."""
    polys = [e.poly for e in els]
    tree = shapely.STRtree(polys)
    conns, connected = [], set()
    if len(els) > 1:
        idx = tree.query(polys, predicate="dwithin", distance=2 * STRIP)
        for a, b in sorted({(int(min(i, j)), int(max(i, j))) for i, j in zip(*idx) if i != j}):
            zone = shapely.intersection(polys[a].buffer(STRIP, join_style="mitre"),
                                        polys[b].buffer(STRIP, join_style="mitre"))
            if zone.area >= 2 * STRIP * T.TOUCH_MIN_LENGTH:
                conns.append(Connection(a, b, "overlap or touch", zone))
                connected.add((a, b))
    rejected = []
    if len(els) < 2:
        return conns, rejected
    union = shapely.union_all(polys, grid_size=T.SNAP)
    joint_pieces = []
    for piece in _closing_pieces(union, T.SLAB_JOINT_MAX / 2):
        touched = sorted(int(i) for i in tree.query(piece, predicate="dwithin", distance=TOUCH))
        new = _bridge_pairs(piece, touched, connected, els, T.SLAB_JOINT_MAX)
        if new:
            joint_pieces.append(piece)
            conns += [Connection(a, b, "joint", z) for a, b, z in new]
    connected2 = connected | {(min(c.a, c.b), max(c.a, c.b)) for c in conns}
    union2 = shapely.union_all(polys + joint_pieces, grid_size=T.SNAP) if joint_pieces else union
    for piece in _closing_pieces(union2, T.SLAB_WALL_GAP_MAX / 2):
        touched = sorted(int(i) for i in tree.query(piece, predicate="dwithin", distance=TOUCH))
        new = _bridge_pairs(piece, touched, connected2, els, T.SLAB_WALL_GAP_MAX)
        if not new:
            continue
        touching = [w for w in walls.walls if w.poly.intersection(piece).area > MIN_PIECE]
        covered = piece.intersection(walls.union).area if walls.walls else 0.0
        if covered < T.WALL_BRIDGE_MIN_COVER * piece.area:
            rejected.append(Rejected("cover", piece, [w.guid for w in touching], set(touched)))
            continue
        conns += [Connection(a, b, "wall", z) for a, b, z in new]
    for c in conns:
        if walls.zone_near(c.zone) and els[c.a].outside and els[c.b].outside and not _stacked(els[c.a], els[c.b]):
            c.cut, c.cut_walls = True, walls.walls_near(c.zone)
    return conns, rejected


def _stacked(a: Element, b: Element) -> bool:
    """Two slabs that lie mostly one over the other (their overlap covers at least SLAB_OUTSIDE_SHARE of the smaller)
    are one piece of floor: no wall can stand between them, so their connection is never cut (Q88)."""
    small = min(a.poly.area, b.poly.area)
    return small > 0 and shapely.intersection(a.poly, b.poly).area >= T.SLAB_OUTSIDE_SHARE * small


def _groups(n: int, conns) -> list[list[int]]:
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for c in conns:
        if not c.cut:
            ra, rb = find(c.a), find(c.b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    out = {}
    for i in range(n):
        out.setdefault(find(i), []).append(i)
    return [out[k] for k in sorted(out)]


def _join_group(els: list[Element], members: list[int], walls: _Walls, index: G.VertexIndex) -> Group:
    """Pass 2: the B2 joining on one group's elements, skipping a piece the cut rule would cut."""
    polys = [els[i].poly for i in members]
    union = shapely.union_all(polys, grid_size=T.SNAP)
    parts = G.polygons_only(union)
    bridges = []

    def cut(piece):
        if not walls.zone_near(piece):
            return False
        return sum(1 for i in members if els[i].outside and piece.distance(els[i].poly) <= TOUCH) >= 2

    if len(parts) > 1:
        for piece in _closing_pieces(union, T.SLAB_JOINT_MAX / 2):
            idx = _touching(piece, parts)
            if len(idx) >= 2 and not cut(piece):
                bridges.append(Bridge("joint", piece, _width(piece), parts=idx))
    union2 = shapely.union_all(parts + [b.poly for b in bridges], grid_size=T.SNAP) if bridges else union
    parts2 = G.polygons_only(union2)
    if len(parts2) > 1:
        for piece in _closing_pieces(union2, T.SLAB_WALL_GAP_MAX / 2):
            idx = _touching(piece, parts2)
            if len(idx) < 2:
                continue
            touching = [w for w in walls.walls if w.poly.intersection(piece).area > MIN_PIECE]
            covered = piece.intersection(walls.union).area if walls.walls else 0.0
            if covered < T.WALL_BRIDGE_MIN_COVER * piece.area or cut(piece):
                continue
            bridges.append(Bridge("wall", piece, _width(piece), [w.guid for w in touching],
                                  any(w.external is None for w in touching), idx))
    walls_b = [b.poly for b in bridges if b.kind == "wall"]
    union3 = shapely.union_all(parts2 + walls_b, grid_size=T.SNAP) if walls_b else union2
    final = []
    for p in G.polygons_only(union3):
        r = G.restore_polygon(p, index)
        final.append(orient(r if r.is_valid and not r.is_empty else p, sign=1.0))
    final.sort(key=_sort_key)
    area = sum(p.area for p in final)
    c = shapely.union_all(final).centroid if final else None
    return Group(members, final, bridges, area, c.x if c else 0.0, c.y if c else 0.0)


def join(items: list, walls: list[WallPlan], index: G.VertexIndex) -> Plate:
    """The floor plate of one storey. `items` are (GlobalId, polygon) pairs or bare polygons."""
    els = _elements(items)
    w = _Walls(walls)
    for e in els:
        e.outside = w.outside(e.poly)
    conns, rejected = _connections(els, w)
    groups = [_join_group(els, m, w, index) for m in _groups(len(els), conns)]
    groups = [g for g in groups if g.polygons]
    if not groups:
        return Plate([], [], rejected, [e.poly for e in els], els, conns, [], 0, [], None)
    top = max(g.area for g in groups)
    equal = [i for i, g in enumerate(groups) if top - g.area <= T.PLATE_TIE_AREA + 1e-9]
    pg = min(equal, key=lambda i: (round(groups[i].cx, 3), round(groups[i].cy, 3), i))
    rivals = [i for i, g in enumerate(groups) if i != pg and g.area >= T.PLATE_SIMILAR_SHARE * groups[pg].area]
    rival = max(rivals, key=lambda i: (groups[i].area, -i)) if rivals else None
    main = groups[pg].polygons[0]
    rest = [(p, pg) for p in groups[pg].polygons[1:]]
    rest += [(p, i) for i, g in enumerate(groups) if i != pg for p in g.polygons]
    rest.sort(key=lambda t: _sort_key(t[0]))
    return Plate([main] + [p for p, _ in rest], groups[pg].bridges, rejected, [e.poly for e in els], els, conns,
                 groups, pg, [pg] + [i for _, i in rest], rival)


def relation(i: int, plate: Plate) -> tuple[str, list]:
    """Why polygon i (1 or more) of the plate's list is not part of the floor plate, with the walls that decided it
    (Q54, Q85). Links to the floor plate decide first, then any link: a cut connection gives "beyond an external
    wall", a wall-gap piece rejected for lack of wall cover gives "gap not covered by a wall"."""
    g = plate.poly_group[i]
    pg = plate.plate_group
    mine = set(plate.groups[g].elements)
    other = set(plate.groups[pg].elements) if g != pg else set()

    def links(targets):
        cuts = [c for c in plate.connections if c.cut and (
            (c.a in mine and (not targets or c.b in targets)) or (c.b in mine and (not targets or c.a in targets)))]
        rej = [r for r in plate.rejected if r.parts & mine and (not targets or r.parts & targets)]
        return cuts, rej

    for targets in ([other] if other else []) + [set()]:
        cuts, rej = links(targets)
        if cuts:
            return "beyond an external wall", sorted({w for c in cuts for w in c.cut_walls})
        if rej:
            return "gap not covered by a wall", sorted({w for r in rej for w in r.walls})
    return "gap wider than 0.60 m", []

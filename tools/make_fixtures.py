#!/usr/bin/env python3
"""Synthetic fixture generator for LYNX TRACE (spec section 9.1).

Builds the class S benchmark buildings as IFC files and writes their ground truth
analytically, from the generator's own parameters.

Rule R7: this module imports ifcopenshell (to write IFC entities) and the standard library.
It never imports or calls any lynxtrace code. The geometry needed for the ground truth
(areas, minimum rotated rectangles, wall support) is computed here by small, separate
routines written for this purpose. A test checks the imports.

Usage:
    python tools/make_fixtures.py            # write every fixture and ground-truth file
    python tools/make_fixtures.py --out DIR  # write into another folder (used by the tests)
    python tools/make_fixtures.py --only S2 S2_mm
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import io
import json
import math
import statistics
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid

GENERATOR = "LYNX TRACE fixture generator"
GEN_VERSION = "0.1"
GEN_DATE = "2026-11-26"
SCOPE_DATE = "2026-11-27"  # addendum 2, B5: every metadata file declares its scope
TIMESTAMP = "2026-01-01T00:00:00"
CREATION_EPOCH = 1767225600  # 2026-01-01T00:00:00Z
NAMESPACE = uuid.UUID("5b0c3f8e-2a51-4c1e-9a4e-6c7d1f0a9b11")
ROOT = Path(__file__).resolve().parents[1]

# Definitions restated from spec section 7, independently of lynxtrace (R7).
WALL_SEARCH = 0.5  # 7.4
PROXY_MIN_HEIGHT, PROXY_SLENDER, PROXY_MAX_AREA, LEAN_LIMIT = 2.0, 4.0, 1.5, 1.0  # 7.5
SAMPLE_INSET, SAMPLE_T = 0.25, (0.25, 0.5, 0.75)  # addendum A1

Pt = tuple  # (x, y)


# ----------------------------------------------------------------------------------------
# Building description
# ----------------------------------------------------------------------------------------
@dataclass
class Slab:
    outline: list  # CCW polygon, design plan coordinates, metres
    thickness: float
    ptype: str = "FLOOR"
    holes: list = field(default_factory=list)  # each written as an IfcOpeningElement
    qto: bool = True
    z_offset: float = 0.0  # top of slab relative to storey elevation
    note: str = ""


@dataclass
class PitchedSlab:
    """A pitched roof slab: a rectangle in plan (x0..x1, ya..yb) whose underside rises or falls linearly
    from za at y = ya to zb at y = yb (absolute Z). Thickness is measured vertically (addendum 2, B1)."""
    x0: float
    x1: float
    ya: float
    yb: float
    za: float
    zb: float
    tv: float
    ptype: str = "ROOF"
    roof_part: bool = False  # True: written as a part of an IfcRoof

    def underside(self, x, y):
        return self.za + (y - self.ya) / (self.yb - self.ya) * (self.zb - self.za)

    def plan(self):
        return rect(self.x0, self.ya, self.x1, self.yb)

    def top_max(self):
        return max(self.za, self.zb) + self.tv


@dataclass
class Wall:
    footprint: list  # polygon, design plan coordinates
    base: float  # relative to storey elevation
    height: float
    external: object = True  # True, False, or None (no IsExternal property)
    openings: list = field(default_factory=list)  # [WallOpening], addendum A3


@dataclass
class WallOpening:
    """A window or door in a wall that runs along slab edge p->q (addendum A3)."""
    cls: str  # IfcWindow or IfcDoor
    edge: tuple  # (p, q): the slab edge the wall runs along
    s0: float  # start along the edge, from p
    width: float
    sill: float  # above the storey's slab top
    height: float
    wall_t: float  # wall thickness (inward from the edge)


@dataclass
class CurtainWall:
    footprint: list  # used when parts is empty
    base: float
    height: float
    parts: list = field(default_factory=list)  # [(ifc_class, predefined_type, footprint)]


@dataclass
class Column:
    pos: Pt  # centre of the bottom footprint, design plan coordinates
    base: float  # absolute Z
    top: float  # absolute Z
    profile: tuple  # ("rect", a, b) or ("circle", r)
    lean: Pt = (0.0, 0.0)  # horizontal offset of the top centre from the bottom centre
    cls: str = "IfcColumn"


@dataclass
class Roof:
    outline: list
    thickness: float
    top: float  # absolute Z


@dataclass
class Storey:
    name: str
    elevation: float
    slabs: list = field(default_factory=list)
    walls: list = field(default_factory=list)
    curtain_walls: list = field(default_factory=list)
    columns: list = field(default_factory=list)
    roof: object = None
    terraces: list = field(default_factory=list)  # extra IfcRoof elements (setback variant)
    pitched: list = field(default_factory=list)  # [PitchedSlab], roof slabs contained in the storey (S5)
    expected: object = None  # S6: the floor plate and its joining, written from the design (dict)


@dataclass
class Building:
    id: str
    base_id: str
    variant: str
    description: str
    storeys: list
    schema: str = "IFC4"
    unit: str = "m"
    true_north: object = 0.0  # degrees anticlockwise from project +Y, or None (absent)
    site_rotation: float = 0.0  # degrees anticlockwise
    site_offset: Pt = (0.0, 0.0)
    latlon: object = (46.0569, 14.5058)  # or None
    site_elevation: object = 295.0
    map_conversion: object = None  # dict or None
    write_elevation: bool = True


# ----------------------------------------------------------------------------------------
# Small geometry routines (independent of lynxtrace)
# ----------------------------------------------------------------------------------------
def area(poly):
    s = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def centroid(poly):
    a = area(poly)
    cx = cy = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        f = x1 * y2 - x2 * y1
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    return (cx / (6 * a), cy / (6 * a))


def hull(points):
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def min_rect(points):
    """Minimum-area rectangle over all hull edge directions. Returns (long, short, long_dir)."""
    h = hull(points)
    best = None
    for i in range(len(h)):
        x1, y1 = h[i]
        x2, y2 = h[(i + 1) % len(h)]
        d = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        a = [px * ux + py * uy for px, py in h]
        b = [-px * uy + py * ux for px, py in h]
        w, l = max(a) - min(a), max(b) - min(b)
        if best is None or w * l < best[0] - 1e-12:
            best = (w * l, w, l, (ux, uy))
    _, w, l, (ux, uy) = best
    if w >= l:
        return w, l, (ux, uy)
    return l, w, (-uy, ux)


def rot(p, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def clip_halfplane(poly, a, b, c):
    """Keep the part of a convex polygon where a*x + b*y <= c (Sutherland-Hodgman)."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def in_poly(pt, poly, tol=1e-9):
    """Point in polygon, boundary included (ray casting plus an edge-distance test)."""
    x, y = pt
    n = len(poly)
    inside = False
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2)) if L2 else 0.0
        if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= tol:
            return True
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * dx / dy:
            inside = not inside
    return inside


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def strip(p, q, d0, d1, s0=0.0, s1=None):
    """Polygon along edge p->q between normal offsets d0..d1 (positive = outward for a CCW
    ring, i.e. to the right of p->q) and between distances s0..s1 from p along the edge."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    s1 = L if s1 is None else s1
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    nx, ny = uy, -ux

    def at(s, d):
        return (p[0] + ux * s + nx * d, p[1] + uy * s + ny * d)

    pts = [at(s0, d0), at(s1, d0), at(s1, d1), at(s0, d1)]
    return pts if area(pts) > 0 else pts[::-1]


# ----------------------------------------------------------------------------------------
# Base buildings
# ----------------------------------------------------------------------------------------
def make_s1():
    t, h_wall, roof_t = 0.30, 3.0, 0.30
    outline = rect(0, 0, 12, 8)
    w = 0.25
    south_edge, east_edge = ((0.0, 0.0), (12.0, 0.0)), ((12.0, 0.0), (12.0, 8.0))
    walls = [
        Wall(rect(0, 0, 12, w), 0.0, h_wall, openings=[  # south, full length, two windows
            WallOpening("IfcWindow", south_edge, 2.0, 1.5, 0.9, 1.5, w),
            WallOpening("IfcWindow", south_edge, 7.0, 1.5, 0.9, 1.5, w)]),
        Wall(rect(0, 8 - w, 12, 8), 0.0, h_wall),  # north, full length
        Wall(rect(0, w, w, 8 - w), 0.0, h_wall),  # west, between
        Wall(rect(12 - w, w, 12, 8 - w), 0.0, h_wall, openings=[  # east, between, one door
            WallOpening("IfcDoor", east_edge, 3.0, 1.0, 0.0, 2.2, w)]),
    ]
    st = Storey("Ground floor", 0.0, slabs=[Slab(outline, t, "BASESLAB", qto=False)], walls=walls,
                roof=Roof(outline, roof_t, h_wall + roof_t))
    return Building("S1", "S1", "base", "Single storey, rectangle 12.0 by 8.0 m, external walls with two "
                    "windows and a door, no TrueNorth in the file (default applies), no quantity sets.", [st], true_north=None)


def make_s2():
    L, W, f2f, t, n = 24.0, 12.0, 3.3, 0.25, 4
    outline = rect(0, 0, L, W)
    storeys = []
    for i in range(n):
        e = round(i * f2f, 6)
        cw_s = CurtainWall(strip((0, 0), (L, 0), 0.1, 0.2), 0.0, f2f)
        cw_n = CurtainWall(strip((L, W), (0, W), 0.1, 0.2), 0.0, f2f)
        wall_h = f2f - t if i < n - 1 else f2f - 0.30
        walls = [Wall(rect(0, 0, 0.3, W), 0.0, wall_h), Wall(rect(L - 0.3, 0, L, W), 0.0, wall_h)]
        cols = [Column((x, y), e, e + f2f, ("rect", 0.4, 0.4)) for y in (0.3, 6.0, 11.7) for x in (6.0, 12.0, 18.0)]
        st = Storey(f"Level {i + 1}", e, slabs=[Slab(outline, t, "BASESLAB" if i == 0 else "FLOOR")],
                    walls=walls, curtain_walls=[cw_s, cw_n], columns=cols)
        storeys.append(st)
    storeys[-1].roof = Roof(outline, 0.30, n * f2f)
    mc = {"eastings": 462000.0, "northings": 101000.0, "orthogonal_height": 295.0, "rotation": 0.0,
          "scale": 1.0, "crs": "EPSG:3794"}
    return Building("S2", "S2", "base", "Four storeys, rectangle 24.0 by 12.0 m, floor to floor 3.3 m, "
                    "column grid at 6.0 m, curtain walls on the long facades, solid external walls on the "
                    "short facades, map conversion, quantity sets.", storeys, map_conversion=mc)


def make_s3():
    f2f, t, n = 3.2, 0.22, 5
    outline = [(0, 0), (30, 0), (30, 12), (12, 12), (12, 24), (0, 24)]
    hole = rect(2, 14, 5, 20)
    storeys = []
    for i in range(n):
        e = round(i * f2f, 6)
        walls = pinwheel_walls(outline, 0.25, 0.0, f2f - t if i < n - 1 else f2f - 0.30)
        cols = [Column(p, e, e + f2f, ("rect", 0.35, 0.35)) for p in ((6, 6), (18, 6), (24, 6), (6, 18))]
        cols.append(Column((12, 6), e, e + f2f, ("circle", 0.25)))
        slabs = [Slab(outline, t, "BASESLAB" if i == 0 else "FLOOR", holes=[] if i == 0 else [hole])]
        if i == 1:
            cols.append(Column((27, 9), 0.0, 2 * f2f, ("rect", 0.5, 0.5)))  # double height, in storey 1
            slabs.append(Slab(rect(2, 18, 5, 19.5), 0.18, "LANDING", qto=False, z_offset=-1.6,
                              note="stair landing inside the opening; excluded from the storey outline"))
        st = Storey(f"Level {i + 1}", e, slabs=slabs, walls=walls, columns=cols)
        storeys.append(st)
    # the double-height column belongs to storey 1: move it there
    dh = storeys[1].columns.pop()
    storeys[0].columns.append(dh)
    storeys[-1].roof = Roof(outline, 0.30, n * f2f)
    return Building("S3", "S3", "base", "Five storeys, L-shaped plan, external walls, stair opening in "
                    "storeys 2 to 5, a landing slab, one circular column per storey, one double-height column.",
                    storeys, true_north=-8.0)


def s4_outline():
    a, b = math.radians(12.0), math.radians(25.0)
    xc = 32.0 - 16.0 * math.tan(a)
    yd = 16.0 + xc * math.tan(b)
    return [(0.0, 0.0), (32.0, 0.0), (xc, 16.0), (0.0, yd)]


S4_ELEV = [0.0, 3.6, 7.0, 10.4, 13.8, 17.2]
S4_TOP = 20.6
S4_T = 0.28


def s4_setback_outline(w):
    """S4 outline with the west side moved to x = w."""
    A, B, C, D = s4_outline()
    return [(w, 0.0), B, C, (w, D[1] - w * math.tan(math.radians(25.0)))]


def s4_storey(i, w=0.0):
    n = len(S4_ELEV)
    e = S4_ELEV[i]
    f2f = (S4_ELEV[i + 1] if i < n - 1 else S4_TOP) - e
    t = S4_T
    A, B, C, D = s4_setback_outline(w)
    outline = [A, B, C, D]
    if True:
        wall_h = f2f - (t if i < n - 1 else 0.30)
        xs = 0.3 * math.tan(math.radians(12.0))
        south = Wall([(w, 0), (32, 0), (32 - xs, 0.3), (w, 0.3)], 0.0, wall_h)
        west = Wall(rect(w, 0.3, w + 0.3, 28.5 if w == 0 else 26.0), 0.0, wall_h)
        east_cw = CurtainWall(strip(B, C, 0.05, 0.15), 0.0, f2f)
        # north facade: curtain wall with no own body; plates in front, mullions behind them
        Ln = math.hypot(D[0] - C[0], D[1] - C[1])
        parts = []
        k = int(Ln // 1.5)
        stations = [j * 1.5 for j in range(k + 1)] + ([Ln] if Ln - k * 1.5 > 1e-9 else [])
        for j in range(len(stations) - 1):
            parts.append(("IfcPlate", "CURTAIN_PANEL", strip(C, D, 0.15, 0.20, stations[j], stations[j + 1])))
        for s in stations:
            s0, s1 = max(0.0, s - 0.025), min(Ln, s + 0.025)
            parts.append(("IfcMember", "MULLION", strip(C, D, 0.0, 0.15, s0, s1)))
        north_cw = CurtainWall([], 0.0, f2f, parts=parts)
        cols = [Column(p, e, e + f2f, ("rect", 0.45, 0.45)) for p in ((8, 8), (16, 8), (24, 8), (8, 16), (16, 16))]
        if i == 0:
            cols.append(Column((24.0, 14.0), e, e + f2f, ("rect", 0.4, 0.4), lean=(0.5, 0.0)))
        st = Storey(f"Level {i + 1}", e, slabs=[Slab(outline, t, "BASESLAB" if i == 0 else "FLOOR")],
                    walls=[south, west], curtain_walls=[east_cw, north_cw], columns=cols)
    return st


def make_s4():
    storeys = [s4_storey(i) for i in range(len(S4_ELEV))]
    storeys[-1].roof = Roof(s4_setback_outline(0.0), 0.30, S4_TOP)
    return Building("S4", "S4", "base", "Six storeys, quadrilateral plan with façade planes at 12 and 25 "
                    "degrees to the orthogonal grid, external walls on two façades, a curtain wall with its "
                    "own body, a curtain wall made of plates and mullions, columns, one inclined column.",
                    storeys, true_north=0.0)


def make_s5():
    """Two storeys; the attic holds one FLOOR slab, 0.1 m inside the storey below, and two pitched slabs
    typed ROOF with a 0.5 m overhang (addendum 2, B9)."""
    pitch = math.tan(math.radians(35.0))
    tv = 0.25 / math.cos(math.radians(35.0))
    z_wall = 3.4  # underside of the roof above the wall line y = 0 and y = 8
    lower = Storey("Ground floor", 0.0, slabs=[Slab(rect(0, 0, 10, 8), 0.25, "BASESLAB", qto=False)],
                   walls=pinwheel_walls(rect(0, 0, 10, 8), 0.25, 0.0, 2.8))
    attic = Storey("Attic", 3.0, slabs=[Slab(rect(0.1, 0.1, 9.9, 7.9), 0.20, "FLOOR", qto=False)])
    attic.pitched = [
        PitchedSlab(-0.5, 10.5, -0.5, 4.0, z_wall - 0.5 * pitch, z_wall + 4.0 * pitch, tv),
        PitchedSlab(-0.5, 10.5, 4.0, 8.5, z_wall + 4.0 * pitch, z_wall - 0.5 * pitch, tv),
    ]
    return Building("S5_roof_slabs", "S5_roof_slabs", "base",
                    "Two storeys; the attic contains one FLOOR slab and two pitched slabs typed ROOF (35 degrees) with "
                    "a 0.5 m overhang. Roof slabs are left out of storey slab values but set the building height and "
                    "count as the slab above.", [lower, attic], true_north=0.0, latlon=(46.0569, 14.5058))


def make_s6(kind="base"):
    """One storey of precast strips with 10 mm joints, a second zone beyond a 0.2 m internal wall, a porch
    beyond a 0.3 m external wall, a 30 mm notch, a 50 by 50 mm hole and a 1.0 by 1.0 m shaft (addendum 2, B9).
    kind: "base", "noext" (no wall has IsExternal) or "nowall" (a 0.3 m gap with no wall instead of the
    internal wall); addendum 3, C5: "balcony", "terrace", "edgestrip" (on top of the base) and "twoplates" (its own
    plan). The expected floor plate is written analytically from the same numbers."""
    if kind == "twoplates":
        return make_s6_twoplates()
    t = 0.20
    strips = [(0.0, 2.495), (2.505, 5.495), (5.505, 8.495), (8.505, 12.0)]  # joints off the quarter points
    zb_x0 = 12.3 if kind == "nowall" else 12.2
    notch = (15.0, 15.03, 0.2)  # x0, x1, depth
    zone_b = [(zb_x0, 0.0), (notch[0], 0.0), (notch[0], notch[2]), (notch[1], notch[2]), (notch[1], 0.0),
              (18.0, 0.0), (18.0, 6.0), (zb_x0, 6.0)]
    tiny = rect(4.0, 3.0, 4.05, 3.05)
    shaft = rect(14.0, 3.0, 15.0, 4.0)
    porch = rect(18.3, 1.5, 21.0, 4.5)
    slabs = [Slab(rect(x0, 0.0, x1, 6.0), t, "FLOOR", holes=[tiny] if i == 1 else [], qto=False,
                  note="precast strip") for i, (x0, x1) in enumerate(strips)]
    slabs.append(Slab(zone_b, t, "FLOOR", holes=[shaft], qto=False, note="second zone with a notch and a shaft"))
    slabs.append(Slab(porch, t, "FLOOR", qto=False, note="porch beyond the external wall"))
    ext = None if kind == "noext" else True
    internal = None if kind == "noext" else False
    walls = [
        Wall(rect(-0.3, -0.3, 18.3, 0.0), -t, 3.0 + t, ext),  # south
        Wall(rect(-0.3, 6.0, 18.3, 6.3), -t, 3.0 + t, ext),  # north
        Wall(rect(-0.3, 0.0, 0.0, 6.0), -t, 3.0 + t, ext),  # west
        Wall(rect(18.0, 0.0, 18.3, 6.0), -t, 3.0 + t, ext),  # east, between the hall and the porch
    ]
    if kind != "nowall":
        walls.append(Wall(rect(12.0, 0.0, 12.2, 6.0), -t, 3.0 + t, internal))  # internal wall in the 0.2 m gap
    base_plate = [(0.0, 0.0), (notch[0], 0.0), (notch[0], notch[2]), (notch[1], notch[2]), (notch[1], 0.0),
                  (18.0, 0.0), (18.0, 6.0), (0.0, 6.0)]
    if kind == "balcony":  # touches strips 2 and 3 along the south edge, under the external south wall
        balcony = rect(4.0, -1.5, 8.0, 0.0)
        slabs.append(Slab(balcony, t, "FLOOR", qto=False, note="balcony outside the external south wall"))
        exp = {"plate": base_plate, "holes": [shaft], "joints": 3, "wall_gaps": 1, "largest_gap": 0.2, "cuts": 3,
               "others": [(porch, "beyond an external wall"), (balcony, "beyond an external wall")]}
    elif kind == "terrace":  # beyond a 10 mm joint under the external north wall, along strips 1 to 3
        terrace = rect(1.0, 6.01, 7.0, 8.0)
        slabs.append(Slab(terrace, t, "FLOOR", qto=False, note="terrace beyond a joint along the external north wall"))
        exp = {"plate": base_plate, "holes": [shaft], "joints": 3, "wall_gaps": 1, "largest_gap": 0.2, "cuts": 4,
               "others": [(porch, "beyond an external wall"), (terrace, "beyond an external wall")]}
    elif kind == "edgestrip":  # 0.3 m wide under the external west wall, beyond a 10 mm joint
        slabs.append(Slab(rect(-0.31, 0.0, -0.01, 6.0), t, "FLOOR", qto=False, note="edge strip under the west wall"))
        plate = [(-0.31, 0.0)] + base_plate[1:7] + [(-0.31, 6.0)]
        exp = {"plate": plate, "holes": [shaft], "joints": 4, "wall_gaps": 1, "largest_gap": 0.2, "cuts": 1,
               "others": [(porch, "beyond an external wall")]}
    elif kind == "base":
        exp = {"plate": base_plate, "holes": [shaft], "joints": 3, "wall_gaps": 1, "largest_gap": 0.2,
               "others": [(porch, "beyond an external wall")]}
    elif kind == "noext":
        plate = base_plate[:6] + [(18.0, 1.5), (21.0, 1.5), (21.0, 4.5), (18.0, 4.5)] + base_plate[6:]
        exp = {"plate": plate, "holes": [shaft], "joints": 3, "wall_gaps": 2, "largest_gap": 0.3, "others": []}
    else:
        exp = {"plate": rect(0.0, 0.0, 12.0, 6.0), "holes": [], "joints": 3, "wall_gaps": 0, "largest_gap": 0.01,
               "others": [(zone_b, "gap not covered by a wall"), (porch, "beyond an external wall")]}
    st = Storey("Ground floor", 0.0, slabs=slabs, walls=walls, roof=Roof(rect(-0.3, -0.3, 21.3, 6.3), 0.30, 3.3))
    st.expected = exp
    names = {"base": ("S6_split_slabs", "base", ""),
             "noext": ("S6_split_slabs_noext", "noext", " Variant: no wall carries an IsExternal property."),
             "nowall": ("S6_split_slabs_nowall", "nowall", " Variant: a 0.3 m gap with no wall instead of the "
                                                            "internal wall."),
             "balcony": ("S6_split_slabs_balcony", "balcony", " Variant: a separate FLOOR slab 4.0 by 1.5 m touches "
                         "the strips' south edge under the external south wall (a balcony); it stays out."),
             "terrace": ("S6_split_slabs_terrace", "terrace", " Variant: a FLOOR slab 6.0 by 1.99 m beyond a 10 mm joint "
                         "that runs under the external north wall (a terrace); it stays out."),
             "edgestrip": ("S6_split_slabs_edgestrip", "edgestrip", " Variant: an edge strip 0.3 m wide under the "
                           "external west wall, beyond a 10 mm joint; it stays in.")}
    bid, var, extra = names[kind]
    return Building(bid, "S6_split_slabs", var, "One storey of four precast strips with 10 mm joints, a second zone "
                    "beyond a 0.2 m internal wall, a porch beyond a 0.3 m external wall, a 30 mm notch, a 50 by 50 mm "
                    "hole and a 1.0 by 1.0 m shaft." + extra, [st], true_north=0.0)


def make_s6_twoplates():
    """Two equal floor plates, 8.0 by 6.0 m each, on either side of a 0.2 m wall with IsExternal TRUE (a party wall
    exported as external), each within its own external walls (addendum 3, C5). The tie rule decides: the plate is
    the one whose centroid has the smaller x."""
    t = 0.20
    a, b = rect(0.0, 0.0, 8.0, 6.0), rect(8.2, 0.0, 16.2, 6.0)
    slabs = [Slab(a, t, "FLOOR", qto=False, note="west dwelling"), Slab(b, t, "FLOOR", qto=False, note="east dwelling")]
    walls = [
        Wall(rect(-0.3, -0.3, 16.5, 0.0), -t, 3.0 + t, True),  # south
        Wall(rect(-0.3, 6.0, 16.5, 6.3), -t, 3.0 + t, True),  # north
        Wall(rect(-0.3, 0.0, 0.0, 6.0), -t, 3.0 + t, True),  # west
        Wall(rect(16.2, 0.0, 16.5, 6.0), -t, 3.0 + t, True),  # east
        Wall(rect(8.0, 0.0, 8.2, 6.0), -t, 3.0 + t, True),  # between the two dwellings
    ]
    st = Storey("Ground floor", 0.0, slabs=slabs, walls=walls, roof=Roof(rect(-0.3, -0.3, 16.5, 6.3), 0.30, 3.3))
    st.expected = {"plate": a, "holes": [], "joints": 0, "wall_gaps": 0, "largest_gap": None, "cuts": 1,
                   "others": [(b, "beyond an external wall")]}
    return Building("S6_split_slabs_twoplates", "S6_split_slabs", "twoplates", "Two equal floor plates, 8.0 by 6.0 m, "
                    "on either side of a 0.2 m wall with IsExternal TRUE. The plate is the one whose centroid has the "
                    "smaller x (tie rule).", [st], true_north=0.0)


def pinwheel_walls(outline, t, base, height):
    """One wall per edge, inside the slab, flush with the slab edge. At a convex corner the wall
    stops one thickness short so that the next wall can start at the corner."""
    walls = []
    n = len(outline)
    for i in range(n):
        p, q, r = outline[i], outline[(i + 1) % n], outline[(i + 2) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        convex = (q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0]) > 0
        walls.append(Wall(strip(p, q, -t, 0.0, 0.0, L - t if convex else L), base, height))
    return walls


# ----------------------------------------------------------------------------------------
# Variants
# ----------------------------------------------------------------------------------------
def split_slab(slab, cuts):
    pieces = []
    poly = slab.outline
    lo = None
    for c in list(cuts) + [None]:
        piece = poly
        if lo is not None:
            piece = clip_halfplane(piece, -1, 0, -lo)
        if c is not None:
            piece = clip_halfplane(piece, 1, 0, c)
        if area(piece) < 0:
            piece = piece[::-1]
        s = copy.deepcopy(slab)
        s.outline = piece
        s.note = "piece of a split slab"
        pieces.append(s)
        lo = c
    return pieces


def variant(base, name):
    b = copy.deepcopy(base)
    b.id = f"{base.id}_{name}"
    b.variant = name
    if name == "mm":
        b.unit = "mm"
        b.description += " Variant: project length unit is millimetres."
    elif name == "ifc2x3":
        b.schema = "IFC2X3"
        b.description += " Variant: written as IFC2X3 (no quantity sets: their IFC2X3 names are not verified, see Q13)."
    elif name == "north30":
        b.true_north = 30.0
        b.description += " Variant: true north rotated 30 degrees anticlockwise from project Y."
    elif name == "rot17":
        b.site_rotation = 17.0
        b.site_offset = (462000.0, 101000.0)
        b.description += " Variant: whole building rotated 17 degrees anticlockwise and moved by (462000, 101000) in the IfcSite placement."
    elif name == "split":
        xmax = max(x for x, _ in base.storeys[0].slabs[0].outline)
        for i, st in enumerate(b.storeys):
            new = []
            for s in st.slabs:
                if s.ptype == "LANDING":
                    new.append(s)
                    continue
                cuts = (xmax * 0.5,) if i % 2 else (xmax / 3.0, 2.0 * xmax / 3.0)
                new.extend(split_slab(s, cuts))
            st.slabs = new
        b.description += " Variant: each slab made of two or three pieces."
    elif name == "proxy":
        for st in b.storeys:
            for c in st.columns:
                c.cls = "IfcBuildingElementProxy"
        b.description += " Variant: columns written as IfcBuildingElementProxy."
    elif name == "noext":
        for st in b.storeys:
            for w in st.walls:
                w.external = None
        b.description += " Variant: walls carry no IsExternal property."
    elif name == "nogeo":
        b.latlon = None
        b.description += " Variant: no latitude and longitude on the site."
    elif name == "noelev":
        b.write_elevation = False
        b.description += " Variant: storey Elevation attribute empty (placement Z still set)."
    elif name == "setback":
        assert base.id == "S4"
        w = 4.0
        for i in (4, 5):
            b.storeys[i] = s4_storey(i, w)
        A, B, C, D = s4_outline()
        Ds = s4_setback_outline(w)[3]
        b.storeys[4].terraces = [Roof([(0.0, 0.0), (w, 0.0), Ds, D], S4_T, S4_ELEV[4])]
        b.storeys[-1].roof = Roof(s4_setback_outline(w), 0.30, S4_TOP)
        b.description += (" Variant: storeys 5 and 6 set back 4 m on the west side; the strip left on storey 4 is "
                          "covered by a terrace modelled as an IfcRoof contained in storey 5.")
    elif name == "roofparts":
        assert base.id == "S5_roof_slabs"
        for st in b.storeys:
            for ps in st.pitched:
                ps.ptype = "NOTDEFINED"
                ps.roof_part = True
        b.description += " Variant: the two roof slabs are untyped parts of an IfcRoof."
    elif name == "untyped" and base.id == "S5_roof_slabs":
        for st in b.storeys:
            for ps in st.pitched:
                ps.ptype = "NOTDEFINED"
                ps.roof_part = False
        b.description += (" Variant: the two roof slabs have no type (NOTDEFINED) and are not parts of an IfcRoof; "
                          "their top surfaces are inclined by 35 degrees.")
    elif name == "untyped":
        for st in b.storeys:
            for s in st.slabs:
                if s.ptype != "LANDING":
                    s.ptype = "NOTDEFINED"
        b.description += " Variant: slab predefined type NOTDEFINED."
    else:
        raise ValueError(name)
    return b


VARIANTS = ["mm", "ifc2x3", "north30", "rot17", "split", "proxy", "noext", "nogeo", "noelev", "untyped"]


def all_buildings():
    s1, s2, s3, s4 = make_s1(), make_s2(), make_s3(), make_s4()
    out = [s1, s2]
    out += [variant(s2, v) for v in VARIANTS]
    out += [s3, s4]
    out += [variant(s4, v) for v in VARIANTS + ["setback"]]
    s5 = make_s5()
    out += [s5, variant(s5, "roofparts"), variant(s5, "untyped")]
    out += [make_s6("base"), make_s6("noext"), make_s6("nowall")]
    out += [make_s6(k) for k in ("balcony", "terrace", "edgestrip", "twoplates")]
    return out


# ----------------------------------------------------------------------------------------
# IFC writer
# ----------------------------------------------------------------------------------------
class Writer:
    def __init__(self, b: Building):
        self.b = b
        self.f = ifcopenshell.file(schema=b.schema)
        self.k = 1000.0 if b.unit == "mm" else 1.0
        self.n = 0
        self.schema = ifcopenshell.ifcopenshell_wrapper.schema_by_name(b.schema)

    # basic entities -------------------------------------------------------------------
    def guid(self):
        self.n += 1
        return ifcopenshell.guid.compress(uuid.uuid5(NAMESPACE, f"{self.b.id}/{self.n}").hex)

    def L(self, v):
        return round(float(v) * self.k, 6 if self.b.unit == "mm" else 9) + 0.0

    def e(self, cls, *args, **kw):
        return self.f.create_entity(cls, *args, **kw)

    def has_attr(self, cls, name):
        return name in [a.name() for a in self.schema.declaration_by_name(cls).all_attributes()]

    def p3(self, x, y, z):
        return self.e("IfcCartesianPoint", Coordinates=(self.L(x), self.L(y), self.L(z)))

    def p2(self, x, y):
        return self.e("IfcCartesianPoint", Coordinates=(self.L(x), self.L(y)))

    def d(self, *v):
        return self.e("IfcDirection", DirectionRatios=tuple(round(float(c), 12) + 0.0 for c in v))

    def ax3(self, origin=(0, 0, 0), xdir=None, zdir=None):
        if xdir is not None and zdir is None:
            zdir = (0.0, 0.0, 1.0)
        return self.e("IfcAxis2Placement3D", Location=self.p3(*origin),
                      Axis=self.d(*zdir) if zdir is not None else None,
                      RefDirection=self.d(*xdir) if xdir is not None else None)

    def lp(self, rel_to, origin=(0, 0, 0), xdir=None):
        if xdir is not None:
            return self.e("IfcLocalPlacement", PlacementRelTo=rel_to,
                          RelativePlacement=self.ax3(origin, xdir=xdir, zdir=(0, 0, 1)))
        return self.e("IfcLocalPlacement", PlacementRelTo=rel_to, RelativePlacement=self.ax3(origin))

    def root(self, cls, name=None, **kw):
        return self.e(cls, GlobalId=self.guid(), OwnerHistory=self.oh, Name=name, **kw)

    # geometry -----------------------------------------------------------------------
    def poly_profile(self, pts):
        cps = [self.p2(x, y) for x, y in pts]
        return self.e("IfcArbitraryClosedProfileDef", ProfileType="AREA",
                      OuterCurve=self.e("IfcPolyline", Points=cps + [cps[0]]))

    def extrude(self, profile, z0, depth, direction=(0.0, 0.0, 1.0)):
        return self.e("IfcExtrudedAreaSolid", SweptArea=profile, Position=self.ax3((0, 0, z0)),
                      ExtrudedDirection=self.d(*direction), Depth=self.L(depth))

    def shape(self, items):
        rep = self.e("IfcShapeRepresentation", ContextOfItems=self.body, RepresentationIdentifier="Body",
                     RepresentationType="SweptSolid", Items=items)
        return self.e("IfcProductDefinitionShape", Representations=[rep])

    def product(self, cls, name, placement, items, ptype=None):
        kw = {}
        if ptype is not None:
            if self.has_attr(cls, "PredefinedType"):
                kw["PredefinedType"] = ptype
            elif cls == "IfcRoof":
                kw["ShapeType"] = ptype
        if cls == "IfcBuildingElementProxy" and self.has_attr(cls, "CompositionType"):
            kw["CompositionType"] = "ELEMENT"
        return self.root(cls, name, ObjectPlacement=placement,
                         Representation=self.shape(items) if items else None, **kw)

    def local_frame(self, poly):
        """Placement origin at the first vertex, X axis along the first edge."""
        (x0, y0), (x1, y1) = poly[0], poly[1]
        dl = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / dl, (y1 - y0) / dl
        local = [((x - x0) * ux + (y - y0) * uy, -(x - x0) * uy + (y - y0) * ux) for x, y in poly]
        return (x0, y0), (ux, uy), local

    def poly_element(self, cls, name, poly, storey_lp, z0, height, ptype=None):
        (x0, y0), (ux, uy), local = self.local_frame(poly)
        place = self.lp(storey_lp, (x0, y0, z0), xdir=(ux, uy, 0.0))
        return self.product(cls, name, place, [self.extrude(self.poly_profile(local), 0.0, height)], ptype)

    def pset(self, el, name, props):
        ps = self.root("IfcPropertySet", name, HasProperties=[
            self.e("IfcPropertySingleValue", Name=k, NominalValue=v) for k, v in props.items()])
        self.root("IfcRelDefinesByProperties", None, RelatedObjects=[el], RelatingPropertyDefinition=ps)

    def qto(self, el, name, quantities):
        q = self.root("IfcElementQuantity", name, Quantities=quantities)
        self.root("IfcRelDefinesByProperties", None, RelatedObjects=[el], RelatingPropertyDefinition=q)

    # whole file ---------------------------------------------------------------------
    def build(self):
        b, f = self.b, self.f
        org = self.e("IfcOrganization", Name="Lynxcraft d.o.o.")
        person = self.e("IfcPerson", FamilyName="Fixture generator")
        pao = self.e("IfcPersonAndOrganization", ThePerson=person, TheOrganization=org)
        app = self.e("IfcApplication", ApplicationDeveloper=org, Version=GEN_VERSION,
                     ApplicationFullName=GENERATOR, ApplicationIdentifier="lynxtrace-fixtures")
        self.oh = self.e("IfcOwnerHistory", OwningUser=pao, OwningApplication=app, ChangeAction="NOCHANGE",
                         CreationDate=CREATION_EPOCH)
        units = [
            self.e("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI" if b.unit == "mm" else None, Name="METRE"),
            self.e("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE"),
            self.e("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE"),
            self.e("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN"),
        ]
        tn = None
        if b.true_north is not None:
            a = math.radians(b.true_north)
            tn = self.d(-math.sin(a), math.cos(a))
        self.ctx = self.e("IfcGeometricRepresentationContext", ContextType="Model", CoordinateSpaceDimension=3,
                          Precision=1e-5, WorldCoordinateSystem=self.ax3(), TrueNorth=tn)
        self.body = self.e("IfcGeometricRepresentationSubContext", ContextIdentifier="Body", ContextType="Model",
                           ParentContext=self.ctx, TargetView="MODEL_VIEW")
        project = self.root("IfcProject", b.id, RepresentationContexts=[self.ctx],
                            UnitsInContext=self.e("IfcUnitAssignment", Units=units))
        project.LongName = b.description[:255] if self.has_attr("IfcProject", "LongName") else None

        site_kw = {"CompositionType": "ELEMENT"}
        if b.latlon is not None:
            site_kw["RefLatitude"] = compound(b.latlon[0])
            site_kw["RefLongitude"] = compound(b.latlon[1])
        if b.site_elevation is not None:
            site_kw["RefElevation"] = self.L(b.site_elevation)
        r = math.radians(b.site_rotation)
        if b.site_rotation or b.site_offset != (0.0, 0.0):
            site_lp = self.lp(None, (b.site_offset[0], b.site_offset[1], 0.0), xdir=(math.cos(r), math.sin(r), 0.0))
        else:
            site_lp = self.lp(None)
        site = self.root("IfcSite", "Site", ObjectPlacement=site_lp, **site_kw)
        bld_lp = self.lp(site_lp)
        building = self.root("IfcBuilding", "Building", ObjectPlacement=bld_lp, CompositionType="ELEMENT")
        self.root("IfcRelAggregates", None, RelatingObject=project, RelatedObjects=[site])
        self.root("IfcRelAggregates", None, RelatingObject=site, RelatedObjects=[building])

        if b.map_conversion:
            self.write_map_conversion(project, b.map_conversion)

        storey_entities = []
        for st in b.storeys:
            s_lp = self.lp(bld_lp, (0, 0, st.elevation))
            kw = {"CompositionType": "ELEMENT"}
            if b.write_elevation:
                kw["Elevation"] = self.L(st.elevation)
            se = self.root("IfcBuildingStorey", st.name, ObjectPlacement=s_lp, **kw)
            storey_entities.append(se)
            contained = []
            for i, s in enumerate(st.slabs):
                contained.append(self.write_slab(s, s_lp, f"{st.name} slab {i + 1}"))
            for i, w in enumerate(st.walls):
                we = self.poly_element("IfcWall", f"{st.name} wall {i + 1}", w.footprint, s_lp, w.base, w.height)
                for j, op in enumerate(w.openings):
                    contained.append(self.write_wall_opening(we, op, s_lp, f"{st.name} wall {i + 1} {op.cls[3:].lower()} "
                                                                           f"{j + 1}"))
                if w.external is not None:
                    self.pset(we, "Pset_WallCommon", {"IsExternal": self.e("IfcBoolean", bool(w.external))})
                contained.append(we)
            for i, cw in enumerate(st.curtain_walls):
                contained.append(self.write_curtain_wall(cw, s_lp, f"{st.name} curtain wall {i + 1}"))
            for i, c in enumerate(st.columns):
                contained.append(self.write_column(c, s_lp, st.elevation, f"{st.name} column {i + 1}"))
            parts = []
            for j, ps in enumerate(st.pitched):
                el = self.write_pitched(ps, s_lp, st.elevation, f"{st.name} roof slab {j + 1}")
                (parts if ps.roof_part else contained).append(el)
            if parts:
                whole = self.product("IfcRoof", "Roof", self.lp(s_lp), None, "GABLE_ROOF")
                self.root("IfcRelAggregates", None, RelatingObject=whole, RelatedObjects=parts)
                contained.append(whole)
            for k, rf in enumerate(([st.roof] if st.roof is not None else []) + list(st.terraces)):
                pl = self.lp(s_lp, (0, 0, rf.top - rf.thickness - st.elevation))
                contained.append(self.product("IfcRoof", "Roof" if k == 0 and st.roof is not None else "Terrace", pl,
                                              [self.extrude(self.poly_profile(rf.outline), 0.0, rf.thickness)],
                                              "FLAT_ROOF"))
            self.root("IfcRelContainedInSpatialStructure", None, RelatedElements=contained, RelatingStructure=se)
        self.root("IfcRelAggregates", None, RelatingObject=building, RelatedObjects=storey_entities)
        return f

    def write_map_conversion(self, project, mc):
        f = self.f
        a = math.radians(mc["rotation"])
        if self.b.schema == "IFC2X3":
            self.pset(project, "ePSet_ProjectedCRS", {"Name": self.e("IfcLabel", mc["crs"])})
            self.pset(project, "ePSet_MapConversion", {
                "Eastings": self.e("IfcLengthMeasure", mc["eastings"]),
                "Northings": self.e("IfcLengthMeasure", mc["northings"]),
                "OrthogonalHeight": self.e("IfcLengthMeasure", mc["orthogonal_height"]),
                "XAxisAbscissa": self.e("IfcReal", round(math.cos(a), 12) + 0.0),
                "XAxisOrdinate": self.e("IfcReal", round(math.sin(a), 12) + 0.0),
                "Scale": self.e("IfcReal", mc["scale"]),
            })
            return
        metre = self.e("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
        crs = self.e("IfcProjectedCRS", Name=mc["crs"], Description="Slovenia 1996 / Slovene National Grid",
                     GeodeticDatum="D96", MapUnit=metre)
        self.e("IfcMapConversion", SourceCRS=self.ctx, TargetCRS=crs, Eastings=mc["eastings"],
               Northings=mc["northings"], OrthogonalHeight=mc["orthogonal_height"],
               XAxisAbscissa=round(math.cos(a), 12) + 0.0, XAxisOrdinate=round(math.sin(a), 12) + 0.0, Scale=mc["scale"])

    def write_slab(self, s, s_lp, name):
        pl = self.lp(s_lp, (0, 0, s.z_offset))
        el = self.product("IfcSlab", name, pl, [self.extrude(self.poly_profile(s.outline), -s.thickness, s.thickness)],
                          s.ptype)
        for j, h in enumerate(s.holes):
            op_pl = self.lp(pl)
            op = self.product("IfcOpeningElement", f"{name} opening {j + 1}", op_pl,
                              [self.extrude(self.poly_profile(h), -s.thickness - 0.1, s.thickness + 0.2)], "OPENING")
            self.root("IfcRelVoidsElement", None, RelatingBuildingElement=el, RelatedOpeningElement=op)
        if s.qto and self.b.schema != "IFC2X3":
            gross = round(area(s.outline), 9) + 0.0
            net = round(gross - sum(area(h) for h in s.holes), 9) + 0.0
            self.qto(el, "Qto_SlabBaseQuantities", [
                self.e("IfcQuantityLength", Name="Width", LengthValue=self.L(s.thickness)),
                self.e("IfcQuantityArea", Name="GrossArea", AreaValue=gross),
                self.e("IfcQuantityArea", Name="NetArea", AreaValue=net),
            ])
        return el

    def write_pitched(self, ps, s_lp, elevation, name):
        """Pitched slab: its (y, z) cross-section extruded along X."""
        pts = [(ps.ya, ps.za - elevation), (ps.yb, ps.zb - elevation), (ps.yb, ps.zb + ps.tv - elevation),
               (ps.ya, ps.za + ps.tv - elevation)]
        position = self.e("IfcAxis2Placement3D", Location=self.p3(ps.x0, 0.0, 0.0), Axis=self.d(1.0, 0.0, 0.0),
                          RefDirection=self.d(0.0, 1.0, 0.0))
        solid = self.e("IfcExtrudedAreaSolid", SweptArea=self.poly_profile(pts), Position=position,
                       ExtrudedDirection=self.d(0.0, 0.0, 1.0), Depth=self.L(ps.x1 - ps.x0))
        return self.product("IfcSlab", name, self.lp(s_lp), [solid], ps.ptype)

    def write_wall_opening(self, wall, op, s_lp, name):
        """IfcOpeningElement voiding the wall, filled by an IfcWindow or IfcDoor with a box body."""
        p, q = op.edge
        hole = strip(p, q, -op.wall_t - 0.05, 0.05, op.s0, op.s0 + op.width)
        body = strip(p, q, -op.wall_t / 2 - 0.05, -op.wall_t / 2 + 0.05, op.s0, op.s0 + op.width)
        o = self.poly_element("IfcOpeningElement", f"{name} opening", hole, s_lp, op.sill, op.height, "OPENING")
        self.root("IfcRelVoidsElement", None, RelatingBuildingElement=wall, RelatedOpeningElement=o)
        el = self.poly_element(op.cls, name, body, s_lp, op.sill, op.height,
                               "WINDOW" if op.cls == "IfcWindow" else "DOOR")
        self.root("IfcRelFillsElement", None, RelatingOpeningElement=o, RelatedBuildingElement=el)
        return el

    def write_curtain_wall(self, cw, s_lp, name):
        if not cw.parts:
            return self.poly_element("IfcCurtainWall", name, cw.footprint, s_lp, cw.base, cw.height)
        pl = self.lp(s_lp)
        whole = self.product("IfcCurtainWall", name, pl, None)
        parts = [self.poly_element(cls, f"{name} {cls[3:].lower()} {i + 1}", fp, pl, cw.base, cw.height, ptype)
                 for i, (cls, ptype, fp) in enumerate(cw.parts)]
        self.root("IfcRelAggregates", None, RelatingObject=whole, RelatedObjects=parts)
        return whole

    def write_column(self, c, s_lp, elevation, name):
        pl = self.lp(s_lp, (c.pos[0], c.pos[1], c.base - elevation))
        pos2 = self.e("IfcAxis2Placement2D", Location=self.p2(0, 0))
        if c.profile[0] == "rect":
            prof = self.e("IfcRectangleProfileDef", ProfileType="AREA", Position=pos2,
                          XDim=self.L(c.profile[1]), YDim=self.L(c.profile[2]))
        else:
            prof = self.e("IfcCircleProfileDef", ProfileType="AREA", Position=pos2, Radius=self.L(c.profile[1]))
        h = c.top - c.base
        dx, dy = c.lean
        length = math.sqrt(dx * dx + dy * dy + h * h)
        solid = self.extrude(prof, 0.0, length, (dx / length, dy / length, h / length))
        ptype = "COLUMN" if c.cls == "IfcColumn" else None
        return self.product(c.cls, name, pl, [solid], ptype)


def compound(deg):
    """Decimal degrees to IFC compound plane angle (all parts with the same sign)."""
    sign = -1 if deg < 0 else 1
    total_us = round(abs(deg) * 3600 * 1_000_000)
    d, rem = divmod(total_us, 3600 * 1_000_000)
    m, rem = divmod(rem, 60 * 1_000_000)
    s, us = divmod(rem, 1_000_000)
    return [sign * d, sign * m, sign * s, sign * us]


def compound_to_deg(c):
    return c[0] + c[1] / 60 + c[2] / 3600 + c[3] / 3.6e9


# ----------------------------------------------------------------------------------------
# Ground truth
# ----------------------------------------------------------------------------------------
class GT:
    def __init__(self, b: Building):
        self.b = b
        self.rows = []

    def P(self, p):
        q = rot(p, self.b.site_rotation)
        return (q[0] + self.b.site_offset[0], q[1] + self.b.site_offset[1])

    def V(self, v):
        return rot(v, self.b.site_rotation)

    def azimuth(self, v):
        v = self.V(v)
        tn = self.b.true_north or 0.0
        nx, ny = -math.sin(math.radians(tn)), math.cos(math.radians(tn))
        return (math.degrees(math.atan2(v[0], v[1]) - math.atan2(nx, ny))) % 360.0

    def add(self, parameter, value, unit, storey="", p1=None, p2=None, note=""):
        self.rows.append({
            "parameter": parameter, "storey": storey,
            "x1": fmt(p1[0], 6) if p1 else "", "y1": fmt(p1[1], 6) if p1 else "",
            "x2": fmt(p2[0], 6) if p2 else "", "y2": fmt(p2[1], 6) if p2 else "",
            "value": value if isinstance(value, str) else fmt(value, 6),
            "unit": unit, "note": note,
        })

    def compute(self):
        b = self.b
        self.planes_in = []
        floor_storeys = [st for st in b.storeys if any(s.ptype != "LANDING" for s in st.slabs)]
        tops = [st.elevation + s.z_offset for st in b.storeys for s in st.slabs]
        tops += [st.roof.top for st in b.storeys if st.roof]
        tops += [rf.top for st in b.storeys for rf in st.terraces]
        tops += [ps.top_max() for st in b.storeys for ps in st.pitched]
        z_top = max(tops)
        eligible = [st.elevation + s.z_offset for st in b.storeys for s in st.slabs
                    if s.ptype in ("FLOOR", "BASESLAB", "NOTDEFINED")]
        z_base = min(eligible)
        self.add("building.height", z_top - z_base, "m")
        self.add("building.storey_count", float(len(floor_storeys)), "1")

        outlines = [storey_outline(st) for st in floor_storeys]
        # every fixture outline lies inside the lowest one, so the union of the outlines is the lowest outline
        assert all(all(in_poly(p, outlines[0]) for p in o) for o in outlines)
        pts = [self.P(p) for o in outlines for p in o]
        lng, sht, ldir = min_rect(pts)
        self.add("building.footprint.length", lng, "m")
        self.add("building.footprint.width", sht, "m")
        tn = b.true_north or 0.0
        nx, ny = -math.sin(math.radians(tn)), math.cos(math.radians(tn))
        rot_az = (math.degrees(math.atan2(ldir[0], ldir[1]) - math.atan2(nx, ny))) % 180.0
        self.add("building.footprint.rotation", rot_az, "deg")
        self.add("project.true_north.angle", tn, "deg",
                 note="no TrueNorth in file; specification default (project +Y) expected, flagged assumed"
                 if b.true_north is None else "")
        if b.latlon is None:
            self.add("site.latitude", "null", "deg", note="expected null: no RefLatitude")
            self.add("site.longitude", "null", "deg", note="expected null: no RefLongitude")
        else:
            self.add("site.latitude", compound_to_deg(compound(b.latlon[0])), "deg")
            self.add("site.longitude", compound_to_deg(compound(b.latlon[1])), "deg")
        self.add("site.elevation", b.site_elevation, "m")
        if b.map_conversion:
            mc = b.map_conversion
            for key in ("eastings", "northings", "orthogonal_height"):
                self.add(f"site.map_conversion.{key}", mc[key], "m")
            self.add("site.map_conversion.rotation", mc["rotation"], "deg")
            self.add("site.map_conversion.scale", mc["scale"], "1")
            self.add("site.map_conversion.crs", mc["crs"], "")

        sts = sorted(b.storeys, key=lambda s: s.elevation)
        for idx, st in enumerate(sts, start=1):
            nxt = sts[idx].elevation if idx < len(sts) else z_top
            f2f = nxt - st.elevation
            self.add("storey.elevation", st.elevation, "m", idx)
            self.add("storey.floor_to_floor", f2f, "m", idx)
            self.add("storey.roof_slabs.count", float(len(st.pitched)), "1", idx)
            slabs = [s for s in st.slabs if s.ptype != "LANDING"]
            if not slabs:
                continue
            outline = storey_outline(st)
            holes = st.expected["holes"] if st.expected else [h for s in slabs for h in s.holes if area(h) >= 0.01]
            exp = st.expected or {"joints": 0, "wall_gaps": 0, "largest_gap": None, "others": []}
            self.add("slab.joined.joints", float(exp["joints"]), "1", idx)
            self.add("slab.joined.wall_gaps", float(exp["wall_gaps"]), "1", idx)
            self.add("slab.joined.largest_gap", exp["largest_gap"] if exp["largest_gap"] is not None else "null",
                     "m", idx)
            if "cuts" in exp:  # addendum 3, C1: connections cut at external walls (new variants only)
                self.add("slab.joined.cut_at_external_walls", float(exp["cuts"]), "1", idx)
            self.add("slab.outlines_other.count", float(len(exp["others"])), "1", idx)
            for ring, rel in exp["others"]:
                c = centroid(ring)
                self.add("slab.outline_other", area(ring), "m2", idx, self.P(c), note="value = area inside the ring")
                self.add("slab.outline_other.relation", rel, "", idx, self.P(c))
            gross = area(outline)
            hole_area = sum(area(h) for h in holes)
            sl, sw, _ = min_rect([self.P(p) for p in outline])
            self.add("slab.gross_area", gross, "m2", idx)
            self.add("slab.area", gross - hole_area, "m2", idx)
            self.add("slab.length", sl, "m", idx)
            self.add("slab.width", sw, "m", idx)
            self.add("slab.thickness", slabs[0].thickness, "m", idx)
            self.add("slab.holes.count", float(len(holes)), "1", idx)
            self.add("slab.holes.area", hole_area, "m2", idx)
            supports = wall_footprints(st)
            n = len(outline)
            for i in range(n):
                p, q = outline[i], outline[(i + 1) % n]
                P1, P2 = self.P(p), self.P(q)
                L = math.hypot(q[0] - p[0], q[1] - p[1])
                d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
                self.add("facade.segment", L, "m", idx, P1, P2)
                self.add("facade.azimuth", self.azimuth((d[1], -d[0])), "deg", idx, P1, P2)
                self.add("facade.height", f2f, "m", idx, P1, P2)
                cov, off = support(p, q, supports)
                self.add("facade.wall_coverage", cov, "1", idx, P1, P2)
                self.add("facade.offset", off if off is not None else "null", "m", idx, P1, P2,
                         note="" if off is not None else "expected null: no supporting wall")
                ch = clear_height(b, st, p, q)
                self.add("facade.opening_height", ch, "m", idx, P1, P2,
                         note="clear height: underside of the slab or roof above minus this storey's slab top")
                self.planes_in.append((P1, P2, st.elevation, f2f, L))
            for w in st.walls:
                for op in w.openings:
                    self.add_existing_opening(op, idx, st)
            # totals are not ground-truth rows; the evaluator derives them from these rows (addendum 2, B5)
            for c in st.columns:
                self.add_column(c, idx, sts)

    def add_existing_opening(self, op, idx, st):
        p, q = op.edge
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        sc = op.s0 + op.width / 2
        centre = (p[0] + ux * sc - uy * (op.wall_t / 2), p[1] + uy * sc + ux * (op.wall_t / 2))  # wall centre line, inside
        C = self.P(centre)
        self.add("facade.existing_opening", op.width, "m", idx, C, note=f"{op.cls}; value = width")
        self.add("facade.existing_opening.position", sc, "m", idx, C, note="centre, along the segment from its start")
        self.add("facade.existing_opening.sill", op.sill, "m", idx, C, note="above this storey's slab top")
        self.add("facade.existing_opening.height", op.height, "m", idx, C)

    def add_planes(self):
        """Façade planes (addendum A2), from the generator's own segments in project coordinates."""
        groups = []
        for P1, P2, lvl, f2f, L in self.planes_in:
            d = ((P2[0] - P1[0]) / L, (P2[1] - P1[1]) / L)
            for g in groups:
                gd, g0 = g["d"], g["p0"]
                same_dir = abs(d[0] - gd[0]) < 1e-9 and abs(d[1] - gd[1]) < 1e-9
                off = max(abs((x - g0[0]) * gd[1] - (y - g0[1]) * gd[0]) for x, y in (P1, P2))
                if same_dir and off < 1e-6:
                    g["m"].append((P1, P2, lvl, f2f, L))
                    break
            else:
                groups.append({"d": d, "p0": P1, "m": [(P1, P2, lvl, f2f, L)]})
        for g in groups:
            d, p0 = g["d"], g["p0"]

            def tt(pt):
                return (pt[0] - p0[0]) * d[0] + (pt[1] - p0[1]) * d[1]
            iv = sorted((min(tt(a), tt(c)), max(tt(a), tt(c))) for a, c, _, _, _ in g["m"])
            length, cur = 0.0, None
            for lo, hi in iv:
                if cur is None or lo > cur[1]:
                    length += (cur[1] - cur[0]) if cur else 0.0
                    cur = [lo, hi]
                else:
                    cur[1] = max(cur[1], hi)
            length += cur[1] - cur[0]
            t0, t1 = iv[0][0], max(hi for _, hi in iv)
            s0 = (p0[0] + d[0] * t0, p0[1] + d[1] * t0)
            s1 = (p0[0] + d[0] * t1, p0[1] + d[1] * t1)
            height = max(lv + f for _, _, lv, f, _ in g["m"]) - min(lv for _, _, lv, _, _ in g["m"])
            self.add("facade.plane", height, "m", "", s0, s1, note="value = plane height; x1..y2 = plan extent")
            self.add("facade.plane.length", length, "m", "", s0, s1)
        # building.open_facade totals are derived by the evaluator from the plane and segment rows (B5)

    def add_column(self, c, idx, sts):
        h = c.top - c.base
        lean = math.degrees(math.atan2(math.hypot(*c.lean), h))
        if c.profile[0] == "rect":
            a, bb = sorted((c.profile[1], c.profile[2]), reverse=True)
            fp_area, shape = a * bb, "rectangular"
            max_dim = a
        else:
            a = bb = 2 * c.profile[1]
            fp_area, shape = math.pi * c.profile[1] ** 2, "circular"
            max_dim = a
        if c.cls != "IfcColumn":
            # spec 7.5 proxy rule, applied by the generator to its own parameters
            if c.cls not in ("IfcBuildingElementProxy", "IfcMember"):
                return
            ok = (h >= PROXY_MIN_HEIGHT and h >= PROXY_SLENDER * max_dim and fp_area <= PROXY_MAX_AREA
                  and lean < LEAN_LIMIT)
            if not ok:
                return
        mid = (c.pos[0] + c.lean[0] / 2, c.pos[1] + c.lean[1] / 2)
        P = self.P(mid)
        self.add("column", "", "m", idx, P)
        self.add("column.base_z", c.base, "m", idx, P)
        self.add("column.top_z", c.top, "m", idx, P)
        self.add("column.section.0", a, "m", idx, P)
        self.add("column.section.1", bb, "m", idx, P)
        self.add("column.shape", shape, "", idx, P)
        spans = [s for s in sts if c.base - 0.01 <= s.elevation < c.top - 0.01]
        self.add("column.spans_storeys", float(len(spans)), "1", idx, P)
        if lean > LEAN_LIMIT:
            self.add("column.inclined.bottom", "", "m", idx, P, self.P(c.pos))
            self.add("column.inclined.top", "", "m", idx, P,
                     self.P((c.pos[0] + c.lean[0], c.pos[1] + c.lean[1])))


def clear_height(b, st, p, q):
    """Clear height of segment p->q of storey st: the smallest (underside above - slab top) over the
    sample points at the quarter points and midpoint, 0.25 m inside the outline (addendum A1, Q41, Q42).
    Elements above: every non-LANDING slab of any storey and every roof or terrace."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    own = [s for s in st.slabs if s.ptype != "LANDING"]
    above = []
    for other in b.storeys:
        for s in other.slabs:
            if s.ptype != "LANDING":
                top = other.elevation + s.z_offset
                above.append((s.outline, s.holes, lambda x, y, z=top - s.thickness: z))
        for rf in ([other.roof] if other.roof else []) + list(other.terraces):
            above.append((rf.outline, [], lambda x, y, z=rf.top - rf.thickness: z))
        for ps in other.pitched:
            above.append((ps.plan(), [], ps.underside))
    best = None
    for t in SAMPLE_T:
        pt = (p[0] + ux * L * t - uy * SAMPLE_INSET, p[1] + uy * L * t + ux * SAMPLE_INSET)
        tops = [st.elevation + s.z_offset for s in own
                if in_poly(pt, s.outline) and not any(in_poly(pt, h, -1) for h in s.holes)]
        if not tops:
            continue
        top = max(tops)
        unders = [u for outline, holes, f in above for u in [f(*pt)]
                  if u > top + 0.001 and in_poly(pt, outline) and not any(in_poly(pt, h, -1) for h in holes)]
        if unders:
            c = min(unders) - top
            best = c if best is None else min(best, c)
    assert best is not None, "every synthetic segment has a slab or roof above"
    return best


def storey_outline(st):
    if st.expected:
        return [tuple(p) for p in st.expected["plate"]]
    slabs = [s for s in st.slabs if s.ptype != "LANDING"]
    if len(slabs) == 1:
        return [tuple(p) for p in slabs[0].outline]
    # split variant: the pieces re-form the original outline; recover it from the base fixture
    return [tuple(p) for p in st._outline]


def wall_footprints(st):
    out = []
    for w in st.walls:
        if w.external is False:
            continue
        out.append(w.footprint)
    for cw in st.curtain_walls:
        if cw.parts:
            out.append([p for _, _, fp in cw.parts for p in fp])  # union of parts, as a point set
        else:
            out.append(cw.footprint)
    return out


def support(p, q, footprints):
    """Spec 7.4 with the readings of Q16 and Q18, from the generator's own parameters."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    nx, ny = uy, -ux
    intervals, offsets = [], []
    for fp in footprints:
        s = [(x - p[0]) * ux + (y - p[1]) * uy for x, y in fp]
        dn = [(x - p[0]) * nx + (y - p[1]) * ny for x, y in fp]
        if max(abs(v) for v in dn) > WALL_SEARCH + 1e-9:
            continue
        lo, hi = min(s), max(s)
        ov = max(0.0, min(hi, L) - max(lo, 0.0))
        if hi - lo <= 0 or ov < 0.5 * (hi - lo) - 1e-9:
            continue
        intervals.append((max(lo, 0.0), min(hi, L)))
        offsets.append(max(dn))
    covered, cur = 0.0, None
    for lo, hi in sorted(intervals):
        if cur is None or lo > cur[1]:
            if cur:
                covered += cur[1] - cur[0]
            cur = [lo, hi]
        else:
            cur[1] = max(cur[1], hi)
    if cur:
        covered += cur[1] - cur[0]
    return covered / L, (statistics.median(offsets) if offsets else None)


def fmt(v, nd):
    if v is None:
        return "null"
    s = f"{float(v):.{nd}f}"
    return "0." + "0" * nd if s.startswith("-") and float(s) == 0 else s


# ----------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------
def write_all(out_root: Path, only=None):
    ifc_dir = out_root / "benchmark" / "synthetic"
    gt_dir = out_root / "benchmark" / "ground_truth" / "synthetic"
    ifc_dir.mkdir(parents=True, exist_ok=True)
    gt_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for b in all_buildings():
        if only and b.id not in only:
            continue
        for st in b.storeys:  # remember the intended outline before any split
            st._outline = None
        if b.variant == "split":
            base = {x.id: x for x in all_buildings()}[b.base_id]
            for st, bst in zip(b.storeys, base.storeys):
                st._outline = [s for s in bst.slabs if s.ptype != "LANDING"][0].outline
        f = Writer(b).build()
        h = f.header.file_name
        h.name = f"{b.id}.ifc"
        h.time_stamp = TIMESTAMP
        h.author = ("LYNX TRACE fixture generator",)
        h.organization = ("Lynxcraft d.o.o.",)
        h.originating_system = f"{GENERATOR} {GEN_VERSION}"
        h.preprocessor_version = f"IfcOpenShell {ifcopenshell.version}"
        h.authorization = "none"
        path = ifc_dir / f"{b.id}.ifc"
        text = f.to_string()
        path.write_bytes(text.encode("utf-8"))
        sha = hashlib.sha256(path.read_bytes()).hexdigest()

        gt = GT(b)
        gt.compute()
        gt.add_planes()
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["parameter", "storey", "x1", "y1", "x2", "y2", "value", "unit", "note"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(gt.rows)
        (gt_dir / f"{b.id}.csv").write_bytes(buf.getvalue().encode("utf-8"))
        meta = {
            "id": b.id, "class": "synthetic", "base": b.base_id, "variant": b.variant,
            "ifc_file": f"benchmark/synthetic/{b.id}.ifc", "sha256": sha,
            "measured_by": "tools/make_fixtures.py: analytical ground truth from the generator's own parameters (rule R7)",
            "date": GEN_DATE, "tool": f"{GENERATOR} {GEN_VERSION}",
            "scope": {"building": True, "storeys": True, "columns": True, "facade_segments": "all",
                      "facade_planes": "all", "existing_openings": "all"},
            "scope_fixed_on": SCOPE_DATE,
            "description": b.description,
            "parameters": strip_private(asdict(b)),
        }
        (gt_dir / f"{b.id}.meta.json").write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))
        index.append((b.id, b.base_id, b.variant, b.schema, b.unit, b.description))
    if not only:
        lines = ["# Synthetic fixtures (class S)", "",
                 "Generated by `tools/make_fixtures.py`. Do not edit by hand: change the generator and run it again.",
                 "Ground truth for each file is in `benchmark/ground_truth/synthetic/`.", "",
                 "Synthetic results show that the code matches its own definitions. They are not evidence of "
                 "accuracy on real models.", "",
                 "| ID | Base | Variant | Schema | Unit | Description |", "|---|---|---|---|---|---|"]
        lines += [f"| {i} | {bb} | {v} | {s} | {u} | {d} |" for i, bb, v, s, u, d in index]
        (ifc_dir / "README.md").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return index


def strip_private(d):
    if isinstance(d, float):
        return round(d, 12) + 0.0
    if isinstance(d, dict):
        return {k: strip_private(v) for k, v in d.items() if not k.startswith("_")}
    if isinstance(d, list):
        return [strip_private(v) for v in d]
    if isinstance(d, tuple):
        return [strip_private(v) for v in d]
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=ROOT, help="repository root to write into")
    ap.add_argument("--only", nargs="*", help="fixture IDs to write")
    args = ap.parse_args(argv)
    idx = write_all(args.out, set(args.only) if args.only else None)
    for row in idx:
        print(f"wrote {row[0]}")


if __name__ == "__main__":
    main()

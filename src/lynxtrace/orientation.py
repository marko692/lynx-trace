"""True north and azimuths (spec section 7.6)."""
from __future__ import annotations

import math

from . import confidence as C
from .evidence import Log, value


def main_context(f, project):
    """The main 3D geometric representation context (not a sub-context).

    Preference: contexts listed in IfcProject.RepresentationContexts, in that order, with
    ContextType 'Model' and dimension 3; then any such context in file order.
    Returns (context, path) or (None, None).
    """
    listed = list(project.RepresentationContexts or [])
    for i, c in enumerate(listed):
        if c.is_a() == "IfcGeometricRepresentationContext" and (c.ContextType or "").lower() == "model" \
                and c.CoordinateSpaceDimension == 3:
            return c, f"IfcProject.RepresentationContexts[{i}].TrueNorth"
    for c in f.by_type("IfcGeometricRepresentationContext", include_subtypes=False):
        if (c.ContextType or "").lower() == "model" and c.CoordinateSpaceDimension == 3:
            return c, f"IfcGeometricRepresentationContext(#{c.id()}).TrueNorth"
    return None, None


def true_north(f, project, log: Log):
    """Return (unit vector (x, y), value object)."""
    pid = project.GlobalId
    ctx, path = main_context(f, project)
    if ctx is not None and ctx.TrueNorth is not None:
        ratios = list(ctx.TrueNorth.DirectionRatios)
        x, y = float(ratios[0]), float(ratios[1]) if len(ratios) > 1 else 0.0
        n = math.hypot(x, y)
        if n > 1e-12:
            wcs = ctx.WorldCoordinateSystem
            ref = getattr(wcs, "RefDirection", None) if wcs is not None else None
            if ref is not None:
                rx, ry = float(ref.DirectionRatios[0]), float(ref.DirectionRatios[1])
                if abs(rx - 1.0) > 1e-9 or abs(ry) > 1e-9:
                    log.warn("CONTEXT_WCS_ROTATED", "The main context's WorldCoordinateSystem is rotated; true "
                             "north is reported as written, in project coordinates.", [pid])
            vec = (x / n, y / n)
            return vec, value([vec[0], vec[1]], "1", "TrueNorth of the main 3D geometric representation context, "
                              "normalised", [pid], C.HIGH, path=path, assumed=False)
        log.warn("TRUE_NORTH_ZERO", "TrueNorth is a zero vector; the IFC default is used.", [pid])
    log.warn("TRUE_NORTH_ASSUMED", "No TrueNorth on the main 3D context; the IFC default (project +Y axis) "
             "is assumed. Azimuths depend on this assumption.", [pid])
    vec = (0.0, 1.0)
    return vec, value([0.0, 1.0], "1", "TrueNorth absent; IFC specification default: the project's positive Y "
                      "axis", [pid], C.for_triggers(["assumption"]), path=path or "IfcProject (no 3D context found)",
                      assumed=True)


def azimuth(d, north) -> float:
    """Azimuth of plan direction d, clockwise from true north, in [0, 360) degrees (spec 7.6)."""
    a = math.degrees(math.atan2(d[0], d[1]) - math.atan2(north[0], north[1])) % 360.0
    return 0.0 if a >= 360.0 - 1e-12 else a


def north_angle(north) -> float:
    """Angle from project +Y to true north, anticlockwise positive, degrees in (-180, 180]."""
    return math.degrees(math.atan2(-north[0], north[1]))

"""Shared tolerances (spec section 7). Every module takes its tolerances from here."""

# Coordinate snap before any 2D union, metres.
SNAP = 0.0005
# Vertices from the geometry engine are rounded to 0.1 micrometre (7 decimals of a metre) before any other step,
# so that last-bit differences between systems cannot decide a rounding to the snap grid (addendum 3, C4; Q90).
VERTEX_DECIMALS = 7
# Collinear merge: angle in degrees and distance in metres.
COLLINEAR_ANGLE_DEG = 0.1
COLLINEAR_DIST = 0.001
# Shortest facade segment kept, metres.
MIN_FACADE_SEGMENT = 0.02
# Distance from a facade segment within which walls are searched, metres.
WALL_SEARCH_DIST = 0.5

# Unassigned elements: storeys up to this far above the element's base Z qualify (spec 7.1, Q6).
STOREY_ASSIGN_DIST = 0.5
# Slab thickness spread that triggers a warning (spec 7.3).
THICKNESS_SPREAD_WARN = 0.005
# Slab thicknesses that agree within this are one group (Q15).
THICKNESS_GROUP = 0.001
# Quantity-set cross-check: disagreement thresholds (spec 7.3).
QTO_LENGTH_TOL = 0.010
QTO_AREA_REL_TOL = 0.01
# Column shape labels (spec 7.5).
RECT_FILL_MIN = 0.98
CIRC_FILL_MIN = 0.74
CIRC_FILL_MAX = 0.80
# Column lean limit, degrees (spec 7.5).
LEAN_LIMIT_DEG = 1.0
# Proxy rule (spec 7.5).
PROXY_MIN_HEIGHT = 2.0
PROXY_MIN_SLENDERNESS = 4.0
PROXY_MAX_FOOTPRINT = 1.5
# Storey span test for columns (Q24).
SPAN_TOL = 0.01
# Holes too small to be openings (addendum 2, B3).
HOLE_MIN_AREA = 0.01
HOLE_MIN_WIDTH = 0.005
# One floor plate from several slabs (addendum 2, B2): conventions set after looking at P07 and P08.
SLAB_JOINT_MAX = 0.05  # construction joints closed regardless of walls
SLAB_WALL_GAP_MAX = 0.60  # gaps up to a thick party wall, closed only where walls cover them
WALL_BRIDGE_MIN_COVER = 0.80  # share of a wall-gap bridge that wall footprints must cover
# External walls separate slab elements, however they meet (addendum 3, C1; replaces B2's external-wall share).
CUT_ZONE_SHARE = 0.5  # a connection is cut when this share of its contact zone lies within WALL_SEARCH_DIST of them
SLAB_OUTSIDE_SHARE = 0.5  # ... and each slab has more than this share of its area outside them grown by:
EDGE_STRIP_MARGIN = 0.10  # an edge strip under an external wall stays in the plate
TOUCH_MIN_LENGTH = 0.02  # two slabs touch when their contact is at least this long; a point contact does not count
BRIDGE_ZONE_TOL = 0.001  # contact zone of a bridge: the part of it within the two slabs' distance plus this
# Floor plates of comparable size (addendum 3, C2).
PLATE_TIE_AREA = 0.01  # groups whose areas differ by at most this (m2) are equal; the smaller centroid x, then y, wins
PLATE_SIMILAR_SHARE = 0.9  # another group with at least this share of the plate's area: PLATE_NOT_UNIQUE
# An element above a clear-height sample counts as inclined beyond this, degrees (addendum 2, B1).
INCLINED_ABOVE_DEG = 1.0
# Inclined slabs (addendum 2, B1 Shoulds): an untyped slab is a roof slab when its top surface is inclined by more
# than ROOF_INFER_DEG over more than INCLINED_SHARE of its plan area; a floor slab has no thickness when its top
# surface is inclined by more than FLOOR_INCLINED_DEG over more than INCLINED_SHARE of its plan area (Q75).
ROOF_INFER_DEG = 5.0
# A window or door without a host-wall relationship is attached to a segment when its centre lies within this
# distance of the segment's line (addendum 2, B8 Should).
OPENING_ATTACH_DIST = 0.3
FLOOR_INCLINED_DEG = 1.0
INCLINED_SHARE = 0.5
# Footprint long axis is ambiguous when the sides differ by less than this (Q21).
AXIS_AMBIGUITY = 0.001

# Output rounding (spec 6): decimals.
ROUND_LENGTH = 3
ROUND_AREA = 2
ROUND_ANGLE = 2
ROUND_LATLON = 7
ROUND_UNITLESS = 7

# Evaluation tolerances: Class S (synthetic, spec 9.1) vs Class A/P (human ground truth, acceptance criterion 1).
EVAL_SYNTH_LENGTH = 0.001  # 1 mm
EVAL_SYNTH_ANGLE = 0.01  # 0.01 deg
EVAL_SYNTH_AREA = 0.01  # 0.01 m2
EVAL_HUMAN_LENGTH = 0.010  # 10 mm
EVAL_HUMAN_ANGLE = 0.5  # 0.5 deg
EVAL_HUMAN_AREA = 0.10  # 0.10 m2
EVAL_EPS = 1e-6
EVAL_MATCH_DIST = 0.5  # facade segments, planes, and columns matched within 0.5 m (spec 10)
EVAL_LATLON_DEG = 1e-7
EVAL_RATIO = 1e-6

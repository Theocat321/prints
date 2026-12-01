"""Prestige F4.9 hull: white topsides above the waterline, grey underbody below it.

The two meet on the waterline plane, so each prints flat on it: the topsides upright, the
underbody upside down (its V bottom then faces up and needs no supports).
"""

from manifold3d import CrossSection, FillRule, Manifold, OpType

from yachts.f49_geom import (
    DRAFT,
    HALF_BEAM,
    HULL_LENGTH,
    MM_PER_M,
    SALON_FLOOR_PX,
    STEM,
    STEM_FOOT_X,
    deck_half,
    interp,
    plan_prism,
    px,
    rounded_rect,
    salon_plan,
    side_prism,
    waterline_half,
    x_of,
    z_of,
)
from yachts.loft import Station, loft, loft_rings

# Top of the hull (bulwark and foredeck) along the profile, px. The aft corner is rounded; the
# step up to the foredeck is steep so the salon can sit in a flat pocket.
SHEER_PX = [
    (200, 440), (205, 410), (212, 390), (222, 373), (232, 366), (360, 366), (385, 373),
    (672, 373), (692, 349), (1000, 348), (1050, 356), (1078, 368),
]  # fmt: skip
SHEER = [px(*p) for p in SHEER_PX]
DECK_TOP_Z = max(z for _, z in SHEER)
BOW_FLARE = 0.85  # most a side may lean out per unit height (under 45 degrees: no supports)
FLARE_HEIGHT = 0.6  # topsides flare over this height above the waterline, then run straight up
STATION_STEP = 0.1

# Underbody: a slightly convex V. Canoe body 0.62 m deep (the IPS pods make up the 1.17 m draft),
# its keel line sweeping up in a quarter ellipse to the stem foot.
KEEL_DEPTH = 0.62
KEEL_RISE_START = 6.5
KEEL_MIN_DEPTH = 0.04  # the last station keeps some depth so its ring stays closed
V_MID_SPAN, V_MID_DEPTH = 0.5, 0.58  # the V's midpoint: half the half-width out, 58% of the keel depth
# IPS pods, one each side: a swept leg with the drive torpedo at its foot (m: x, z), 0.24 m thick.
# The torpedo flares out of the leg at under 45 degrees: the underbody prints upside down.
POD_PROFILE = [
    (0.9, 0.0),
    (2.3, 0.0),
    (2.15, -0.95),
    (2.25, -1.07),
    (1.3, -DRAFT),
    (0.98, -1.07),
    (1.08, -0.95),
]
POD_Y, POD_HALF = 0.8, 0.12

COCKPIT_PX = (240, 400)  # aft cockpit well, behind a transom wall, to the salon door
COCKPIT_FLOOR_PX = 400
COCKPIT_INSET = 0.3
# Cockpit furniture from f49-plan-main.png: a bench across the transom wall and a table.
COCKPIT_BENCH = ((0.63, 1.15), (-1.6, 1.3), 2.0)  # x range, y range, top z (m); grey, printed apart
COCKPIT_TABLE = ((1.45, 2.15), (-0.9, 0.5), 2.2)
FURNITURE_CORNER = 0.12
# Foredeck sunpad ahead of the windscreen.
SUNPAD_PX = (805, 935, 337)
SUNPAD_HALF, SUNPAD_CORNER = 0.95, 0.25

# Dark bands and design lines on the hull sides, cut as grooves (a black paint pen fills the
# bands crisply). The upper band runs out through the side-deck bulwark top, so no lip is left.
UPPER_BAND_PX = [
    (400, 360),
    (680, 360),
    (690, 374),
    (1000, 374),
    (1012, 378),
    (1000, 392),
    (760, 400),
    (450, 398),
]
LOWER_BAND_PX = [
    (407, 409),
    (470, 414),
    (700, 418),
    (772, 446),
    (700, 457),
    (500, 455),
    (470, 438),
    (420, 416),
]
LINE_PX = 4  # design lines are 4 px (0.8 mm) wide
DESIGN_LINES_PX = [
    # Aft shoulder diagonal: in the drawing it runs on as the lower band's aft edge; it stops short
    # here, and the gunwale line short of the upper band, as grooves that touch break the mesh.
    [(333, 366), (338, 366), (415, 405), (410, 405)],
    [(255, 398), (440, 398), (440, 402), (255, 402)],
    [(225, 402), (262, 402), (255, 412), (220, 412)],  # aft quarter vent
]
GROOVE_MM = 0.6


def _station(x: float) -> Station:
    z_top = interp(SHEER, x)
    z_bottom = 0.0 if x <= STEM_FOOT_X else interp(STEM, x)
    top = deck_half(x)
    bottom = waterline_half(x) if x <= STEM_FOOT_X else 0.0
    flare = min(FLARE_HEIGHT, z_top - z_bottom)
    bottom = min(top, max(bottom, top - BOW_FLARE * flare))
    return Station(x, z_bottom, bottom, z_top, top, FLARE_HEIGHT)


def _grooves(body: Manifold) -> Manifold:
    """Band and line prisms, kept to a thin skin of the hull's sides."""
    depth_m = GROOVE_MM / MM_PER_M
    core = body.scale((1, (HALF_BEAM - depth_m) / HALF_BEAM, 1))
    outlines = [UPPER_BAND_PX, LOWER_BAND_PX, *DESIGN_LINES_PX]
    return Manifold.batch_boolean([side_prism(o) for o in outlines], OpType.Add) - core


def _cockpit_well() -> Manifold:
    half = HALF_BEAM - COCKPIT_INSET
    well = Manifold.cube((x_of(COCKPIT_PX[1]) - x_of(COCKPIT_PX[0]), 2 * half, 20.0))
    return well.translate((x_of(COCKPIT_PX[0]), -half, z_of(COCKPIT_FLOOR_PX)))


def _furniture(spec, bottom: float) -> Manifold:
    (x0, x1), (y0, y1), top = spec
    return plan_prism(rounded_rect(x0, x1, y0, y1, FURNITURE_CORNER), bottom, top)


def cockpit_bench() -> Manifold:
    """Grey bench across the transom wall, glued to the cockpit floor."""
    return _furniture(COCKPIT_BENCH, z_of(COCKPIT_FLOOR_PX))


def _sunpad() -> Manifold:
    x0, x1, top = SUNPAD_PX
    pad = rounded_rect(x_of(x0), x_of(x1), -SUNPAD_HALF, SUNPAD_HALF, SUNPAD_CORNER)
    return plan_prism(pad, z_of(350), z_of(top))


def topsides() -> Manifold:
    """White hull above the waterline, with cockpit, table, sunpad and side grooves. Only the
    sunpad rises above the highest deck (DECK_TOP_Z), so a filament swap there turns it grey."""
    n = int(HULL_LENGTH / STATION_STEP)
    body = loft([_station(HULL_LENGTH * i / n) for i in range(n + 1)])
    body -= _cockpit_well()
    body -= _grooves(body)
    body -= plan_prism(salon_plan(), z_of(SALON_FLOOR_PX))  # the salon stands in a flat pocket
    return Manifold.batch_boolean(
        [body, _furniture(COCKPIT_TABLE, z_of(COCKPIT_FLOOR_PX) - 0.01), _sunpad()], OpType.Add
    )


def _keel_z(x: float) -> float:
    if x <= KEEL_RISE_START:
        return -KEEL_DEPTH
    u = min(1.0, (x - KEEL_RISE_START) / (STEM_FOOT_X - KEEL_RISE_START))
    return -max(KEEL_MIN_DEPTH, KEEL_DEPTH * (1 - u * u) ** 0.5)


def _underbody_ring(x: float) -> list[tuple[float, float, float]]:
    w, zk = _station(x).half_bottom, _keel_z(x)
    mid_w, mid_z = V_MID_SPAN * w, V_MID_DEPTH * zk
    return [(x, -w, 0.0), (x, -mid_w, mid_z), (x, 0.0, zk), (x, mid_w, mid_z), (x, w, 0.0)]


def _pod(y: float) -> Manifold:
    outline = CrossSection([POD_PROFILE], FillRule.NonZero)
    return outline.extrude(2 * POD_HALF).rotate((90, 0, 0)).translate((0, y + POD_HALF, 0))


def underbody() -> Manifold:
    """Grey hull below the waterline with the two IPS pods; its top face is the waterline."""
    n = int(STEM_FOOT_X / STATION_STEP)
    body = loft_rings([_underbody_ring(STEM_FOOT_X * i / n) for i in range(n + 1)])
    pods = [_pod(y) for y in (-POD_Y, POD_Y)]
    return Manifold.batch_boolean([body, *pods], OpType.Add)

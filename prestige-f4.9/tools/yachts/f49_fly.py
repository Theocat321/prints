"""Prestige F4.9 flybridge: a white deck with its furniture, and a charcoal windscreen sweep.

Heights come from the profile (f49-profile.png, px). Furniture plan positions come from
f49-plan-flybridge.png, read in that drawing's pixels and placed with PLAN_* below: the satellite
domes, which both drawings show, pin the plan to the profile. The plan's top edge is starboard.
"""

from manifold3d import Manifold, OpType

from yachts.f49_geom import (
    ARC_SEGMENTS,
    BIG,
    HALF_BEAM,
    MM_PER_M,
    plan_prism,
    rounded_plan,
    rounded_rect,
    side_prism,
    x_of,
    z_of,
)

PLAN_M_PER_PX = 4.49 / 266  # the plan's beam
PLAN_DOME_X_PX, PLAN_CENTRE_Y_PX = 175, 156

BOTTOM_PX = 300
SLAB_PX = [(258, 300), (258, 280), (270, 270), (600, 262), (700, 275), (745, 298), (745, 300)]
SLAB_HALF = 0.83 * HALF_BEAM
SLAB_X = (0.85, 7.0, 8.45)
FLOOR_PX = 266  # inside the coaming
COAMING_PX = [(300, 300), (300, 250), (640, 250), (666, 230), (672, 300)]
COAMING_HALF = 0.78 * HALF_BEAM
COAMING_X = (1.5, 6.4, 7.2)
COAMING_WALL = 0.13

# The dark sweep: everything forward of the helm and above a thin white lip of the deck slab.
VISOR_FROM_PX, VISOR_BOTTOM_PX = 605, 294

# Furniture: (plan x0, x1, y0, y1 in plan px; top in profile px). Cushioned seats are grey
# prints of their own; the table and console are white, part of the flybridge.
SOFA_SEATS = [
    (200, 235, 67, 240, 245),  # aft sofa, across the boat
    (202, 337, 195, 242, 245),  # its leg along the port side
]
SOFA_BACKS = [
    (200, 210, 67, 240, 230),  # backrest along the aft sofa
    (202, 337, 232, 242, 236),  # along the port leg
]
TABLE = (235, 285, 135, 195, 252)
LOUNGER = (340, 405, 150, 242, 248)  # port, ahead of the sofa
LOUNGER_BACK = (402, 440, 150, 230, 240)
HELM_SEAT = (355, 400, 82, 112, 245)
HELM_SEAT_BACK = (355, 363, 82, 112, 228)
CONSOLE = (415, 450, 72, 155, 234)
CONSOLE_DASH = (440, 450, 72, 155, 228)  # raised instrument panel at the console's front
FURNITURE_CORNER = 0.08
FIT_GAP = 0.15 / MM_PER_M  # 0.15 mm on the print
CORNER_SHARE = 0.3
# Stairwell down to the cockpit (starboard), stepping down towards the aft end.
STAIR = (237, 337, 57, 100)
STAIR_STEPS, STAIR_DEPTH = 4, 0.42

MAST_PX = [(255, 300), (277, 300), (260, 186), (243, 186)]
MAST_HALF = 0.17
RADOME_X_PX, RADOME_BOTTOM_PX, RADOME_TOP_PX, RADOME_R = 251, 192, 168, 0.22
DOME_X_PX, DOME_TOP_PX, DOME_R, DOME_Y = 278, 222, 0.24, 0.73


def _plan_x(x_px: float) -> float:
    return x_of(DOME_X_PX) + (x_px - PLAN_DOME_X_PX) * PLAN_M_PER_PX


def _plan_y(y_px: float) -> float:
    return (y_px - PLAN_CENTRE_Y_PX) * PLAN_M_PER_PX


def _plan_box(spec, bottom_px: float = BOTTOM_PX) -> Manifold:
    x0, x1, y0, y1, top_px = spec
    xa, xb, ya, yb = _plan_x(x0), _plan_x(x1), _plan_y(y0), _plan_y(y1)
    corner = min(FURNITURE_CORNER, CORNER_SHARE * min(xb - xa, yb - ya))  # thin backrests stay whole
    outline = rounded_rect(xa, xb, ya, yb, corner)
    return plan_prism(outline, z_of(bottom_px), z_of(top_px))


def _dome(x: float, y: float, z0: float, z1: float, r: float) -> Manifold:
    body = Manifold.cylinder(z1 - z0 - r, r, r, ARC_SEGMENTS * 2).translate((x, y, z0))
    cap = Manifold.sphere(r, ARC_SEGMENTS * 2) ^ Manifold.cube((2 * r, 2 * r, r)).translate((-r, -r, 0))
    return body + cap.translate((x, y, z1 - r))


def _radome() -> Manifold:
    """Closed radar dome on the mast head; its underside flares at 45 degrees from the mast."""
    x, z0, z1, r = x_of(RADOME_X_PX), z_of(RADOME_BOTTOM_PX), z_of(RADOME_TOP_PX), RADOME_R
    flare = r - MAST_HALF
    cone = Manifold.cylinder(flare, MAST_HALF, r, ARC_SEGMENTS * 2).translate((x, 0, z0))
    return cone + _dome(x, 0, z0 + flare, z1, r)


def _coaming_plan():
    return rounded_plan(*COAMING_X, COAMING_HALF, corner=0.3)


def _deck() -> Manifold:
    """Slab and coaming, hollow down to the floor."""
    slab = side_prism(SLAB_PX) ^ plan_prism(rounded_plan(*SLAB_X, SLAB_HALF, corner=0.4))
    coaming = side_prism(COAMING_PX) ^ plan_prism(_coaming_plan())
    coaming -= plan_prism(_coaming_plan().offset(-COAMING_WALL), z_of(FLOOR_PX))
    return slab + coaming


def _visor_zone() -> Manifold:
    x0, z0 = x_of(VISOR_FROM_PX), z_of(VISOR_BOTTOM_PX)
    return Manifold.cube((BIG, 2 * BIG, BIG)).translate((x0, -BIG, z0))


def _stairwell() -> Manifold:
    """Steps cut into the floor, the deepest at the aft end."""
    x0, x1, y0, y1 = STAIR
    xa, xb, ya, yb = _plan_x(x0), _plan_x(x1), _plan_y(y0), _plan_y(y1)
    tread = (xb - xa) / STAIR_STEPS
    floor = z_of(FLOOR_PX)
    steps = []
    for i in range(STAIR_STEPS):
        depth = STAIR_DEPTH * (STAIR_STEPS - i) / STAIR_STEPS
        cut = Manifold.cube((tread, yb - ya, depth + 0.5)).translate((xa + i * tread, ya, floor - depth))
        steps.append(cut)
    return Manifold.batch_boolean(steps, OpType.Add)


def _furniture() -> list[Manifold]:
    """White fixed furniture, part of the flybridge print."""
    inside = plan_prism(_coaming_plan())
    return [_plan_box(b) ^ inside for b in (TABLE, CONSOLE, CONSOLE_DASH)]


def _cushion(boxes) -> Manifold:
    """Grey upholstered seat, printed on its own and glued to the floor inside the coaming."""
    inside = plan_prism(_coaming_plan().offset(-COAMING_WALL - FIT_GAP))
    solid = Manifold.batch_boolean([_plan_box(b, FLOOR_PX) for b in boxes], OpType.Add)
    return solid ^ inside


def cushions() -> dict[str, Manifold]:
    return {
        "fly-sofa": _cushion([*SOFA_SEATS, *SOFA_BACKS]),
        "fly-lounger": _cushion([LOUNGER, LOUNGER_BACK]),
        "helm-seat": _cushion([HELM_SEAT, HELM_SEAT_BACK]),
    }


def flybridge() -> Manifold:
    """White piece: deck aft of the sweep with its lip forward, table, console, mast and domes."""
    deck = _deck() - _visor_zone() - _stairwell()
    mast = side_prism(MAST_PX, MAST_HALF)
    domes = [_dome(x_of(DOME_X_PX), y, z_of(272), z_of(DOME_TOP_PX), DOME_R) for y in (-DOME_Y, DOME_Y)]
    return Manifold.batch_boolean([deck, mast, _radome(), *domes, *_furniture()], OpType.Add)


def fly_visor() -> Manifold:
    """Charcoal sweep at the front of the flybridge: the raised windscreen and coaming, glued on the lip."""
    return _deck() ^ _visor_zone()

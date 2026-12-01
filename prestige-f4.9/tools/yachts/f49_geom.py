"""Prestige F4.9: drawing calibration, shared plan shapes and solid helpers.

Sources (in models/prestige-f49/refs/):
- f49-profile.png: the starboard profile from the Prestige 2026 collection brochure, p.62.
  Every height and length in the yacht modules is read off it in pixels.
- f49-plan-main.png, f49-plan-flybridge.png: deck plans from the same brochure, for widths.
- Prestige spec: overall length 15.18 m, hull length 13.44 m, beam 4.49 m, draft 1.17 m.

Axes (metres before scaling): x forward from the transom (x = 0), y to port, z up from the waterline.
"""

import math
from itertools import pairwise

from manifold3d import CrossSection, FillRule, JoinType, Manifold

SCALE = 1 / 75
MM_PER_M = 1000 * SCALE

# Hull length 13.44 m spans transom (px 200) to stem head (px 1078); the waterline is the
# drawing's bottom edge. Gives 15.2 m from platform to anchor, as specified.
PX_TRANSOM, PX_WATERLINE = 200, 506
M_PER_PX = 13.44 / (1078 - PX_TRANSOM)

HALF_BEAM = 4.49 / 2
HULL_LENGTH = 13.44
DRAFT = 1.17  # to the bottom of the IPS pods

# Deck half-width as a fraction of the half beam, against x / HULL_LENGTH, read off f49-plan-main.png.
DECK_PLAN = [
    (0.0, 1.0), (0.05, 1.0), (0.62, 1.0), (0.676, 0.974), (0.727, 0.951), (0.779, 0.906),
    (0.830, 0.831), (0.882, 0.718), (0.933, 0.571), (0.964, 0.447), (0.985, 0.32), (1.0, 0.05),
]  # fmt: skip
WATERLINE_FRACTION = 0.9  # hull half-width at the waterline against the deck: slight flare
WATERLINE_BOW_START = 7.0  # forward of this the waterline plan is drawn in towards the stem foot
# Stem below the foredeck, from where it leaves the water to the stem head, px. Drawn straight:
# the drawing's slight curve dips under 45 degrees near the waterline, which would need supports.
STEM_PX = [(960, 506), (1078, 375)]

# Salon (dark glass): its plan is shared by the salon piece and the pocket in the foredeck.
SALON_HALF = 0.80 * HALF_BEAM
SALON_X = (2.4, 7.3, 9.2)  # aft end, start of the rounded front, front tip (m)
SALON_FLOOR_PX = 373

ARC_SEGMENTS = 24
BIG = 20.0


def px(x_px: float, z_px: float) -> tuple[float, float]:
    """Profile pixel -> (x, z) metres."""
    return ((x_px - PX_TRANSOM) * M_PER_PX, (PX_WATERLINE - z_px) * M_PER_PX)


def x_of(x_px: float) -> float:
    return px(x_px, PX_WATERLINE)[0]


def z_of(z_px: float) -> float:
    return px(PX_TRANSOM, z_px)[1]


def interp(points: list[tuple[float, float]], x: float) -> float:
    xs, ys = zip(*points)
    if x <= xs[0]:
        return ys[0]
    for (x0, y0), (x1, y1) in pairwise(points):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return ys[-1]


STEM = [px(*p) for p in STEM_PX]
STEM_FOOT_X = STEM[0][0]


def deck_half(x: float) -> float:
    return HALF_BEAM * interp(DECK_PLAN, x / HULL_LENGTH)


def waterline_half(x: float) -> float:
    """The deck plan, squeezed forward so its tip lands on the stem foot."""
    if x > WATERLINE_BOW_START:
        k = (HULL_LENGTH - WATERLINE_BOW_START) / (STEM_FOOT_X - WATERLINE_BOW_START)
        x = WATERLINE_BOW_START + (x - WATERLINE_BOW_START) * k
    return WATERLINE_FRACTION * deck_half(min(x, HULL_LENGTH))


def side_prism(points_px, half: float = BIG, y_mid: float = 0.0) -> Manifold:
    """A profile polygon (px) extruded across the boat, y from y_mid - half to y_mid + half."""
    outline = CrossSection([[px(*p) for p in points_px]], FillRule.NonZero)
    return outline.extrude(2 * half).rotate((90, 0, 0)).translate((0, y_mid + half, 0))


def side_box(x0_px: float, x1_px: float, top_px: float, bottom_px: float, y0: float, y1: float) -> Manifold:
    """Block between two profile x positions and two heights (px), from y0 to y1 (m)."""
    corners = [(x0_px, bottom_px), (x1_px, bottom_px), (x1_px, top_px), (x0_px, top_px)]
    return side_prism(corners, (y1 - y0) / 2, (y0 + y1) / 2)


def rounded_plan(
    x_aft: float, x_round: float, x_tip: float, half: float, corner: float = 0.0
) -> CrossSection:
    """Plan outline: straight sides from x_aft, an elliptical bow from x_round to x_tip, corners rounded."""
    angles = (-math.pi / 2 + math.pi * i / ARC_SEGMENTS for i in range(ARC_SEGMENTS + 1))
    bow = [(x_round + (x_tip - x_round) * math.cos(a), half * math.sin(a)) for a in angles]
    outline = CrossSection([[(x_aft, -half), *bow, (x_aft, half)]], FillRule.NonZero)
    if corner:
        outline = outline.offset(-corner, JoinType.Round).offset(corner, JoinType.Round)
    return outline


def rounded_rect(x0: float, x1: float, y0: float, y1: float, corner: float) -> CrossSection:
    rect = CrossSection.square((x1 - x0, y1 - y0)).translate((x0, y0))
    return rect.offset(-corner, JoinType.Round).offset(corner, JoinType.Round)


def plan_prism(outline: CrossSection, z0: float = -BIG, z1: float = BIG) -> Manifold:
    return outline.extrude(z1 - z0).translate((0, 0, z0))


def salon_plan() -> CrossSection:
    return rounded_plan(*SALON_X, SALON_HALF)

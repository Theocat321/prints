"""Prestige F4.9 superstructure: charcoal salon (the glass) and the swim platform.

The flybridge is in f49_fly.
"""

from manifold3d import CrossSection, Manifold

from yachts.f49_geom import (
    HALF_BEAM,
    SALON_FLOOR_PX,
    plan_prism,
    rounded_rect,
    salon_plan,
    side_prism,
    x_of,
    z_of,
)

# Salon: aft face leans forward, windscreen slopes down to the foredeck (px).
SALON_SIDE_PX = [(400, SALON_FLOOR_PX), (452, 300), (700, 300), (795, 349), (795, SALON_FLOOR_PX)]

PLATFORM_PX = (113, 200, 452, 478)  # swim platform: aft end, transom, top, bottom
PLATFORM_HALF = 0.9 * HALF_BEAM
PLATFORM_CORNER = 0.3


def salon() -> Manifold:
    return side_prism(SALON_SIDE_PX) ^ plan_prism(salon_plan())


def platform() -> Manifold:
    """Separate flat print, glued to the transom below the cockpit."""
    aft, transom, top, bottom = PLATFORM_PX
    x0, x1 = x_of(aft), x_of(transom)
    plan = rounded_rect(x0, x1 + PLATFORM_CORNER, -PLATFORM_HALF, PLATFORM_HALF, PLATFORM_CORNER)
    plan ^= CrossSection.square((x1 - x0, 2 * PLATFORM_HALF)).translate((x0, -PLATFORM_HALF))
    return plan_prism(plan, z_of(bottom), z_of(top))

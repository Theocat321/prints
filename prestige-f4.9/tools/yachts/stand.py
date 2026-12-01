"""Display stand: a charcoal plinth with two saddles shaped to the hull bottom (mm).

The saddles are cut from blocks with the hull itself, so their tops are its exact section and
the boat sits in them without rocking. They print upright with the plinth as one piece.
"""

from manifold3d import CrossSection, Manifold, OpType

SADDLE_THICKNESS = 4.0  # along the boat
SADDLE_SPAN = 0.7  # of the hull's half-width at the saddle: the saddle hugs the bottom, not the sides
CLEARANCE_BELOW_BOAT = 5.0  # lowest point of the boat (the pod feet) above the plinth
PLINTH_LENGTH_SHARE = 0.62  # plinth length against the boat's length
PLINTH_WIDTH_SHARE = 0.95  # plinth width against the beam
BASE_H = 10.0
BEVEL = 1.5


def _plinth(x0: float, x1: float, y0: float, y1: float) -> Manifold:
    """Rectangular plinth with a bevelled top edge; top face at z = 0."""
    bl, bw = x1 - x0, y1 - y0
    footprint = CrossSection.square((bl, bw), center=True)
    slab = footprint.extrude(BASE_H - BEVEL)
    bevel = footprint.extrude(BEVEL, scale_top=((bl - 2 * BEVEL) / bl, (bw - 2 * BEVEL) / bw))
    return (slab + bevel.translate((0, 0, BASE_H - BEVEL))).translate(((x0 + x1) / 2, (y0 + y1) / 2, -BASE_H))


def _saddle(hull: Manifold, x: float, z_floor: float) -> Manifold:
    """A plate across the boat at x, from the plinth up into the hull, minus the hull."""
    t = SADDLE_THICKNESS
    big = 1000.0
    slab = Manifold.cube((t, 2 * big, 2 * big)).translate((x - t / 2, -big, -big))
    _, y0, _, _, y1, _ = (hull ^ slab).bounding_box()
    half = SADDLE_SPAN * max(-y0, y1)
    block = Manifold.cube((t, 2 * half, -z_floor)).translate((x - t / 2, -half, z_floor))
    return block - hull


def stand(boat: Manifold, hull_bottom: Manifold, saddle_xs: tuple[float, ...]) -> Manifold:
    """Plinth plus saddles under the boat; boat frame (waterline at z = 0)."""
    bx0, by0, bz0, bx1, by1, _ = boat.bounding_box()
    z_top = bz0 - CLEARANCE_BELOW_BOAT
    mid = sum(saddle_xs) / len(saddle_xs)
    half_len = PLINTH_LENGTH_SHARE * (bx1 - bx0) / 2
    half_w = PLINTH_WIDTH_SHARE * (by1 - by0) / 2
    plinth = _plinth(mid - half_len, mid + half_len, -half_w, half_w).translate((0, 0, z_top))
    saddles = [_saddle(hull_bottom, x, z_top - 0.01) for x in saddle_xs]
    return Manifold.batch_boolean([plinth, *saddles], OpType.Add)

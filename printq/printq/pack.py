"""Pack 2D part footprints onto as few plates as possible.

Greedy bottom-left fill: biggest parts first, each tried at 0/90/180/270
degrees on a grid, placed at the lowest (y, x) spot that is inside the bed
margin and at least `spacing` away from everything already on the plate.
Uses real outlines, so small parts nest into the gaps of L-shaped ones.
"""
from dataclasses import dataclass

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import box

from . import config


@dataclass
class Item:
    key: str  # "<job_id>#<n>"
    poly: object  # shapely Polygon / MultiPolygon


@dataclass
class Placement:
    key: str
    rot: int  # degrees about Z, counter-clockwise
    dx: float  # rotated outline's min corner sits at (dx, dy)
    dy: float
    poly: object  # outline in bed coordinates


def _normalise(poly):
    minx, miny, _, _ = poly.bounds
    return affinity.translate(poly, -minx, -miny)


def _rotations(poly):
    """Distinct rotations of the outline, each moved to the origin."""
    out = []
    for rot in (0, 90, 180, 270):
        p = _normalise(affinity.rotate(poly, rot, origin=(0, 0)))
        if not any(p.equals_exact(q, 1e-6) for _, q in out):
            out.append((rot, p))
    return out


class _Plate:
    def __init__(self, bed, spacing, margin):
        self.bed, self.spacing, self.margin = bed, spacing, margin
        self.placements: list[Placement] = []
        self.blocked = None  # union of placed outlines grown by spacing

    def try_place(self, item: Item, step: float) -> Placement | None:
        W, H = self.bed
        m = self.margin
        best = None
        for rot, p in _rotations(item.poly):
            _, _, w, h = p.bounds
            if w > W - 2 * m + 1e-9 or h > H - 2 * m + 1e-9:
                continue
            xs = np.append(np.arange(m, W - m - w, step), W - m - w)
            ys = np.append(np.arange(m, H - m - h, step), H - m - h)
            spot = self._first_free(p, xs, ys, best)
            if spot and (best is None or (spot[1], spot[0]) < (best[2], best[1])):
                best = (rot, spot[0], spot[1], p)
        if best is None:
            return None
        rot, x, y, p = best
        placed = Placement(item.key, rot, float(x), float(y), affinity.translate(p, x, y))
        self.placements.append(placed)
        grown = placed.poly.buffer(self.spacing, join_style="mitre")
        self.blocked = grown if self.blocked is None else self.blocked.union(grown)
        return placed

    def _first_free(self, p, xs, ys, best):
        if self.blocked is None:
            return (xs[0], ys[0])
        shapely.prepare(self.blocked)
        for y in ys:
            if best is not None and y > best[2]:
                return None  # cannot beat the best rotation already found
            for x in xs:
                if not self.blocked.intersects(affinity.translate(p, x, y)):
                    return (x, y)
        return None


def pack(items, bed=config.BED, spacing=config.SPACING, margin=config.MARGIN, step=2.0):
    """Return one list of Placements per plate."""
    plates: list[_Plate] = []
    for item in sorted(items, key=lambda i: -i.poly.area):
        for plate in plates:
            # coarse grid first; a fine grid only when the coarse one finds no spot
            if plate.try_place(item, step) or plate.try_place(item, step / 4):
                break
        else:
            plate = _Plate(bed, spacing, margin)
            if not plate.try_place(item, step):
                w, h = item.poly.bounds[2] - item.poly.bounds[0], item.poly.bounds[3] - item.poly.bounds[1]
                raise ValueError(f"{item.key}: {w:.0f}x{h:.0f} mm does not fit the bed")
            plates.append(plate)
    return [p.placements for p in plates]

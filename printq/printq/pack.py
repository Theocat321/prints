"""Pack 2D part footprints onto as few plates as possible.

Greedy bottom-left fill: biggest bounding boxes first, each tried at 0/90/180/270
degrees on a grid, placed at the lowest (y, x) spot that is inside the bed
margin and at least `spacing` away from everything already on the plate.
Uses real outlines, so small parts nest into the gaps of L-shaped ones.
"""
from dataclasses import dataclass

import numpy as np
import shapely
from shapely import affinity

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
        self.free_area = (bed[0] - 2 * margin) * (bed[1] - 2 * margin)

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
        self.free_area -= placed.poly.area
        grown = placed.poly.buffer(self.spacing, join_style="mitre")
        self.blocked = grown if self.blocked is None else self.blocked.union(grown)
        return placed

    def _first_free(self, p, xs, ys, best):
        if self.blocked is None:
            return (xs[0], ys[0])
        shapely.prepare(self.blocked)
        k = shapely.get_num_coordinates(p)
        row = np.full(len(xs), p, dtype=object)
        for y in ys:
            if best is not None and y > best[2]:
                return None  # cannot beat the best rotation already found
            # translate the outline to every x in this row at once (vectorised)
            offs = np.repeat(np.column_stack([xs, np.full(len(xs), y)]), k, axis=0)
            cands = shapely.transform(row, lambda c: c + offs)
            free = ~shapely.intersects(self.blocked, cands)
            if free.any():
                return (xs[int(np.argmax(free))], y)
        return None


def pack(items, bed=config.BED, spacing=config.SPACING, margin=config.MARGIN, step=2.0):
    """Return one list of Placements per plate."""
    plates: list[_Plate] = []
    def size(i):
        # biggest bounding box first: L-shaped / hollow outlines claim a plate early, so small parts
        # can then nest inside their gaps instead of filling space next to solid blocks
        minx, miny, maxx, maxy = i.poly.bounds
        return (-(maxx - minx) * (maxy - miny), -i.poly.area)

    for item in sorted(items, key=size):
        for i, plate in enumerate(plates):
            if plate.free_area < item.poly.area:
                continue
            # coarse grid first; the fine grid only on the newest plate, where
            # a tight interlock is worth the extra search time
            if plate.try_place(item, step):
                break
            if i == len(plates) - 1 and plate.try_place(item, step / 4):
                break
        else:
            plate = _Plate(bed, spacing, margin)
            if not plate.try_place(item, step):
                w, h = item.poly.bounds[2] - item.poly.bounds[0], item.poly.bounds[3] - item.poly.bounds[1]
                raise ValueError(f"{item.key}: {w:.0f}x{h:.0f} mm does not fit the bed")
            plates.append(plate)
    return [p.placements for p in plates]

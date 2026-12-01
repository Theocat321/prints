"""Lofted hull: a solid built from cross-sections (stations) along the boat.

Each station is a section in the (y, z) plane, symmetric about y = 0: half-width `half_bottom`
at height `z_bottom` (the waterline or the stem), flaring out to `half_top` at `z_knuckle`, then
straight up to the deck at `z_top`. The flare is a fixed height above the bottom on every station,
so the topsides line up along the boat even where the deck height changes.
Consecutive stations are joined with straight panels and the two end stations are capped.
"""

from dataclasses import dataclass

import numpy as np
import trimesh
from manifold3d import Manifold

from geom import to_manifold

MIN_HALF_WIDTH = 0.04  # a station never collapses to a line: the mesh needs a closed ring


@dataclass(frozen=True)
class Station:
    x: float
    z_bottom: float
    half_bottom: float
    z_top: float
    half_top: float
    flare_height: float

    @property
    def z_knuckle(self) -> float:
        return min(self.z_top, self.z_bottom + self.flare_height)

    def ring(self) -> list[tuple[float, float, float]]:
        hb = max(self.half_bottom, MIN_HALF_WIDTH)
        ht = max(self.half_top, MIN_HALF_WIDTH)
        zk = self.z_knuckle
        return [
            (self.x, -hb, self.z_bottom),
            (self.x, hb, self.z_bottom),
            (self.x, ht, zk),
            (self.x, ht, self.z_top),
            (self.x, -ht, self.z_top),
            (self.x, -ht, zk),
        ]


def loft(stations: list[Station]) -> Manifold:
    """Closed solid through the stations, ordered by x."""
    return loft_rings([s.ring() for s in stations])


def loft_rings(rings: list[list[tuple[float, float, float]]]) -> Manifold:
    """Closed solid through convex rings of equal length (one per station, ordered by x),
    joined with straight panels; the first and last rings are capped."""
    points = np.array(rings)  # (n, k, 3)
    n, k, _ = points.shape
    idx = np.arange(n * k).reshape(n, k)
    faces = []
    for i in range(n - 1):
        for j in range(k):
            a, b = idx[i, j], idx[i, (j + 1) % k]
            c, d = idx[i + 1, (j + 1) % k], idx[i + 1, j]
            faces += [(a, b, c), (a, c, d)]
    for ring, flip in ((idx[0], True), (idx[-1], False)):
        fan = [(ring[0], ring[j], ring[j + 1]) for j in range(1, k - 1)]
        faces += [tuple(reversed(f)) for f in fan] if flip else fan
    mesh = trimesh.Trimesh(vertices=points.reshape(-1, 3), faces=np.array(faces), process=True)
    if mesh.volume < 0:
        mesh.invert()
    return to_manifold(mesh)

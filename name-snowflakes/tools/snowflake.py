"""Name snowflake ornament: six-arm flake with the name raised on a bar through the hub.

All geometry is built in 2D (mm, flake centred on origin, top tip on +Y) and extruded:
the flake layer is BASE_H thick, the name stands NAME_H proud of it.
"""
import math
import random

import numpy as np
import trimesh
from manifold3d import CrossSection, FillRule, JoinType, Manifold
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

NAMES = ["Amelia", "Alice", "Callum", "Jess", "Adam", "Tom", "Jake", "Tierney", "Liv"]
FONT = "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"

FLAKE_MM = 70.0          # tip to tip
R = FLAKE_MM / 2
BASE_H = 2.4             # flake thickness
NAME_H = 1.2             # name stands proud of the flake
TOTAL_H = BASE_H + NAME_H
MIN_W = 1.6              # 4 nozzle widths
ARM_W = 2.4
SPIKE_W = 1.8
SPIKE_GAP = 4.5         # min distance between spike roots along an arm
CAP_H = 9.0              # name cap height
NAME_MAX_W = 54.0        # name bar must stay inside the flake (arms at +-30 deg reach x=30.3)
BAR_PAD = 2.0            # bar margin around the name
HOLE_D = 3.0
HOLE_CENTRE_Y = R - 5.0
RING_R = HOLE_D / 2 + 1.8
SEGS = 48
CLOSE_R = 0.4           # slots under 0.8 mm get filled


def _bar(x0, y0, x1, y1, w) -> CrossSection:
    """Stadium (rounded-end bar) of width w between two points."""
    length = math.hypot(x1 - x0, y1 - y0)
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    rect = CrossSection.square([length, w]).translate([0, -w / 2])
    ends = CrossSection.circle(w / 2, SEGS).translate([length, 0])
    return (rect + CrossSection.circle(w / 2, SEGS) + ends).rotate(ang).translate([x0, y0])


def _arm(rng: random.Random) -> CrossSection:
    """One arm along +Y with its side spikes; the pattern comes from rng."""
    arm = _bar(0, 0, 0, R - ARM_W / 2, ARM_W)
    n = rng.choice([2, 3])
    while True:   # spikes closer than this leave gaps narrower than the nozzle between them
        starts = sorted(rng.uniform(0.38, 0.72) * R for _ in range(n))
        if all(b - a >= SPIKE_GAP for a, b in zip(starts, starts[1:])):
            break
    for i, s in enumerate(starts):
        length = rng.uniform(5.0, 10.0) * (1 - 0.25 * i)
        dx, dy = math.cos(math.radians(35)), math.sin(math.radians(35))
        while math.hypot(s + dy * length, dx * length) > R - 2.0:   # no spike clipped by the tip circle
            length -= 0.25
        for side in (-1, 1):
            a = math.radians(90 + side * 55)
            arm += _bar(0, s, length * math.cos(a), s + length * math.sin(a), SPIKE_W)
    return arm


def name_outline(name: str) -> CrossSection:
    """Upper-case name in the rounded font, centred on the origin, cap height CAP_H (shrunk to fit)."""
    path = TextPath((0, 0), name.upper(), size=1.0, prop=FontProperties(fname=FONT))
    polys = [p for p in path.to_polygons() if len(p) >= 3]
    text = CrossSection(polys, FillRule.EvenOdd)
    xmin, ymin, xmax, ymax = text.bounds()
    scale = CAP_H / (ymax - ymin)
    scale = min(scale, NAME_MAX_W / (xmax - xmin))
    text = text.scale([scale, scale])
    xmin, ymin, xmax, ymax = text.bounds()
    return text.translate([-(xmin + xmax) / 2, -(ymin + ymax) / 2])


def flake_outline(name: str) -> CrossSection:
    rng = random.Random(name.lower())
    arm = _arm(rng)
    flake = CrossSection()
    for k in range(6):
        flake += arm.rotate(60 * k)
    flake += CrossSection.circle(7.0, 6).rotate(30)          # hex hub
    xmin, _, xmax, _ = name_outline(name).bounds()
    bar_w = (xmax - xmin) + 2 * BAR_PAD
    bar_h = CAP_H + 2 * BAR_PAD
    flake += _bar(-bar_w / 2 + bar_h / 2, 0, bar_w / 2 - bar_h / 2, 0, bar_h)
    flake += CrossSection.circle(RING_R, SEGS).translate([0, HOLE_CENTRE_Y])
    # fill slots narrower than 2 x CLOSE_R (spike against ring or bar) so none is under the nozzle
    flake = flake.offset(CLOSE_R, JoinType.Round).offset(-CLOSE_R, JoinType.Round)
    flake = flake ^ CrossSection.circle(R, 6 * SEGS)          # keep spikes inside the tip circle
    return flake - CrossSection.circle(HOLE_D / 2, SEGS).translate([0, HOLE_CENTRE_Y])


def build_flake(name: str) -> Manifold:
    base = Manifold.extrude(flake_outline(name), BASE_H)
    text = Manifold.extrude(name_outline(name), NAME_H).translate([0, 0, BASE_H])
    return base + text


def to_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)

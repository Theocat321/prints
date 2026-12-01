"""Printability checks for the Ender-3 V2 (0.4 mm nozzle), per DESIGN.md constraints."""

import numpy as np
import trimesh
from manifold3d import CrossSection, FillRule, JoinType

from geom import to_manifold

BED_MM = 220.0
BUILDING_LONGEST_MM = 100.0
SCALE_TOLERANCE_MM = 0.5
MIN_BASE_MM = (80.0, 60.0)
MIN_FEATURE_MM = 0.8
THIN_PIECE_AREA_MM2 = 0.1  # corner rounding at r=0.4 loses ~0.034 mm2; a thin rib loses more
# Lost pieces thinner than this are corner rounding or clipper slivers, not features:
# a corner sliver at r=0.4 is at most ~0.17 mm thick, a lost 0.5 mm pin is 0.5 mm.
SLIVER_HALF_THICKNESS_MM = 0.1
SLICE_STEP_MM = 1.0
MAX_CANTILEVER_MM = 1.0  # furthest a downward face may reach from material below it
SUPPORT_PROBE_MM = 0.15  # slice this far under a patch to find what holds it up
UNSUPPORTED_AREA_MM2 = 0.05
OVERHANG_NZ = -np.cos(np.radians(45))  # steeper-than-45 downward faces
BOTTOM_EPS_MM = 0.01


def check_piece(piece: trimesh.Trimesh) -> list[str]:
    """Checks one separately printed piece: it must print cleanly on its own."""
    return [
        f
        for f in (
            _watertight(piece),
            _single_body(piece),
            _fits_bed(piece),
            _thin_features(piece),
            _overhangs(piece),
        )
        if f
    ]


def check_printable(combined: trimesh.Trimesh, building: trimesh.Trimesh) -> list[str]:
    """Return one human-readable failure per problem; empty list means printable."""
    return [
        f
        for f in (
            _watertight(combined),
            _single_body(combined),
            _fits_bed(combined),
            _scale(building),
            _base_size(combined),
            _thin_features(building),
            _overhangs(building),
        )
        if f
    ]


def _watertight(mesh):
    return None if mesh.is_watertight else "model is not watertight"


def _single_body(mesh):
    n = len(to_manifold(mesh).decompose())  # trimesh.body_count would need scipy
    return None if n == 1 else f"model has {n} separate bodies, expected 1"


def _fits_bed(mesh):
    x, y, _ = mesh.extents
    return None if max(x, y) <= BED_MM else f"model {x:.1f} x {y:.1f} mm exceeds {BED_MM:.0f} mm bed"


def _scale(building):
    longest = building.extents.max()
    if abs(longest - BUILDING_LONGEST_MM) <= SCALE_TOLERANCE_MM:
        return None
    return f"building longest dimension {longest:.1f} mm, expected 100 mm"


def _base_size(mesh):
    x, y, _ = mesh.extents
    if x >= MIN_BASE_MM[0] and y >= MIN_BASE_MM[1]:
        return None
    return f"base {x:.1f} x {y:.1f} mm smaller than {MIN_BASE_MM[0]:.0f} x {MIN_BASE_MM[1]:.0f} mm"


def _thin_features(building):
    """Slice horizontally; a morphological opening removes anything under MIN_FEATURE_MM.

    A lost piece only counts if it is lost at the same place in two consecutive slices: real
    pins and fins persist as they rise, the thin tip under a sloped top does not.
    """
    solid = to_manifold(building)
    z_lo, z_hi = building.bounds[:, 2]
    r = MIN_FEATURE_MM / 2
    prev_lost = None
    for z in np.arange(z_lo + SLICE_STEP_MM / 2, z_hi, SLICE_STEP_MM):
        section = solid.slice(float(z))
        opened = section.offset(-r, JoinType.Round).offset(r, JoinType.Round)
        lost = (section - opened).offset(-SLIVER_HALF_THICKNESS_MM, JoinType.Round).offset(
            SLIVER_HALF_THICKNESS_MM, JoinType.Round
        )
        if prev_lost is not None:
            persistent = (lost ^ prev_lost).decompose()
            if any(p.area() > THIN_PIECE_AREA_MM2 for p in persistent):
                return f"thin feature under {MIN_FEATURE_MM} mm at z={z:.1f} mm"
        prev_lost = lost
    return None


def _overhangs(building):
    """Downward faces steeper than 45 deg must sit within MAX_CANTILEVER_MM of material directly below.

    Patches are grouped by connectivity; for each, the solid is sliced just under the patch and
    anything in the patch's plan view further than MAX_CANTILEVER_MM from that support fails.
    Short bridges pass (every point is near a support on one side or the other); one-sided
    ledges wider than the limit fail.
    """
    nz = building.face_normals[:, 2]
    tri_z = building.triangles[:, :, 2]
    above_bottom = tri_z.min(axis=1) > building.bounds[0, 2] + BOTTOM_EPS_MM
    down = np.flatnonzero(above_bottom & (nz < OVERHANG_NZ))
    if len(down) == 0:
        return None
    solid = to_manifold(building)
    in_down = np.zeros(len(building.faces), dtype=bool)
    in_down[down] = True
    adj = building.face_adjacency
    edges = adj[in_down[adj[:, 0]] & in_down[adj[:, 1]]]
    for patch in trimesh.graph.connected_components(edges, nodes=down, engine="networkx"):
        z = tri_z[patch].min()
        plan = CrossSection(list(building.triangles[patch][:, :, :2]), fillrule=FillRule.NonZero)
        support = solid.slice(float(z - SUPPORT_PROBE_MM))
        unsupported = plan - support.offset(MAX_CANTILEVER_MM, JoinType.Round)
        if unsupported.area() > UNSUPPORTED_AREA_MM2:
            return f"overhang more than {MAX_CANTILEVER_MM} mm from support at z={z:.1f} mm"
    return None

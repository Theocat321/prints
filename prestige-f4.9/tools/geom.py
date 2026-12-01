"""Small geometry helpers shared by building scripts, checks and export."""

from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh


def box(x0, y0, z0, x1, y1, z1) -> Manifold:
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def to_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(
        vertices=np.asarray(mesh.vert_properties)[:, :3], faces=np.asarray(mesh.tri_verts)
    )


def to_manifold(tm: trimesh.Trimesh) -> Manifold:
    return Manifold(
        Mesh(
            vert_properties=np.asarray(tm.vertices, dtype=np.float32),
            tri_verts=np.asarray(tm.faces, dtype=np.uint32),
        )
    )


def fit_longest(m: Manifold, target_mm: float) -> Manifold:
    """Uniformly scale so the longest bounding-box dimension equals target_mm."""
    x0, y0, z0, x1, y1, z1 = m.bounding_box()
    k = target_mm / max(x1 - x0, y1 - y0, z1 - z0)
    return m.scale((k, k, k))


CUSTOMER_LOGOS = Path(__file__).resolve().parent / "customer-logos"


RECESS_SOFFIT_DEG = 50.0  # steeper than 45 degrees: prints without supports


def recess(x0: float, x1: float, z0: float, z1: float, depth: float) -> Manifold:
    """A recess cut for a y=0 face (building at +y) whose ceiling rises towards the face at
    RECESS_SOFFIT_DEG: full height at the opening, so the soffit prints without supports."""
    import math

    from manifold3d import CrossSection

    outside = 1.0
    drop = depth * math.tan(math.radians(RECESS_SOFFIT_DEG))
    profile = CrossSection(
        [[(-outside, z0), (depth, z0), (depth, max(z0, z1 - drop)), (0, z1), (-outside, z1)]]
    )  # (y, z) profile
    # extrude along +z then map (a, b, c) -> (c, a, b) so the extrusion runs along +x
    prism = profile.extrude(x1 - x0).transform([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]])
    return prism.translate((x0, 0, 0))

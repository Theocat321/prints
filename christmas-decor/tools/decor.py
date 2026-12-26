"""Original Christmas decorations for white PLA, built with manifold3d.

Every piece sits flat on the bed and keeps overhangs under ~45 degrees, so none need supports.
"""
import math

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold


def star_polygon(points, r_out, r_in, phase=0.0):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = phase + math.pi * i / points
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def star_section(points, r_out, r_in, phase=0.0):
    return CrossSection([star_polygon(points, r_out, r_in, phase)])


def twisted_tree(height=130.0, points=8, r_out=36.0, r_in=22.0, twist=150.0, tip=0.04):
    """Star cross-section that twists and tapers to a point."""
    sec = star_section(points, r_out, r_in)
    layers = int(height / 1.0)
    return Manifold.extrude(sec, height, n_divisions=layers, twist_degrees=twist,
                            scale_top=(tip, tip))


def _frustum(sec, z0, h, scale_top, twist, rot=0.0):
    m = Manifold.extrude(sec, h, n_divisions=max(2, int(h)), twist_degrees=twist,
                         scale_top=(scale_top, scale_top))
    return m.rotate((0, 0, rot)).translate((0, 0, z0))


def faceted_star(r_out=32.0, r_in=14.0, thick=9.0, hole_r=1.8):
    """Five-point star with a ridged pyramid top and flat back, with a hanging hole in one arm."""
    outline = star_polygon(5, r_out, r_in, phase=math.pi / 2)
    verts = [(x, y, 0.0) for x, y in outline] + [(0, 0, 0.0), (0, 0, thick)]
    n = len(outline)
    bottom, apex = n, n + 1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((apex, i, j))
        faces.append((bottom, j, i))
    mesh = Manifold(_mesh_from(verts, faces))
    # flat rim so the edge prints cleanly, ~1 mm
    rim = Manifold.extrude(CrossSection([outline]), 1.0)
    star = mesh + rim
    tip = (0.0, r_out * 0.72)
    hole = Manifold.cylinder(thick * 3, hole_r, hole_r, 24).translate((tip[0], tip[1], -thick))
    return star - hole


def _mesh_from(verts, faces):
    from manifold3d import Mesh
    return Mesh(vert_properties=np.array(verts, dtype=np.float32),
                tri_verts=np.array(faces, dtype=np.uint32))


def _union_all(parts):
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def twisted_icicle(height=80.0, points=5, r_out=10.0, r_in=6.0, twist=300.0, hole_r=1.5):
    """Twisted star spike, printed point up; hangs point down from a cross hole in the base."""
    ice = twisted_tree(height, points, r_out, r_in, twist, tip=0.03)
    hole = (Manifold.cylinder(3 * r_out, hole_r, hole_r, 24, center=True)
            .rotate((0, 90, 0)).translate((0, 0, 4.5)))
    return ice - hole


def build_all():
    return {
        "tree-twisted": twisted_tree(),
        "tree-tiered": tiered_tree(),
        "tree-mini": twisted_tree(height=90.0, points=6, r_out=26.0, r_in=15.0, twist=-150.0),
        "icicle-a": twisted_icicle(),
        "icicle-b": twisted_icicle(twist=-300.0),
        "star-a": faceted_star(),
        "star-b": faceted_star(),
        "star-c": faceted_star(),
        "star-d": faceted_star(),
    }


def tiered_tree(tiers=4, points=6, base_r=40.0, top_r=14.0, height=120.0, twist=40.0):
    """Stacked star tiers, each flaring out at 45 degrees at the star tips then tapering, each tier rotated."""
    trunk_h = 8.0
    parts = [Manifold.cylinder(trunk_h + 2, 9.0, 9.0, 48)]
    z = trunk_h
    tier_h = (height - trunk_h) / (tiers - 0.35)
    for i in range(tiers):
        f = i / max(1, tiers - 1)
        r = base_r + (top_r - base_r) * f
        rot = i * (180.0 / points)
        neck = 0.45
        flare_h = r * (1 - neck)
        parts.append(_frustum(star_section(points, r * neck, r * neck * 0.62), z, flare_h,
                              1 / neck, twist * 0.25, rot))
        top_scale = 0.32 if i < tiers - 1 else 0.03
        taper_h = tier_h if i < tiers - 1 else tier_h * 1.25
        parts.append(_frustum(star_section(points, r, r * 0.62), z + flare_h, taper_h,
                              top_scale, twist, rot - twist * 0.25))
        z += flare_h + taper_h * 0.55
    return _union_all(parts)


def to_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts, process=False)

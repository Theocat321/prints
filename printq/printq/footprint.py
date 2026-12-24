"""2D footprint of an STL as it sits on the bed."""
import numpy as np
import shapely
import trimesh

from . import config


def load_mesh(stl) -> trimesh.Trimesh:
    mesh = trimesh.load_mesh(str(stl), process=False)
    if isinstance(mesh, trimesh.Scene):
        mesh = mesh.to_mesh()
    return mesh


def mesh_footprint(mesh: trimesh.Trimesh):
    """Union of all triangles projected to XY, shifted so min corner is at origin.

    May be a MultiPolygon for parts with several separate bodies.
    """
    tri = mesh.triangles[:, :, :2] - mesh.bounds[0][:2]
    a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    tri = tri[area > 1e-9]
    polys = shapely.polygons(np.concatenate([tri, tri[:, :1]], axis=1))
    fp = shapely.union_all(polys).buffer(0.05, join_style="mitre").buffer(-0.05, join_style="mitre")
    return fp.simplify(0.2)


def load_footprint(stl):
    return mesh_footprint(load_mesh(stl))


def check_fits(stl) -> None:
    mesh = load_mesh(stl)
    x, y, z = mesh.extents
    w, h = config.BED[0] - 2 * config.MARGIN, config.BED[1] - 2 * config.MARGIN
    if z > config.MAX_Z:
        raise ValueError(f"part is {z:.0f} mm tall, printer max is {config.MAX_Z:.0f} mm")
    if not ((x <= w and y <= h) or (y <= w and x <= h)):
        raise ValueError(
            f"part {x:.0f}x{y:.0f}x{z:.0f} mm does not fit {config.BED[0]:.0f}x{config.BED[1]:.0f} bed"
        )

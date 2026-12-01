"""Shaded review renders: orthographic z-buffer rasteriser with shadow mapping (numpy only).

Matplotlib's 3D painter ordering mis-sorts large faces, so we rasterise ourselves. Shadows come
from a second z-buffer rendered from the light, so window reveals, terraces and undercrofts read
the way they will on the print.
"""

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh

PX = 900  # render resolution per view
SHADOW_PX = 2000  # shadow-map resolution
SHADOW_BIAS_MM = 0.25  # depth tolerance so lit faces don't shadow themselves
SHADOW_DARKEN = 0.45
LIGHT = np.array([-0.35, -0.6, 0.9])  # direction towards the light
BUILDING_RGB = np.array([0.95, 0.94, 0.92])
BASE_RGB = np.array([0.20, 0.20, 0.22])
FILAMENT_RGB = {"white": BUILDING_RGB, "charcoal": BASE_RGB, "grey": np.array([0.60, 0.61, 0.63])}
EDGE_ANGLE_DEG = 25  # crease threshold for drawn outlines
EDGE_DARKEN = 0.55
EDGE_DEPTH_TOL_MM = 0.15
PERSPECTIVE_STANDOFF = 1.15  # camera a little further back than the tightest fit
COMPARE_FOV_DEG = 50.0  # roughly a phone camera's wide lens
VIEWS = [  # (title, elevation, azimuth); azimuth measured from +x towards +y
    ("Front three-quarter", 25, -125),
    ("Rear / north-east", 30, 55),
    ("Front, logo", 35, -90),
]


def _basis(eye: np.ndarray) -> np.ndarray:
    """Rows: screen-right, screen-up, towards-viewer, for an orthographic view along -eye."""
    eye = eye / np.linalg.norm(eye)
    right = np.cross([0, 0, 1], eye)
    right /= np.linalg.norm(right)
    return np.stack([right, np.cross(eye, right), eye])


def view_matrix(elev_deg, azim_deg):
    e, a = np.radians(elev_deg), np.radians(azim_deg)
    return _basis(np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]))


def face_colours(mesh, change_z):
    """Charcoal below the filament change height, white above."""
    top = mesh.vertices[mesh.faces][:, :, 2].max(axis=1)
    return np.where((top <= change_z + 1e-3)[:, None], BASE_RGB, BUILDING_RGB)


def _project(points, rot, centre, span, px):
    """World points -> (pixel x, pixel y, depth towards viewer)."""
    v = (points - centre) @ rot.T
    xy = (v[:, :2] / span + 0.5) * px
    xy[:, 1] = px - xy[:, 1]
    return xy, v[:, 2]


def _zbuffer(xy, depth, faces, px):
    """Nearest depth and face index per pixel."""
    zbuf = np.full((px, px), -np.inf)
    fid = np.full((px, px), -1, dtype=np.int64)
    for i, f in enumerate(faces):
        p, z = xy[f], depth[f]
        x0, y0 = np.floor(p.min(axis=0)).astype(int).clip(0, px - 1)
        x1, y1 = np.ceil(p.max(axis=0)).astype(int).clip(0, px - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = p
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
        region = zbuf[y0:y1 + 1, x0:x1 + 1]
        win = inside & (zz > region)
        region[win] = zz[win]
        fid[y0:y1 + 1, x0:x1 + 1][win] = i
    return zbuf, fid


def in_shadow(mesh, points):
    """True where something sits between the point and the light (shadow map lookup)."""
    rot = _basis(LIGHT.astype(float))
    centre = mesh.bounds.mean(axis=0)
    span = np.linalg.norm(np.ptp(mesh.bounds, axis=0)) * 1.05
    xy, depth = _project(mesh.vertices, rot, centre, span, SHADOW_PX)
    zbuf, _ = _zbuffer(xy, depth, mesh.faces, SHADOW_PX)
    pxy, pdepth = _project(np.asarray(points, dtype=float), rot, centre, span, SHADOW_PX)
    ix = np.clip(pxy[:, 0].astype(int), 0, SHADOW_PX - 1)
    iy = np.clip(pxy[:, 1].astype(int), 0, SHADOW_PX - 1)
    return zbuf[iy, ix] > pdepth + SHADOW_BIAS_MM


def _perspective(points, rot, centre, dist):
    """World points -> (screen x, screen y, w = 1/distance); w interpolates exactly in screen space."""
    v = (points - centre) @ rot.T
    d = dist - v[:, 2]
    return v[:, 0] / d, v[:, 1] / d, 1.0 / d


def rasterise(mesh, elev, azim, change_z, fov_deg=None, face_rgb=None):
    """Shaded image of the mesh. fov_deg=None: orthographic; else a perspective camera with that
    field of view, placed so the whole model fits (as a photographer standing back would)."""
    rot = view_matrix(elev, azim)
    centre = mesh.bounds.mean(axis=0)
    if fov_deg is None:
        span = np.ptp(((mesh.vertices - centre) @ rot.T)[:, :2], axis=0).max() * 1.08
        xy, depth = _project(mesh.vertices, rot, centre, span, PX)
        to_world = lambda ix, iy, z: np.column_stack(
            [((ix + 0.5) / PX - 0.5) * span, (0.5 - (iy + 0.5) / PX) * span, z]
        ) @ rot + centre
        depth_tol = EDGE_DEPTH_TOL_MM
    else:
        radius = np.linalg.norm(mesh.vertices - centre, axis=1).max()
        dist = radius / np.sin(np.radians(fov_deg) / 2) * PERSPECTIVE_STANDOFF
        sx, sy, depth = _perspective(mesh.vertices, rot, centre, dist)
        lo = np.array([sx.min(), sy.min()])
        span = max(np.ptp(sx), np.ptp(sy)) * 1.08
        mid = lo + np.array([np.ptp(sx), np.ptp(sy)]) / 2
        xy = np.column_stack([((sx - mid[0]) / span + 0.5) * PX, (0.5 - (sy - mid[1]) / span) * PX])

        def to_world(ix, iy, w):
            px = ((ix + 0.5) / PX - 0.5) * span + mid[0]
            py = (0.5 - (iy + 0.5) / PX) * span + mid[1]
            d = 1.0 / w
            return np.column_stack([px * d, py * d, dist - d]) @ rot + centre

        depth_tol = EDGE_DEPTH_TOL_MM / dist**2  # same tolerance in 1/distance units
    zbuf, fid = _zbuffer(xy, depth, mesh.faces, PX)

    light = LIGHT / np.linalg.norm(LIGHT)
    shade = 0.42 + 0.58 * np.clip(mesh.face_normals @ light, 0, 1)
    base_rgb = face_colours(mesh, change_z) if face_rgb is None else face_rgb
    colours = base_rgb * shade[:, None]
    img = np.ones((PX, PX, 3))
    covered = fid >= 0
    img[covered] = colours[fid[covered]]

    iy, ix = np.nonzero(covered)
    dark = in_shadow(mesh, to_world(ix, iy, zbuf[iy, ix]))
    img[iy[dark], ix[dark]] *= SHADOW_DARKEN
    draw_creases(mesh, xy, depth, zbuf, img, depth_tol)
    return img


def draw_creases(mesh, xy, depth, zbuf, img, depth_tol=None):
    """Darken visible sharp edges so recesses and roof lines read clearly."""
    angles = mesh.face_adjacency_angles
    edges = mesh.face_adjacency_edges[angles > np.radians(EDGE_ANGLE_DEG)]
    for a, b in edges:
        n = int(np.linalg.norm(xy[a] - xy[b]) * 1.5) + 2
        t = np.linspace(0, 1, n)
        px = (xy[a][None] * (1 - t[:, None]) + xy[b][None] * t[:, None]).astype(int)
        pz = depth[a] * (1 - t) + depth[b] * t
        ok = (px[:, 0] >= 0) & (px[:, 0] < PX) & (px[:, 1] >= 0) & (px[:, 1] < PX)
        px, pz = px[ok], pz[ok]
        tol = EDGE_DEPTH_TOL_MM if depth_tol is None else depth_tol
        visible = pz >= zbuf[px[:, 1], px[:, 0]] - tol
        img[px[visible, 1], px[visible, 0]] *= EDGE_DARKEN


def render(mesh, png_path, title, change_z, face_rgb=None):
    fig, axes = plt.subplots(1, len(VIEWS), figsize=(16, 5.8), dpi=120)
    for ax, (label, elev, azim) in zip(axes, VIEWS):
        ax.imshow(rasterise(mesh, elev, azim, change_z, face_rgb=face_rgb))
        ax.set_axis_off()
        ax.set_title(label, fontsize=11)
    fig.suptitle(title, fontsize=13)
    fig.tight_layout()
    fig.savefig(png_path, facecolor="white")
    plt.close(fig)


def render_compare(mesh, photo_path, png_path, title, change_z, elev, azim, face_rgb=None, fov_deg=COMPARE_FOV_DEG):
    """fov_deg=None renders orthographic, for references that are architectural isometrics."""
    """Reference photo beside the model rendered from a matching camera angle."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.5), dpi=120)
    axes[0].imshow(plt.imread(photo_path))
    axes[0].set_title("Reference photo", fontsize=11)
    axes[1].imshow(rasterise(mesh, elev, azim, change_z, fov_deg=fov_deg, face_rgb=face_rgb))
    view = "isometric" if fov_deg is None else "perspective"
    axes[1].set_title(f"Model, {view} (elevation {elev:.0f}, azimuth {azim:.0f})", fontsize=11)
    for ax in axes:
        ax.set_axis_off()
    fig.suptitle(title, fontsize=13)
    fig.tight_layout()
    fig.savefig(png_path, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    render(trimesh.load(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4]))

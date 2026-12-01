"""CLI: python make_yacht.py  ->  ../out/ deliverables.

The yacht sits on a cradle stand (yachts.stand). Every piece is checked to print on its own,
in the orientation it is exported in, without supports, before anything is written.
"""

import sys
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold

from checks import BED_MM, check_piece
from geom import to_trimesh
from render import FILAMENT_RGB, render, render_compare
from yachts import prestige_f49
from yachts.prestige_f49 import CHARCOAL, Colours, Piece

SLUG = "prestige-f49"
TITLE = "Prestige F4.9, 1:75"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
PROFILE = ROOT / "refs" / "f49-profile.png"
BELOW_WATER = ("underbody",)  # left out of the comparison with the profile drawing
COLOUR_EPS_MM = 0.01


def _print_pose(piece: Piece) -> Manifold:
    """The piece as it lies on the bed: flipped if printed upside down, bottom at z = 0."""
    solid = piece.solid.mirror((0, 0, 1)) if piece.upside_down else piece.solid
    return solid.translate((0, 0, -solid.bounding_box()[2]))


def _face_rgb(mesh: trimesh.Trimesh, colours: Colours, bottom_z: float) -> np.ndarray:
    """Per-face filament colour; a face counts as above a swap if its centre is."""
    face_z = mesh.triangles[:, :, 2].mean(axis=1) - bottom_z
    rgb = np.tile(FILAMENT_RGB[colours[0][1]], (len(mesh.faces), 1))
    for start, name in colours[1:]:
        rgb[face_z > start + COLOUR_EPS_MM] = FILAMENT_RGB[name]
    return rgb


def _coloured(parts: list[tuple[Manifold, Colours]]) -> tuple[trimesh.Trimesh, np.ndarray]:
    meshes = [to_trimesh(solid) for solid, _ in parts]
    rgb = [_face_rgb(m, c, s.bounding_box()[2]) for m, (s, c) in zip(meshes, parts)]
    return trimesh.util.concatenate(meshes), np.vstack(rgb)


def _failures(stand: Manifold, pieces: list[Piece]) -> list[str]:
    failures = [f"stand: {f}" for f in check_piece(to_trimesh(stand))]
    for p in pieces:
        failures += [f"{p.name}: {f}" for f in check_piece(to_trimesh(_print_pose(p)))]
    return failures


def _colour_line(colours: Colours) -> str:
    swaps = [f"swap to {name} at {start:.2f} mm" for start, name in colours[1:]]
    return colours[0][1] + (" (" + "; ".join(swaps) + ")" if swaps else "")


def _notes(size, pieces: list[Piece]) -> str:
    prints = [f"- `{SLUG}-stand.3mf`: charcoal (base-process.json), saddles up."]
    for p in pieces:
        pose = ", upside down (waterline face on the bed)" if p.upside_down else ""
        prints.append(f"- `{SLUG}-{p.name}.3mf`: {_colour_line(p.colours)} (building-process.json){pose}.")
    return (
        prestige_f49.NOTES.rstrip()
        + "\n\n## Prints\n"
        + "\n".join(prints)
        + f"\n\n## Assembled size\n- {size[0]} x {size[1]} x {size[2]} mm on its stand (bed {BED_MM:.0f} mm).\n"
        + "- Every piece passed in its print pose: watertight, single body, fits bed, no features under "
        "0.8 mm, no downward face more than 1 mm from support (no supports needed).\n"
    )


def main() -> int:
    pieces = prestige_f49.pieces()
    stand = prestige_f49.base(pieces)
    failures = _failures(stand, pieces)
    print(f"failures={failures}")
    if failures:
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    lift = (0, 0, -stand.bounding_box()[2])
    for name, solid in [("stand", stand.translate(lift))] + [(p.name, _print_pose(p)) for p in pieces]:
        mesh = to_trimesh(solid)
        mesh.export(OUT / f"{SLUG}-{name}.3mf")
        mesh.export(OUT / f"{SLUG}-{name}.stl")
    parts = [(stand.translate(lift), CHARCOAL)] + [(p.solid.translate(lift), p.colours) for p in pieces]
    assembled, rgb = _coloured(parts)
    assembled.export(OUT / f"{SLUG}-assembled.stl")
    size = tuple(round(float(v), 1) for v in assembled.extents)
    title = f"{TITLE} ({size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm)"
    render(assembled, OUT / f"{SLUG}-review.png", title, -1.0, face_rgb=rgb)
    boat, boat_rgb = _coloured([(p.solid, p.colours) for p in pieces if p.name not in BELOW_WATER])
    render_compare(boat, PROFILE, OUT / f"{SLUG}-compare.png", TITLE, -1.0, 0, -90, face_rgb=boat_rgb, fov_deg=None)
    (OUT / "NOTES.md").write_text(_notes(size, pieces))
    print(f"slug={SLUG} size_mm={size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

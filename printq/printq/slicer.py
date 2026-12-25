"""Turn a packed plate into gcode with the OrcaSlicer CLI."""
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh

from . import config
from .footprint import load_mesh


@dataclass
class SliceResult:
    gcode: Path
    seconds: int
    grams: float


def placed_mesh(pl, stl) -> trimesh.Trimesh:
    """Part mesh rotated about Z by pl.rot and moved so its XY min is (pl.dx, pl.dy), Z min 0."""
    mesh = load_mesh(stl).copy()
    if pl.rot:
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(pl.rot), [0, 0, 1]))
    lo = mesh.bounds[0]
    mesh.apply_translation([pl.dx - lo[0], pl.dy - lo[1], -lo[2]])
    return mesh


def write_plate_stl(placements, stl_for, out: Path) -> None:
    meshes = [placed_mesh(pl, stl_for(pl.key)) for pl in placements]
    trimesh.util.concatenate(meshes).export(out)


_TIME = re.compile(r"^; estimated printing time \(normal mode\) = (.+)$", re.M)
_GRAMS = re.compile(r"^; total filament used \[g\] = ([\d.]+)", re.M)
_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}


def parse_gcode_stats(path) -> tuple[int, float]:
    text = Path(path).read_text(errors="replace")
    t, g = _TIME.search(text), _GRAMS.search(text)
    if not t or not g:
        raise ValueError(f"{path}: no time/filament stats in gcode")
    seconds = sum(int(n) * _UNITS[u] for n, u in re.findall(r"(\d+)([dhms])", t.group(1)))
    return seconds, float(g.group(1))


_OBJ = re.compile(r"^EXCLUDE_OBJECT_DEFINE .*?CENTER=([-\d.]+),([-\d.]+)", re.M)


def object_centres(path) -> list[tuple[float, float]]:
    text = Path(path).read_text(errors="replace")
    return [(float(x), float(y)) for x, y in _OBJ.findall(text)]


_OBJ_POLY = re.compile(r"^EXCLUDE_OBJECT_DEFINE NAME=(\S+).*?POLYGON=(\[\[.*?\]\])", re.M)


def object_outlines(path) -> list:
    """[(object name, outline Polygon)] from Orca's EXCLUDE_OBJECT_DEFINE lines."""
    import json

    from shapely.geometry import Polygon

    out = []
    for name, poly in _OBJ_POLY.findall(Path(path).read_text(errors="replace")):
        name = re.sub(r"(\.stl)?_id_\d+_copy_\d+$", "", name)
        pts = json.loads(poly)
        if len(pts) >= 3:
            out.append((name, Polygon(pts).buffer(0)))
    return out


def object_heights(path) -> dict:
    """{object name: highest layer Z it is printed on}, from ;Z: markers and EXCLUDE_OBJECT_START/END."""
    heights: dict[str, float] = {}
    z, obj = 0.0, None
    with open(path, errors="replace") as fh:
        for line in fh:
            if line.startswith(";Z:"):
                z = float(line[3:])
                if obj:
                    heights[obj] = max(heights.get(obj, 0.0), z)
            elif line.startswith("EXCLUDE_OBJECT_START NAME="):
                obj = re.sub(r"(\.stl)?_id_\d+_copy_\d+$", "", line.split("=", 1)[1].strip())
                heights[obj] = max(heights.get(obj, 0.0), z)
            elif line.startswith("EXCLUDE_OBJECT_END"):
                obj = None
    return heights


def slice_plate(stl: Path, process: Path, outdir: Path) -> SliceResult:
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        config.ORCA, "--arrange", "0", "--orient", "0", "--slice", "0",
        "--load-settings", f"{config.MACHINE};{process}",
        "--load-filaments", str(config.FILAMENT),
        "--outputdir", str(outdir), str(stl),
    ]
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    gcodes = sorted(outdir.glob("*.gcode"), key=lambda p: p.stat().st_mtime)
    if run.returncode != 0 or not gcodes:
        tail = (run.stdout + run.stderr).strip().splitlines()[-3:]
        raise RuntimeError(f"Orca slice failed ({run.returncode}): {' | '.join(tail)}")
    gcode = gcodes[-1]
    seconds, grams = parse_gcode_stats(gcode)
    return SliceResult(gcode, seconds, grams)

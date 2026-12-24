import os

import pytest
import trimesh
from shapely.geometry import box

from printq import config, slicer
from printq.footprint import load_footprint
from printq.pack import Item, Placement, pack

needs_orca = pytest.mark.skipif(not os.path.exists(config.ORCA), reason="OrcaSlicer not installed")


def test_parse_stats(tmp_path):
    p = tmp_path / "a.gcode"
    p.write_text("G1 X1\n; total filament used [g] = 12.34\n; estimated printing time (normal mode) = 1d 2h 3m 4s\n")
    assert slicer.parse_gcode_stats(p) == (93784, 12.34)


def test_parse_stats_minutes_only(tmp_path):
    p = tmp_path / "a.gcode"
    p.write_text("; estimated printing time (normal mode) = 59m 2s\n; total filament used [g] = 22.00\n")
    assert slicer.parse_gcode_stats(p) == (3542, 22.0)


def test_plate_stl_matches_layout(cube, tmp_path):
    a, b = cube((40, 20, 10)), cube((30, 30, 5))
    stls = {"a": a, "b": b}
    (plate,) = pack([Item("a#0", load_footprint(a)), Item("b#0", load_footprint(b))])
    out = tmp_path / "plate.stl"
    slicer.write_plate_stl(plate, lambda key: stls[key.split("#")[0]], out)
    mesh = trimesh.load_mesh(out)
    want = box(*plate[0].poly.bounds).union(box(*plate[1].poly.bounds)).bounds
    assert tuple(mesh.bounds[0][:2]) + tuple(mesh.bounds[1][:2]) == pytest.approx(want, abs=0.05)
    assert mesh.bounds[0][2] == pytest.approx(0, abs=1e-6)


def test_rotation_applied(cube, tmp_path):
    a = cube((40, 10, 5))
    pl = Placement("a#0", 90, 50.0, 60.0, box(50, 60, 60, 100))
    out = tmp_path / "plate.stl"
    slicer.write_plate_stl([pl], lambda key: a, out)
    mesh = trimesh.load_mesh(out)
    assert tuple(mesh.bounds[0][:2]) + tuple(mesh.bounds[1][:2]) == pytest.approx((50, 60, 60, 100), abs=0.05)


def test_object_centres(tmp_path):
    p = tmp_path / "a.gcode"
    p.write_text("EXCLUDE_OBJECT_DEFINE NAME=x_id_0 CENTER=110,107.5 POLYGON=[[1,2]]\n"
                 "EXCLUDE_OBJECT_DEFINE NAME=y_id_1 CENTER=20.5,30 POLYGON=[[1,2]]\n")
    assert slicer.object_centres(p) == [(110.0, 107.5), (20.5, 30.0)]


@pytest.mark.orca
@needs_orca
def test_orca_keeps_positions(cube, tmp_path):
    a = cube((20, 20, 2))
    pl = Placement("a#0", 0, 150.0, 20.0, box(150, 20, 170, 40))
    stl = tmp_path / "plate.stl"
    slicer.write_plate_stl([pl], lambda key: a, stl)
    res = slicer.slice_plate(stl, config.DEFAULT_PROCESS, tmp_path / "out")
    assert res.gcode.exists() and res.seconds > 0 and res.grams > 0
    (cx, cy), = slicer.object_centres(res.gcode)
    assert (cx, cy) == pytest.approx((160, 30), abs=1.0)

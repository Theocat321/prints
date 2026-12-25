import urllib.error
import urllib.request

import pytest

from printq import planner, printer, slicer, store

from .test_planner import fake_slice  # noqa: F401
from .test_web import server  # noqa: F401


@pytest.fixture(autouse=True)
def idle(monkeypatch):
    monkeypatch.setattr(printer, "status", lambda: {"state": "standby", "filename": None, "progress": 0})


GCODE = ("EXCLUDE_OBJECT_DEFINE NAME=house.stl_id_0_copy_0 CENTER=110,150 "
         "POLYGON=[[100,140],[120,140],[120,160],[100,160],[100,140]]\n"
         "EXCLUDE_OBJECT_DEFINE NAME=roof.stl_id_1_copy_0 CENTER=50,50 POLYGON=[[40,40],[60,40],[50,60],[40,40]]\n"
         ";Z:0.2\nEXCLUDE_OBJECT_START NAME=house.stl_id_0_copy_0\nG1 X1\nEXCLUDE_OBJECT_END NAME=house.stl_id_0_copy_0\n"
         "EXCLUDE_OBJECT_START NAME=roof.stl_id_1_copy_0\nEXCLUDE_OBJECT_END NAME=roof.stl_id_1_copy_0\n"
         ";Z:12.5\nEXCLUDE_OBJECT_START NAME=house.stl_id_0_copy_0\nEXCLUDE_OBJECT_END NAME=house.stl_id_0_copy_0\n"
         "; total filament used [g] = 1.00\n; estimated printing time (normal mode) = 5m 0s\n")


def test_object_heights(tmp_path):
    p = tmp_path / "a.gcode"
    p.write_text(GCODE)
    assert slicer.object_heights(p) == {"house": 12.5, "roof": 0.2}


def get(url):
    return urllib.request.urlopen(url).read()


def test_glb_for_stl_plate(server, cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 2, "white")
    plan = planner.make_plan()
    data = get(server[0] + f"/plate/{plan.created}/1.glb")
    assert data[:4] == b"glTF"


def test_glb_for_presliced_plate(server, tmp_path):
    p = tmp_path / "6.gcode"
    p.write_text(GCODE)
    store.add_gcode_job(p, color="grey")
    plan = planner.make_plan()
    import trimesh
    scene = trimesh.load(trimesh.util.wrap_as_stream(get(server[0] + f"/plate/{plan.created}/1.glb")), file_type="glb")
    zmax = max(g.bounds[1][2] for g in scene.dump())
    assert zmax == pytest.approx(12.5, abs=0.01) or max(g.bounds[1][1] for g in scene.dump()) == pytest.approx(12.5, abs=0.01)


def test_glb_stale_plan_404(server, cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    planner.make_plan()
    with pytest.raises(urllib.error.HTTPError) as e:
        get(server[0] + "/plate/19990101-000000/1.glb")
    assert e.value.code == 404


def test_page_has_3d_view(server, cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    plan = planner.make_plan()
    html = get(server[0] + "/").decode()
    assert f"data-glb='/plate/{plan.created}/1.glb'" in html and "three" in html

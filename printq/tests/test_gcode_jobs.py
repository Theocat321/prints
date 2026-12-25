"""Pre-sliced gcode plates (e.g. multi-colour with filament-swap pauses) from other sessions."""
import urllib.request

import pytest

from printq import cli, planner, printer, store

from .test_planner import fake_slice  # noqa: F401
from .test_web import server  # noqa: F401


@pytest.fixture(autouse=True)
def idle_printer(monkeypatch):
    monkeypatch.setattr(printer, "status", lambda: {"state": "standby", "filename": None, "progress": 0})


@pytest.fixture
def gcode(tmp_path):
    def make(name, t="5h 42m 43s", g="76.29"):
        p = tmp_path / name
        p.write_text(f"G1 X1\n; total filament used [g] = {g}\n; estimated printing time (normal mode) = {t}\n")
        return p
    return make


def test_add_gcode_job_parses_stats(gcode):
    j = store.add_gcode_job(gcode("5-grey.gcode"), color="grey", note="no pause", printer_file="5-grey.gcode")
    assert j.kind == "gcode" and j.seconds == 20563 and j.grams == 76.29
    assert j.printer_file == "5-grey.gcode" and j.stl != str(gcode)


def test_gcode_jobs_are_own_plates_in_added_order(gcode, cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    a = store.add_gcode_job(gcode("5-grey.gcode"), color="grey", printer_file="5-grey.gcode")
    b = store.add_gcode_job(gcode("1-bases.gcode", "6h 26m 48s", "94.45"), color="black", printer_file="1-bases.gcode")
    plan = planner.make_plan()
    gplates = [p for p in plan.plates if p.presliced]
    assert [list(p.parts) for p in gplates] == [[a.id], [b.id]]
    assert gplates[1].seconds == 23208 and gplates[1].uploaded_as == "1-bases.gcode"
    assert gplates[0].placements == []


def test_gcode_plate_note_shown(gcode, server):
    store.add_gcode_job(gcode("6.gcode"), color="grey+white", note="PAUSE at Z44.48 swap to white",
                        printer_file="6.gcode")
    planner.make_plan()
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "PAUSE at Z44.48 swap to white" in html and "pre-sliced" in html


def test_complete_gcode_plate(gcode, fake_slice):
    j = store.add_gcode_job(gcode("7.gcode"), color="grey", printer_file="7.gcode")
    planner.make_plan()
    planner.complete_plate(1)
    assert store.get_job(j.id).remaining == 0


def test_auto_detect_printing_presliced(gcode, server, monkeypatch):
    store.add_gcode_job(gcode("7.gcode"), color="grey", printer_file="7.gcode")
    planner.make_plan()
    monkeypatch.setattr(printer, "status", lambda: {"state": "printing", "filename": "7.gcode", "progress": 0.1})
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "printing 10%" in html


def test_cli_add_gcode(gcode, capsys):
    cli.main(["add-gcode", str(gcode("2-base.gcode")), "--color", "black", "--note", "PAUSE Z10.1",
              "--on-printer"])
    (j,) = store.list_jobs()
    assert j.printer_file == "2-base.gcode" and j.note == "PAUSE Z10.1"


def test_gcode_without_stats_rejected(tmp_path):
    p = tmp_path / "x.gcode"
    p.write_text("G1 X1\n")
    with pytest.raises(ValueError, match="stats"):
        store.add_gcode_job(p, color="grey")


def test_object_outlines_parsed(tmp_path):
    from printq import slicer

    p = tmp_path / "a.gcode"
    p.write_text("EXCLUDE_OBJECT_DEFINE NAME=house.stl_id_0_copy_0 CENTER=110,150 "
                 "POLYGON=[[100,140],[120,140],[120,160],[100,160],[100,140]]\n"
                 "EXCLUDE_OBJECT_DEFINE NAME=roof.stl_id_1_copy_0 CENTER=50,50 "
                 "POLYGON=[[40,40],[60,40],[50,60],[40,40]]\n")
    objs = slicer.object_outlines(p)
    assert [name for name, _ in objs] == ["house", "roof"]
    assert objs[0][1].area == 400


def test_presliced_plate_gets_preview(tmp_path, fake_slice, server):
    p = tmp_path / "6-house.gcode"
    p.write_text("EXCLUDE_OBJECT_DEFINE NAME=house.stl_id_0_copy_0 CENTER=110,150 "
                 "POLYGON=[[100,140],[120,140],[120,160],[100,160],[100,140]]\n"
                 "; total filament used [g] = 80.00\n; estimated printing time (normal mode) = 5h 40m 21s\n")
    store.add_gcode_job(p, color="grey+white", printer_file="6-house.gcode")
    plate = planner.make_plan().plates[0]
    assert len(plate.placements) == 1 and plate.placements[0]["label"] == "house"
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert ">pre-sliced</text>" not in html and "<path" in html


def test_presliced_legend_lists_objects(tmp_path, fake_slice, server):
    p = tmp_path / "5.gcode"
    p.write_text("EXCLUDE_OBJECT_DEFINE NAME=kodak-brick.stl_id_0_copy_0 CENTER=1,1 POLYGON=[[0,0],[9,0],[9,9],[0,0]]\n"
                 "EXCLUDE_OBJECT_DEFINE NAME=morris-tower.stl_id_1_copy_0 CENTER=1,1 POLYGON=[[20,0],[29,0],[29,9],[20,0]]\n"
                 "; total filament used [g] = 1.00\n; estimated printing time (normal mode) = 5m 0s\n")
    store.add_gcode_job(p, color="grey")
    planner.make_plan()
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "kodak-brick" in html and "morris-tower" in html

"""Regression tests for the final-review findings."""
import threading
import time
import urllib.error
import urllib.request

import pytest
from shapely.geometry import box

from printq import planner, printer, slicer, store
from printq.pack import Item, pack

from .test_planner import fake_slice  # noqa: F401
from .test_web import post, server  # noqa: F401


@pytest.fixture(autouse=True)
def no_real_printer(monkeypatch):
    monkeypatch.setattr(printer, "status", lambda: {"state": "standby", "filename": None, "progress": 0})


def test_complete_plate_concurrent_counts_once(cube, fake_slice):
    j = store.add_job(cube((90, 90, 5)), 10, "white")
    plan = planner.make_plan()
    k = plan.plates[0].parts[j.id]
    errors = []

    def go():
        try:
            planner.complete_plate(1)
        except ValueError as e:
            errors.append(e)

    ts = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert store.get_job(j.id).remaining == 10 - k
    assert len(errors) == 3


def test_complete_plate_skips_removed_job(cube, fake_slice):
    a = store.add_job(cube((20, 20, 5)), 2, "white")
    b = store.add_job(cube((20, 20, 5)), 2, "white")
    planner.make_plan()
    store.remove_job(a.id)
    planner.complete_plate(1)
    assert store.get_job(b.id).remaining == 0
    assert planner.load_plan().plates[0].printed


def test_stale_plan_id_refused(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    old = planner.make_plan().created
    time.sleep(1.1)
    planner.make_plan()
    with pytest.raises(ValueError, match="plan changed"):
        planner.complete_plate(1, plan_id=old)


def test_queue_change_during_planning_rejected(cube, monkeypatch):
    j = store.add_job(cube((20, 20, 5)), 3, "white")

    def slow(stl, process, outdir):
        store.mark_done(j.id, 1)  # someone marks parts printed mid-slice
        outdir.mkdir(parents=True, exist_ok=True)
        g = outdir / "p.gcode"
        g.write_text(";")
        return slicer.SliceResult(g, 60, 1.0)

    monkeypatch.setattr(slicer, "slice_plate", slow)
    with pytest.raises(RuntimeError, match="queue changed"):
        planner.make_plan()
    assert planner.load_plan() is None


def test_upload_name_has_time(tmp_path, monkeypatch):
    g = tmp_path / "p.gcode"
    g.write_text(";")
    planner.save_plan(planner.Plan("20261224-150754", [planner.Plate(1, "white", "p", {}, {}, [], gcode=str(g))]))
    monkeypatch.setattr(printer, "upload", lambda path, name: None)
    assert printer.send_plate(1) == "printq-20261224-150754-plate1-white.gcode"


def test_save_plan_concurrent_no_corruption():
    plan = planner.Plan("x", [])
    errs = []

    def go():
        try:
            for _ in range(30):
                planner.save_plan(plan)
        except Exception as e:
            errs.append(e)

    ts = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert errs == [] and planner.load_plan() == plan


def test_web_rejects_cross_site_post(server):
    url = server[0] + "/spool"
    req = urllib.request.Request(url, data=b"color=white&grams=1", method="POST",
                                 headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 403 and store.spools() == {}


def test_web_rejects_foreign_host(server):
    req = urllib.request.Request(server[0] + "/", headers={"Host": "attacker.example:7431"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 403


def test_web_stale_plan_409(server, cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    planner.make_plan()
    assert post(server[0] + "/done/19990101-000000/1") == 409


def test_web_bad_grams_400(server):
    assert post(server[0] + "/spool", {"color": "white", "grams": "lots"}) == 400


def test_web_unexpected_error_500(server, monkeypatch):
    def boom(n, plan_id=None):
        raise FileNotFoundError("gcode gone")

    monkeypatch.setattr(printer, "send_plate", boom)
    assert post(server[0] + "/send/x/1") == 500


def test_index_survives_corrupt_plan(server):
    (planner._plan_file()).write_text("{not json")
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "plan file unreadable" in html


def test_pack_many_large_parts_fast():
    t = time.time()
    plates = pack([Item(f"a#{i}", box(0, 0, 120, 90)) for i in range(20)])
    assert time.time() - t < 10
    assert len(plates) <= 10  # at least 2 per plate

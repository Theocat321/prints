import urllib.request

import pytest

from printq import cli, planner, printer, store

from .test_planner import fake_slice  # noqa: F401
from .test_web import _plan_two_jobs, post, server  # noqa: F401


@pytest.fixture
def status(monkeypatch):
    st = {"state": "standby", "filename": None, "progress": 0}
    monkeypatch.setattr(printer, "status", lambda: dict(st))
    return st


def test_start_plate_marks_only_one(status):
    planner.save_plan(_plan_two_jobs())
    planner.start_plate(1)
    planner.start_plate(2)
    plates = planner.load_plan().plates
    assert [p.printing for p in plates] == [False, True]


def test_complete_clears_printing(cube, fake_slice, status):
    store.add_job(cube((20, 20, 5)), 1, "white")
    planner.make_plan()
    planner.start_plate(1)
    planner.complete_plate(1)
    p = planner.load_plan().plates[0]
    assert p.printed and not p.printing


def test_start_printed_plate_refused(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    planner.make_plan()
    planner.complete_plate(1)
    with pytest.raises(ValueError, match="already"):
        planner.start_plate(1)


def test_web_mark_printing_shows_progress(server, status):
    plan = _plan_two_jobs()
    planner.save_plan(plan)
    status.update(state="printing", filename="old-name.gcode", progress=0.37)
    assert post(server[0] + f"/printing/{plan.created}/1") == 303
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "printing 37%" in html
    assert "class='next'" in html and html.index("class='printing'") < html.index("class='next'")


def test_auto_detect_printing_by_upload_name(server, status):
    plan = _plan_two_jobs()
    plan.plates[1].uploaded_as = "printq-x-plate2-white.gcode"
    planner.save_plan(plan)
    status.update(state="printing", filename="printq-x-plate2-white.gcode", progress=0.5)
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "printing 50%" in html


def test_cli_printing(status, capsys):
    planner.save_plan(_plan_two_jobs())
    cli.main(["printing", "--plate", "2"])
    assert planner.load_plan().plates[1].printing


def test_stop_plate_unmarks(status):
    planner.save_plan(_plan_two_jobs())
    planner.start_plate(1)
    planner.stop_plate(1)
    assert not planner.load_plan().plates[0].printing


def test_web_not_printing_button(server, status):
    plan = _plan_two_jobs()
    planner.save_plan(plan)
    planner.start_plate(1)
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert f"/notprinting/{plan.created}/1" in html
    assert post(server[0] + f"/notprinting/{plan.created}/1") == 303
    assert not planner.load_plan().plates[0].printing


def test_cli_printing_off(status):
    planner.save_plan(_plan_two_jobs())
    planner.start_plate(2)
    cli.main(["printing", "--plate", "2", "--off"])
    assert not planner.load_plan().plates[1].printing

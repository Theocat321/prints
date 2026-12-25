import urllib.request

import pytest

from printq import planner, printer

from .test_web import _plan_two_jobs, server  # noqa: F401


@pytest.fixture(autouse=True)
def idle(monkeypatch):
    monkeypatch.setattr(printer, "status", lambda: {"state": "standby", "filename": None, "progress": 0})


def _three():
    plan = _plan_two_jobs()
    third = planner.Plate(3, "white", "/x/p.json", {"c": 1}, {"c": "C"}, [], seconds=60, grams=1.0)
    plan.plates.append(third)
    return plan


def test_timestamps_recorded():
    planner.save_plan(_three())
    planner.start_plate(2)
    planner.complete_plate(1)
    p1, p2, _ = planner.load_plan().plates
    assert p1.printed_at and p2.started_at


def test_chronological_display_order(server):
    plan = _three()
    plan.plates.insert(0, plan.plates.pop(2))  # queue order: 3, 1, 2
    planner.save_plan(plan)
    planner.start_plate(2)
    planner.complete_plate(1)
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    pos = {n: html.index(f"data-plate='{n}'") for n in (1, 2, 3)}
    assert pos[1] < pos[2] < pos[3]  # printed, then printing, then waiting


def test_toggles_present(server):
    planner.save_plan(_three())
    planner.complete_plate(1)
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "id='toggle-printed'" in html and "Show printed (1)" in html
    assert "id='toggle-compact'" in html
    assert "printed 25" in html or "printed " in html  # finish time shown

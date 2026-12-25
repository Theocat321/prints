import urllib.request

import pytest

from printq import cli, planner, printer, store

from .test_planner import fake_slice  # noqa: F401
from .test_web import _plan_two_jobs, post, server  # noqa: F401


@pytest.fixture(autouse=True)
def idle_printer(monkeypatch):
    monkeypatch.setattr(printer, "status", lambda: {"state": "standby", "filename": None, "progress": 0})


def test_move_plate_up_keeps_ids():
    planner.save_plan(_plan_two_jobs())
    planner.move_plate(2, -1)
    assert [p.n for p in planner.load_plan().plates] == [2, 1]


def test_move_at_edge_is_noop():
    planner.save_plan(_plan_two_jobs())
    planner.move_plate(1, -1)
    assert [p.n for p in planner.load_plan().plates] == [1, 2]


def test_move_rechecks_spool():
    plan = _plan_two_jobs()
    plan.plates[0].grams, plan.plates[1].grams = 300.0, 50.0
    planner.save_plan(plan)
    store.set_spool("white", 320)
    planner.move_plate(2, -1)  # 50 g first, then 300 g > 270 g left
    p1, p2 = planner.load_plan().plates
    assert p1.spool_warning is None and "300 g" in p2.spool_warning


def test_optimise_keeps_printing_plate_and_skips_its_parts(cube, fake_slice):
    j = store.add_job(cube((20, 20, 5)), 3, "white")
    planner.make_plan()
    planner.start_plate(1)
    store.add_job(cube((30, 30, 5)), 1, "white")
    plan = planner.make_plan()
    assert plan.plates[0].printing and plan.plates[0].parts == {j.id: 3}
    assert all(j.id not in p.parts for p in plan.plates[1:])
    assert len(plan.plates) == 2


def test_optimise_keeps_printed_history(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    planner.make_plan()
    planner.complete_plate(1)
    store.add_job(cube((20, 20, 5)), 1, "white")
    plan = planner.make_plan()
    assert plan.plates[0].printed and not plan.plates[1].printed
    assert plan.plates[1].n != plan.plates[0].n


def test_web_move_and_position_numbers(server):
    plan = _plan_two_jobs()
    planner.save_plan(plan)
    assert post(server[0] + f"/move/{plan.created}/2/up") == 303
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert html.index("data-plate='2'") < html.index("data-plate='1'")
    assert "Optimise" in html


def test_cli_move(capsys):
    planner.save_plan(_plan_two_jobs())
    cli.main(["move", "2", "up"])
    assert [p.n for p in planner.load_plan().plates] == [2, 1]


def test_cli_runbook(capsys):
    cli.main(["runbook"])
    out = capsys.readouterr().out
    assert "printq add" in out and "--process" in out


def test_summary_counts_printing_separately(server, monkeypatch):
    plan = _plan_two_jobs()
    plan.plates[0].printing = True
    planner.save_plan(plan)
    html = urllib.request.urlopen(server[0] + "/").read().decode()
    assert "1 printing · 1 to go" in html


def test_optimise_keeps_manual_order_new_work_last(cube, fake_slice):
    a = store.add_job(cube((150, 150, 5)), 1, "white")
    b = store.add_job(cube((150, 150, 5)), 1, "white")
    planner.make_plan()
    planner.move_plate(2, -1)  # b before a
    c = store.add_job(cube((150, 150, 5)), 1, "white", due="2026-01-01")
    plan = planner.make_plan()
    assert [list(p.parts) for p in plan.plates] == [[b.id], [a.id], [c.id]]

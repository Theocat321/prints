from pathlib import Path

import pytest

from printq import cli, planner, slicer, store


@pytest.fixture
def fake_slice(monkeypatch):
    stats = {"seconds": 3600, "grams": 50.0}

    def fake(stl, process, outdir):
        outdir.mkdir(parents=True, exist_ok=True)
        g = outdir / (Path(stl).stem + ".gcode")
        g.write_text("; fake\n")
        return slicer.SliceResult(g, stats["seconds"], stats["grams"])

    monkeypatch.setattr(slicer, "slice_plate", fake)
    return stats


def _proc(tmp_path, name, layer):
    p = tmp_path / f"{name}.json"
    p.write_text(f'{{"layer_height": "{layer}"}}')
    return p


def test_empty_queue(fake_slice):
    assert planner.make_plan().plates == []


def test_small_parts_share_plate(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 3, "white")
    store.add_job(cube((30, 10, 5)), 2, "white")
    plan = planner.make_plan()
    assert len(plan.plates) == 1
    assert sum(plan.plates[0].parts.values()) == 5
    assert plan.plates[0].seconds == 3600 and Path(plan.plates[0].gcode).exists()


def test_groups_split_by_process(cube, fake_slice, tmp_path):
    store.add_job(cube((20, 20, 5)), 1, "white", process=_proc(tmp_path, "a", 0.2))
    store.add_job(cube((20, 20, 5)), 1, "white", process=_proc(tmp_path, "b", 0.28))
    plan = planner.make_plan()
    assert len(plan.plates) == 2
    assert plan.plates[0].process != plan.plates[1].process


def test_groups_split_by_color(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    store.add_job(cube((20, 20, 5)), 1, "black")
    assert sorted(p.color for p in planner.make_plan().plates) == ["black", "white"]


def test_due_first(cube, fake_slice):
    store.add_job(cube((150, 150, 5)), 1, "white")
    j = store.add_job(cube((150, 150, 5)), 1, "white", due="2026-12-26")
    plan = planner.make_plan()
    assert list(plan.plates[0].parts) == [j.id]


def test_spool_warning(cube, fake_slice):
    fake_slice["grams"] = 300.0
    store.add_job(cube((150, 150, 5)), 2, "white")
    store.set_spool("white", 400)
    plan = planner.make_plan()
    assert plan.plates[0].spool_warning is None
    assert "300 g" in plan.plates[1].spool_warning


def test_overnight_flag(cube, fake_slice):
    fake_slice["seconds"] = 9 * 3600
    store.add_job(cube((20, 20, 5)), 1, "white")
    assert planner.make_plan().plates[0].overnight is True


def test_no_slice_mode(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    p = planner.make_plan(do_slice=False).plates[0]
    assert p.seconds is None and p.gcode is None


def test_complete_plate_updates_remaining(cube, fake_slice):
    j = store.add_job(cube((90, 90, 5)), 5, "white")
    plan = planner.make_plan()
    k = plan.plates[0].parts[j.id]
    planner.complete_plate(1)
    assert store.get_job(j.id).remaining == 5 - k
    with pytest.raises(ValueError, match="already"):
        planner.complete_plate(1)


def test_load_plan_roundtrip(cube, fake_slice):
    store.add_job(cube((20, 20, 5)), 1, "white")
    plan = planner.make_plan()
    assert planner.load_plan() == plan


def test_cli_plan_table(cube, fake_slice, capsys):
    store.add_job(cube((20, 20, 5)), 1, "white")
    cli.main(["plan"])
    out = capsys.readouterr().out
    assert "1h00m" in out and "50 g" in out


def test_cli_orca_failure_exit1(cube, monkeypatch, capsys):
    def boom(*a):
        raise RuntimeError("Orca slice failed (1): bad")

    monkeypatch.setattr(slicer, "slice_plate", boom)
    store.add_job(cube((20, 20, 5)), 1, "white")
    with pytest.raises(SystemExit) as e:
        cli.main(["plan"])
    assert e.value.code == 1 and "Orca slice failed" in capsys.readouterr().err

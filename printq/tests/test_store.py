import multiprocessing as mp
import os

import pytest

from printq import cli, store


def test_add_and_list(cube):
    j = store.add_job(cube((20, 20, 20)), qty=3, color="white")
    assert [x.id for x in store.list_jobs()] == [j.id]
    assert j.remaining == 3


def test_reject_oversize(cube):
    with pytest.raises(ValueError, match="does not fit"):
        store.add_job(cube((230, 230, 5)), 1, "white")
    assert store.list_jobs() == []


def test_fits_rotated(cube):
    store.add_job(cube((10, 214, 10)), 1, "white")
    assert len(store.list_jobs()) == 1


def test_too_tall(cube):
    with pytest.raises(ValueError, match="tall"):
        store.add_job(cube((10, 10, 250)), 1, "white")


def _add_many(args):
    home, stl = args
    os.environ["PRINTQ_HOME"] = home
    for _ in range(10):
        store.add_job(stl, 1, "white")


def test_concurrent_adds(cube):
    stl = cube((10, 10, 10))
    home = os.environ["PRINTQ_HOME"]
    with mp.get_context("spawn").Pool(2) as pool:
        pool.map(_add_many, [(home, str(stl))] * 2)
    assert len(store.list_jobs()) == 20


def test_mark_done_hides(cube):
    j = store.add_job(cube((10, 10, 10)), 2, "white")
    store.mark_done(j.id, 2)
    assert store.list_jobs() == []
    assert len(store.list_jobs(include_done=True)) == 1


def test_remove(cube):
    j = store.add_job(cube((10, 10, 10)), 1, "white")
    store.remove_job(j.id)
    assert store.list_jobs(include_done=True) == []


def test_spools():
    store.set_spool("white", 750)
    assert store.spools() == {"white": 750}


def test_process_copied(cube, tmp_path):
    proc = tmp_path / "p.json"
    proc.write_text('{"layer_height": "0.28"}')
    j = store.add_job(cube((10, 10, 10)), 1, "white", process=proc)
    assert j.process != str(proc) and open(j.process).read() == proc.read_text()


def test_cli_add_list(cube, capsys):
    cli.main(["add", str(cube((10, 10, 10))), "--qty", "2", "--color", "white"])
    cli.main(["list"])
    assert "white" in capsys.readouterr().out


def test_cli_add_oversize_exit1(cube, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["add", str(cube((300, 10, 10))), "--color", "white"])
    assert e.value.code == 1
    assert "does not fit" in capsys.readouterr().err


def test_set_remaining(cube):
    j = store.add_job(cube((10, 10, 10)), 4, "white")
    store.set_remaining(j.id, 1)
    assert store.get_job(j.id).remaining == 1


def test_set_remaining_rejects_negative(cube):
    j = store.add_job(cube((10, 10, 10)), 4, "white")
    with pytest.raises(ValueError):
        store.set_remaining(j.id, -1)


def test_cli_set_left(cube, capsys):
    j = store.add_job(cube((10, 10, 10)), 4, "white")
    cli.main(["set", j.id, "--left", "0"])
    assert store.get_job(j.id).remaining == 0


def test_set_color_and_process(cube, tmp_path):
    proc = tmp_path / "p.json"
    proc.write_text('{"layer_height": "0.2"}')
    j = store.add_job(cube((10, 10, 10)), 1, "white")
    store.update_job(j.id, color="Black", process=proc)
    k = store.get_job(j.id)
    assert k.color == "black" and open(k.process).read() == proc.read_text()


def test_cli_set_color(cube):
    j = store.add_job(cube((10, 10, 10)), 1, "white")
    cli.main(["set", j.id, "--color", "black"])
    assert store.get_job(j.id).color == "black"

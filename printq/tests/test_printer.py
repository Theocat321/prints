import json
import subprocess
from pathlib import Path

import pytest

from printq import cli, planner, printer


class FakeCurl:
    def __init__(self, size=None, rc=0, status=None):
        self.size, self.rc, self.status, self.calls = size, rc, status, []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        url = cmd[-1]
        if self.rc:
            return subprocess.CompletedProcess(cmd, self.rc, "", "curl: (7) Failed to connect")
        if "metadata" in url:
            out = json.dumps({"result": {"size": self.size}})
        elif "objects/query" in url:
            out = json.dumps({"result": {"status": self.status}})
        else:
            out = json.dumps({"result": {"item": {"path": "x"}}})
        return subprocess.CompletedProcess(cmd, 0, out, "")


@pytest.fixture
def gcode(tmp_path):
    g = tmp_path / "p.gcode"
    g.write_text("G1 X1\n" * 10)
    return g


def test_upload_ok(gcode, monkeypatch):
    fake = FakeCurl(size=gcode.stat().st_size)
    monkeypatch.setattr(printer.subprocess, "run", fake)
    printer.upload(gcode, "printq-x.gcode")
    assert any("/server/files/upload" in c[-1] for c in fake.calls)
    assert any("filename=printq-x.gcode" in a for c in fake.calls for a in c)


def test_upload_verifies_size(gcode, monkeypatch):
    monkeypatch.setattr(printer.subprocess, "run", FakeCurl(size=3))
    with pytest.raises(printer.PrinterError, match="size"):
        printer.upload(gcode, "printq-x.gcode")


def test_unreachable(gcode, monkeypatch):
    monkeypatch.setattr(printer.subprocess, "run", FakeCurl(rc=7))
    with pytest.raises(printer.PrinterError, match="printer unreachable"):
        printer.upload(gcode, "printq-x.gcode")


def test_status(monkeypatch):
    st = {"print_stats": {"state": "printing", "filename": "a.gcode"}, "virtual_sdcard": {"progress": 0.25}}
    monkeypatch.setattr(printer.subprocess, "run", FakeCurl(status=st))
    assert printer.status() == {"state": "printing", "filename": "a.gcode", "progress": 0.25, "print_duration": None}


def test_never_calls_start():
    src = Path(printer.__file__).read_text()
    assert "/printer/print" not in src and "job_queue" not in src


def test_send_plate_records_name(gcode, monkeypatch):
    plan = planner.Plan("20261224-120000", [planner.Plate(1, "white", "p.json", {"a": 1}, {"a": "x"}, [], gcode=str(gcode))])
    planner.save_plan(plan)
    monkeypatch.setattr(printer.subprocess, "run", FakeCurl(size=gcode.stat().st_size))
    name = printer.send_plate(1)
    assert name == "printq-20261224-120000-plate1-white.gcode"
    assert planner.load_plan().plates[0].uploaded_as == name


def test_cli_send_unreachable_exit2(gcode, monkeypatch, capsys):
    planner.save_plan(planner.Plan("20261224-120000", [planner.Plate(1, "white", "p.json", {}, {}, [], gcode=str(gcode))]))
    monkeypatch.setattr(printer.subprocess, "run", FakeCurl(rc=7))
    with pytest.raises(SystemExit) as e:
        cli.main(["send", "1"])
    assert e.value.code == 2 and "printer unreachable" in capsys.readouterr().err

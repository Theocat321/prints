import urllib.request

import pytest

from printq import printer, web

from .test_web import server  # noqa: F401


def page(url):
    return urllib.request.urlopen(url + "/").read().decode()


@pytest.fixture
def status(monkeypatch):
    st = {"state": "printing", "filename": "printq-old-plate2-white.gcode", "progress": 0.37,
          "print_duration": 3700.0}
    monkeypatch.setattr(printer, "status", lambda: dict(st))
    return st


def test_now_printing_panel(server, status):
    html = page(server[0])
    assert "Now printing" in html and "printq-old-plate2-white.gcode" in html
    assert "width:37%" in html
    assert "1h45m left" in html  # 3700 s elapsed at 37% -> 6300 s left


def test_no_panel_when_idle(server, status):
    status.update(state="standby", progress=0, filename=None)
    assert "Now printing" not in page(server[0])


def test_paused_shows_paused(server, status):
    status.update(state="paused")
    html = page(server[0])
    assert "Paused" in html


def test_status_includes_duration(monkeypatch):
    import json
    import subprocess

    out = json.dumps({"result": {"status": {"print_stats": {"state": "printing", "filename": "a", "print_duration": 12.5},
                                            "virtual_sdcard": {"progress": 0.5}}}})
    monkeypatch.setattr(printer.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, out, ""))
    assert printer.status()["print_duration"] == 12.5

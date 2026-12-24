import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest

from printq import planner, printer, store, web


@pytest.fixture(autouse=True)
def no_real_printer(monkeypatch):
    monkeypatch.setattr(printer, "status", lambda: {"state": "standby", "filename": None, "progress": 0})


@pytest.fixture
def server():
    srv = web.make_server(0, "127.0.0.1")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", srv
    srv.shutdown()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def post(url, data=None):
    opener = urllib.request.build_opener(NoRedirect)
    body = urllib.parse.urlencode(data or {}).encode()
    try:
        return opener.open(urllib.request.Request(url, data=body, method="POST")).status
    except urllib.error.HTTPError as e:
        return e.code


def get(url):
    return urllib.request.urlopen(url).read().decode()


def test_index_lists_jobs(server, cube):
    store.add_job(cube((20, 20, 5)), 2, "white")
    html = get(server[0] + "/")
    assert "cube" in html and "white" in html and "standby" in html


def test_post_spool_sets(server):
    assert post(server[0] + "/spool", {"color": "white", "grams": "640"}) == 303
    assert store.spools() == {"white": 640.0}


def test_rm_job(server, cube):
    j = store.add_job(cube((20, 20, 5)), 1, "white")
    assert post(server[0] + f"/rm/{j.id}") == 303
    assert store.list_jobs() == []


def test_send_unreachable_502(server, monkeypatch):
    def boom(n, plan_id=None):
        raise printer.PrinterError("printer unreachable")

    monkeypatch.setattr(printer, "send_plate", boom)
    assert post(server[0] + "/send/1") == 502


def test_done_unknown_plate_400(server):
    assert post(server[0] + "/done/9") == 400


def test_svg_has_one_path_per_part():
    plate = planner.Plate(1, "white", "p.json", {"a": 2}, {"a": "x"}, [
        {"key": "a#0", "rot": 0, "dx": 1, "dy": 1, "outline": "POLYGON ((1 1, 21 1, 21 21, 1 21, 1 1))"},
        {"key": "a#1", "rot": 0, "dx": 30, "dy": 1, "outline": "POLYGON ((30 1, 50 1, 50 21, 30 21, 30 1))"},
    ])
    svg = web.plate_svg(plate)
    assert svg.count("<path") == 2 and 'viewBox="0 0 220 215"' in svg


def test_binds_localhost_only():
    srv = web.make_server(0)
    assert srv.server_address[0] == "127.0.0.1"
    srv.server_close()

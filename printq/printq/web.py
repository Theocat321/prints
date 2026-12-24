"""Local web page for the queue: http://127.0.0.1:7431"""
import html
import os
import threading
import traceback
import urllib.parse
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from shapely import wkt

from . import config, planner, printer, store
from .cli import fmt_time

PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#9c755f"]
_state = {"planning": False, "error": None}
_lock = threading.Lock()


def _colour(jid: str) -> str:
    return PALETTE[zlib.crc32(jid.encode()) % len(PALETTE)]


def _path_d(geom) -> str:
    polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    d = []
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            pts = list(ring.coords)
            d.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z")
    return " ".join(d)


def plate_svg(plate) -> str:
    W, H = config.BED
    parts = []
    labels = []
    for pl in plate.placements:
        jid = pl["key"].split("#")[0]
        geom = wkt.loads(pl["outline"])
        name = html.escape(plate.names.get(jid, jid))
        parts.append(f'<path d="{_path_d(geom)}" fill="{_colour(jid)}" fill-opacity="0.75" '
                     f'stroke="#222" stroke-width="0.4" fill-rule="evenodd"><title>{name}</title></path>')
        c = geom.representative_point()
        if geom.area > 600:
            labels.append(f'<text x="{c.x:.1f}" y="{H - c.y:.1f}" font-size="6" text-anchor="middle">{name}</text>')
    return (f'<svg viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" class="plate">'
            f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#f4f4f2" stroke="#888"/>'
            f'<g transform="translate(0,{H:.0f}) scale(1,-1)">{"".join(parts)}</g>{"".join(labels)}</svg>')


CSS = """
body{font:14px/1.4 -apple-system,system-ui,sans-serif;margin:24px auto;max-width:1100px;color:#222;padding:0 16px}
h1{font-size:20px;margin:0 0 4px} h2{font-size:16px;margin:28px 0 8px}
.muted{color:#777} .warn{color:#b3261e;font-weight:600} .ok{color:#2e7d32}
table{border-collapse:collapse;width:100%} td,th{padding:4px 8px;border-bottom:1px solid #eee;text-align:left}
.plates{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}
.card{border:1px solid #ddd;border-radius:8px;padding:12px} .card.printed{opacity:.45}
.plate{width:100%;height:auto} form{display:inline} button{cursor:pointer;padding:4px 10px}
.tag{display:inline-block;background:#eef;border-radius:4px;padding:0 6px;margin-right:4px;font-size:12px}
"""


def _printer_line() -> str:
    try:
        st = printer.status()
    except printer.PrinterError as e:
        return f'<span class="warn">{html.escape(str(e))}</span>'
    pct = "" if st["progress"] in (None, 0) else f" {st['progress'] * 100:.0f}%"
    return f"Printer: <b>{html.escape(str(st['state']))}</b>{pct} {html.escape(st['filename'] or '')}"


def render_index() -> str:
    jobs = store.list_jobs()
    spools = store.spools()
    plan_error = None
    try:
        plan = planner.load_plan()
    except (ValueError, TypeError, KeyError) as e:
        plan, plan_error = None, f"plan file unreadable ({type(e).__name__}) - press Re-plan"
    out = [f"<!doctype html><html><head><meta charset='utf-8'><title>printq</title><style>{CSS}</style>"]
    if _state["planning"]:
        out.append("<meta http-equiv='refresh' content='3'>")
    out.append("</head><body><h1>printq — K2 SE queue</h1>")
    out.append(f"<div>{_printer_line()}</div>")
    if _state["error"]:
        out.append(f"<p class='warn'>Last plan failed: {html.escape(_state['error'])}</p>")

    out.append("<h2>Spools</h2>")
    out.append(" ".join(f"<span class='tag'>{html.escape(c)}: {g:.0f} g</span>" for c, g in spools.items())
               or "<span class='muted'>none set</span>")
    out.append("<form method='post' action='/spool' style='margin-left:12px'>"
               "<input name='color' placeholder='colour' value='white' size='8'> "
               "<input name='grams' placeholder='grams left' size='8'> <button>Set</button></form>")

    out.append(f"<h2>Queue ({sum(j.remaining for j in jobs)} parts)</h2>")
    if jobs:
        out.append("<table><tr><th>part</th><th>left</th><th>colour</th><th>process</th><th>due</th>"
                   "<th>added by</th><th></th></tr>")
        for j in jobs:
            out.append(
                f"<tr><td>{html.escape(j.name)}<br><span class='muted'>{html.escape(j.note)}</span></td>"
                f"<td>{j.remaining}/{j.qty}</td><td>{html.escape(j.color)}</td>"
                f"<td>{html.escape(os.path.basename(j.process))}</td><td>{html.escape(j.due or '-')}</td>"
                f"<td>{html.escape(j.added_by)}</td>"
                f"<td><form method='post' action='/rm/{j.id}'><button>remove</button></form></td></tr>")
        out.append("</table>")
    else:
        out.append("<p class='muted'>Empty. Add with <code>printq add part.stl --qty 2 --color white</code></p>")

    out.append("<h2>Plan</h2>")
    if plan_error:
        out.append(f"<p class='warn'>{html.escape(plan_error)}</p>")
    if _state["planning"]:
        out.append("<p>Planning and slicing… this page refreshes.</p>")
    else:
        out.append("<form method='post' action='/plan'><button>Re-plan + slice</button></form>")
    if plan and plan.plates:
        todo = [p for p in plan.plates if not p.printed]
        tot_s = sum(p.seconds or 0 for p in todo)
        tot_g = sum(p.grams or 0 for p in todo)
        out.append(f" <span class='muted'>plan {plan.created}: {len(todo)} plates to go, "
                   f"{fmt_time(tot_s)}, {tot_g:.0f} g</span><div class='plates' style='margin-top:12px'>")
        for p in plan.plates:
            parts = ", ".join(f"{html.escape(p.names[j])} ×{c}" for j, c in p.parts.items())
            grams = "-" if p.grams is None else f"{p.grams:.0f} g"
            flags = []
            if p.overnight:
                flags.append("<span class='tag'>overnight</span>")
            if p.uploaded_as:
                flags.append(f"<span class='tag ok'>on printer: {html.escape(p.uploaded_as)}</span>")
            warn = f"<div class='warn'>{html.escape(p.spool_warning)}</div>" if p.spool_warning else ""
            buttons = "" if p.printed else (
                f"<form method='post' action='/send/{plan.created}/{p.n}'><button>Send to printer</button></form> "
                f"<form method='post' action='/done/{plan.created}/{p.n}'><button>Mark printed</button></form>")
            out.append(
                f"<div class='card{' printed' if p.printed else ''}'><b>Plate {p.n}</b> · {html.escape(p.color)} · "
                f"{html.escape(os.path.basename(p.process))}<br>{fmt_time(p.seconds)} · {grams} "
                f"{''.join(flags)}{warn}{plate_svg(p)}<div class='muted'>{parts}</div>{buttons}</div>")
        out.append("</div>")
    out.append("<p class='muted' style='margin-top:24px'>Uploads only — start prints on the printer screen.</p>")
    out.append("</body></html>")
    return "".join(out)


def _plan_in_background():
    with _lock:
        if _state["planning"]:
            return
        _state["planning"], _state["error"] = True, None

    def work():
        try:
            planner.make_plan()
        except Exception as e:  # shown on the page
            _state["error"] = f"{type(e).__name__}: {e}"
            traceback.print_exc()
        finally:
            _state["planning"] = False

    threading.Thread(target=work, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code: int, body: str, ctype="text/html; charset=utf-8"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self):
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _allowed(self, post: bool) -> bool:
        """Block DNS rebinding (Host) and cross-site form posts (Origin / Sec-Fetch-Site)."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in hosts:
            return False
        if post:
            if self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
                return False
            origin = self.headers.get("Origin")
            if origin and origin not in {f"http://{h}" for h in hosts}:
                return False
        return True

    def do_GET(self):
        if not self._allowed(post=False):
            return self._send(403, "forbidden", "text/plain")
        try:
            if self.path in ("/", "/index.html"):
                self._send(200, render_index())
            else:
                self._send(404, "not found", "text/plain")
        except Exception as e:
            traceback.print_exc()
            self._send(500, f"<p>error: {html.escape(f'{type(e).__name__}: {e}')}</p>")

    def do_POST(self):
        if not self._allowed(post=True):
            return self._send(403, "forbidden", "text/plain")
        try:
            length = int(self.headers.get("Content-Length") or 0)
            form = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(length).decode()).items()}
            parts = self.path.strip("/").split("/")
            action, plan_id, n = parts[0], None, None
            if action in ("send", "done") and len(parts) in (2, 3):
                plan_id = parts[1] if len(parts) == 3 else None
                n = int(parts[-1])
            if parts == ["plan"]:
                _plan_in_background()
            elif parts == ["spool"]:
                grams = float(form["grams"])
                if not (0 <= grams < 100000):
                    raise ValueError("grams must be between 0 and 100000")
                store.set_spool(form["color"], grams)
            elif action == "send" and n is not None:
                printer.send_plate(n, plan_id=plan_id)
            elif action == "done" and n is not None:
                planner.complete_plate(n, plan_id=plan_id)
            elif action == "rm" and len(parts) == 2:
                store.remove_job(parts[1])
            else:
                return self._send(404, "not found", "text/plain")
        except printer.PrinterError as e:
            return self._send(502, f"<p>{html.escape(str(e))}</p><a href='/'>back</a>")
        except planner.StalePlan as e:
            return self._send(409, f"<p>{html.escape(str(e))}</p><a href='/'>back</a>")
        except (ValueError, KeyError) as e:
            return self._send(400, f"<p>{html.escape(str(e))}</p><a href='/'>back</a>")
        except Exception as e:
            traceback.print_exc()
            return self._send(500, f"<p>error: {html.escape(f'{type(e).__name__}: {e}')}</p><a href='/'>back</a>")
        self._redirect()


def make_server(port: int = config.PORT, host: str = config.HOST) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def serve(port: int = config.PORT, host: str = config.HOST) -> None:
    srv = make_server(port, host)
    print(f"printq on http://{host}:{srv.server_address[1]}")
    srv.serve_forever()

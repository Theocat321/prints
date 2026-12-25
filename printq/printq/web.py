"""Local web page for the queue: http://127.0.0.1:7431"""
import html
import os
import threading
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from shapely import wkt

from . import config, mockup, planner, printer, store
from .cli import fmt_time

# Okabe-Ito based: distinct for colour-blind eyes, strong on white. Yellow last (weakest on white).
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#7B61FF", "#56B4E9", "#CC79A7", "#8C564B",
           "#2F4F4F", "#F0C020"]
_state = {"planning": False, "error": None}
_lock = threading.Lock()


def job_colours(plan) -> dict:
    """One distinct colour per job, in order of first appearance in the plan."""
    out = {}
    for plate in (plan.plates if plan else []):
        for jid in plate.parts:
            if jid not in out:
                out[jid] = PALETTE[len(out) % len(PALETTE)]
    return out


def _process_name(path: str) -> str:
    """'…/shelf-process-1962e3bf.json' -> 'shelf-process'."""
    stem = os.path.basename(path).removesuffix(".json")
    head, _, tail = stem.rpartition("-")
    return head if head and len(tail) == 8 and all(c in "0123456789abcdef" for c in tail) else stem


def _path_d(geom) -> str:
    polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    d = []
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            d.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in ring.coords) + " Z")
    return " ".join(d)


def plate_svg(plate, colours=None) -> str:
    W, H = config.BED
    if getattr(plate, "presliced", False) and not plate.placements:
        return (f'<svg viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" class="plate">'
                f'<rect x="0.5" y="0.5" width="{W - 1:.0f}" height="{H - 1:.0f}" rx="4" fill="#fafaf7" '
                f'stroke="#bbb" stroke-dasharray="6 4"/><text x="{W / 2:.0f}" y="{H / 2:.0f}" font-size="18" '
                f'text-anchor="middle" fill="#888">pre-sliced</text></svg>')
    colours = colours or {}
    parts = []
    for i, pl in enumerate(plate.placements):
        jid = pl["key"].split("#")[0]
        geom = wkt.loads(pl["outline"])
        name = html.escape(pl.get("label") or plate.names.get(jid, jid))
        # pre-sliced plates: one colour per object so the separate pieces are clear
        fill = PALETTE[i % len(PALETTE)] if getattr(plate, "presliced", False) else colours.get(jid, PALETTE[0])
        parts.append(f'<path d="{_path_d(geom)}" fill="{fill}" '
                     f'stroke="#1a1a1a" stroke-width="0.6" fill-rule="evenodd"><title>{name}</title></path>')
    return (f'<svg viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" class="plate">'
            f'<rect x="0.5" y="0.5" width="{W - 1:.0f}" height="{H - 1:.0f}" rx="4" fill="#fafaf7" stroke="#bbb"/>'
            f'<g transform="translate(0,{H:.0f}) scale(1,-1)">{"".join(parts)}</g></svg>')


CSS = """
:root{color-scheme: light}
html,body{background:#fff;color:#1d1d1f}
body{font:15px/1.45 -apple-system,system-ui,sans-serif;margin:32px auto;max-width:1120px;padding:0 20px}
h1{font-size:22px;margin:0 0 6px} h2{font-size:15px;text-transform:uppercase;letter-spacing:.06em;color:#555;margin:36px 0 10px}
a{color:#0063c6} code{background:#f2f2f2;padding:1px 5px;border-radius:4px}
.muted{color:#6e6e73} .warn{color:#b3261e;font-weight:600} .ok{color:#1b7f3b}
.status{display:inline-block;padding:4px 10px;border-radius:999px;background:#f2f2f2;font-size:14px}
.status.printing{background:#e7f3ea;color:#1b5e20}
table{border-collapse:collapse;width:100%} td,th{padding:8px 10px;border-bottom:1px solid #ececec;text-align:left;vertical-align:middle}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#6e6e73;font-weight:600}
.swatch{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px;border:1px solid rgba(0,0,0,.25)}
button{cursor:pointer;padding:6px 12px;border:1px solid #c7c7cc;border-radius:8px;background:#fff;color:#1d1d1f;font:inherit;font-size:14px}
button:hover{background:#f5f5f7} button.primary{background:#0071e3;border-color:#0071e3;color:#fff} button.primary:hover{background:#0062c4}
input{font:inherit;font-size:14px;padding:5px 8px;border:1px solid #c7c7cc;border-radius:8px;background:#fff;color:#1d1d1f}
form{display:inline}
.toggles{display:flex;gap:18px;margin:12px 0 0;font-size:14px;color:#444} .toggles input{vertical-align:-1px}
ol.todo.hide-printed li.printed{display:none}
ol.todo.compact li{grid-template-columns:44px 1fr auto;padding:8px 0} ol.todo.compact .plate,ol.todo.compact .iso{display:none}
ol.todo{list-style:none;padding:0;margin:14px 0 0;counter-reset:none}
ol.todo li{display:grid;grid-template-columns:44px 150px 150px 1fr auto;gap:16px;align-items:center;padding:14px 0;border-bottom:1px solid #ececec}
ol.todo li .num{width:34px;height:34px;border-radius:50%;background:#1d1d1f;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700}
ol.todo li.next .num{background:#0071e3}
ol.todo li.printed{opacity:.5} ol.todo li.printed .num{background:#1b7f3b}
ol.todo li.printed .title{text-decoration:line-through}
ol.todo li.printing{background:#f0f9f2;border-radius:10px} ol.todo li.printing .num{background:#1b7f3b}
.plate{width:150px;height:auto;display:block}
.iso{width:150px;height:146px;display:block;border-radius:4px;background:#f3f4f6;cursor:zoom-in;object-fit:cover}
#viewer{position:fixed;inset:0;background:rgba(20,20,25,.55);display:none;align-items:center;justify-content:center;z-index:9}
#viewer.open{display:flex} #viewer .box{background:#fff;border-radius:14px;padding:10px;position:relative}
#viewer canvas{display:block;border-radius:8px} #viewer .x{position:absolute;top:14px;right:16px}
.title{font-weight:650;font-size:16px} .meta{color:#444;margin:2px 0 6px}
.legend span{display:inline-block;margin:2px 14px 2px 0} .legend span.obj{font-weight:400;font-size:13px;color:#444}
.tag{display:inline-block;border-radius:6px;padding:1px 8px;margin-left:6px;font-size:12px;font-weight:600;background:#eef2ff;color:#3730a3}
.tag.night{background:#1e1b4b;color:#fff} .tag.printing{background:#1b7f3b;color:#fff} .tag.next{background:#0071e3;color:#fff} .tag.up{background:#e7f3ea;color:#1b5e20}
.now{margin:16px 0 0;padding:14px 16px;border-radius:12px;background:#f0f9f2;border:1px solid #cfe8d6}
.now.paused{background:#fff7e0;border-color:#f2d58a}
.now-head{display:flex;justify-content:space-between;font-size:16px;margin-bottom:8px}
.bar{height:10px;border-radius:999px;background:#dde7e0;overflow:hidden;margin-bottom:6px}
.bar div{height:100%;background:#1b7f3b;border-radius:999px} .now.paused .bar div{background:#E69F00}
.note{margin-top:4px;padding:3px 8px;background:#fff7e0;border-left:3px solid #E69F00;border-radius:4px;font-size:14px}
.actions{display:flex;flex-direction:column;gap:6px;align-items:stretch}
.arrows{display:flex;gap:6px} .arrows form{flex:1} .arrows button{width:100%;padding:4px 0}
"""


VIEWER_HTML = r"""
<div id="viewer"><div class="box"><button class="x" onclick="closeViewer()">close</button><div id="vcanvas"></div>
<div class="muted" style="padding:6px 4px 0">drag to rotate · scroll to zoom · front of the bed is towards you</div></div></div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js",
"three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="module">
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
const BED = [220, 215], loader = new GLTFLoader(), cache = {};
// list toggles (remembered in this browser)
const list = document.getElementById("plates");
for (const [id, cls, invert] of [["toggle-printed", "hide-printed", true], ["toggle-compact", "compact", false]]) {
  const box = document.getElementById(id); if (!box || !list) continue;
  box.checked = localStorage.getItem(id) === "1";
  const apply = () => { list.classList.toggle(cls, invert ? !box.checked : box.checked);
    localStorage.setItem(id, box.checked ? "1" : "0"); };
  box.addEventListener("change", apply); apply();
}

function makeScene(gltf) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf3f4f6);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.8); sun.position.set(-150, 320, 260); scene.add(sun);
  // bed: printer coords are Z-up (x right, y back); three.js is Y-up, so turn the model -90 deg about X
  const root = new THREE.Group(); root.rotation.x = -Math.PI / 2; scene.add(root);
  const bed = new THREE.Mesh(new THREE.BoxGeometry(BED[0], BED[1], 2),
    new THREE.MeshStandardMaterial({ color: 0x2b2d31, roughness: .9 }));
  bed.position.set(BED[0] / 2, BED[1] / 2, -1); root.add(bed);
  const grid = new THREE.GridHelper(220, 11, 0x555a63, 0x44484f); grid.rotation.x = Math.PI / 2;
  grid.position.set(110, 107.5, 0.05); root.add(grid);
  const model = gltf.scene.clone(true);
  // GLB from trimesh has no normals: flat shading lights each face from its own geometry
  model.traverse(o => { if (o.isMesh) { o.material = new THREE.MeshStandardMaterial({
    color: o.material.color, roughness: .55, metalness: 0, flatShading: true }); } });
  root.add(model);
  return scene;
}
function makeCamera(aspect, scene) {
  // slicer-style default view from the front and above (bed front edge nearest), framed to fit
  const cam = new THREE.PerspectiveCamera(35, aspect, 1, 5000);
  const sphere = new THREE.Box3().setFromObject(scene).getBoundingSphere(new THREE.Sphere());
  const dir = new THREE.Vector3(0, 0.78, 0.63).normalize();
  const fov = THREE.MathUtils.degToRad(35) / 2, fit = Math.min(fov, Math.atan(Math.tan(fov) * aspect));
  cam.position.copy(sphere.center).addScaledVector(dir, sphere.radius / Math.sin(fit) * 0.92);
  cam.lookAt(sphere.center); cam.userData.target = sphere.center.clone();
  return cam;
}
function load(url) { return cache[url] ??= loader.loadAsync(url); }

const thumb = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
thumb.setSize(300, 292);
for (const img of document.querySelectorAll("img.iso")) {
  try {
    const gltf = await load(img.dataset.glb);
    const sc = makeScene(gltf); thumb.render(sc, makeCamera(300 / 292, sc));
    img.src = thumb.domElement.toDataURL("image/png");
  } catch (e) { img.alt = "3D unavailable"; }
  img.onclick = () => openViewer(img.dataset.glb);
}
let live = null;
async function openViewer(url) {
  const gltf = await load(url);
  const w = Math.min(900, innerWidth - 60), h = Math.min(640, innerHeight - 120);
  const r = new THREE.WebGLRenderer({ antialias: true }); r.setSize(w, h);
  const box = document.getElementById("vcanvas"); box.innerHTML = ""; box.appendChild(r.domElement);
  const scene = makeScene(gltf), cam = makeCamera(w / h, scene);
  const ctl = new OrbitControls(cam, r.domElement); ctl.target.copy(cam.userData.target); ctl.update();
  document.getElementById("viewer").classList.add("open");
  live = { r, stop: false };
  const tick = () => { if (live?.r !== r || live.stop) return; ctl.update(); r.render(scene, cam); requestAnimationFrame(tick); };
  tick();
}
window.closeViewer = () => { if (live) { live.stop = true; live.r.dispose(); live = null; }
  document.getElementById("viewer").classList.remove("open"); };
document.getElementById("viewer").addEventListener("click", e => { if (e.target.id === "viewer") closeViewer(); });
</script>
"""


def _printer_status():
    try:
        return printer.status(), None
    except printer.PrinterError as e:
        return None, str(e)


def _printer_line(st, err) -> str:
    if st is None:
        return f'<span class="status warn">{html.escape(err)}</span>'
    state = str(st["state"])
    pct = "" if st["progress"] in (None, 0) else f" {st['progress'] * 100:.0f}%"
    return (f"<span class='status {html.escape(state)}'>Printer: <b>{html.escape(state)}</b>{pct} "
            f"{html.escape(st['filename'] or '')}</span>")


def _now_printing(st, plan) -> str:
    """Panel at the top whenever the printer is busy, whether or not the file is a plan plate."""
    if not st or st.get("state") not in ("printing", "paused"):
        return ""
    prog = st.get("progress") or 0
    left = ""
    dur = st.get("print_duration") or 0
    if prog > 0.01 and dur:
        left = f" · {fmt_time(int(dur * (1 - prog) / prog))} left"
    fname = st.get("filename") or ""
    match = next((p for p in (plan.plates if plan else []) if fname and p.uploaded_as == fname), None)
    which = f"plate {match.n}: " + ", ".join(f"{match.names[j]} ×{c}" for j, c in match.parts.items()) if match else ""
    paused = st.get("state") == "paused"
    label = "Paused (filament swap or check the printer)" if paused else "Now printing"
    return (f"<div class='now{' paused' if paused else ''}'><div class='now-head'><b>{label}</b>"
            f"<span>{prog * 100:.0f}%{left}</span></div>"
            f"<div class='bar'><div style='width:{prog * 100:.0f}%'></div></div>"
            f"<div class='muted'>{html.escape(fname)}{(' · ' + html.escape(which)) if which else ''}</div></div>")


def _when(iso: str) -> str:
    import datetime as dt

    try:
        return dt.datetime.fromisoformat(iso).strftime("%d %b %H:%M")
    except ValueError:
        return html.escape(iso)


def _is_printing(p, st) -> bool:
    if p.printed:
        return False
    if p.printing:
        return True
    return bool(st and p.uploaded_as and st.get("state") == "printing" and st.get("filename") == p.uploaded_as)


def _plate_item(p, plan, colours, is_next, st, pos) -> str:
    grams = "-" if p.grams is None else f"{p.grams:.0f} g"
    printing = _is_printing(p, st)
    tags = []
    if p.printed:
        tags.append("<span class='tag up'>printed</span>")
    elif printing:
        pct = ""
        if st and st.get("state") == "printing" and st.get("progress"):
            pct = f" {st['progress'] * 100:.0f}%"
        tags.append(f"<span class='tag printing'>printing{pct}</span>")
    elif is_next:
        tags.append("<span class='tag next'>next</span>")
    if p.overnight and not p.printed:
        tags.append("<span class='tag night'>overnight</span>")
    if p.uploaded_as and not p.printed and not printing:
        tags.append("<span class='tag up'>on printer</span>")
    if p.presliced and p.placements:
        legend = f"<span>{html.escape(next(iter(p.names.values())))}</span><br>" + "".join(
            f"<span class='obj'><i class='swatch' style='background:{PALETTE[i % len(PALETTE)]}'></i>"
            f"{html.escape(pl.get('label', ''))}</span>" for i, pl in enumerate(p.placements))
    else:
        legend = "".join(
            f"<span><i class='swatch' style='background:{colours.get(j, PALETTE[0])}'></i>"
            f"{html.escape(p.names[j])} ×{c}</span>" for j, c in p.parts.items())
    warn = f"<div class='warn'>⚠ {html.escape(p.spool_warning)}</div>" if p.spool_warning and not p.printed else ""
    if p.printed and p.printed_at:
        warn += f"<div class='muted'>printed {_when(p.printed_at)}</div>"
    elif printing and p.started_at:
        warn += f"<div class='muted'>started {_when(p.started_at)}</div>"
    if p.note:
        warn += f"<div class='note'>{html.escape(p.note)}</div>"
    if p.presliced and p.uploaded_as:
        warn += f"<div class='muted'>on printer as {html.escape(p.uploaded_as)}</div>"
    done_btn = (f"<form method='post' action='/done/{plan.created}/{p.n}'>"
                f"<button class='{'primary' if printing else ''}'>Mark printed</button></form>")
    base = f"/move/{plan.created}/{p.n}"
    arrows = (f"<div class='arrows'><form method='post' action='{base}/up'><button title='earlier'>↑</button></form>"
              f"<form method='post' action='{base}/down'><button title='later'>↓</button></form></div>")
    if p.printed:
        actions = ""
    elif printing:
        undo = ("" if not p.printing else
                f"<form method='post' action='/notprinting/{plan.created}/{p.n}'><button>Not printing</button></form>")
        actions = done_btn + undo
    else:
        send = "" if (p.presliced and p.uploaded_as) else (
            f"<form method='post' action='/send/{plan.created}/{p.n}'>"
            f"<button class='{'primary' if is_next else ''}'>Send to printer</button></form>")
        actions = (send +
                   f"<form method='post' action='/printing/{plan.created}/{p.n}'><button>Mark printing</button></form>"
                   + done_btn + arrows)
    cls = "printed" if p.printed else ("printing" if printing else ("next" if is_next else ""))
    num = "✓" if p.printed else ("▶" if printing else pos)
    iso = (f"<img class='iso' data-glb='/plate/{plan.created}/{p.n}.glb' alt='3D view of plate {p.n}' "
           f"title='click to rotate in 3D'>")
    return (f"<li class='{cls}' data-plate='{p.n}'><div class='num'>{num}</div>{plate_svg(p, colours)}{iso}"
            f"<div><div class='title legend'>{legend}{''.join(tags)}</div>"
            f"<div class='meta'>{fmt_time(p.seconds)} · {grams} · {html.escape(p.color)} · "
            f"{html.escape(_process_name(p.process))} <span class='muted'>· plate {p.n}</span></div>{warn}</div>"
            f"<div class='actions'>{actions}</div></li>")


def render_index() -> str:
    jobs = store.list_jobs()
    spools = store.spools()
    plan_error = None
    try:
        plan = planner.load_plan()
    except (ValueError, TypeError, KeyError) as e:
        plan, plan_error = None, f"plan file unreadable ({type(e).__name__}) - press Re-plan"
    colours = job_colours(plan)
    for j in jobs:  # jobs not in the plan yet still get a colour
        colours.setdefault(j.id, PALETTE[len(colours) % len(PALETTE)])

    out = ["<!doctype html><html><head><meta charset='utf-8'><meta name='color-scheme' content='light'>"
           f"<title>printq</title><style>{CSS}</style>"]
    if _state["planning"]:
        out.append("<meta http-equiv='refresh' content='3'>")
    out.append("</head><body><h1>printq · K2 SE queue</h1>")
    st, st_err = _printer_status()
    out.append(f"<div>{_printer_line(st, st_err)}</div>")
    out.append(_now_printing(st, plan))
    if _state["error"]:
        out.append(f"<p class='warn'>Last plan failed: {html.escape(_state['error'])}</p>")

    # --- plan first: it is the to-do list
    out.append("<h2>Print order</h2>")
    if plan_error:
        out.append(f"<p class='warn'>{html.escape(plan_error)}</p>")
    if _state["planning"]:
        out.append("<p>Planning and slicing… this page refreshes.</p>")
    else:
        out.append("<form method='post' action='/plan'><button title='re-pack everything not yet printed into the fewest plates, then slice'>Optimise (re-pack + slice)</button></form>")
    if plan and plan.plates:
        todo = [p for p in plan.plates if not p.printed]
        waiting = [p for p in todo if not _is_printing(p, st)]
        n_printing = len(todo) - len(waiting)
        lead = f"{n_printing} printing · " if n_printing else ""
        out.append(f" <span class='muted'>{lead}{len(waiting)} to go · "
                   f"{fmt_time(sum(p.seconds or 0 for p in waiting))} · "
                   f"{sum(p.grams or 0 for p in waiting):.0f} g</span>"
                   f"<div class='toggles'><label><input type='checkbox' id='toggle-printed'> "
                   f"Show printed ({len(plan.plates) - len(todo)})</label>"
                   f"<label><input type='checkbox' id='toggle-compact'> Compact</label></div>"
                   f"<ol class='todo hide-printed' id='plates'>")
        first = waiting[0].n if waiting else None
        # chronological: printed (oldest first) -> printing -> waiting in queue order
        done = sorted((p for p in plan.plates if p.printed), key=lambda p: p.printed_at or "")
        now = [p for p in plan.plates if not p.printed and _is_printing(p, st)]
        pos = 0
        for p in done + now + waiting:
            if p in waiting:
                pos += 1
            out.append(_plate_item(p, plan, colours, p.n == first, st, pos))
        out.append("</ol>")
    elif not plan_error:
        out.append(" <span class='muted'>no plan yet</span>")

    out.append(f"<h2>Queue · {sum(j.remaining for j in jobs)} parts</h2>")
    if jobs:
        out.append("<table><tr><th>part</th><th>left</th><th>colour</th><th>process</th><th>due</th>"
                   "<th>added by</th><th></th></tr>")
        for j in jobs:
            note = f"<div class='muted'>{html.escape(j.note)}</div>" if j.note else ""
            out.append(
                f"<tr><td><i class='swatch' style='background:{colours[j.id]}'></i>{html.escape(j.name)}{note}</td>"
                f"<td>{j.remaining}/{j.qty}</td><td>{html.escape(j.color)}</td>"
                f"<td>{html.escape(_process_name(j.process))}</td><td>{html.escape(j.due or '-')}</td>"
                f"<td class='muted'>{html.escape(j.added_by)}</td>"
                f"<td><form method='post' action='/rm/{j.id}'><button>remove</button></form></td></tr>")
        out.append("</table>")
    else:
        out.append("<p class='muted'>Empty. Add with <code>printq add part.stl --qty 2 --color white</code></p>")

    out.append("<h2>Spools</h2>")
    out.append(" ".join(f"<span class='status'>{html.escape(c)}: {g:.0f} g</span>" for c, g in spools.items())
               or "<span class='muted'>none set - plan can't warn about running out</span>")
    out.append(" <form method='post' action='/spool' style='margin-left:12px'>"
               "<input name='color' value='white' size='8'> "
               "<input name='grams' placeholder='grams left' size='9'> <button>Set</button></form>")
    out.append("<p class='muted' style='margin-top:32px'>Uploads only. Start prints on the printer screen.</p>")
    out.append(VIEWER_HTML)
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
            parts = self.path.strip("/").split("/")
            if self.path in ("/", "/index.html"):
                self._send(200, render_index())
            elif len(parts) == 3 and parts[0] == "plate" and parts[2].endswith(".glb"):
                plan = planner.load_plan()
                if plan is None or plan.created != parts[1]:
                    return self._send(404, "plan changed", "text/plain")
                plate = planner.get_plate(plan, int(parts[2][:-4]))
                data = mockup.plate_glb(plan, plate, job_colours(plan), PALETTE)
                self.send_response(200)
                self.send_header("Content-Type", "model/gltf-binary")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "max-age=86400")
                self.end_headers()
                self.wfile.write(data)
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
            if action == "move" and len(parts) == 4:
                plan_id, n = parts[1], int(parts[2])
            if action in ("send", "done", "printing", "notprinting") and len(parts) in (2, 3):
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
            elif action == "move" and n is not None:
                delta = {"up": -1, "down": 1}.get(parts[3])
                if delta is None:
                    raise ValueError("direction must be up or down")
                planner.move_plate(n, delta, plan_id=plan_id)
            elif action == "notprinting" and n is not None:
                planner.stop_plate(n, plan_id=plan_id)
            elif action == "printing" and n is not None:
                planner.start_plate(n, plan_id=plan_id)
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

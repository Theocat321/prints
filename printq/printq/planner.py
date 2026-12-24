"""Group queued jobs, pack them onto plates, slice, order and sanity-check."""
import dataclasses
import datetime as dt
import json
from pathlib import Path

from shapely import wkt

from . import config, slicer, store
from .footprint import load_footprint
from .pack import Item, pack

NEW_SPOOL_GRAMS = 1000.0


@dataclasses.dataclass
class Plate:
    n: int
    color: str
    process: str
    parts: dict  # job_id -> count on this plate
    names: dict  # job_id -> job name
    placements: list  # [{key, rot, dx, dy, outline(wkt)}]
    stl: str | None = None
    seconds: int | None = None
    grams: float | None = None
    gcode: str | None = None
    overnight: bool = False
    spool_warning: str | None = None
    printed: bool = False
    uploaded_as: str | None = None


@dataclasses.dataclass
class Plan:
    created: str
    plates: list


def _plan_file() -> Path:
    return config.home() / "plans" / "current.json"


def save_plan(plan: Plan) -> None:
    tmp = _plan_file().with_suffix(".tmp")
    tmp.write_text(json.dumps(dataclasses.asdict(plan), indent=2))
    tmp.replace(_plan_file())


def load_plan() -> Plan | None:
    if not _plan_file().exists():
        return None
    d = json.loads(_plan_file().read_text())
    return Plan(d["created"], [Plate(**p) for p in d["plates"]])


def _due_key(due):
    return due or "9999-99-99"


def make_plan(do_slice: bool = True) -> Plan:
    jobs = store.list_jobs()
    by_id = {j.id: j for j in jobs}
    groups: dict[tuple, list] = {}
    for j in jobs:
        groups.setdefault((j.color, j.process), []).append(j)

    plates = []
    for (color, process), group in groups.items():
        items = []
        for j in group:
            fp = load_footprint(j.stl)
            items += [Item(f"{j.id}#{i}", fp) for i in range(j.remaining)]
        for placements in pack(items):
            parts: dict[str, int] = {}
            for pl in placements:
                jid = pl.key.split("#")[0]
                parts[jid] = parts.get(jid, 0) + 1
            plates.append((placements, Plate(
                n=0, color=color, process=process, parts=parts,
                names={jid: by_id[jid].name for jid in parts},
                placements=[{"key": p.key, "rot": p.rot, "dx": p.dx, "dy": p.dy, "outline": p.poly.wkt}
                            for p in placements],
            )))

    def order(entry):
        placements, plate = entry
        due = min(_due_key(by_id[j].due) for j in plate.parts)
        added = min(by_id[j].added_at for j in plate.parts)
        area = sum(p.poly.area for p in placements)
        return (due, added, plate.color, -area)

    plates.sort(key=order)
    created = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    outdir = config.home() / "plans" / created
    outdir.mkdir(parents=True, exist_ok=True)

    result = []
    for n, (placements, plate) in enumerate(plates, start=1):
        plate.n = n
        stl = outdir / f"plate-{n}-{plate.color}.stl"
        slicer.write_plate_stl(placements, lambda key: by_id[key.split("#")[0]].stl, stl)
        plate.stl = str(stl)
        if do_slice:
            res = slicer.slice_plate(stl, Path(plate.process), outdir / f"plate-{n}")
            plate.gcode, plate.seconds, plate.grams = str(res.gcode), res.seconds, res.grams
            plate.overnight = res.seconds > config.OVERNIGHT_SECONDS
        result.append(plate)

    _spool_check(result)
    plan = Plan(created, result)
    save_plan(plan)
    return plan


def _spool_check(plates) -> None:
    left = store.spools()
    for p in plates:
        if p.grams is None or p.color not in left:
            continue
        if p.grams > left[p.color]:
            p.spool_warning = (f"needs {p.grams:.0f} g, ~{left[p.color]:.0f} g left on "
                               f"{p.color} spool - load a new spool first")
            left[p.color] = NEW_SPOOL_GRAMS
        left[p.color] -= p.grams


def complete_plate(n: int) -> None:
    plan = load_plan()
    plate = next((p for p in (plan.plates if plan else []) if p.n == n), None)
    if plate is None:
        raise ValueError(f"no plate {n} in current plan")
    if plate.printed:
        raise ValueError(f"plate {n} already marked printed")
    for jid, count in plate.parts.items():
        store.mark_done(jid, count)
    plate.printed = True
    save_plan(plan)

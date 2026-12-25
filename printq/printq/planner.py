"""Group queued jobs, pack them onto plates, slice, order and sanity-check."""
import contextlib
import dataclasses
import datetime as dt
import fcntl
import json
import os
import threading
from pathlib import Path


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
    printing: bool = False
    presliced: bool = False
    note: str = ""
    started_at: str | None = None
    printed_at: str | None = None


@dataclasses.dataclass
class Plan:
    created: str
    plates: list


class StalePlan(ValueError):
    """The request names a plan that is no longer current."""


def _plan_file() -> Path:
    return config.home() / "plans" / "current.json"


@contextlib.contextmanager
def plan_lock():
    """Exclusive lock for any read-modify-write of the current plan (threads and processes)."""
    with open(config.home() / "plans" / "plan.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def save_plan(plan: Plan) -> None:
    tmp = _plan_file().with_name(f"current.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(dataclasses.asdict(plan), indent=2))
    tmp.replace(_plan_file())


def get_plate(plan: "Plan | None", n: int, plan_id: str | None = None) -> "Plate":
    if plan is None:
        raise ValueError("no plan yet - run printq plan")
    if plan_id is not None and plan_id != plan.created:
        raise StalePlan(f"plan changed (page shows {plan_id}, current is {plan.created}) - reload")
    for p in plan.plates:
        if p.n == n:
            return p
    raise ValueError(f"no plate {n} in current plan")


def load_plan() -> Plan | None:
    if not _plan_file().exists():
        return None
    d = json.loads(_plan_file().read_text())
    return Plan(d["created"], [Plate(**p) for p in d["plates"]])


def _due_key(due):
    return due or "9999-99-99"


def make_plan(do_slice: bool = True) -> Plan:
    """Optimise: re-pack everything not yet printed into the fewest plates.

    Plates already printed or printing are kept at the top unchanged; parts on
    the printing plate are left out of the re-pack (they are not done yet).
    """
    try:
        old = load_plan()
    except (ValueError, TypeError, KeyError):
        old = None
    kept = [p for p in (old.plates if old else []) if p.printed or p.printing]
    # remember the user's order: each job's position among the old plan's waiting plates
    prev_pos: dict[str, int] = {}
    waiting_old = [p for p in (old.plates if old else []) if not (p.printed or p.printing)]
    for i, p in enumerate(waiting_old):
        for jid in p.parts:
            prev_pos.setdefault(jid, i)
    held: dict[str, int] = {}
    for p in kept:
        if p.printing:
            for jid, c in p.parts.items():
                held[jid] = held.get(jid, 0) + c

    jobs = store.list_jobs(include_done=True)
    by_id = {j.id: j for j in jobs}
    snapshot = {j.id: j.remaining for j in jobs}
    order_idx = {j.id: i for i, j in enumerate(jobs)}
    jobs = [j for j in jobs if j.remaining - held.get(j.id, 0) > 0]
    groups: dict[tuple, list] = {}
    for j in jobs:
        if j.kind != "gcode":
            groups.setdefault((j.color, j.process), []).append(j)

    plates = []
    for (color, process), group in groups.items():
        items = []
        for j in group:
            fp = load_footprint(j.stl)
            items += [Item(f"{j.id}#{i}", fp) for i in range(j.remaining - held.get(j.id, 0))]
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

    for j in jobs:
        if j.kind == "gcode":
            plates.append(([], Plate(
                n=0, color=j.color, process="pre-sliced", parts={j.id: 1}, names={j.id: j.name},
                placements=[], presliced=True, note=j.note,
            )))

    def order(entry):
        """Keep the user's previous order; plates of new jobs go after, by due date then age."""
        placements, plate = entry
        prev = min((prev_pos[j] for j in plate.parts if j in prev_pos), default=float("inf"))
        due = min(_due_key(by_id[j].due) for j in plate.parts)
        first = min(order_idx[j] for j in plate.parts)
        area = sum(p.poly.area for p in placements)
        return (prev, due, first, -area)

    plates.sort(key=order)
    created = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    outdir = config.home() / "plans" / created
    outdir.mkdir(parents=True, exist_ok=True)

    result = list(kept)
    first_n = max((p.n for p in kept), default=0) + 1
    for n, (placements, plate) in enumerate(plates, start=first_n):
        plate.n = n
        if plate.presliced:
            job = by_id[next(iter(plate.parts))]
            plate.gcode, plate.seconds, plate.grams = job.stl, job.seconds, job.grams
            plate.uploaded_as = job.printer_file
            plate.placements = [
                {"key": f"{job.id}#{i}", "rot": 0, "dx": 0.0, "dy": 0.0, "outline": poly.wkt, "label": name}
                for i, (name, poly) in enumerate(slicer.object_outlines(job.stl))
            ]
            plate.overnight = (job.seconds or 0) > config.OVERNIGHT_SECONDS
            result.append(plate)
            continue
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
    with plan_lock():
        now = {j.id: j.remaining for j in store.list_jobs(include_done=True)}
        if any(now.get(jid) != rem for jid, rem in snapshot.items()):
            raise RuntimeError("queue changed during planning - re-plan")
        save_plan(plan)
    return plan


def _spool_check(plates) -> None:
    """Walk the plates in print order and warn where a spool would run out."""
    left = store.spools()
    for p in plates:
        p.spool_warning = None
        if p.printed or p.printing or p.grams is None or p.color not in left:
            continue
        if p.grams > left[p.color]:
            p.spool_warning = (f"needs {p.grams:.0f} g, ~{left[p.color]:.0f} g left on "
                               f"{p.color} spool - load a new spool first")
            left[p.color] = NEW_SPOOL_GRAMS
        left[p.color] -= p.grams


def complete_plate(n: int, plan_id: str | None = None) -> None:
    with plan_lock():
        plan = load_plan()
        plate = get_plate(plan, n, plan_id)
        if plate.printed:
            raise ValueError(f"plate {n} already marked printed")
        store.mark_many(plate.parts)
        plate.printed = True
        plate.printing = False
        plate.printed_at = dt.datetime.now().isoformat(timespec="minutes")
        save_plan(plan)


def move_plate(n: int, delta: int, plan_id: str | None = None) -> None:
    """Move plate n up (delta<0) or down in the print order; ids stay the same."""
    with plan_lock():
        plan = load_plan()
        plate = get_plate(plan, n, plan_id)
        i = plan.plates.index(plate)
        j = min(max(i + delta, 0), len(plan.plates) - 1)
        plan.plates.insert(j, plan.plates.pop(i))
        _spool_check(plan.plates)
        save_plan(plan)


def stop_plate(n: int, plan_id: str | None = None) -> None:
    """Undo 'Mark printing' (e.g. clicked on the wrong plate)."""
    with plan_lock():
        plan = load_plan()
        get_plate(plan, n, plan_id).printing = False
        save_plan(plan)


def start_plate(n: int, plan_id: str | None = None) -> None:
    """Mark plate n as the one on the printer now (only one at a time)."""
    with plan_lock():
        plan = load_plan()
        plate = get_plate(plan, n, plan_id)
        if plate.printed:
            raise ValueError(f"plate {n} already marked printed")
        for p in plan.plates:
            p.printing = p is plate
        plate.started_at = dt.datetime.now().isoformat(timespec="minutes")
        save_plan(plan)

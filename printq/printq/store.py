"""Shared job queue in ~/.printq (safe for several processes at once)."""
import contextlib
import dataclasses
import datetime as dt
import fcntl
import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path

from . import config, footprint


@dataclasses.dataclass
class Job:
    id: str
    name: str
    stl: str
    process: str
    color: str
    qty: int
    remaining: int
    due: str | None = None
    note: str = ""
    added_by: str = ""
    added_at: str = ""
    kind: str = "stl"  # "stl" (packed + sliced by printq) or "gcode" (pre-sliced, own plate)
    printer_file: str | None = None  # pre-sliced: name already on the printer
    seconds: int | None = None  # pre-sliced: from the gcode
    grams: float | None = None


def _db_path() -> Path:
    return config.home() / "jobs.json"


def _read() -> dict:
    p = _db_path()
    if not p.exists():
        return {"jobs": [], "spools": {}}
    return json.loads(p.read_text())


@contextlib.contextmanager
def _locked(write: bool = True):
    """Hold an exclusive lock; yield the db dict; write it back atomically."""
    h = config.home()
    with open(h / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            db = _read()
            yield db
            if write:
                tmp = h / f"jobs.json.{os.getpid()}.tmp"
                tmp.write_text(json.dumps(db, indent=2))
                os.replace(tmp, _db_path())
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _copy_process(process) -> str:
    src = Path(process) if process else config.DEFAULT_PROCESS
    data = src.read_bytes()
    dst = config.home() / "processes" / f"{src.stem}-{hashlib.sha1(data).hexdigest()[:8]}.json"
    if not dst.exists():
        dst.write_bytes(data)
    return str(dst)


def add_job(stl, qty=1, color="white", process=None, due=None, note="", added_by="") -> Job:
    stl = Path(stl)
    footprint.check_fits(stl)
    if qty < 1:
        raise ValueError("qty must be at least 1")
    jid = uuid.uuid4().hex[:8]
    dst = config.home() / "parts" / f"{jid}.stl"
    shutil.copyfile(stl, dst)
    job = Job(
        id=jid, name=stl.stem, stl=str(dst), process=_copy_process(process),
        color=color.lower(), qty=qty, remaining=qty, due=due, note=note,
        added_by=added_by, added_at=dt.datetime.now().isoformat(timespec="seconds"),
    )
    with _locked() as db:
        db["jobs"].append(dataclasses.asdict(job))
    return job


def add_gcode_job(gcode, color="white", note="", printer_file=None, due=None, added_by="") -> Job:
    """Queue a pre-sliced gcode as its own plate (never re-packed or re-sliced)."""
    from .slicer import parse_gcode_stats

    gcode = Path(gcode)
    try:
        seconds, grams = parse_gcode_stats(gcode)
    except ValueError:
        raise ValueError(f"{gcode.name}: no time/filament stats in gcode - is it an Orca gcode?")
    jid = uuid.uuid4().hex[:8]
    dst = config.home() / "parts" / f"{jid}.gcode"
    shutil.copyfile(gcode, dst)
    job = Job(
        id=jid, name=gcode.stem, stl=str(dst), process="pre-sliced", color=color.lower(),
        qty=1, remaining=1, due=due, note=note, added_by=added_by,
        added_at=dt.datetime.now().isoformat(timespec="seconds"),
        kind="gcode", printer_file=printer_file, seconds=seconds, grams=grams,
    )
    with _locked() as db:
        db["jobs"].append(dataclasses.asdict(job))
    return job


def list_jobs(include_done: bool = False) -> list[Job]:
    with _locked(write=False) as db:
        jobs = [Job(**j) for j in db["jobs"]]
    return [j for j in jobs if include_done or j.remaining > 0]


def get_job(jid: str) -> Job:
    for j in list_jobs(include_done=True):
        if j.id == jid:
            return j
    raise KeyError(f"no job {jid}")


def remove_job(jid: str) -> None:
    with _locked() as db:
        before = len(db["jobs"])
        db["jobs"] = [j for j in db["jobs"] if j["id"] != jid]
        if len(db["jobs"]) == before:
            raise KeyError(f"no job {jid}")


def mark_done(jid: str, count: int) -> Job:
    with _locked() as db:
        for j in db["jobs"]:
            if j["id"] == jid:
                j["remaining"] = max(0, j["remaining"] - count)
                return Job(**j)
    raise KeyError(f"no job {jid}")


def set_remaining(jid: str, remaining: int) -> Job:
    if remaining < 0:
        raise ValueError("remaining can't be negative")
    with _locked() as db:
        for j in db["jobs"]:
            if j["id"] == jid:
                j["remaining"] = remaining
                return Job(**j)
    raise KeyError(f"no job {jid}")


def update_job(jid: str, color: str | None = None, process=None) -> Job:
    """Change colour and/or process; the job keeps its id, so it keeps its place in the order."""
    new_process = _copy_process(process) if process else None
    with _locked() as db:
        for j in db["jobs"]:
            if j["id"] == jid:
                if color:
                    j["color"] = color.lower()
                if new_process:
                    j["process"] = new_process
                return Job(**j)
    raise KeyError(f"no job {jid}")


def mark_many(counts: dict[str, int]) -> None:
    """Count down several jobs in one transaction; jobs removed meanwhile are skipped."""
    with _locked() as db:
        for j in db["jobs"]:
            if j["id"] in counts:
                j["remaining"] = max(0, j["remaining"] - counts[j["id"]])


def set_spool(color: str, grams: float) -> None:
    with _locked() as db:
        db["spools"][color.lower()] = grams


def spools() -> dict[str, float]:
    with _locked(write=False) as db:
        return dict(db["spools"])

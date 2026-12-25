"""Moonraker access: upload files and read status. Never starts a print."""
import json
import subprocess
import urllib.parse
from pathlib import Path

from . import config, planner


class PrinterError(Exception):
    pass


def _base() -> str:
    url = config.moonraker()
    if not url:
        raise PrinterError("printer address not set - run: printq config --moonraker http://<printer-ip>:7125")
    return url


def _curl(args: list[str], timeout: int = 15) -> dict:
    cmd = ["curl", "-sS", "-m", str(timeout), *args]
    run = subprocess.run(cmd, capture_output=True, text=True)
    if run.returncode in (6, 7, 28):  # resolve / connect / timeout
        raise PrinterError("printer unreachable")
    if run.returncode != 0:
        raise PrinterError(f"curl failed ({run.returncode}): {run.stderr.strip()}")
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        raise PrinterError(f"unexpected reply from printer: {run.stdout[:200]}")


def upload(gcode: Path, name: str) -> None:
    gcode = Path(gcode)
    _curl(["-F", f"file=@{gcode};filename={name}", f"{_base()}/server/files/upload"], timeout=1800)  # slow Wi-Fi: 13 MB took >5 min
    meta = _curl([f"{_base()}/server/files/metadata?filename={urllib.parse.quote(name)}"])
    size = meta.get("result", {}).get("size")
    if size != gcode.stat().st_size:
        raise PrinterError(f"upload size mismatch: printer has {size}, local {gcode.stat().st_size}")


def status() -> dict:
    d = _curl([f"{_base()}/printer/objects/query?print_stats&virtual_sdcard"], timeout=5)
    st = d.get("result", {}).get("status", {})
    ps, sd = st.get("print_stats", {}), st.get("virtual_sdcard", {})
    return {"state": ps.get("state"), "filename": ps.get("filename"), "progress": sd.get("progress"),
            "print_duration": ps.get("print_duration")}


def send_plate(n: int, plan_id: str | None = None) -> str:
    with planner.plan_lock():
        plan = planner.load_plan()
        plate = planner.get_plate(plan, n, plan_id)
        if not plate.gcode:
            raise ValueError(f"plate {n} is not sliced - run printq plan")
        name = f"printq-{plan.created}-plate{n}-{plate.color}.gcode"
        upload(Path(plate.gcode), name)
        plate.uploaded_as = name
        planner.save_plan(plan)
    return name

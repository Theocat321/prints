"""Fixed settings for the K2 SE queue."""
import os
from pathlib import Path

BED = (220.0, 215.0)
MAX_Z = 245.0
SPACING = 5.0
MARGIN = 1.0  # bed edge; 3 mm stops two spool holders interlocking
PORT = 7431
HOST = "127.0.0.1"
ORCA = os.environ.get("PRINTQ_ORCA", "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer")
PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"
MACHINE = PROFILES_DIR / "k2se-machine.json"
FILAMENT = PROFILES_DIR / "k2se-pla.json"
DEFAULT_PROCESS = PROFILES_DIR / "base-process.json"
OVERNIGHT_SECONDS = 8 * 3600


def home() -> Path:
    h = Path(os.environ.get("PRINTQ_HOME", Path.home() / ".printq"))
    for sub in ("parts", "processes", "plans"):
        (h / sub).mkdir(parents=True, exist_ok=True)
    return h


def _file() -> dict:
    import json

    p = home() / "config.json"
    return json.loads(p.read_text()) if p.exists() else {}


def moonraker() -> str | None:
    """Printer's Moonraker URL: $PRINTQ_MOONRAKER, else ~/.printq/config.json "moonraker"."""
    url = os.environ.get("PRINTQ_MOONRAKER") or _file().get("moonraker")
    return url.rstrip("/") if url else None


def set_value(key: str, value) -> None:
    import json

    data = _file()
    data[key] = value
    (home() / "config.json").write_text(json.dumps(data, indent=2))

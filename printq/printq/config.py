"""Fixed settings for the K2 SE queue."""
import os
from pathlib import Path

BED = (220.0, 215.0)
MAX_Z = 245.0
SPACING = 5.0
MARGIN = 1.0  # bed edge; 3 mm stops two spool holders interlocking
PORT = 7431
HOST = "127.0.0.1"
MOONRAKER = "http://192.168.1.199:7125"
ORCA = "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer"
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

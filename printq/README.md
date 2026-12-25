# printq: K2 SE print queue + plate packer

This is one queue for everything waiting to print. Any Claude session or terminal on this Mac can add to it.
printq packs the parts onto as few plates as it can, slices each plate with OrcaSlicer, and uploads the gcode to the printer.
**It never starts a print.** You start prints on the printer screen.

## Setup

Needs Python 3.12+ and [OrcaSlicer](https://github.com/SoftFever/OrcaSlicer) on macOS (set `PRINTQ_ORCA` for a different path), plus a Klipper printer running Moonraker.

```sh
git clone https://github.com/Theocat321/printq && cd printq
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
ln -s "$PWD/bin/printq" ~/.local/bin/printq        # put it on PATH
printq config --moonraker http://<printer-ip>:7125
printq serve                                        # http://127.0.0.1:7431
```

The defaults are for a Creality K2 SE: a 220 x 215 mm bed, 245 mm max height, and the profiles in `profiles/`. For another printer, change `BED`/`MAX_Z` in `printq/config.py` and swap the profiles.

## Use

```sh
printq add part.stl --qty 4 --color white [--process my-process.json] [--due 2026-12-26] [--note "..."]
printq list                 # queued jobs
printq plan                 # pack + slice into plates (--no-slice = pack only, fast)
printq send 1               # upload plate 1 gcode to the printer
printq done --plate 1       # plate 1 came off the bed; counts go down
printq spool white 640      # grams left; plan warns before a plate would run out
printq status               # printer state
printq serve                # web page at http://127.0.0.1:7431
```

- STLs must already be oriented for printing. printq only turns parts about Z and moves them; it never changes their shape.
- Parts share a plate only if they have the same colour **and** the same process JSON. Copies of the same process file count as the same.
- Plates are ordered by earliest `--due` first, then by the date each job was added.
- Plates over 8 h are flagged `overnight`.
- Set `PRINTQ_BY=<name>` so the queue shows who added each job.

## For other Claude sessions

Step-by-step: [RUNBOOK.md](RUNBOOK.md) (also `printq runbook`).

Run `printq add <stl> ...`. It is on PATH through `~/.local/bin/printq`, so it works from any directory. Don't slice or upload separately; run `printq plan` and let the user pick plates in the web page.

## How it works

- Queue: `~/.printq/jobs.json` (file-locked, so several sessions can add at once) plus copies of the STLs in `parts/` and the process files in `processes/`.
- Packer (`printq/pack.py`): takes each part's real outline seen from above, tries 0/90/180/270°, and puts it at the lowest free spot (bottom-left first). Biggest parts go first and small ones fill the gaps. Parts stay 5 mm apart and 1 mm from the bed edge.
- Slicer: each plate becomes one STL with the parts already in place. Orca runs with `--arrange 0 --orient 0`, which keeps the positions (checked against the object centres in the gcode).
- Plans are kept in `~/.printq/plans/<timestamp>/`. `plans/current.json` is the active plan.
- Printer: talks to Moonraker at the address from `printq config --moonraker URL` (or `$PRINTQ_MOONRAKER`). It only uses upload, metadata and status, and checks the file size after each upload.

## Dev

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest            # PRINTQ_HOME is redirected to a temp dir in tests
```

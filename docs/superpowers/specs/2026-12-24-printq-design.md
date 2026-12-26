# printq: local print queue + plate packer — design

## Intent
One queue on this Mac for everything waiting to print on the Creality K2 SE, fed by any
Claude session (this worktree, the main checkout, others). It packs queued parts onto as few
220x215 mm plates as possible, slices them with the OrcaSlicer CLI and shows what to put on
next. The user still starts every print on the printer screen.

Why: less babysitting. Fewer plates and fewer swaps, no plate dying halfway on low filament,
and long plates landing at a sensible time.

## Goals
- Shared queue that several sessions can write to at once safely (`~/.printq/`, outside any worktree).
- CLI `printq add <stl> --qty N --color white --process <json> [--due DATE] [--note]`, plus
  `printq list`, `printq plan`, `printq serve`.
- Packer: group by (colour, process). Fill plates with rotation (0/90/180/270 at least), and
  tuck small parts into gaps of big ones (polygon footprints, not bounding boxes).
- Slice each planned plate with the Orca CLI (`--orient 0`, our placements, no `--arrange`).
  Report time and grams from the gcode.
- Plan view: ordered plates, filament check against the spool-remaining value the user enters,
  long plates (>8 h) flagged "overnight".
- Local web page on **port 7431** (not 8765): queue, plan, plate previews, and a
  "Send to printer" button that uploads gcode to Moonraker (`/server/files/upload`) only.

## Non-goals / anti-goals
- Never start, pause or cancel a print remotely. No `/printer/print/start`, and no Moonraker job_queue start.
- No cloud, no accounts. Localhost only.
- Don't modify part geometry. Parts are placed and rotated only.

## Constraints
- Printer: K2 SE, bed 220x215, height 245, 0.4 nozzle, Moonraker at 192.168.1.199:7125.
- Orca CLI quirks (from the repo): output dir must exist; `--export-3mf` runs separately with an absolute path.
- Python, reusing the existing venv stack (manifold3d, trimesh, shapely).
- Parts with a different process (layer height, infill) can't share a plate.

## Approaches
1. **Own packer + Orca slices fixed placements** (picked). Full control: mixes jobs and nests
   into gaps, as the spool-holder nesting did.
2. Orca `--arrange` on combined STLs. Zero packing code, but poor nesting, and it spills to
   extra plates unpredictably.
3. Moonraker job_queue as the queue. Already on the printer, but it only holds gcode (sliced
   too early to pack) and is tied to auto-starting.

## Decided
- Port 7431. Queue data lives in `~/.printq/` (jobs.json behind a file lock, plus copies of the STLs).
- Code lives in the repo at `printq/`.
- The user didn't pick an objective. Default is fewest plates / fewest hours, with the overnight
  flag as a secondary ordering hint (a `--mode schedule` can come later).

## Left to the builder
- Packing algorithm details (greedy bottom-left over rotated convex-hull or shapely footprints,
  ~5 mm spacing, honouring brim).
- How to place parts in Orca: write one STL per plate with parts pre-translated, `--orient 0`,
  and no arrange. Verify Orca keeps the positions.
- Web UI styling (simple server-rendered HTML is fine).

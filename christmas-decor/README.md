# Christmas decor

Original white PLA decorations, all printed on one K2 SE plate with no supports.

| Piece | Size (mm) | Notes |
|---|---|---|
| `tree-twisted` | 72 x 72 x 130 | 8-point star, 150 degree twist, tapers to a point |
| `tree-tiered` | 79 x 75 x 156 | 4 star tiers, each flares out at 45 degrees and is turned 30 degrees |
| `tree-mini` | 52 x 46 x 90 | 6-point star, twists the opposite way |
| `icicle-a/b` | 19 x 19 x 80 | printed point up, hang point down from the 3 mm cross hole in the base |
| `star-a..d` | 61 x 58 x 9 | faceted five-point star, flat back, hanging hole in one arm |

Whole plate: 6 h 42 m, 122 g (3 walls, 10% gyroid, 0.2 mm layers).
Short plate `decor-plate-3h.3mf`: twisted tree, icicle-a, icicle-b, star-a; 3 h 04 m, 50 g.

- `out/`: STLs, `decor-plate.3mf` (arranged plate), `decor-review.png`, `gcode-white/`.
- `tools/`: `decor.py` (geometry), `make_decor.py` (writes STLs + review render).
- `slicing/`: K2 SE profiles; `decor-process.json` is `base-process.json` with 3 walls, 10% infill,
  4 top / 3 bottom layers.

```bash
cd tools
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
.venv/bin/python make_decor.py
cd ../slicing
ORCA=/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer
$ORCA --arrange 1 --orient 0 --slice 0 --load-settings "k2se-machine.json;decor-process.json" \
  --load-filaments k2se-pla.json --outputdir OUT ../out/*.stl
$ORCA --arrange 1 --orient 0 --load-settings "k2se-machine.json;decor-process.json" \
  --load-filaments k2se-pla.json --export-3mf "$PWD/../out/decor-plate.3mf" ../out/*.stl
```
Export the 3MF in a separate run with an absolute path: combined with `--slice` it fails.

Model sites (Printables, Thingiverse, Cults) gate downloads behind bot checks, so third-party
models have to be downloaded by hand.

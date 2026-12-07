# Name snowflakes

White PLA snowflake ornaments, 70 mm tip to tip, each with a friend's name raised on a bar through
the hub. Spike pattern is seeded from the name, so every flake is different but rebuilds the same.

- `out/`: one STL per name, `snowflakes-plate.3mf` (all 8 on one plate), sliced gcode in
  `gcode-white/`, `flakes-review.png`, `NOTES.md`.
- `tools/`: `snowflake.py` (geometry), `make_flakes.py` (writes STLs + review render), tests.
- `slicing/`: K2 SE profiles copied from `prestige-f4.9/slicing/`.

Add or change names in `NAMES` in `tools/snowflake.py`, then:

```bash
cd tools
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
.venv/bin/python make_flakes.py
.venv/bin/python -m pytest -q tests
cd ../slicing
/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer --arrange 1 --orient 0 --slice 0 \
  --load-settings "k2se-machine.json;base-process.json" --load-filaments k2se-pla.json \
  --export-3mf snowflakes-plate.3mf --outputdir OUT ../out/flake-*.stl
```
`--export-3mf` is written relative to `--outputdir`.

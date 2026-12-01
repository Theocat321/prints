# Prestige F4.9, 1:75 desk model

- `out/`: printable STL/3MF per piece, review renders, `NOTES.md` (sources, prints, colours, assembly).
- `refs/`: Prestige brochure profile and deck plans, photos. Local only (gitignored, copyrighted); the brochure link is in `out/NOTES.md`. `make_yacht.py` needs `refs/f49-profile.png` for the comparison render.
- `tools/`: CAD code. `yachts/` holds the boat; `checks.py`, `geom.py`, `render.py` are copies
  from an earlier desk-models toolkit.
- `slicing/`: OrcaSlicer CLI profiles for the K2 SE (copied from the same toolkit).

Rebuild and test:

```bash
cd tools
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
.venv/bin/python make_yacht.py
.venv/bin/python -m pytest -q
```

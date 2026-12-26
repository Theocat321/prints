# Prints

3D prints for a Creality K2 SE (0.4 mm nozzle, PLA), one folder per model. Each model is built in
code (Python, manifold3d), checked to print without supports, and exported as STL/3MF per piece.

## Models

| Folder | Model | Scale | Filaments |
|---|---|---|---|
| [`prestige-f4.9/`](prestige-f4.9/) | Prestige F4.9 flybridge motor yacht on a cradle stand | 1:75 (197 x 60 x 100 mm) | white, grey, charcoal |
| [`name-snowflakes/`](name-snowflakes/) | Christmas snowflake ornaments with friends' names | 70 mm across | white |
| [`christmas-decor/`](christmas-decor/) | Twisted and tiered Christmas trees, icicles, stars | up to 156 mm tall | white |
| [`k2se-poop-chute/`](k2se-poop-chute/) | Purge chute and bin for the K2 SE (DS Prints, CC BY) | 80 x 72 x 137 mm | white |
| [`k2se-spool-holder/`](k2se-spool-holder/) | Side spool holder for the K2 SE (TimD, CC BY), x3 | 138 x 190 x 35 mm | white |
| [`shoe-shelf/`](shoe-shelf/) | All-printed raised shoe shelf | 500 x 400 x 200 mm | any PLA |

## Tools

- [`printq`](https://github.com/Theocat321/printq) (own repo): shared print queue for all sessions. It packs parts onto as few plates as possible, slices them with Orca, and uploads to the K2 SE without starting anything. Web page at http://127.0.0.1:7431.

## Layout of a model folder

- `out/`: printable pieces (`.stl`, `.3mf`), review renders, sliced plates (`gcode-*/`) and
  `NOTES.md` with sources, what was modelled, print settings per piece and assembly steps.
- `tools/`: the CAD code and its tests. Rebuild with `make_yacht.py` (see the model's README).
- `slicing/`: OrcaSlicer profiles for the K2 SE and the CLI command to slice and upload.
- `refs/`: reference drawings and photos. Not committed (manufacturer copyright); sources are
  linked in `NOTES.md`.

## Printing

Slice with the OrcaSlicer CLI using the profiles in `slicing/`, upload to the printer over
Moonraker, then start the print from the printer's screen once the right filament is loaded and
the bed is clear.

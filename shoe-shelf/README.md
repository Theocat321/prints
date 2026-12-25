# Shoe shelf

Raised shoe shelf, 500 wide x 400 deep x 200 tall, all printed in PLA on the K2 SE.

The side profile is a hollow box section (1.2 mm walls): 16 mm legs, a 24 mm deep top beam and a
diagonal brace in each corner, extruded front to back. Depth is split into two 200 mm halves.

| Part | Count | Print | Time | Filament |
|---|---|---|---|---|
| `shelf-test-fit` | 1 | dovetail socket + tongue end-slices and a plug | 59 m | 22 g |
| `shelf-L` (leg + 208 mm of top) | 4 (same part) | standing on its outer cap | 10 h 58 m each | 318 g each |
| `shelf-middle` | 2 (same part), one plate | lying flat, top face down | 8 h 36 m | 215 g |
| `shelf-plug` | 8, one plate | standing | 1 h 40 m | 45 g |

Total about 54 h and 1.55 kg. `out/shelf-all-plates.3mf` is Orca's own arrangement: one L with the
test fit and all plugs tucked inside it (13 h 29 m), plus the middles plate. Settings: `slicing/shelf-process.json` (base process, 0.28 mm
layers, 3 walls, 15% infill, auto brim).

## Assembly

1. Print the test fit first. The middle's tongue should slide into the L socket by hand, and
   the plug should push into the L's top cell. If too tight or loose, change `CLEAR` (dovetail,
   per side) or `PLUG` in `tools/shelf.py` and rebuild.
2. Front half: stand two L pieces facing each other (caps to the front), slide a middle into
   both sockets from the back. Same again for the back half.
3. Push plugs into the open cells on the seam face of one half (top beam cells and leg cells),
   glue, and push the other half on. Superglue the dovetails.

## Half-depth build (200 mm deep): what is being printed

A single depth half works on its own: **2 L + 1 middle + `shelf-L-endcap`**, no plugs.

1. Stand the two L pieces facing each other. They are the same part, so the right-hand one is turned
   round: its solid cap faces the back and its open cells face the front.
2. Slide the middle into both sockets, solid end to the front, and superglue the dovetails.
3. Glue `shelf-L-endcap` (2 mm, prints flat in about 30 min) over the open front of the right-hand L.
   Flip it over if the outline doesn't line up.

## Rebuild

```bash
cd tools
.venv/bin/python make_shelf.py      # .venv links to ../../christmas-decor/tools/.venv
cd ../slicing
ORCA=/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer
mkdir -p G/L
$ORCA --arrange 1 --orient 0 --slice 0 --load-settings "k2se-machine.json;shelf-process.json" \
  --load-filaments k2se-pla.json --outputdir G/L ../out/shelf-L.stl
```

A slatted top was tried and dropped: the walls needed around each slot weighed more than the
slots removed (356 vs 301 cm3 per L).

# K2 SE poop chute

Purge-waste chute and removable bin for the back of the Creality K2 SE.

Source: [Creality K2 SE Poop Chute](https://www.printables.com/model/1726945) by DS Prints,
CC BY 4.0. `out/k2-se-poop-bin.stl` is the author's file, unchanged (the STEP file was not
downloaded).

- Prints upright as supplied (80 x 72 x 137 mm). The second body is a sacrificial support tab:
  snap it off after printing.
- Mounts in the two blank holes on the back of the printer with **2x M4 x 8 mm bolts**.
- Slice: `base-process.json` (4 walls, 20% gyroid, 0.2 mm), white PLA: 2 h 58 m, 57 g.

```bash
cd slicing
ORCA=/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer
mkdir -p OUT
$ORCA --arrange 1 --orient 0 --slice 0 --load-settings "k2se-machine.json;base-process.json" \
  --load-filaments k2se-pla.json --outputdir OUT ../out/k2-se-poop-bin.stl
```

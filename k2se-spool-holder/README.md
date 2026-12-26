# K2 SE side spool holder

Source: [Creality K2 SE Side Spool Holder](https://www.printables.com/model/1820182) by TimD,
CC BY 4.0. `out/creality-k2-se-side-spool-holder.stl` is the author's file, unchanged.

- `out/spool-holder-flat.stl`: same part laid on its edge (rotated 90 degrees about X). The plate
  and hook print as a flat 35 mm profile, the spool arm lies along the bed (stronger, and tree
  supports only under the arm).
- `out/spool-holder-x2.stl` / `.3mf`: two nested head to tail on one plate. Three do not fit.
- Settings: `slicing/spool-holder-process.json` (4 walls, 50% infill as the author recommends for
  a full spool, tree supports from the bed, 40 degree threshold).

| Plate | Time | Filament |
|---|---|---|
| 2 holders (`spool-holder-x2.gcode`) | 7 h 10 m | 161 g |
| 1 holder (`spool-holder-x1.gcode`) | 3 h 36 m | 80 g |

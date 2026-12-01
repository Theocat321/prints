# Slicing for the Creality K2 SE (K2SE-DEA3, 192.168.1.199)

Flattened Creality profiles for the OrcaSlicer CLI (the Creality Print CLI crashes):

- `k2se-machine.json`, `k2se-pla.json`: Creality K2 SE 0.4 nozzle, Generic PLA.
- `building-process.json`: building pieces. 0.12 mm layers, 3 walls, 15% gyroid infill (holds the roof up; lightning let it flex),
  outer wall 60 mm/s, seam back. Roof skin 1.6 mm and bottom 1.2 mm: the first white Canmoor
  test (2026-11-14) showed light through a 0.8 mm roof.
- `base-process.json`: bases, all black. 0.20 mm layers, 4 walls, 20% gyroid so they do not flex
  when squeezed (2026-11-15). No colour swap: logos are separate white inlays (sliced with
  `building-process.json`).

```
/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer --slice 0 --arrange 1 --orient 0 \
  --load-settings "k2se-machine.json;building-process.json" --load-filaments k2se-pla.json \
  --outputdir OUT piece.stl
```
Upload: `curl -F "file=@plate_1.gcode;filename=NAME.gcode" http://192.168.1.199:7125/server/files/upload`

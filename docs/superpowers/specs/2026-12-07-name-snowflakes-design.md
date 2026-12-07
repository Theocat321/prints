# Name snowflakes: design

## Intent

Christmas gifts for friends: one white PLA snowflake ornament per person, with their name running
through the centre. Names: Amelia, Alice, Callum, Jess, Adam, Tom, Jake, Tierney.

## Approaches

- **A. Name as centre bar (picked).** Name runs horizontally through the hub, letters fused to a
  baseline rail and the hub. Reads instantly; fits names up to 7 letters.
- B. Name in a centre medallion. Strongest, but the name looks stamped on rather than woven in.
- C. One letter per arm. Most "woven", but only 6 arms and hard to read at a glance.

## Design

- Six-arm flake, flat, printed face up with no supports, white PLA, single filament.
- Arms get branching side spikes; the pattern varies per name (seeded from the name) so each flake
  is unique.
- Name in Arial Rounded Bold, raised above the flake face, fused to a rail through the hub so the
  part is one solid body.
- Hanging hole near the top arm tip for ribbon.
- Minimum feature width 1.6 mm (4 nozzle widths) so arms survive handling.
- Optional colour swap at the name layer (off by default).

## Builder's calls

- Size 70 mm tip to tip (down from 80 mm discussed) so all 8 fit one 220 x 215 mm K2 SE plate in
  a 3 x 3 grid: one print instead of two. Flake 2.4 mm thick, name +1.2 mm.
- Code lives in `name-snowflakes/` following the prestige-f4.9 layout (tools/, out/, slicing/),
  reusing its K2 SE OrcaSlicer profiles.

## Non-goals

Lithophanes, multi-part assembly, multi-colour by default.

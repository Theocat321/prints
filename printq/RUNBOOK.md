# printq runbook: adding print work from any session

There is one queue on this Mac for the Creality K2 SE. Every Claude session, and any terminal, adds to the same list.
The user sees it at http://127.0.0.1:7431 and starts every print on the printer screen.

## 1. Prepare the STL
- Make one STL per distinct part, **already oriented for printing**. printq only turns parts about Z; it never tips them over.
- The part must fit 218 x 213 mm and be no taller than 245 mm. `printq add` refuses anything larger.
- Pick a process JSON (layer height, walls, infill, supports). Copy `printq/profiles/base-process.json` and change it, or reuse a model's own `slicing/*.json`. Parts only share a plate when the colour **and** the process are the same.

## 2. Add it
```sh
export PRINTQ_BY=<short-session-name>        # shows in the "added by" column
printq add path/to/part.stl --qty 2 --color white \
    --process path/to/process.json --note "what it is" [--due YYYY-MM-DD]
printq list                                   # check it landed
```
- `--due` moves the job up: earlier dates print first. Leave it off for "whenever".
- To remove a job: `printq rm <id>` (the id comes from `printq list`).

### Already sliced? (multi-colour, filament-swap pauses, custom plates)
```sh
printq add-gcode path/to/plate.gcode --color grey+white \
    --note "PAUSE at Z44.48: swap to white" --on-printer   # --on-printer = already uploaded, same name
```
Each pre-sliced gcode becomes its own plate. It is never re-packed or re-sliced, and its time and grams come from the gcode. Pre-sliced plates added together stay in the order they were added.

**Small parts and big plates:** a small part only fills the gap on a big plate if it uses the **same process JSON**. Re-add it with that plate's process if you want it to share.

## 3. Optimise the plates
```sh
printq plan            # re-pack everything not yet printed + slice (Orca), prints the order
printq plan --no-slice # quick pack only, no times/grams
```
Plates that are printed or printing stay as they are; everything else is re-packed into the fewest plates.

## 4. Hand over to the user
Tell the user what you added. They reorder (↑/↓), press **Send to printer**, then **Mark printing** and **Mark printed** in the web page. From a terminal the same steps are:
```sh
printq move 4 up | down | top | bottom
printq send 4          # upload only, never starts a print
printq printing --plate 4
printq done --plate 4
printq spool white 640 # grams left; the plan warns before a plate would run out
```

## Rules
- Never start, pause or cancel a print remotely. printq only uploads.
- Don't slice or upload separately for queued work. Use the queue, so the plates stay packed together.

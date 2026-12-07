# Name Snowflakes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate one printable white snowflake ornament per friend with their name across the hub, all 8 on one K2 SE plate, opened in OrcaSlicer.

**Architecture:** Python script builds each flake as a 2D `CrossSection` (arms + spikes + hub + name rail + text outline), extrudes to a `Manifold`, exports STL. OrcaSlicer CLI arranges all STLs on one plate and exports a 3MF that is opened in the OrcaSlicer GUI.

**Tech Stack:** Python 3, manifold3d 3.5.4, matplotlib `TextPath` (font outlines), trimesh, OrcaSlicer CLI, pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-name-snowflakes-design.md`

## Global Constraints

- Names: Amelia, Alice, Callum, Jess, Adam, Tom, Jake, Tierney (printed upper case).
- Flake 70 mm tip to tip, 2.4 mm thick; name raised +1.2 mm (total 3.6 mm).
- Min feature width 1.6 mm; hanging hole 3 mm diameter, centred 5 mm in from top tip.
- Font: `/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf`.
- Every flake one watertight body, fits 220 x 215 mm bed with all 8 on one plate.
- Slicer profiles copied from `prestige-f4.9/slicing/` (k2se-machine.json, k2se-pla.json, base-process.json).

## Review Focus

- Longest name (TIERNEY, 7 letters) must fit inside hub bar without clipping arm tips: test text width <= 54 mm.
- Letters with counters (A, E) must keep their holes after union: visual check in render.
- Short names (TOM) must still fuse to rail as one body: single-body test across all names.
- Spike pattern seeded per name must be deterministic: same name gives identical volume twice.
- Hole must not cut through a spike and leave a sliver: min-width check around hole (render review).

---

### Task 1: Snowflake geometry + STL export

**Files:**
- Create: `name-snowflakes/tools/snowflake.py`, `name-snowflakes/tools/make_flakes.py`, `name-snowflakes/tools/requirements.txt` (copy of prestige's)
- Test: `name-snowflakes/tools/tests/test_snowflake.py`

**Interfaces:**
- Produces: `build_flake(name: str) -> manifold3d.Manifold`; `make_flakes.py` writes `name-snowflakes/out/flake-<name>.stl` for every name.

- [ ] **Step 1: Write failing tests**: for each name, mesh is watertight, single body, bounding box X and Y <= 70.5 mm, Z == 3.6 mm ± 0.01; `build_flake("Tierney")` text width <= 54 mm; `build_flake("Jake").volume() == build_flake("Jake").volume()`; flakes for two names differ in volume.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests` and see failures (module missing).
- [ ] **Step 3: Implement** `build_flake`: six arms (width 2.4 mm), 2-3 spike pairs per arm at 60° with lengths drawn from `random.Random(name)`, hexagonal hub, horizontal rail 1.6 mm under text baseline spanning text width, text from `TextPath` scaled to cap height 9 mm (shrunk if width > 54 mm), hole at top tip.
- [ ] **Step 4: Run tests**: all pass.
- [ ] **Step 5: Commit** `feat: add name snowflake generator`.

### Task 2: Plate 3MF + open in OrcaSlicer

**Files:**
- Create: `name-snowflakes/slicing/` (copied profiles), `name-snowflakes/README.md`, `name-snowflakes/out/NOTES.md`
- Modify: root `README.md` model table.

- [ ] **Step 1: Run** OrcaSlicer CLI with `--arrange 1 --export-3mf out/snowflakes-plate.3mf` on all 8 STLs; expect a 3MF with 8 objects on plate 1.
- [ ] **Step 2: Open** `open -a OrcaSlicer out/snowflakes-plate.3mf`; confirm all 8 on one plate.
- [ ] **Step 3: Commit** `feat: add snowflake plate and docs`.

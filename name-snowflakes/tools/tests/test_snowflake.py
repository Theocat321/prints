import sys
from pathlib import Path

import pytest
from manifold3d import JoinType

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from snowflake import FLAKE_MM, NAME_MAX_W, NAMES, TOTAL_H, build_flake, name_outline, to_trimesh  # noqa: E402


@pytest.mark.parametrize("name", NAMES)
def test_flake_is_one_watertight_body_of_right_size(name):
    mesh = to_trimesh(build_flake(name))
    assert mesh.is_watertight
    assert len(mesh.split(only_watertight=False)) == 1
    ext = mesh.bounds[1] - mesh.bounds[0]
    assert ext[0] <= FLAKE_MM + 0.5
    assert ext[1] <= FLAKE_MM + 0.5
    assert ext[2] == pytest.approx(TOTAL_H, abs=0.01)


def test_longest_name_fits_hub_bar():
    xmin, _, xmax, _ = name_outline("Tierney").bounds()
    assert xmax - xmin <= NAME_MAX_W


def test_pattern_is_deterministic_per_name():
    assert build_flake("Jake").volume() == build_flake("Jake").volume()


def test_names_get_different_patterns():
    assert build_flake("Jake").volume() != build_flake("Jess").volume()


def test_hanging_hole_present():
    from manifold3d import CrossSection
    from snowflake import HOLE_CENTRE_Y, flake_outline
    probe = CrossSection.circle(1.2, 32).translate([0, HOLE_CENTRE_Y])
    assert (flake_outline("Tom") ^ probe).area() == 0


@pytest.mark.parametrize("name", NAMES)
def test_no_slots_narrower_than_nozzle(name):
    # morphological closing at 0.25 mm radius fills any slot under 0.5 mm wide;
    # acute arm/spike corners add ~0.05 mm^2 each, a real slot adds far more
    from snowflake import flake_outline
    cs = flake_outline(name)
    filled = (cs.offset(0.25, join_type=JoinType.Round).offset(-0.25, join_type=JoinType.Round) - cs).decompose()
    assert max((p.area() for p in filled), default=0) < 0.1

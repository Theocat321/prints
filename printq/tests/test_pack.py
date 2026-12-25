import itertools

import pytest
from shapely.geometry import Polygon, box

from printq import config
from printq.pack import Item, pack


def sq(w, h):
    return box(0, 0, w, h)


def test_four_small_one_plate():
    assert len(pack([Item(f"a#{i}", sq(50, 50)) for i in range(4)])) == 1


def test_overflow_two_plates():
    assert len(pack([Item(f"a#{i}", sq(150, 150)) for i in range(2)])) == 2


def test_no_overlap_and_in_bed():
    plates = pack([Item(f"a#{i}", sq(40, 30)) for i in range(12)])
    for p in plates:
        for a, b in itertools.combinations(p, 2):
            assert a.poly.distance(b.poly) >= 5 - 1e-6
        for a in p:
            m = config.MARGIN
            assert box(m, m, 220 - m, 215 - m).buffer(1e-6).contains(a.poly)
    assert sum(len(p) for p in plates) == 12


def test_rotation_used():
    plates = pack([Item("a#0", sq(30, 205)), Item("b#0", sq(150, 30))])
    assert len(plates) == 1


def test_long_part_rotated_to_fit():
    (plate,) = pack([Item("a#0", sq(10, 214))])
    assert plate[0].rot in (90, 270)


def test_nest_into_L_gap():
    L = Polygon([(0, 0), (208, 0), (208, 200), (190, 200), (190, 18), (0, 18)])
    plates = pack([Item("L#0", L)] + [Item(f"p#{i}", sq(13, 21)) for i in range(8)])
    assert len(plates) == 1


def test_too_big_raises():
    with pytest.raises(ValueError, match="does not fit"):
        pack([Item("a#0", sq(230, 230))])


def test_placement_poly_is_rotated_translated_item():
    (plate,) = pack([Item("a#0", sq(40, 20))])
    pl = plate[0]
    assert abs(pl.poly.area - 800) < 1e-6
    minx, miny, *_ = pl.poly.bounds
    assert (minx, miny) == (pl.dx, pl.dy)


def test_footprint_of_box(cube):
    from printq.footprint import load_footprint

    fp = load_footprint(cube((40, 20, 10)))
    assert abs(fp.area - 800) < 2
    assert fp.bounds[:2] == pytest.approx((0, 0), abs=0.05)


SPOOL_HOLDER = Polygon([(0, 189.5), (5, 189.5), (5, 187), (100, 187), (100, 189.5), (105, 189.5),
                        (105, 20), (120, 5), (128, 5), (128, 10), (135.5, 10), (135.5, 12.575),
                        (132, 12.575), (132, 15.075), (138, 15.075), (138, 10), (128, 0),
                        (119.5, 0), (100, 19.5), (100, 157), (5, 157), (5, 154.5), (0, 154.5)])


def test_two_spool_holders_interlock_on_one_plate():
    plates = pack([Item(f"s#{i}", SPOOL_HOLDER) for i in range(2)])
    assert len(plates) == 1
    a, b = plates[0]
    assert a.poly.distance(b.poly) >= 5 - 1e-6


def test_small_part_fills_big_outline_gap_first():
    # thin L outline (large bounding box, small area) + a solid block that can't sit in its gap
    L = Polygon([(0, 0), (208, 0), (208, 200), (190, 200), (190, 18), (0, 18)])
    block = sq(102, 200)
    chute = sq(80, 72)
    plates = pack([Item("block#0", block), Item("L#0", L), Item("chute#0", chute)])
    by_key = {pl.key: i for i, p in enumerate(plates) for pl in p}
    assert by_key["chute#0"] == by_key["L#0"]

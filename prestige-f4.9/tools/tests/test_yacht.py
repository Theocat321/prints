from checks import check_piece
from geom import to_trimesh
from make_yacht import _print_pose
from yachts.loft import Station, loft
from yachts.prestige_f49 import base, pieces


def test_loft_of_a_box_is_a_closed_box():
    box = loft([Station(0, 0, 1, 2, 1, 1), Station(3, 0, 1, 2, 1, 1)])
    assert abs(box.volume() - 3 * 2 * 2) < 1e-6


def test_every_prestige_piece_prints_without_supports():
    boat = pieces()
    for p in boat:
        assert check_piece(to_trimesh(_print_pose(p))) == [], p.name
    assert check_piece(to_trimesh(base(boat))) == []

"""Write printable STLs to ../out and a review render of the assembled shelf."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import shelf

OUT = Path(__file__).resolve().parents[1] / "out"


def main():
    OUT.mkdir(exist_ok=True)
    for name, fn in (("shelf-L", shelf.l_print), ("shelf-middle", shelf.mid_print),
                     ("shelf-plug", shelf.plug_print), ("shelf-L-endcap", shelf.endcap_print)):
        t = shelf.to_trimesh(fn())
        assert t.is_watertight, name
        t.export(OUT / f"{name}.stl")
        print(name, t.extents.round(1), f"{t.volume / 1000:.0f} cm3")

    fig = plt.figure(figsize=(14, 6))
    colours = ["#e8e8e8", "#d4d4d4", "#e8e8e8", "#d4d4d4", "#b9c7d6", "#a9b9cb"]
    for i, (elev, azim) in enumerate(((22, -55), (0, -90))):
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        for m, c in zip(shelf.assembled(), colours):
            t = shelf.to_trimesh(m)
            ax.plot_trisurf(t.vertices[:, 0], t.vertices[:, 1], t.faces, t.vertices[:, 2],
                            color=c, edgecolor="#6b7a8a", linewidth=0.05, shade=True)
        ax.set_xlim(0, 500); ax.set_ylim(-50, 450); ax.set_zlim(0, 500)
        ax.set_box_aspect((1, 1, 1)); ax.axis("off"); ax.view_init(elev, azim)
    fig.suptitle("Shoe shelf 500 x 400 x 200 mm: 4 L pieces (grey), 2 middles (blue)")
    fig.tight_layout()
    fig.savefig(OUT / "shelf-review.png", dpi=100)

    t = shelf.to_trimesh(test_fit())
    t.export(OUT / "shelf-test-fit.stl")
    print("test fit", t.extents.round(1), f"{t.volume / 1000:.0f} cm3")


def test_fit():
    """Short end-slices of an L piece and a middle (near the seam), to check the dovetail and plug fit."""
    from manifold3d import Manifold
    clip_l = Manifold.cube((60, 30, 40)).translate((shelf.L_SPAN - 58, shelf.HALF_DEPTH - 30, shelf.HEIGHT - 38))
    l = (shelf.l_piece() ^ clip_l).rotate((90, 0, 0))
    clip_m = Manifold.cube((40, 30, 40)).translate((shelf.L_SPAN - 12, shelf.HALF_DEPTH - 30, shelf.HEIGHT - 38))
    m = (shelf.mid_piece() ^ clip_m).rotate((180, 0, 0))
    out = []
    for part, dx in ((l, 0.0), (m, 75.0)):
        b = part.bounding_box()
        out.append(part.translate((dx - b[0], -b[1], -b[2])))
    plug = shelf.plug_print().translate((130.0, 0, 0))
    return out[0] + out[1] + plug


if __name__ == "__main__":
    main()

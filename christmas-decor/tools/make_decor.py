"""Write one STL per decoration to ../out, plus a review render."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from decor import build_all, to_trimesh

OUT = Path(__file__).resolve().parents[1] / "out"


def main():
    OUT.mkdir(exist_ok=True)
    pieces = build_all()
    fig = plt.figure(figsize=(4 * len(pieces), 5))
    for i, (name, m) in enumerate(pieces.items(), 1):
        t = to_trimesh(m)
        assert t.is_watertight, name
        t.export(OUT / f"{name}.stl")
        ax = fig.add_subplot(1, len(pieces), i, projection="3d")
        ax.plot_trisurf(t.vertices[:, 0], t.vertices[:, 1], t.faces, t.vertices[:, 2],
                        color="#f4f4f4", edgecolor="#9aa7b4", linewidth=0.1, shade=True)
        lo, hi = t.bounds
        r = (hi - lo).max() / 2
        c = (hi + lo) / 2
        ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
        ax.set_box_aspect((1, 1, 1)); ax.axis("off"); ax.view_init(18, 35)
        ax.set_title(f"{name}\n{(hi-lo).round(0).astype(int).tolist()} mm")
    fig.tight_layout()
    fig.savefig(OUT / "decor-review.png", dpi=100)
    print("wrote", len(pieces), "pieces to", OUT)


if __name__ == "__main__":
    main()

"""Write one STL per name to ../out, plus a review render of all flakes."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

from snowflake import NAMES, build_flake, flake_outline, name_outline, to_trimesh

OUT = Path(__file__).resolve().parents[1] / "out"


def main():
    OUT.mkdir(exist_ok=True)
    cols = 3
    rows = -(-len(NAMES) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4 * cols, 4.25 * rows))
    for name, ax in zip(NAMES, axes.flat):
        to_trimesh(build_flake(name)).export(OUT / f"flake-{name.lower()}.stl")
        for poly in flake_outline(name).to_polygons():
            ax.add_patch(Polygon(poly, closed=True, fc="#dfe6ee", ec="#56677a", lw=0.6))
        for poly in name_outline(name).to_polygons():
            ax.add_patch(Polygon(poly, closed=True, fc="#ffffff", ec="#22303f", lw=0.8))
        ax.set_xlim(-37, 37); ax.set_ylim(-37, 37); ax.set_aspect("equal"); ax.axis("off")
        ax.set_title(name)
    fig.tight_layout()
    fig.savefig(OUT / "flakes-review.png", dpi=110)
    print("wrote", len(NAMES), "flakes to", OUT)


if __name__ == "__main__":
    main()

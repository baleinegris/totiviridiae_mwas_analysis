"""Draw the pipeline funnel in outputs/<dataset>/pipeline_funnel.csv as a Sankey style flow diagram.

One panel per unit, because the pipeline changes what it is counting along the way: findings become candidate
pairs, pairs become the clusters they group into, and the significance filters then run on clusters. Each panel
has its own linear scale, so band thickness is comparable within a panel but not across panels.

The surviving flow runs along the bottom of each panel and everything dropped peels off upwards, labelled with
how much went and why.

usage: python plot_pipeline_funnel.py [--dataset NAME] [--funnel PATH] [--out PATH]
"""

import argparse
import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon

# dataset.py lives one folder up, in scripts/
sys.path.append(str(Path(__file__).resolve().parents[1]))
from dataset import add_dataset_argument, from_args  # noqa: E402

FIGURES_DIR = Path(__file__).resolve().parent / "figures"

INK = "#52514e"
GRID = "#eeeeea"
KEPT = "#2a78d6"
FINAL = "#1baf7a"
DROPPED = "#a9a8a3"

# the panels, as a title, the name of what enters, and the steps of outputs/pipeline_funnel.csv to draw. Each
# panel is rescaled to what enters it, so the last few filters stay visible after the pipeline has shed 99% of
# its clusters. Step 3 is the entry to the pairs panel rather than a filter, and step 9, parsing the cluster
# hypotheses, annotates clusters rather than filtering them, so neither is drawn as a transition
PANELS = [
    ("Findings", "Raw MWAS findings", [1, 2, 7]),
    ("Candidate pairs", "Candidate pairs from embedding", [4, 5, 6]),
    ("Clusters", "Clusters from Leiden", [8, 10, 11, 12]),
    ("Significance filters", "Clusters passing FDR", [13, 14, 15]),
]

# width of the narrowing between two steps, as a fraction of the gap, the rest is drawn flat
TRANSITION = 0.55


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = {}
        for row in csv.DictReader(f):
            for key in ("step", "n_in", "n_kept", "n_dropped"):
                row[key] = int(row[key])
            rows[row["step"]] = row
    return rows


def smoothstep(t):
    """Ease between two heights so the bands read as flows rather than wedges."""
    return t * t * (3 - 2 * t)


def wrap(text, width=26):
    words, lines, line = text.split(), [], ""
    for word in words:
        if len(line) + len(word) + 1 > width and line:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    return "\n".join(lines)


def slot_label(ax, x, count, name):
    """The count at a slot boundary, with the name of what that count is underneath."""
    ax.annotate(f"{count:,}", xy=(x, 0), xytext=(0, -7), textcoords="offset points",
                ha="center", va="top", fontsize=8.5, color=INK, fontweight="bold")
    ax.annotate(wrap(name, 22), xy=(x, 0), xytext=(0, -20), textcoords="offset points",
                ha="center", va="top", fontsize=7.5, color=INK, linespacing=1.3)


def draw_panel(ax, title, entry_name, steps, rows, is_last_panel=False):
    entries = [rows[step] for step in steps]
    scale = max(entry["n_in"] for entry in entries)

    # one x slot per step, plus a final slot for what comes out of the last one
    n_slots = len(entries) + 1
    xs = np.arange(n_slots, dtype=float)

    for i, entry in enumerate(entries):
        x0, x1 = xs[i], xs[i + 1]
        h_in = entry["n_in"] / scale
        h_kept = entry["n_kept"] / scale

        # the surviving flow, flat then easing down to the next height
        start = x0 + (1 - TRANSITION) / 2
        end = x1 - (1 - TRANSITION) / 2
        t = np.linspace(0, 1, 60)
        curve_x = np.concatenate([[x0], start + t * (end - start), [x1]])
        curve_y = np.concatenate([[h_in], h_in + (h_kept - h_in) * smoothstep(t), [h_kept]])

        color = FINAL if is_last_panel and i == len(entries) - 1 else KEPT
        ax.fill_between(curve_x, 0, curve_y, color=color, alpha=0.9, linewidth=0, zorder=2)

        # everything dropped at this step, peeling off above the surviving flow
        if entry["n_dropped"]:
            ax.fill_between(curve_x, curve_y, h_in, color=DROPPED, alpha=0.55, linewidth=0, zorder=2)
            ax.add_patch(Polygon([[x1, h_kept], [x1, h_in]], closed=False, edgecolor="white", linewidth=1.5, zorder=3))
            ax.annotate(
                f"−{entry['n_dropped']:,}\n{wrap(entry['dropped_label'])}",
                xy=((x0 + x1) / 2, h_in),
                xytext=(0, 6),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
                color=INK,
                linespacing=1.3,
            )

        # stage names what survives the step, so it labels the slot on the right of the band
        slot_label(ax, x1, entry["n_kept"], entry["stage"])

    # what entered the panel, named by the panel rather than by a step
    slot_label(ax, xs[0], entries[0]["n_in"], entry_name)

    ax.set_title(f"{title}   ", loc="left", fontsize=11, color=INK, fontweight="bold")
    ax.set_xlim(-0.35, n_slots - 1 + 0.35)
    ax.set_ylim(-0.02, 1.85)
    ax.axis("off")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dataset_argument(parser)
    parser.add_argument("--funnel", type=Path, default=None, help="the funnel CSV to read, by default the dataset's")
    parser.add_argument("--out", type=Path, default=None, help="where to write the figure")
    args = parser.parse_args()

    dataset = from_args(args)
    # one figure per family, so a second family does not overwrite the first
    funnel = args.funnel or dataset.funnel_path
    out = args.out or FIGURES_DIR / f"pipeline_funnel_{dataset}.png"

    rows = load(funnel)
    missing = [step for _, _, steps in PANELS for step in steps if step not in rows]
    if missing:
        raise SystemExit(f"{funnel} has no rows for steps {missing}, "
                         f"run scripts/pipeline_funnel.py --dataset {dataset} first")

    fig, axes = plt.subplots(len(PANELS), 1, figsize=(13, 12))
    for i, (ax, (title, entry_name, steps)) in enumerate(zip(axes, PANELS)):
        draw_panel(ax, title, entry_name, steps, rows, is_last_panel=i == len(PANELS) - 1)

    first, last = rows[PANELS[0][2][0]], rows[PANELS[-1][2][-1]]
    fig.suptitle(
        f"From {first['n_in']:,} MWAS findings to {last['n_kept']:,} significant clusters",
        x=0.012, y=0.985, ha="left", fontsize=15, color="#1d1c1a",
    )
    fig.text(
        0.012, 0.952,
        "Each panel is rescaled to what enters it, and counts a different thing: findings, then the pairs "
        "they are compared in, then the clusters those pairs build.",
        ha="left", fontsize=9.5, color=INK,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

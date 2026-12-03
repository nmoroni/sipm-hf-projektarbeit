#!/usr/bin/env python3
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import uproot

HISTOGRAM_PATH = "Histograms/TEST/TEST_RawToTAllChannels"
TOT_MIN, TOT_MAX = 0.0, 100.0

parser = argparse.ArgumentParser()
parser.add_argument("root_file", type=Path)
parser.add_argument("--channels", type=int, nargs="+", default=[1, 16, 18, 32])
parser.add_argument("--full-range", action="store_true",
                    help="start with the x axis at 0-100 instead of zoomed to the data")
parser.add_argument("--save", action="store_true",
                    help="also save a PNG of each channel next to the ROOT file")
args = parser.parse_args()

with uproot.open(args.root_file) as f:
    counts, x_edges, y_edges = f[HISTOGRAM_PATH].to_numpy(flow=False)

y_centers = (y_edges[:-1] + y_edges[1:]) / 2
sel = np.flatnonzero((y_centers >= TOT_MIN) & (y_centers <= TOT_MAX))
first, last = sel[0], sel[-1] + 1
tot_edges = y_edges[first:last + 1]
tot_counts = counts[:, first:last]

for channel in args.channels:
    x_bin = int(np.searchsorted(x_edges, channel, side="right") - 1)
    if x_bin < 0 or x_bin >= len(x_edges) - 1:
        print(f"Channel {channel}: outside X axis, skipped")
        continue
    proj = tot_counts[x_bin, :]
    print(f"Channel {channel}: X bin {x_bin + 1}, "
          f"edges [{x_edges[x_bin]:g}, {x_edges[x_bin + 1]:g}), "
          f"entries = {proj.sum():g}")

    fig, ax = plt.subplots(figsize=(9, 6))
    ax.stairs(proj, tot_edges, linewidth=1.5)
    ax.set(title=f"Channel {channel} - {args.root_file.parent.name}",
           xlabel="ToT", ylabel="Counts")
    ax.grid(alpha=0.25)

    nz = np.flatnonzero(proj > 0)
    if args.full_range or nz.size == 0:
        ax.set_xlim(TOT_MIN, TOT_MAX)
    else:
        pad = 0.1 * (tot_edges[nz[-1] + 1] - tot_edges[nz[0]]) + 1
        ax.set_xlim(max(TOT_MIN, tot_edges[nz[0]] - pad),
                    min(TOT_MAX, tot_edges[nz[-1] + 1] + pad))
    fig.tight_layout()

    if args.save:
        out = args.root_file.parent / "plots" / f"tot_ch{channel}.png"
        out.parent.mkdir(exist_ok=True)
        fig.savefig(out, dpi=160)

plt.show()

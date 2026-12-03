#!/usr/bin/env python3
"""Plot a 2D channel-vs-ToT histogram and four single-channel projections.

Usage:
    python plot_tot.py path/to/batch_0.root
    python plot_tot.py path/to/batch_0.root --output-dir plots
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import uproot

HISTOGRAM_PATH = "Histograms/TEST/TEST_RawToTAllChannels"
CHANNELS = (1, 16, 18, 32)
TOT_MIN, TOT_MAX = 0.0, 100.0


def find_channel_bin(x_edges, channel):
    """Return the X-bin index containing a channel number (one bin only)."""
    index = int(np.searchsorted(x_edges, channel, side="right") - 1)
    if index < 0 or index >= len(x_edges) - 1:
        raise ValueError(f"Channel {channel} is outside the X-axis range.")
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root_file", type=Path, help="Input batch_0.root file")
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="Where to save PNGs (default: plots/ beside input file)")
    args = parser.parse_args()

    output_dir = args.output_dir or args.root_file.parent / "plots"
    output_dir.mkdir(parents=True, exist_ok=True)

    # A TH2 histogram has two axes. uproot returns:
    # counts.shape == (number_of_X_bins, number_of_Y_bins).
    # flow=False excludes underflow and overflow bins.
    with uproot.open(args.root_file) as root_file:
        histogram = root_file[HISTOGRAM_PATH]
        counts, x_edges, y_edges = histogram.to_numpy(flow=False)

    if counts.ndim != 2:
        raise ValueError("Expected a 2D histogram (TH2).")

    # Select only the Y bins whose centers lie between 0 and 100.
    # This preserves the original histogram bins and their counts.
    y_centers = (y_edges[:-1] + y_edges[1:]) / 2
    selected = np.flatnonzero((y_centers >= TOT_MIN) & (y_centers <= TOT_MAX))
    if selected.size == 0:
        raise ValueError("No ToT bins found between 0 and 100.")
    first, last = selected[0], selected[-1] + 1
    tot_edges = y_edges[first:last + 1]
    tot_counts = counts[:, first:last]

    # Figure 1: original 2D histogram.
    fig, ax = plt.subplots(figsize=(10, 6))
    image = ax.pcolormesh(x_edges, tot_edges, tot_counts.T,
                          shading="flat", cmap="viridis")
    fig.colorbar(image, ax=ax, label="Counts")
    ax.set(xlabel="Channel", ylabel="ToT", title="Raw ToT — all channels")
    ax.set_ylim(TOT_MIN, TOT_MAX)
    fig.tight_layout()
    two_d_path = output_dir / "tot_2d.png"
    fig.savefig(two_d_path, dpi=160)
    plt.close(fig)
    print(f"Saved: {two_d_path}")

    # Figure 2: four Y projections, one X bin per channel.
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex=True)
    for channel, ax in zip(CHANNELS, axes.flat):
        x_bin = find_channel_bin(x_edges, channel)
        projection = tot_counts[x_bin, :]  # one X bin; all selected Y bins
        print(f"Channel {channel}: X bin {x_bin + 1}, "
              f"edges [{x_edges[x_bin]:g}, {x_edges[x_bin + 1]:g}), "
              f"entries in shown ToT range = {projection.sum():g}")
        ax.stairs(projection, tot_edges, linewidth=1.5)
        ax.set(title=f"Channel {channel}", xlabel="ToT", ylabel="Counts",
               xlim=(TOT_MIN, TOT_MAX))
        ax.grid(alpha=0.25)

    fig.suptitle("Raw ToT — single-channel Y projections")
    fig.tight_layout()
    projections_path = output_dir / "tot_projections.png"
    fig.savefig(projections_path, dpi=160)
    plt.close(fig)
    print(f"Saved: {projections_path}")


if __name__ == "__main__":
    main()

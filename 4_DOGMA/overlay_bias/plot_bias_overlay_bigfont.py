import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import uproot

RESULTS = Path(__file__).resolve().parent.parent / "results"
RUNS = {
    "34.5 V": "thresh1000_ene_0fast_34_5V_trgch1ene_28_08_26_board1_3_dark_counts_0000",
    "40 V": "thresh1000_ene_0fast_40V_trgch1ene_31_08_26_board1_3_dark_counts_0000",
}
COLOURS = {"34.5 V": "#6C93B8", "40 V": "#1F3864"}
HIST_PATH = "Histograms/TEST/TEST_RawToTAllChannels"
CHANNEL = 16
TOT_RANGE = (0.0, 6.0)
REBIN = 4
OUTPUT = Path(__file__).resolve().parent / f"dogma_bias_overlay_ch{CHANNEL}_bigfont.png"
FIGSIZE = (4.2, 3.2)
FONTSIZE = 10


def load(run, channel):
    h = uproot.open(RESULTS / run / "batch_0.root")[HIST_PATH]
    counts, xe, ye = h.to_numpy(flow=False)
    xb = np.searchsorted(xe, channel, side="right") - 1
    y = counts[xb].astype(float)
    n = (len(y) // REBIN) * REBIN
    y = y[:n].reshape(-1, REBIN).sum(axis=1)
    edges = ye[: n + 1 : REBIN]
    centres = 0.5 * (edges[1:] + edges[:-1])
    m = (centres >= TOT_RANGE[0]) & (centres <= TOT_RANGE[1])
    y = y[m]
    edges = edges[np.r_[m, False] | np.r_[False, m]]
    return edges, y / y.sum()


def main():
    plt.rcParams.update({"font.size": FONTSIZE, "axes.labelsize": FONTSIZE + 1, "xtick.labelsize": FONTSIZE, "ytick.labelsize": FONTSIZE, "legend.fontsize": FONTSIZE, "legend.title_fontsize": FONTSIZE})
    p = argparse.ArgumentParser()
    p.add_argument("--channel", type=int, default=CHANNEL)
    p.add_argument("--output", type=Path, default=None)
    a = p.parse_args()
    out = a.output or OUTPUT.with_name(f"dogma_bias_overlay_ch{a.channel}_bigfont.png")

    fig, ax = plt.subplots(figsize=FIGSIZE)
    for label, run in RUNS.items():
        edges, y = load(run, a.channel)
        ax.stairs(y, edges, color=COLOURS[label], lw=1.4, label=label)
    ax.set_xlim(*TOT_RANGE)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("ToT (ns)")
    ax.set_ylabel("Normalised counts")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, title=f"Ch {a.channel}, bias")
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print(out)


if __name__ == "__main__":
    main()

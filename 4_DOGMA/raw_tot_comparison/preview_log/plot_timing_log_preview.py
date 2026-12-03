import sys
from pathlib import Path

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plot_raw_tot_comparison import CHANNELS, PRIMARY, RUNS, spectrum

CHANNEL_LIST = (18, 16)
TOT_RANGE = (0, 30)
REBIN = 4
FIGSIZE = (4.2, 3.0)
OUTDIR = Path(__file__).resolve().parent

for ch in CHANNEL_LIST:
    edges, y = spectrum(RUNS["source"], ch, REBIN)
    m = (edges[:-1] >= TOT_RANGE[0]) & (edges[1:] <= TOT_RANGE[1])
    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.stairs(y[m], edges[:-1][m].tolist() + [edges[1:][m][-1]], color=PRIMARY, lw=0.8)
    ax.set_yscale("log")
    ax.set_xlim(*TOT_RANGE)
    ax.set_ylim(0.8, None)
    ax.set_xlabel("ToT (ns)")
    ax.set_ylabel(f"Counts / {edges[1] - edges[0]:.2f} ns")
    ax.spines[["top", "right"]].set_visible(False)
    kind, board = CHANNELS[ch]
    ax.text(0.97, 0.95, f"{board}, ch {ch} ({kind})\nsource", transform=ax.transAxes,
            ha="right", va="top", fontsize=9, color=PRIMARY)
    fig.tight_layout()
    fig.savefig(OUTDIR / f"dogma_timing_log_source_ch{ch}.png", dpi=300)
    plt.close(fig)
    print(f"dogma_timing_log_source_ch{ch}.png")

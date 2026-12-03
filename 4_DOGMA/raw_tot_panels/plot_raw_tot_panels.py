from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import uproot

RESULTS = Path(__file__).resolve().parent.parent / "results"
OUTDIR = Path(__file__).resolve().parent
HIST_PATH = "Histograms/TEST/TEST_RawToTAllChannels"
SOURCE_RUN = "thresh1000_ene_0fast_34_5V_trgch1ene_27_08_26_board1_3_source_0000"
DARK_RUN = "thresh1000_ene_0fast_34_5V_trgch1ene_28_08_26_board1_3_dark_counts_0000"
CHANNEL_NAMES = {1: "energy", 18: "timing", 32: "energy", 16: "timing"}
PRIMARY = "#1F3864"
SECONDARY = "#6C93B8"
FIGSIZE = (4.2, 3.0)
PANELS = [
    dict(name="dogma_raw_ch1_source_full", run=SOURCE_RUN, ch=1, rng=(0, 80), rebin=20, label="source"),
    dict(name="dogma_raw_ch1_source_zoom", run=SOURCE_RUN, ch=1, rng=(2, 20), rebin=4, label="source"),
    dict(name="dogma_raw_ch16_source_zoom", run=SOURCE_RUN, ch=16, rng=(6, 28), rebin=4, label="source", loc="left"),
    dict(name="dogma_raw_ch18_dark", run=DARK_RUN, ch=18, rng=(0, 4), rebin=4, label="no source"),
    dict(name="dogma_raw_ch16_dark", run=DARK_RUN, ch=16, rng=(0, 6), rebin=4, label="no source"),
    dict(name="dogma_raw_ch32_dark", run=DARK_RUN, ch=32, rng=(0, 6), rebin=4, label="no source"),
]

_cache = {}


def spectrum(run, ch, rebin):
    if run not in _cache:
        _cache[run] = uproot.open(RESULTS / run / "batch_0.root")[HIST_PATH].to_numpy(flow=False)
    counts, xe, ye = _cache[run]
    y = counts[np.searchsorted(xe, ch, side="right") - 1].astype(float)
    n = (len(y) // rebin) * rebin
    return ye[: n + 1 : rebin], y[:n].reshape(-1, rebin).sum(axis=1)


def plot_panel(p):
    edges, y = spectrum(p["run"], p["ch"], p["rebin"])
    lo, hi = p["rng"]
    m = (edges[:-1] >= lo) & (edges[1:] <= hi)
    i0, i1 = np.argmax(m), len(m) - np.argmax(m[::-1])
    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.stairs(y[i0:i1], edges[i0 : i1 + 1], color=PRIMARY, lw=1.0, fill=True, alpha=0.25)
    ax.stairs(y[i0:i1], edges[i0 : i1 + 1], color=PRIMARY, lw=1.0)
    ax.set_xlim(lo, hi)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("ToT (ns)")
    ax.set_ylabel(f"Counts / {edges[1] - edges[0]:.2f} ns")
    ax.spines[["top", "right"]].set_visible(False)
    left = p.get("loc") == "left"
    ax.text(0.03 if left else 0.97, 0.95, f"Ch {p['ch']} ({CHANNEL_NAMES[p['ch']]}), {p['label']}",
            transform=ax.transAxes, ha="left" if left else "right", va="top", fontsize=9, color=PRIMARY)
    fig.tight_layout()
    out = OUTDIR / f"{p['name']}.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(out.name)


if __name__ == "__main__":
    for p in PANELS:
        plot_panel(p)

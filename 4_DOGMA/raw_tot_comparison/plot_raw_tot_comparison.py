from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import uproot

RESULTS = Path(__file__).resolve().parent.parent / "results"
OUTDIR = Path(__file__).resolve().parent
HIST_PATH = "Histograms/TEST/TEST_RawToTAllChannels"
RUNS = {
    "source": "thresh1000_ene_0fast_34_5V_trgch1ene_27_08_26_board1_3_source_0000",
    "dark": "thresh1000_ene_0fast_34_5V_trgch1ene_28_08_26_board1_3_dark_counts_0000",
}
CHANNELS = {
    1: ("energy", "Board II"),
    32: ("energy", "Board III"),
    18: ("timing", "Board II"),
    16: ("timing", "Board III"),
}
VIEWS = {
    "energy_full": dict(channels=(1, 32), rng=(0, 80), rebin=20),
    "energy_zoom": dict(channels=(1, 32), rng=(2, 20), rebin=4),
    "energy_low": dict(channels=(1, 32), rng=(0, 6), rebin=4),
    "timing_full": dict(channels=(18, 16), rng=(0, 30), rebin=4),
    "timing_low": dict(channels=(18, 16), rng=(0, 6), rebin=4),
    "timing_tail": dict(channels=(16,), rng=(6, 28), rebin=4, runs=("source",), loc="left"),
}
PRIMARY = "#1F3864"
FIGSIZE = (4.2, 3.0)

_cache = {}


def spectrum(run, ch, rebin):
    if run not in _cache:
        _cache[run] = uproot.open(RESULTS / run / "batch_0.root")[HIST_PATH].to_numpy(flow=False)
    counts, xe, ye = _cache[run]
    y = counts[np.searchsorted(xe, ch, side="right") - 1].astype(float)
    n = (len(y) // rebin) * rebin
    return ye[: n + 1 : rebin], y[:n].reshape(-1, rebin).sum(axis=1)


def plot(run_key, ch, view_key, view):
    edges, y = spectrum(RUNS[run_key], ch, view["rebin"])
    lo, hi = view["rng"]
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
    kind, board = CHANNELS[ch]
    label = "source" if run_key == "source" else "no source"
    left = view.get("loc") == "left"
    ax.text(0.03 if left else 0.97, 0.95, f"{board}, ch {ch} ({kind})\n{label}", transform=ax.transAxes,
            ha="left" if left else "right", va="top", fontsize=9, color=PRIMARY)
    fig.tight_layout()
    out = OUTDIR / f"dogma_{view_key}_{run_key}_ch{ch}.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


if __name__ == "__main__":
    for view_key, view in VIEWS.items():
        for run_key in view.get("runs", RUNS):
            for ch in view["channels"]:
                print(plot(run_key, ch, view_key, view).name)

import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import os
import re
import glob
from scipy.optimize import curve_fit
from scipy.ndimage import gaussian_filter1d


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "511_kev_events")

FIRST_BOARD_IS_CH1 = False
SHOW_PLOTS = False

V_INDEX = 0

CH3_INDEX = 2
CH4_INDEX = 3

BIN_WIDTH_MV = 0.4
SMOOTH_SIGMA = 1.0
SEARCH_FRAC = 0.3
FIT_WINDOW_FRAC = 0.3
N_SIGMA_GATE = 2.0

OVERRIDES = {
    "HG_40V_II_IV": {"CH4": {"fit_window_frac": 0.15, "n_sigma_gate": 1.5}},
    "LG_40V_II_IV": {"CH4": {"fit_window_frac": 0.15, "n_sigma_gate": 1.5}},
    "HG_40V_IV_III": {"CH3": {"fit_window_frac": 0.15, "n_sigma_gate": 1.5}},
    "LG_40V_IV_III": {"CH3": {"fit_window_frac": 0.15, "n_sigma_gate": 1.5}},
}

FILENAME_PATTERN = re.compile(
    r"CTR_SiPM_(?P<gain>High|Low)_Gain_(?P<v1>\d+)-(?P<v2>\d+)V_(?P<cts>\d+)cts_"
    r"(?P<b1>II|III|IV)_(?P<b2>II|III|IV)\.npz$", re.IGNORECASE)

def parse_filename(path):
    m = FILENAME_PATTERN.search(os.path.basename(path))
    if m is None:
        return None
    gain_word = m.group("gain").capitalize()
    b1, b2 = m.group("b1").upper(), m.group("b2").upper()
    board_lh, board_rh = (b1, b2) if FIRST_BOARD_IS_CH1 else (b2, b1)
    v1, v2 = m.group("v1"), m.group("v2")
    return {"gain": f"{gain_word} Gain", "gain_short": "HG" if gain_word == "High" else "LG",
            "voltage": v1 if v1 == v2 else f"{v1}-{v2}", "b1": b1, "b2": b2,
            "board_lh": f"Board {board_lh}", "board_rh": f"Board {board_rh}"}

def baseline_subtract(signal, n_baseline=100):
    return signal - np.mean(signal[:n_baseline])

def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu)**2 / (2 * sigma**2))

def compute_energy(amplitude, v_index, ch_index, n_baseline=100):
    n_events = amplitude.shape[1]
    energies = np.empty(n_events)
    for event in range(n_events):
        ch = baseline_subtract(amplitude[v_index, event, :, ch_index], n_baseline)
        energies[event] = -np.min(ch)
    return energies

def find_photopeak(energy, bin_width_mv=BIN_WIDTH_MV, smooth_sigma=SMOOTH_SIGMA,
                   search_frac=SEARCH_FRAC, fit_window_frac=FIT_WINDOW_FRAC,
                   search_range=None, manual_gate=None, n_sigma_gate=N_SIGMA_GATE):

    bin_width_v = bin_width_mv * 1e-3

    edges = np.arange(energy.min(), energy.max() + bin_width_v, bin_width_v)

    counts, edges = np.histogram(energy, bins=edges)
    centers = (edges[:-1] + edges[1:]) / 2
    smoothed = gaussian_filter1d(counts.astype(float), sigma=smooth_sigma)

    if search_range is not None:
        search_mask = (centers >= search_range[0]) & (centers <= search_range[1])

    else:
        search_mask = centers > search_frac * centers.max()

    if not np.any(search_mask):
        raise RuntimeError("Search region is empty")

    search_indices = np.where(search_mask)[0]
    peak_idx = search_indices[np.argmax(smoothed[search_mask])]
    peak_pos = centers[peak_idx]

    window = fit_window_frac * peak_pos
    fit_mask = (centers > peak_pos - window) & (centers < peak_pos + window)

    fit_x = centers[fit_mask]
    fit_y = counts[fit_mask]

    p0 = [np.max(fit_y), peak_pos, window / 2]
    params, _ = curve_fit(gaussian, fit_x, fit_y, p0=p0, bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf]))

    A, mu, sigma = params

    return {"mu": mu, "sigma": sigma, "centers": centers, "counts": counts, "params": params,
            "fit_x": fit_x, "manual_gate": manual_gate, "n_sigma": n_sigma_gate}

def get_gate(result):
    if result["manual_gate"] is not None:
        return result["manual_gate"][0], result["manual_gate"][1]
    return (result["mu"] - result["n_sigma"] * result["sigma"], result["mu"] + result["n_sigma"] * result["sigma"])

def plot_photopeak(ax, result, label):

    ax.hist(result["centers"], bins=len(result["centers"]), weights=result["counts"], alpha=0.5, label="Energy spectrum")

    x = np.linspace(result["centers"].min(), result["centers"].max(), 800)

    ax.plot(x, gaussian(x, *result["params"]), linewidth=2, label="Gaussian fit")

    mu = result["mu"]
    gate_low, gate_high = get_gate(result)
    gate_label = "manual gate" if result["manual_gate"] is not None else f"±{result['n_sigma']:g}σ gate"

    #ax.axvspan(result["fit_x"].min(), result["fit_x"].max(), color="g", alpha=0.08, label="fit window")
    ax.axvline(mu, linestyle="--", color="k", label=f"μ = {mu:.3f} V")
    ax.axvline(gate_low, linestyle=":", color="r", label=gate_label)
    ax.axvline(gate_high, linestyle=":", color="r")
    ax.set_xlabel("Pulse height [V]")
    ax.set_ylabel("Counts")
    ax.set_title(label)
    ax.grid(alpha=0.3)
    ax.legend()

def process_file(filename, info):
    suffix = f"{info['gain_short']}_{info['voltage']}V_{info['b1']}_{info['b2']}"

    gates_path = os.path.join(OUT_DIR, f"photopeak_gates_{suffix}.npz")
    plot_path = os.path.join(OUT_DIR, f"photopeak_spectra_{suffix}.png")

    measurement_label = f"{info['gain']} — {info['voltage']} V — {info['board_lh']} vs {info['board_rh']}"

    print(f"Measurement: {measurement_label}")
    print(f"Data file  : {os.path.basename(filename)}")

    data = np.load(filename, allow_pickle=True)
    amplitude = data["amplitude"]

    print("amplitude shape:", amplitude.shape)

    energy_CH3 = compute_energy(amplitude, V_INDEX, CH3_INDEX)
    energy_CH4 = compute_energy(amplitude, V_INDEX, CH4_INDEX)

    key = suffix
    overrides = OVERRIDES.get(key, {})

    print(f"Override key: {key}" + (f"  (overrides active for: {', '.join(overrides)})" if overrides else ""))

    result3 = find_photopeak(energy_CH3, **overrides.get("CH3", {}))
    result4 = find_photopeak(energy_CH4, **overrides.get("CH4", {}))

    print("CH3 photopeak: mu = {:.4f} V, sigma = {:.4f} V".format(result3["mu"], result3["sigma"]))
    print("CH4 photopeak: mu = {:.4f} V, sigma = {:.4f} V".format(result4["mu"], result4["sigma"]))

    gate3_low, gate3_high = get_gate(result3)
    gate4_low, gate4_high = get_gate(result4)

    print(f"CH3 gate ({result3['n_sigma']:g} sigma): [{gate3_low:.4f}, {gate3_high:.4f}] V")
    print(f"CH4 gate ({result4['n_sigma']:g} sigma): [{gate4_low:.4f}, {gate4_high:.4f}] V")

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))

    plot_photopeak(axes[0], result3, f"CH3 — {info['board_lh']}")
    plot_photopeak(axes[1], result4, f"CH4 — {info['board_rh']}")

    fig.suptitle(measurement_label)
    fig.tight_layout()
    fig.savefig(plot_path, dpi=300)
    if SHOW_PLOTS:
        plt.show()
    plt.close(fig)

    np.savez(gates_path, mu3=result3["mu"], sigma3=result3["sigma"], gate3_low=gate3_low, gate3_high=gate3_high,
             mu4=result4["mu"], sigma4=result4["sigma"], gate4_low=gate4_low, gate4_high=gate4_high)

    print(f"Gates saved to   : {gates_path}")
    print(f"Spectra saved to : {plot_path}")


if not SHOW_PLOTS:
    matplotlib.use("Agg")


os.makedirs(OUT_DIR, exist_ok=True)

files = sorted(glob.glob(os.path.join(DATA_DIR, "*.npz")))

print(f"Found {len(files)} .npz files in {DATA_DIR}")

n_done = 0
failed = []


for filename in files:
    info = parse_filename(filename)

    if info is None:
        print(f"\nfilename does not match pattern: {os.path.basename(filename)}")
        continue
    print("\n" + "=" * 70)

    try:
        process_file(filename, info)
        n_done += 1

    except Exception as e:
        print(f"FAILED: {e}")
        failed.append((os.path.basename(filename), str(e)))

print(f"\nProcessed {n_done} files.")
if failed:
    print("Failed files:")
    for name, err in failed:
        print(f"  {name}: {err}")
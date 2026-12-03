import os
import re
import glob
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

INPUT_FOLDER = "1_SPTR/data"
OUTPUT_FOLDER = "1_SPTR/1pe_windows"
PLOT = True  

def parse_dataset_info(filepath):

    name = os.path.basename(filepath).lower()
    tokens = re.split(r"[_\-.']+", name)

    if "defocused" in tokens:
        focus = "defocused"
    elif "focused" in tokens:
        focus = "focused"
    else:
        focus = "unknown"

    if "hg" in tokens or ("high" in tokens and "gain" in tokens):
        gain = "high"
    elif "lg" in tokens or ("low" in tokens and "gain" in tokens):
        gain = "low"
    else:
        gain = "unknown"

    return focus, gain


def baseline_subtract(signal, n_baseline=100):
    return signal - np.mean(signal[:n_baseline])


def get_amplitudes(waveform, v_index):
    amps = np.empty(waveform.shape[1])
    for event in range(waveform.shape[1]):
        sipm = baseline_subtract(waveform[v_index, event, :, 1, 0])
        amps[event] = np.max(sipm)
    return amps


def gaussian(x, a, mu, sigma):
    return a * np.exp(-(x - mu) ** 2 / (2 * sigma ** 2))


def find_clusters(counts, threshold):
 
    above = counts > threshold
    clusters = []
    start = None
    for i, val in enumerate(above):
        if val and start is None:
            start = i
        elif not val and start is not None:
            clusters.append((start, i - 1))
            start = None
    if start is not None:
        clusters.append((start, len(above) - 1))
    return clusters


def find_1pe_window(
    amplitudes,
    bins=100,
    pedestal_min_counts=10,
    pe1_min_counts=10,
    n_sigma=2,
    plot=False,
    title="",
    verbose=True,
):
    counts, edges = np.histogram(amplitudes, bins=bins)
    centers = 0.5 * (edges[:-1] + edges[1:])

    pedestal_clusters = find_clusters(counts, pedestal_min_counts)
    if not pedestal_clusters:
        raise RuntimeError(f"No cluster found (pedestal)")
    ped_start, ped_end = pedestal_clusters[0]

    if verbose:
        print(f"pedestal: amplitude [{centers[ped_start]:.4f}, {centers[ped_end]:.4f}] V")

    pe1_clusters = [(s, e) for (s, e) in find_clusters(counts, pe1_min_counts) if s > ped_end]
    if not pe1_clusters:
        raise RuntimeError(f"No cluster was found after pedestal")
    pe1_start, pe1_end = pe1_clusters[0]

    if verbose:
        print(f"1 p.e.: amplitude [{centers[pe1_start]:.4f}, {centers[pe1_end]:.4f}] V")

    x = centers[pe1_start:pe1_end + 1]
    y = counts[pe1_start:pe1_end + 1]
    peak_local_idx = np.argmax(y)
    p0 = [y[peak_local_idx], x[peak_local_idx], (x[-1] - x[0]) / 4 if len(x) > 1 else 0.01]
    popt, _ = curve_fit(gaussian, x, y, p0=p0, maxfev=5000)
    a_pe1, mu_pe1, sigma_pe1 = popt
    sigma_pe1 = abs(sigma_pe1)

    low = mu_pe1 - n_sigma * sigma_pe1
    high = mu_pe1 + n_sigma * sigma_pe1

    if verbose:
        print(f"1 p.e. fit: mu={mu_pe1:.4f} V, sigma={sigma_pe1:.4f} V, {n_sigma}-sigma window [{low:.4f}, {high:.4f}] V")

    if plot:
        plt.figure(figsize=(8, 5))
        plt.hist(amplitudes, bins=bins, alpha=0.7, label="All events")
        xf = np.linspace(centers[0], centers[-1], 1000)
        plt.plot(xf, gaussian(xf, *popt), "g--", label="1 p.e. fit")
        plt.axvline(low, color="red", linewidth=1.2, label=f"{n_sigma}-sigma window")
        plt.axvline(high, color="red", linewidth=1.2)
        #plt.axvspan(centers[ped_start], centers[ped_end], color="black", alpha=0.15, label="Pedestal cluster")
        plt.xlabel("SiPM pulse amplitude [V]")
        plt.ylabel("Counts #")
        plt.title(title)
        plt.grid()
        plt.legend()
        plt.show()

    return low, high, mu_pe1


def process_file(filepath, output_folder, plot=True):
    focus, gain = parse_dataset_info(filepath)

    data = np.load(filepath, allow_pickle=True)
    waveform = data["waveform"]
    voltages = data["voltages"]

    results = {}

    for v_index, voltage in enumerate(voltages):
        amplitudes = get_amplitudes(waveform, v_index)
        print(f"  Voltage {voltage} V:")

        try:
            low, high, peak_pos = find_1pe_window(
                amplitudes, plot=plot, title=f"{focus}/{gain} - {voltage} V"
            )
        except RuntimeError as e:
            print(f"    skipped: {e}")
            continue

        selected_events = np.where((amplitudes > low) & (amplitudes < high))[0]
        print(f"peak at {peak_pos:.4f} V, {len(selected_events)} events selected")

        results[str(voltage)] = {
            "low": low,
            "high": high,
            "peak": peak_pos,
            "selected_events": selected_events,
            "amplitudes": amplitudes,
        }

    os.makedirs(output_folder, exist_ok=True)
    out_name = f"1pe_windows_{focus}_{gain}.npz"
    out_path = os.path.join(output_folder, out_name)

    np.savez(
        out_path,
        voltages=voltages,
        focus=focus,
        gain=gain,
        source_file=os.path.basename(filepath),
        **{f"{v}_low": r["low"] for v, r in results.items()},
        **{f"{v}_high": r["high"] for v, r in results.items()},
        **{f"{v}_peak": r["peak"] for v, r in results.items()},
        **{f"{v}_selected_events": r["selected_events"] for v, r in results.items()},
    )
    print(f"  saved -> {out_path}\n")


if __name__ == "__main__":
    npz_files = sorted(glob.glob(os.path.join(INPUT_FOLDER, "*.npz")))
    if not npz_files:
        raise RuntimeError(f"No .npz files found in {INPUT_FOLDER}")

    print()

    for filepath in npz_files:
        process_file(filepath, OUTPUT_FOLDER, plot=PLOT)
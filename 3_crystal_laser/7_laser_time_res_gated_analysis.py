import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
import zipfile
import struct
import glob
import os
import re
import sys

plt.rcParams.update({
    "font.size": 14,
    "axes.labelsize": 19,
    "axes.titlesize": 16,
    "xtick.labelsize": 12,
    "ytick.labelsize": 12,
    "legend.fontsize": 14,
})

DATA_DIR = "3_crystal_laser"
FILE_PATTERN = "data/Laser_SiPM_Crystal_teflon_wrapped_{v}V_OD*_8000cts_High_Gain.npz"
OUTPUT_DIR = "3_crystal_laser/results_LE"

VOLTAGE = 36
OD_REFERENCE = 2.0

CH_SIPM = 0
CH_ENERGY = 1
CH_LASER = 2

INVERT_SIPM = False
N_BASELINE = 100

SIPM_THRESHOLD = 0.15
LASER_THRESHOLD = 1.25
SIPM_SEARCH_WINDOW = (40e-9, 90e-9)
APPLY_GATE = True
N_SIGMA_GATE = 2.0
GATE_N_BINS = 100
NA22_GATES_FILE = "3_crystal_laser/Na22_SiPM_gates_HG_36V.npz"

BIN_WIDTHS = {2.0: 2.0, 1.7: 2.0, 1.5: 1.5, 1.0: 1.0}
DEFAULT_BIN_WIDTH = 2.0
HIST_RANGE_STD = 3

CHUNK_SIZE = 500
SHOW_PLOTS = False

COLOR_PRIMARY = "#1F3864"
COLOR_SECONDARY = "#6C93B8"


class Tee:
    def __init__(self, *files):
        self.files = files

    def write(self, text):
        for f in self.files:
            f.write(text)
            f.flush()

    def flush(self):
        for f in self.files:
            f.flush()


def open_waveform(filename):
    try:
        z = zipfile.ZipFile(filename)
        info = z.getinfo("waveform.npy")
        if info.compress_type != 0:
            raise ValueError
        with open(filename, "rb") as fh:
            fh.seek(info.header_offset)
            header = fh.read(30)
            name_len, extra_len = struct.unpack("<HH", header[26:30])
            fh.seek(info.header_offset + 30 + name_len + extra_len)
            version = np.lib.format.read_magic(fh)
            if version == (1, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(fh)
            else:
                shape, fortran, dtype = np.lib.format.read_array_header_2_0(fh)
            if fortran:
                raise ValueError
            offset = fh.tell()
        return np.memmap(filename, dtype=dtype, mode="r", offset=offset, shape=shape)
    except (KeyError, ValueError, zipfile.BadZipFile):
        return np.load(filename, allow_pickle=True)["waveform"]


def od_from_filename(filename):
    digits = re.search(r"_OD(\d+)_", os.path.basename(filename)).group(1)
    return int(digits) / 10


def baseline_subtract(signal, invert=False):
    corrected = signal - np.mean(signal[:N_BASELINE])
    return -corrected if invert else corrected


def find_threshold_time(time, signal, threshold, search_start=None, search_end=None):
    if search_start is not None:
        mask = (time >= search_start) & (time <= search_end)
        time = time[mask]
        signal = signal[mask]

    peak_index = np.argmax(signal)
    rising = signal[:peak_index]
    rising_time = time[:peak_index]

    crossings = np.where((rising[:-1] < threshold) & (rising[1:] >= threshold))[0]
    if len(crossings) == 0:
        return None

    i = crossings[0]
    return (
        rising_time[i]
        + (threshold - rising[i])
        * (rising_time[i + 1] - rising_time[i])
        / (rising[i + 1] - rising[i])
    )


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu) ** 2 / (2 * sigma ** 2))


def fit_gaussian(values, bins):
    counts, edges = np.histogram(values, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    peak = centers[np.argmax(counts)]
    std = np.std(values)
    region = (centers > peak - HIST_RANGE_STD * std) & (centers < peak + HIST_RANGE_STD * std)
    params, pcov = curve_fit(
        gaussian, centers[region], counts[region],
        p0=[counts.max(), peak, std],
        bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf]),
        maxfev=5000,
    )
    return params, np.sqrt(np.diag(pcov)), counts, edges


def process_events(waveform, v_index):
    n_events = waveform.shape[1]
    energy_amp = np.full(n_events, np.nan)
    t_sipm = np.full(n_events, np.nan)
    t_laser = np.full(n_events, np.nan)

    for start in range(0, n_events, CHUNK_SIZE):
        block = np.asarray(waveform[v_index, start:start + CHUNK_SIZE])
        for j, ev in enumerate(block):
            k = start + j

            energy = baseline_subtract(ev[:, 1, CH_ENERGY])
            energy_amp[k] = np.max(energy)

            sipm = baseline_subtract(ev[:, 1, CH_SIPM], invert=INVERT_SIPM)
            ts = find_threshold_time(ev[:, 0, CH_SIPM], sipm, SIPM_THRESHOLD, *SIPM_SEARCH_WINDOW)

            laser = baseline_subtract(ev[:, 1, CH_LASER])
            tl = find_threshold_time(ev[:, 0, CH_LASER], laser, LASER_THRESHOLD)

            if ts is not None:
                t_sipm[k] = ts
            if tl is not None:
                t_laser[k] = tl

    return energy_amp, t_sipm, t_laser


def energy_gate(energy_amp, od):
    params, _, counts, edges = fit_gaussian(energy_amp, GATE_N_BINS)
    _, mu, sigma = params
    low, high = mu - N_SIGMA_GATE * sigma, mu + N_SIGMA_GATE * sigma

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.stairs(counts, edges, fill=True, color=COLOR_SECONDARY, alpha=0.6, label="Laser pulse height")
    x = np.linspace(edges[0], edges[-1], 800)
    ax.plot(x, gaussian(x, *params), color=COLOR_PRIMARY, linewidth=1.5, label="Gaussian fit")
    ax.axvline(low, color=COLOR_PRIMARY, linestyle=":", label=f"$\\pm{N_SIGMA_GATE:g}\\sigma$ gate")
    ax.axvline(high, color=COLOR_PRIMARY, linestyle=":")
    ax.set_xlabel("Energy-channel pulse height [V]")
    ax.set_ylabel("Counts")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"energy_gate_{VOLTAGE}V_OD{od}.png"), dpi=300)
    if SHOW_PLOTS:
        plt.show()
    plt.close(fig)

    return mu, sigma, low, high


def analyse_od(filename, na22_window):
    od = od_from_filename(filename)
    tag = f"{VOLTAGE}V_OD{od}"

    log_file = open(os.path.join(OUTPUT_DIR, f"results_{tag}.txt"), "w")
    original_stdout = sys.stdout
    sys.stdout = Tee(original_stdout, log_file)

    try:
        waveform = open_waveform(filename)
        voltages = np.atleast_1d(np.load(filename, allow_pickle=True)["voltages"])
        v_index = np.where(voltages == VOLTAGE)[0][0]

        print("=" * 60)
        print(f"File: {os.path.basename(filename)}")
        print("Waveform shape:", waveform.shape)
        print(f"Voltage: {VOLTAGE} V | OD: {od} | relative intensity: {10 ** (OD_REFERENCE - od):.2f}")
        print(f"Timing method: leading edge | SiPM threshold = {SIPM_THRESHOLD} V | "
              f"laser threshold = {LASER_THRESHOLD} V")
        print(f"SiPM search window: {SIPM_SEARCH_WINDOW[0]*1e9:.0f}-{SIPM_SEARCH_WINDOW[1]*1e9:.0f} ns")

        energy_amp, t_sipm, t_laser = process_events(waveform, v_index)
        n_total = len(energy_amp)

        if APPLY_GATE:
            mu_e, sigma_e, low, high = energy_gate(energy_amp, od)
            gate_mask = (energy_amp > low) & (energy_amp < high)
            print(f"Energy-channel pulse height: mu = {mu_e*1e3:.1f} mV, sigma = {sigma_e*1e3:.1f} mV")
            print(f"Gate ({N_SIGMA_GATE:g} sigma): [{low*1e3:.1f}, {high*1e3:.1f}] mV")
            if na22_window is not None:
                inside = na22_window[0] < mu_e < na22_window[1]
                print(f"Mean inside 511 keV Na22 window "
                      f"[{na22_window[0]*1e3:.1f}, {na22_window[1]*1e3:.1f}] mV: {inside}")
        else:
            mu_e = sigma_e = low = high = np.nan
            gate_mask = np.ones(n_total, dtype=bool)

        valid = gate_mask & ~np.isnan(t_sipm) & ~np.isnan(t_laser)
        delta_t = (t_sipm[valid] - t_laser[valid]) * 1e12

        print(f"Gated events: {gate_mask.sum()} / {n_total}")
        print(f"Valid timing events: {len(delta_t)}")

        if len(delta_t) < 20:
            print("Not enough events - skipping fit.")
            return None

        mean_est, std_est = np.mean(delta_t), np.std(delta_t)
        bin_width = BIN_WIDTHS.get(od, DEFAULT_BIN_WIDTH)
        bins = np.arange(mean_est - HIST_RANGE_STD * std_est,
                         mean_est + HIST_RANGE_STD * std_est + bin_width, bin_width)

        params, errors, counts, edges = fit_gaussian(delta_t, bins)
        _, mu, sigma = params
        fwhm = 2.355 * sigma
        fwhm_err = 2.355 * errors[2]

        print(f"Bin width: {bin_width} ps")
        print(f"Timing resolution FWHM = {fwhm:.1f} +/- {fwhm_err:.1f} ps")
        print(f"Mean Delta t = {mu:.1f} +/- {errors[1]:.1f} ps")

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.stairs(counts, edges, fill=True, color=COLOR_SECONDARY, alpha=0.6, label="Timing data")
        x = np.linspace(edges[0], edges[-1], 500)
        ax.plot(x, gaussian(x, *params), color=COLOR_PRIMARY, linewidth=1.5,
                label=f"Gaussian fit\nFWHM = {fwhm:.1f} $\\pm$ {fwhm_err:.1f} ps")
        ax.set_xlabel("SiPM $-$ laser time [ps]")
        ax.set_ylabel("Counts")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(os.path.join(OUTPUT_DIR, f"timing_histogram_{tag}.png"), dpi=300)
        if SHOW_PLOTS:
            plt.show()
        plt.close(fig)

        np.savez_compressed(
            os.path.join(OUTPUT_DIR, f"delta_t_{tag}.npz"),
            voltage=VOLTAGE, od=od, delta_t=delta_t,
            fwhm_ps=fwhm, fwhm_err_ps=fwhm_err, mean_ps=mu, sigma_ps=sigma,
            n_total=n_total, n_gated=gate_mask.sum(), n_valid=len(delta_t),
            gate_applied=APPLY_GATE, gate_low=low, gate_high=high,
            energy_mu=mu_e, energy_sigma=sigma_e,
            sipm_threshold=SIPM_THRESHOLD, laser_threshold=LASER_THRESHOLD,
            bin_width=bin_width,
        )

        return dict(od=od, fwhm=fwhm, fwhm_err=fwhm_err, energy_mu=mu_e,
                    n_valid=len(delta_t), n_total=n_total)

    finally:
        sys.stdout = original_stdout
        log_file.close()


if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    files = sorted(glob.glob(os.path.join(DATA_DIR, FILE_PATTERN.format(v=VOLTAGE))),
                   key=od_from_filename, reverse=True)
    if not files:
        raise FileNotFoundError(f"No files matching {FILE_PATTERN.format(v=VOLTAGE)} in {DATA_DIR}")

    na22_window = None
    if os.path.exists(NA22_GATES_FILE):
        gates = np.load(NA22_GATES_FILE)
        na22_window = (float(gates["gate_amp_low"]), float(gates["gate_amp_high"]))

    results = [r for r in (analyse_od(f, na22_window) for f in files) if r is not None]

    od = np.array([r["od"] for r in results])
    fwhm = np.array([r["fwhm"] for r in results])
    fwhm_err = np.array([r["fwhm_err"] for r in results])
    energy_mu = np.array([r["energy_mu"] for r in results])
    rel = 10 ** (OD_REFERENCE - od)

    summary_lines = [
        f"{'OD':>5} {'rel. int.':>10} {'E-ch. mu [mV]':>14} {'events':>12} {'FWHM [ps]':>16}",
    ]
    for r, ri in zip(results, rel):
        summary_lines.append(
            f"{r['od']:>5.1f} {ri:>10.2f} {r['energy_mu']*1e3:>14.1f} "
            f"{r['n_valid']:>5d}/{r['n_total']:<6d} {r['fwhm']:>8.1f} +/- {r['fwhm_err']:<4.1f}"
        )
    summary = "\n".join(summary_lines)
    print("\n" + summary)
    with open(os.path.join(OUTPUT_DIR, f"summary_{VOLTAGE}V.txt"), "w") as f:
        f.write(summary + "\n")

    np.savez_compressed(
        os.path.join(OUTPUT_DIR, f"summary_{VOLTAGE}V.npz"),
        od=od, relative_intensity=rel, fwhm_ps=fwhm, fwhm_err_ps=fwhm_err,
        energy_mu=energy_mu, sipm_threshold=SIPM_THRESHOLD,
    )

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.errorbar(rel, fwhm, yerr=fwhm_err, fmt="o", markersize=3, capsize=4,
                color=COLOR_PRIMARY, ecolor=COLOR_SECONDARY)
    for x, y, o in zip(rel, fwhm, od):
        ax.annotate(f"OD {o:g}", (x, y), textcoords="offset points", xytext=(8, 6), fontsize=12)
    ax.set_xlabel("Relative emulated energy (a.u.)")
    ax.set_ylabel("Timing resolution FWHM [ps]")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"timing_vs_energy_{VOLTAGE}V.png"), dpi=300)
    if SHOW_PLOTS:
        plt.show()
    plt.close(fig)

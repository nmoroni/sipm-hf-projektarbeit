import numpy as np
import os
import re
import glob
import matplotlib
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, "data")
GATES_DIR = os.path.join(BASE_DIR, "511_kev_events")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
SUMMARY_FILENAME = os.path.join(RESULTS_DIR, "CTR_results_gated_ALL.txt")

FIRST_BOARD_IS_CH1 = False

THRESHOLD_CH1 = -0.05      # V
THRESHOLD_CH2 = -0.05      # V

WINDOW_BEFORE_PEAK_NS = 5  # ns
BASELINE_SAMPLES = 100

SHOW_EXAMPLE_EVENTS = 0
SHOW_HISTOGRAM = False     

V_INDEX = 0
CH1_INDEX = 0   # timing, SiPM 1
CH3_INDEX = 2   # energy, SiPM 1
CH2_INDEX = 1   # timing, SiPM 2
CH4_INDEX = 3   # energy, SiPM 2

XMIN = -800    # ps
XMAX = 800     # ps
BIN_WIDTH = 12  # ps -20

#Breaks down file names to get the gain, voltage, and board information. Example file name:
# CTR_SiPM_High_Gain_30-30V_1000cts_II_III.npz
#For a board measured at high gain, with a voltage of 30V, 1000 coincidence events, board II (CH1 + CH3) and board III (CH2 + CH4).

FILENAME_PATTERN = re.compile(
    r"CTR_SiPM_(?P<gain>High|Low)_Gain_(?P<v1>\d+)-(?P<v2>\d+)V_(?P<cts>\d+)cts_"
    r"(?P<b1>II|III|IV)_(?P<b2>II|III|IV)\.npz$",
    re.IGNORECASE,
)


def parse_filename(path):
    m = FILENAME_PATTERN.search(os.path.basename(path))
    if m is None:
        return None

    gain_word = m.group("gain").capitalize()
    b1, b2 = m.group("b1").upper(), m.group("b2").upper()

    if FIRST_BOARD_IS_CH1:
        board_lh, board_rh = b1, b2
    else:
        board_lh, board_rh = b2, b1

    v1, v2 = m.group("v1"), m.group("v2")
    voltage = v1 if v1 == v2 else f"{v1}-{v2}"

    return {
        "gain": f"{gain_word} Gain",
        "gain_short": "HG" if gain_word == "High" else "LG",
        "voltage": voltage,
        "b1": b1,
        "b2": b2,
        "board_lh": f"Board {board_lh}",   # CH1 + CH3
        "board_rh": f"Board {board_rh}",   # CH2 + CH4
    }


def baseline_subtract(signal, n_baseline=100):
    return signal - np.mean(signal[:n_baseline])


def find_threshold_time(time, signal, threshold, window_before_peak):

    peak_index = np.argmin(signal)
    t_peak = time[peak_index]

    window_mask = (time >= t_peak - window_before_peak) & (time <= t_peak)

    t_window = time[window_mask]
    sig_window = signal[window_mask]

    if len(sig_window) < 2:
        return None

    crossings = np.where(
        (sig_window[:-1] > threshold) &
        (sig_window[1:] <= threshold)
    )[0]

    if len(crossings) == 0:
        return None

    i = crossings[0]

    t_cross = (t_window[i]+(threshold - sig_window[i])*(t_window[i + 1] - t_window[i])/(sig_window[i + 1] - sig_window[i]))

    return t_cross


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu)**2 / (2 * sigma**2))


def header(title):
    line = "_" * 31
    return [line, title, line]


def analyse_file(filename, info):

    base = os.path.splitext(os.path.basename(filename))[0]
    suffix = f"{info['gain_short']}_{info['voltage']}V_{info['b1']}_{info['b2']}"
    gates_filename = os.path.join(GATES_DIR, f"photopeak_gates_{suffix}.npz")
    plot_filename = os.path.join(RESULTS_DIR, f"CTR_histogram_gated_{suffix}.png")
    delta_t_filename = os.path.join(RESULTS_DIR, f"delta_t_values_gated_{suffix}.txt")

    measurement_label = (
        f"{info['gain']} — {info['voltage']} V — "
        f"{info['board_lh']} vs {info['board_rh']}"
    )

    out = []

    def log(text=""):
        print(text)
        out.append(text)

    log(f"Measurement: {measurement_label}")
    log(f"Data file  : {os.path.basename(filename)}")

    if not os.path.isfile(gates_filename):
        log(f"ates file not found: {gates_filename}")
        return out

    data = np.load(filename, allow_pickle=True)
    time = data["time"]
    amplitude = data["amplitude"]

    log(f"Time shape: {time.shape}")
    log(f"Amplitude shape: {amplitude.shape}")

    gates = np.load(gates_filename)
    gate3_low, gate3_high = float(gates["gate3_low"]), float(gates["gate3_high"])
    gate4_low, gate4_high = float(gates["gate4_low"]), float(gates["gate4_high"])

    log(f"CH3 gate: [{gate3_low:.4f}, {gate3_high:.4f}] V")
    log(f"CH4 gate: [{gate4_low:.4f}, {gate4_high:.4f}] V")

    N_EVENTS = amplitude.shape[1]
    log(f"Total events: {N_EVENTS}")

    WINDOW_BEFORE_PEAK = WINDOW_BEFORE_PEAK_NS * 1e-9  # seconds

    delta_t = []
    example_counter = 0
    n_pass_energy_gate = 0

    for event in range(N_EVENTS):

        t = time[V_INDEX, event]

        ch3 = baseline_subtract(amplitude[V_INDEX, event, :, CH3_INDEX], BASELINE_SAMPLES)
        ch4 = baseline_subtract(amplitude[V_INDEX, event, :, CH4_INDEX], BASELINE_SAMPLES)

        E3 = -np.min(ch3)
        E4 = -np.min(ch4)

        # 511 keV coincidence gate
        if not (gate3_low <= E3 <= gate3_high):
            continue
        if not (gate4_low <= E4 <= gate4_high):
            continue

        n_pass_energy_gate += 1

        ch1 = baseline_subtract(amplitude[V_INDEX, event, :, CH1_INDEX], BASELINE_SAMPLES)
        ch2 = baseline_subtract(amplitude[V_INDEX, event, :, CH2_INDEX], BASELINE_SAMPLES)

        t1 = find_threshold_time(t, ch1, THRESHOLD_CH1, WINDOW_BEFORE_PEAK)
        t2 = find_threshold_time(t, ch2, THRESHOLD_CH2, WINDOW_BEFORE_PEAK)

        if t1 is None or t2 is None:
            continue

        dt = (t1 - t2) * 1e12
        delta_t.append(dt)

        if example_counter < SHOW_EXAMPLE_EVENTS:

            print()
            print(f"Event {event}")
            print(f"CH3 energy = {E3:.3f} V, CH4 energy = {E4:.3f} V")
            print(f"Δt = {dt:.1f} ps")

            plt.figure(figsize=(7, 5))

            plt.plot(t * 1e9, ch1, label="CH1")
            plt.plot(t * 1e9, ch2, label="CH2")
            plt.plot(t * 1e9, ch3)
            plt.plot(t * 1e9, ch4)

            plt.scatter(t1 * 1e9, THRESHOLD_CH1, color="tab:blue", s=60, zorder=5,
                        label=f"t1 crossing = {t1*1e9:.3f} ns")
            plt.scatter(t2 * 1e9, THRESHOLD_CH2, color="tab:orange", s=60, zorder=5,
                        label=f"t2 crossing = {t2*1e9:.3f} ns")

            plt.axhline(THRESHOLD_CH1, linestyle="--", color="tab:blue", alpha=0.5)
            plt.axhline(THRESHOLD_CH2, linestyle="--", color="tab:orange", alpha=0.5)

            plt.xlabel("Time (ns)")
            plt.ylabel("Voltage (V)")
            plt.title(f"Event {event} — Δt = {dt:.1f} ps")
            plt.grid(True)
            plt.legend()
            plt.tight_layout()
            plt.show()

            example_counter += 1

    delta_t = np.array(delta_t)

    log(f"Events passing energy coincidence gate: {n_pass_energy_gate}")
    log(f"Valid timing coincidence events: {len(delta_t)}")

    if len(delta_t) < 20:
        log("Not enough valid coincidence events.")
        return out

    bins = np.arange(XMIN, XMAX + BIN_WIDTH, BIN_WIDTH)

    counts, edges = np.histogram(delta_t, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2

    peak_position = centers[np.argmax(counts)]

    fit_region = (centers > peak_position - 1000) & (centers < peak_position + 1000)
    fit_x = centers[fit_region]
    fit_y = counts[fit_region]

    p0 = [np.max(fit_y), peak_position, np.std(delta_t)]

    try:
        params, covariance = curve_fit(
            gaussian, fit_x, fit_y, p0=p0,
            bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf])
        )
    except Exception as e:
        log(f"Gaussian fit failed: {e}")
        return out

    A, mu, sigma = params
    CTR_FWHM = 2.355 * sigma

    A_err, mu_err, sigma_err = np.sqrt(np.diag(covariance))
    CTR_FWHM_err = 2.355 * sigma_err

    log()
    for l in header("CTR RESULTS (energy-gated)"):
        log(l)
    log(f"Mean = {mu:.2f} ps")
    log(f"Sigma = {sigma:.2f} ps")
    log(f"Sigma error = {sigma_err:.2f} ps")
    log(f"CTR FWHM = {CTR_FWHM:.2f} ps")
    log(f"CTR FWHM error = {CTR_FWHM_err:.2f} ps")

    log()
    for l in header("Statistics"):
        log(l)
    log(f"Total coincidence events : {len(delta_t)}")
    log(f"Mean                    : {np.mean(delta_t):.2f} ps")
    log(f"Std (raw)               : {np.std(delta_t):.2f} ps")
    log(f"Median                  : {np.median(delta_t):.2f} ps")
    log(f"Minimum                 : {np.min(delta_t):.2f} ps")
    log(f"Maximum                 : {np.max(delta_t):.2f} ps")

    # Plot
    plt.figure(figsize=(8, 5))

    plt.hist(delta_t, bins=bins, alpha=0.5, label="Measured data (gated)")

    x = np.linspace(XMIN, XMAX, 800)
    plt.plot(x, gaussian(x, *params), linewidth=2,
             label=f"Gaussian fit\nCTR = {CTR_FWHM:.1f} ps")
    plt.axvline(mu, linestyle="--", label=f"Mean = {mu:.1f} ps")

    plt.xlabel(r"$t_{CH1}-t_{CH2}$ (ps)")
    plt.ylabel("Counts")
    plt.title(f"{measurement_label}\n"
              f"Coincidence Timing Resolution (511 keV gated)")

    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(plot_filename, dpi=300)

    if SHOW_HISTOGRAM:
        plt.show()
    plt.close()

    np.savetxt(
        delta_t_filename,
        delta_t,
        fmt="%.3f",
        header="CH1 - CH2 time difference (ps), energy-gated on 511 keV coincidence"
    )

    log()
    log(f"Histogram saved as : {plot_filename}")
    log(f"Timing values saved as : {delta_t_filename}")

    return out

if not SHOW_HISTOGRAM and SHOW_EXAMPLE_EVENTS == 0:
    matplotlib.use("Agg")

os.makedirs(RESULTS_DIR, exist_ok=True)

files = sorted(glob.glob(os.path.join(DATA_DIR, "*.npz")))
print(f"Found {len(files)} .npz files in {DATA_DIR}")

all_lines = []
n_done = 0

for filename in files:

    info = parse_filename(filename)

    if info is None:
        print(f"\nfilename does not match pattern: {os.path.basename(filename)}")
        continue

    print("\n" + "=" * 70)
    all_lines.append("=" * 70)

    lines = analyse_file(filename, info)
    all_lines.extend(lines)
    all_lines.append("")
    n_done += 1

with open(SUMMARY_FILENAME, "w", encoding="utf-8") as f:
    f.write("\n".join(all_lines))

print(f"\nProcessed {n_done} files.")
print(f"Summary saved as : {SUMMARY_FILENAME}")
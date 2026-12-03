import os
import re
import glob
import sys
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

plt.rcParams.update({
    "font.size": 16,
    "axes.labelsize": 16,
    "axes.titlesize": 18,
    "xtick.labelsize": 14,
    "ytick.labelsize": 14,
    "legend.fontsize": 14,
    "legend.title_fontsize": 14,
    "lines.markersize": 7,
})

RAW_DATA_FOLDER = "1_SPTR/data"
WINDOWS_FOLDER = "1_SPTR/1pe_windows"
OUTPUT_FOLDER = "1_SPTR/sptr_results"

SIPM_CFD = 0.5 
LASER_THRESHOLD = 1.25  # V

PLOT_EXAMPLE_EVENTS = False 
PLOT_SPTR_HIST = False        
EXAMPLE_PLOTS_PER_VOLTAGE = 1
NORMALIZE_EXAMPLE = False  # True: plot both signals normalised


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


def baseline_subtract(signal, n_baseline=100):
    return signal - np.mean(signal[:n_baseline])


def find_cfd_time(time, signal, fraction, search_start=None, search_end=None):
    if search_start is not None:
        mask = (time >= search_start) & (time <= search_end)
        time = time[mask]
        signal = signal[mask]

    peak_index = np.argmax(signal)
    peak = signal[peak_index]
    threshold = fraction * peak

    rising = signal[:peak_index]
    rising_time = time[:peak_index]

    crossings = np.where((rising[:-1] < threshold) & (rising[1:] >= threshold))[0]
    if len(crossings) == 0:
        return None, None

    i = crossings[0]
    t_cross = (rising_time[i] + (threshold - rising[i]) * (rising_time[i + 1] - rising_time[i]) / (rising[i + 1] - rising[i]))
    return t_cross, threshold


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
    t_cross = (rising_time[i] + (threshold - rising[i]) * (rising_time[i + 1] - rising_time[i]) / (rising[i + 1] - rising[i]))
    return t_cross


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu) ** 2 / (2 * sigma ** 2))


def load_one_pe_windows(windows_path):
    wdata = np.load(windows_path, allow_pickle=True)
    voltages = wdata["voltages"]

    windows = {}
    for voltage in voltages:
        low_key = f"{voltage}_low"
        high_key = f"{voltage}_high"
        if low_key in wdata and high_key in wdata:
            windows[voltage] = (float(wdata[low_key]), float(wdata[high_key]))
    return windows


def process_combo(raw_filepath, windows_path, output_folder, focus, gain):
    os.makedirs(output_folder, exist_ok=True)

    output_filename = os.path.join(output_folder, f"SPTR_analysis_results_{focus}_{gain}.txt")
    plot_filename = os.path.join(output_folder, f"SPTR_vs_bias_{focus}_{gain}.png")

    output_file = open(output_filename, "w")
    original_stdout = sys.stdout
    sys.stdout = Tee(original_stdout, output_file)

    try:
        print(f"    -> Focus={focus}, gain={gain}")

        one_pe_windows = load_one_pe_windows(windows_path)
        if not one_pe_windows:
            print("No 1 p.e. window found -- skipping.")
            return

        data = np.load(raw_filepath, allow_pickle=True)
        waveform = data["waveform"]
        voltages = data["voltages"]

        sptr_results = []
        sptr_errors = []
        voltages_plot = []

        for voltage in voltages:
            if voltage not in one_pe_windows:
                print(f"\n{voltage} V: no 1 p.e. window -- skipping")
                continue

            voltages_plot.append(voltage)
            print(f"  {voltage} V ___________")

            low, high = one_pe_windows[voltage]
            CFD_fraction = SIPM_CFD

            v_index = np.where(voltages == voltage)[0][0]

            amplitudes = []
            for event in range(waveform.shape[1]):
                sipm = waveform[v_index, event, :, 1, 0]
                sipm = baseline_subtract(sipm)
                amplitudes.append(np.max(sipm))
            amplitudes = np.array(amplitudes)

            selected_events = np.where((amplitudes > low) & (amplitudes < high))[0]
            #print("Selected events:", len(selected_events))

            delta_t = []
            plot_counter = 0

            for event in selected_events:
                time_sipm = waveform[v_index, event, :, 0, 0]
                sipm = waveform[v_index, event, :, 1, 0]
                sipm = baseline_subtract(sipm)

                time_laser = waveform[v_index, event, :, 0, 1]
                laser = waveform[v_index, event, :, 1, 1]
                laser = baseline_subtract(laser)

                t_sipm, thr_sipm = find_cfd_time(time_sipm, sipm, CFD_fraction, search_start=45e-9, search_end=60e-9)
                t_laser = find_threshold_time(time_laser, laser, LASER_THRESHOLD)
                thr_laser = LASER_THRESHOLD

                if t_sipm is None or t_laser is None:
                    continue

                dt_ps = (t_sipm - t_laser) * 1e12
                delta_t.append(dt_ps)

                if PLOT_EXAMPLE_EVENTS and plot_counter < EXAMPLE_PLOTS_PER_VOLTAGE:
                    print(
                        f"Event {event}: "
                        f"Laser = {t_laser * 1e9:.3f} ns, "
                        f"SiPM = {t_sipm * 1e9:.3f} ns, "
                        f"Delta t = {dt_ps:.2f} ps"
                    )

                    fig, ax = plt.subplots(figsize=(9, 7))

                    if NORMALIZE_EXAMPLE:
                        laser_peak, sipm_peak = np.max(laser), np.max(sipm)
                        laser_plot, sipm_plot = laser / laser_peak, sipm / sipm_peak
                        y_laser, y_sipm = thr_laser / laser_peak, thr_sipm / sipm_peak
                        ylabel = "Normalised amplitude"
                    else:
                        laser_plot, sipm_plot = laser, sipm
                        y_laser, y_sipm = thr_laser, thr_sipm
                        ylabel = "Amplitude [V]"

                    line_laser, = ax.plot(time_laser * 1e9, laser_plot, color="tab:orange", linewidth=1.5, label="Laser signal")
                    line_sipm, = ax.plot(time_sipm * 1e9, sipm_plot, color="tab:blue", linewidth=1.5, label="SiPM signal")

                    dot_laser = ax.scatter(t_laser * 1e9, y_laser, color="tab:orange", edgecolor="k", s=50, zorder=5, label="Threshold crossing")
                    dot_sipm = ax.scatter(t_sipm * 1e9, y_sipm, color="tab:blue", edgecolor="k", s=50, zorder=5, label="CFD crossing")

                    ax.set_xlim(min(t_laser, t_sipm) * 1e9 - 3, max(t_laser, t_sipm) * 1e9 + 8)
                    y_min, y_max = ax.get_ylim()
                    margin = 0.05 * (y_max - y_min)
                    ax.set_ylim(y_min - margin, y_max + margin)
                    y_min, y_max = ax.get_ylim()
                    ax.plot([t_laser * 1e9, t_sipm * 1e9], [y_laser, y_laser], color="saddlebrown", linestyle=":", linewidth=1.5)
                    ax.plot([t_sipm * 1e9, t_sipm * 1e9], [y_sipm, y_laser], color="saddlebrown", linestyle=":", linewidth=1.5)
                    ax.text((t_laser + t_sipm) / 2 * 1e9, y_laser - 0.01 * (y_max - y_min),
                            f"Δt = {dt_ps:.1f} ps", ha="center", va="top", color="saddlebrown")

                    ax.legend(handles=[line_laser, dot_laser, line_sipm, dot_sipm],
                              loc="upper right", frameon=False,
                              title=f"{focus.capitalize()} · {gain.capitalize()} gain · {voltage} V")
                    ax.set_xlabel("Time [ns]")
                    ax.set_ylabel(ylabel)
                    ax.spines[["top", "right"]].set_visible(False)

                    plt.tight_layout()
                    plt.show()
                    plot_counter += 1

            delta_t = np.array(delta_t)
            #print("Valid timing events:", len(delta_t))

            if len(delta_t) < 20:
                print("Not enough events")
                sptr_results.append(np.nan)
                sptr_errors.append(np.nan)
                continue

            bin_width = 20  # ps 
            peak_guess = np.median(delta_t)
            hist_low = peak_guess - 1000
            hist_high = peak_guess + 1000
            bins = np.arange(hist_low, hist_high + bin_width, bin_width)
            counts, bins = np.histogram(delta_t, bins=bins)
            centers = (bins[:-1] + bins[1:]) / 2

            peak_position = centers[np.argmax(counts)]
            fit_region = (centers > peak_position - 1000) & (centers < peak_position + 1000)
            fit_x = centers[fit_region]
            fit_y = counts[fit_region]

            p0 = [np.max(fit_y), peak_position, np.std(delta_t)]

            try:
                params, pcov = curve_fit(gaussian, fit_x, fit_y, p0=p0, bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf]))
            except RuntimeError as e:
                print(f"gaussian fit failed: {e}")
                sptr_results.append(np.nan)
                sptr_errors.append(np.nan)
                continue

            A, mu, sigma = params
            FWHM = 2.355 * sigma
            FWHM_err = 2.355 * np.sqrt(pcov[2, 2])  
            print(f"FWHM = {FWHM:.1f} +/- {FWHM_err:.1f} ps")
            sptr_results.append(FWHM)
            sptr_errors.append(FWHM_err)

            if PLOT_SPTR_HIST:
                plt.figure(figsize=(8, 5))
                plt.hist(delta_t, bins=bins, alpha=0.5, label="Timing data")
                x = np.linspace(hist_low, hist_high, 500)
                plt.plot(x, gaussian(x, *params), label=f"Gaussian fit\n FWHM = {FWHM:.1f} ps")
                plt.axvline(mu, linestyle="--", label=f"Mean = {mu:.1f} ps")
                plt.xlabel("SiPM - laser time [ps]")
                plt.ylabel("Counts #")
                plt.title(f"{focus}/{gain} - {voltage} V - SPTR timing distribution")
                plt.grid(True, alpha=0.3)
                plt.legend()
                plt.tight_layout()
                plt.show()

        if voltages_plot:
            plt.figure(figsize=(8, 5))
            plt.errorbar(voltages_plot, sptr_results, yerr=sptr_errors, marker="o", linewidth=1.5, capsize=3)
            plt.xlabel("Bias voltage [V]")
            plt.ylabel("SPTR FWHM [ps]")
            plt.title(f"SPTR vs bias voltage ({focus}, {gain})")
            #plt.text(
            #    0.98, 0.98,
            #    f"SiPM CFD = {SIPM_CFD * 100:.0f}%\nLaser Threshold = {LASER_THRESHOLD}V",
            #    transform=plt.gca().transAxes, ha="right", va="top", fontsize=10,
            #    bbox=dict(facecolor="white", alpha=0.8)
            #)
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(plot_filename, dpi=300, bbox_inches="tight")
            plt.show()

        print(f"\nResults saved in {output_filename}")

    finally:
        sys.stdout = original_stdout
        output_file.close()


if __name__ == "__main__":
    raw_files = sorted(glob.glob(os.path.join(RAW_DATA_FOLDER, "*.npz")))
    if not raw_files:
        raise RuntimeError(f"No .npz files found in {RAW_DATA_FOLDER}")

    print(f"Found {len(raw_files)} raw data file(s):")
    for f in raw_files:
        print(f"  {f}")
    print()

    for raw_filepath in raw_files:
        focus, gain = parse_dataset_info(raw_filepath)
        windows_path = os.path.join(WINDOWS_FOLDER, f"1pe_windows_{focus}_{gain}.npz")

        if not os.path.exists(windows_path):
            print(f"Skipping {os.path.basename(raw_filepath)} ({focus}/{gain}): "
                  f"no windows file found at {windows_path}\n")
            continue

        process_combo(raw_filepath, windows_path, OUTPUT_FOLDER, focus, gain)
        print()
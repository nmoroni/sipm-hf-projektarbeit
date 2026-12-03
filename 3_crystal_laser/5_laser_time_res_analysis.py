import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
import sys

VOLTAGE = 36
OD = 1_0
ODe = 1.0

FILENAME = f"3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD10_8000cts_High_Gain.npz"

AMPLITUDE_WINDOW = (0.08, 0.11)
APPLY_511KEV_GATE = False

INVERT_SIPM = False

SIPM_THRESHOLD = 0.31
LASER_THRESHOLD = 1.25

BIN_WIDTH = 1.5

PLOT_EXAMPLE_EVENT = False

OUTPUT_TXT = f"SPTR_results_{VOLTAGE}V_OD{OD}.txt"
OUTPUT_PLOT = f"SPTR_histogram_{VOLTAGE}V_OD{OD}.png"
OUTPUT_DATA = f"SPTR_delta_t_{VOLTAGE}V_OD{OD}.npz"

output_file = open(OUTPUT_TXT, "w")


class Tee:
    def __init__(self, *files):
        self.files = files

    def write(self, text):
        for file in self.files:
            file.write(text)
            file.flush()

    def flush(self):
        for file in self.files:
            file.flush()


original_stdout = sys.stdout
sys.stdout = Tee(original_stdout, output_file)

data = np.load(FILENAME, allow_pickle=True)

waveform = data["waveform"]
voltages = data["voltages"]

print("Waveform shape:", waveform.shape)
print("Voltages available:", voltages)
print(f"Analyzing voltage: {VOLTAGE} V")
print(f"OD filter: {ODe}")
print(f"511 keV amplitude gate: {AMPLITUDE_WINDOW} (applied = {APPLY_511KEV_GATE})")
print("SiPM threshold:", SIPM_THRESHOLD)
print("Laser threshold:", LASER_THRESHOLD)
print("SiPM inverted:", INVERT_SIPM)


def baseline_subtract(signal, n_baseline=100, invert=False):
    corrected = signal - np.mean(signal[:n_baseline])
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
    t_cross = (rising_time[i]+ (threshold - rising[i])* (rising_time[i + 1] - rising_time[i])/ (rising[i + 1] - rising[i]))

    return t_cross


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu) ** 2 / (2 * sigma ** 2))


v_index = np.where(voltages == VOLTAGE)[0][0]

amplitudes = []

for event in range(waveform.shape[1]):
    sipm = waveform[v_index, event, :, 1, 0]
    sipm = baseline_subtract(sipm, invert=INVERT_SIPM)
    amplitude = np.max(sipm)
    amplitudes.append(amplitude)

amplitudes = np.array(amplitudes)

if APPLY_511KEV_GATE:
    low, high = AMPLITUDE_WINDOW
    selected_events = np.where((amplitudes > low) & (amplitudes < high))[0]
else:
    selected_events = np.arange(waveform.shape[1])

print("Selected events:", len(selected_events), "/", waveform.shape[1])

delta_t = []
example_plots = 1 if PLOT_EXAMPLE_EVENT else 0
plot_counter = 0

for event in selected_events:

    time_sipm = waveform[v_index, event, :, 0, 0]
    sipm = waveform[v_index, event, :, 1, 0]
    sipm = baseline_subtract(sipm, invert=INVERT_SIPM)

    time_laser = waveform[v_index, event, :, 0, 2]
    laser = waveform[v_index, event, :, 1, 2]
    laser = baseline_subtract(laser)

    t_sipm = find_threshold_time(time_sipm, sipm, SIPM_THRESHOLD, search_start=40e-9, search_end=60e-9)
    thr_sipm = SIPM_THRESHOLD

    t_laser = find_threshold_time(time_laser, laser, LASER_THRESHOLD)
    thr_laser = LASER_THRESHOLD

    if t_sipm is None or t_laser is None:
        continue

    dt_ps = (t_sipm - t_laser) * 1e12
    delta_t.append(dt_ps)

    if plot_counter < example_plots:

        print(
            f"Event {event}: "
            f"Laser = {t_laser*1e9:.3f} ns, "
            f"SiPM = {t_sipm*1e9:.3f} ns, "
            f"Delta t = {dt_ps:.2f} ps"
        )

        fig, (ax_laser, ax_sipm) = plt.subplots(2, 1, figsize=(10, 7), sharex=True, gridspec_kw={"hspace": 0.05})

        ax_laser.plot(time_laser * 1e9, laser, color="tab:orange", linewidth=1.5, label="Laser")
        ax_laser.axhline(
            thr_laser,
            color="tab:orange",
            linestyle="--",
            linewidth=1.0,
            label=f"Laser Threshold = {LASER_THRESHOLD}",
        )
        ax_laser.scatter(
            t_laser * 1e9,
            thr_laser,
            color="tab:red",
            s=45,
            zorder=5,
            label=f"Crossing = {t_laser*1e9:.3f} ns",
        )
        ax_laser.set_ylabel("Laser [V]")
        ax_laser.set_title(
            f"{VOLTAGE} V, OD{ODe} — Event {event}\n"
            f"SiPM Threshold = {SIPM_THRESHOLD} V   |   "
            f"Laser Threshold = {LASER_THRESHOLD}   |   "
            f"Δt = {dt_ps:.2f} ps"
        )
        ax_laser.grid(True, alpha=0.3)
        ax_laser.legend(loc="best")

        ax_sipm.plot(time_sipm * 1e9, sipm, color="tab:blue", linewidth=1.2, label="SiPM")
        ax_sipm.axhline(
            thr_sipm,
            color="tab:blue",
            linestyle="--",
            linewidth=1.0,
        )
        ax_sipm.scatter(
            t_sipm * 1e9,
            thr_sipm,
            color="tab:green",
            s=45,
            zorder=5,
        )
        ax_sipm.set_xlabel("Time [ns]")
        ax_sipm.set_ylabel("SiPM [V]")
        ax_sipm.grid(True, alpha=0.3)
        ax_sipm.legend(loc="best")

        x_laser_display = ax_laser.transData.transform((t_laser * 1e9, 0))[0]
        x_sipm_display = ax_sipm.transData.transform((t_sipm * 1e9, 0))[0]
        x_laser_fig = fig.transFigure.inverted().transform((x_laser_display, 0))[0]
        x_sipm_fig = fig.transFigure.inverted().transform((x_sipm_display, 0))[0]

        line_laser = plt.Line2D(
            [x_laser_fig, x_laser_fig], [0.08, 0.92], transform=fig.transFigure,
            color="tab:brown", linestyle=":", linewidth=1.2, alpha=0.8,
        )
        line_sipm = plt.Line2D(
            [x_sipm_fig, x_sipm_fig], [0.08, 0.92], transform=fig.transFigure,
            color="tab:brown", linestyle=":", linewidth=1.2, alpha=0.8,
        )
        fig.add_artist(line_laser)
        fig.add_artist(line_sipm)

        ax_laser.annotate(
            "",
            xy=(t_sipm * 1e9, 0.92),
            xytext=(t_laser * 1e9, 0.92),
            arrowprops=dict(arrowstyle="<->", linestyle="--", linewidth=1.0),
            xycoords=("data", "axes fraction"),
        )

        midpoint = (t_laser + t_sipm) / 2
        ax_laser.text(
            midpoint * 1e9, 0.96, f"Δt = {dt_ps:.1f} ps",
            transform=ax_laser.get_xaxis_transform(), ha="center", va="top", fontsize=8,
        )

        plt.tight_layout()
        plt.show()
        plot_counter += 1

delta_t = np.array(delta_t)

print("Valid timing events:", len(delta_t))

if len(delta_t) < 20:
    print("Not enough events - stopping without a fit.")
    sys.stdout = original_stdout
    output_file.close()
    sys.exit(1)

print("delta_t min/mean/max/std:", delta_t.min(), delta_t.mean(), delta_t.max(), delta_t.std())

mean_est = np.mean(delta_t)
std_est = np.std(delta_t)

HIST_LOW = mean_est - 5 * std_est
HIST_HIGH = mean_est + 5 * std_est

bins = np.arange(HIST_LOW, HIST_HIGH + BIN_WIDTH, BIN_WIDTH)
counts, bins = np.histogram(delta_t, bins=bins)
centers = (bins[:-1] + bins[1:]) / 2

peak_position = centers[np.argmax(counts)]

fit_region = (centers > peak_position - 5 * std_est) & (centers < peak_position + 5 * std_est)
fit_x = centers[fit_region]
fit_y = counts[fit_region]

p0 = [np.max(fit_y), peak_position, std_est]

params, _ = curve_fit(
    gaussian, fit_x, fit_y, p0=p0,
    bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf]),
    maxfev=5000,
)

A, mu, sigma = params
FWHM = 2.355 * sigma

print(f"SPTR/timing resolution FWHM = {FWHM:.1f} ps")
print(f"Mean Delta t = {mu:.1f} ps")

plt.figure(figsize=(8, 5))
plt.hist(delta_t, bins=bins, alpha=0.5, label="Timing data")

x = np.linspace(HIST_LOW, HIST_HIGH, 500)
plt.plot(x, gaussian(x, *params), label=f"Gaussian fit\nFWHM = {FWHM:.1f} ps")
plt.axvline(mu, linestyle="--", label=f"Mean = {mu:.1f} ps")

plt.xlabel("SiPM - laser time [ps]")
plt.ylabel("Counts #")
plt.title(f"{VOLTAGE} V, OD{ODe} — timing distribution (511 keV-gated)")
plt.text(
    0.98, 0.53,
    f"SiPM Threshold = {SIPM_THRESHOLD} V\nLaser Threshold = {LASER_THRESHOLD} V\nOD = {ODe}",
    transform=plt.gca().transAxes,
    ha="right", va="bottom", fontsize=9,
    bbox=dict(facecolor="white", alpha=0.8),
)
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig(OUTPUT_PLOT, dpi=300, bbox_inches="tight")
plt.show()

np.savez_compressed(
    OUTPUT_DATA,
    voltage=VOLTAGE,
    od=ODe,
    delta_t=delta_t,
    fwhm_ps=FWHM,
    mean_ps=mu,
    sigma_ps=sigma,
    n_selected_events=len(selected_events),
    n_valid_events=len(delta_t),
    amplitude_gate=AMPLITUDE_WINDOW,
    gate_applied=APPLY_511KEV_GATE,
    sipm_inverted=INVERT_SIPM,
)

sys.stdout = original_stdout
output_file.close()
print(f"Analysis results saved to: {OUTPUT_TXT}")
print(f"Plot saved to: {OUTPUT_PLOT}")
print(f"Data saved to: {OUTPUT_DATA}")
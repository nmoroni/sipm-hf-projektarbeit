import numpy as np
import os
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
import sys



filename = "data/CTR_SiPM_High_Gain_40-40V_8000cts_II_IV.npz"
gates_filename = "511_kev_events/photopeak_gates_HG_40V_II_IV.npz"


output_filename = os.path.join("results", "CTR_results_gated_HG_40V_IV_II_2.txt")
plot_filename = os.path.join("results", "CTR_histogram_gated_HG_40V_II_IV_2.png")

GAIN = "High Gain"
VOLTAGE = 40
BOARD_LH = "Board IV" #CH1+CH3
BOARD_RH = "Board II" #Ch2+CH4

THRESHOLD_CH1 = -0.05      # V
THRESHOLD_CH2 = -0.05      # V

WINDOW_BEFORE_PEAK_NS = 5   # ns
BASELINE_SAMPLES = 100
SHOW_EXAMPLE_EVENTS = 1

V_INDEX = 0

CH1_INDEX = 0   # timing, SiPM 1
CH3_INDEX = 2   # energy, SiPM 1
CH2_INDEX = 1   # timing, SiPM 2
CH4_INDEX = 3   # energy, SiPM 2

MEASUREMENT_LABEL = (
    f"{GAIN} — {VOLTAGE} V — "
    f"{BOARD_LH} vs {BOARD_RH}")

##############################################

output_file = open(output_filename, "w")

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


original_stdout = sys.stdout
sys.stdout = Tee(original_stdout, output_file)

data = np.load(filename, allow_pickle=True)
time = data["time"]
amplitude = data["amplitude"]

print("Time shape:", time.shape)
print("Amplitude shape:", amplitude.shape)

gates = np.load(gates_filename)

gate3_low, gate3_high = float(gates["gate3_low"]), float(gates["gate3_high"])
gate4_low, gate4_high = float(gates["gate4_low"]), float(gates["gate4_high"])

print()
print(f"CH3 gate: [{gate3_low:.4f}, {gate3_high:.4f}] V")
print(f"CH4 gate: [{gate4_low:.4f}, {gate4_high:.4f}] V")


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

    crossings = np.where((sig_window[:-1] > threshold) & (sig_window[1:] <= threshold))[0]

    if len(crossings) == 0:
        return None

    i = crossings[0]

    t_cross = (
        t_window[i]
        +
        (threshold - sig_window[i])
        *
        (t_window[i + 1] - t_window[i])
        /
        (sig_window[i + 1] - sig_window[i])
    )

    return t_cross


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu)**2 / (2 * sigma**2))

##############################################

delta_t = []
example_counter = 0

N_EVENTS = amplitude.shape[1]

print()
print("Total events:", N_EVENTS)

n_pass_energy_gate = 0

WINDOW_BEFORE_PEAK = WINDOW_BEFORE_PEAK_NS * 1e-9  # seconds

for event in range(N_EVENTS):

    t = time[V_INDEX, event]

    ch3 = baseline_subtract(amplitude[V_INDEX, event, :, CH3_INDEX], BASELINE_SAMPLES)
    ch4 = baseline_subtract(amplitude[V_INDEX, event, :, CH4_INDEX], BASELINE_SAMPLES)

    E3 = -np.min(ch3)
    E4 = -np.min(ch4)

    # 511keV coincidence gate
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


    ##############################################

    if example_counter < SHOW_EXAMPLE_EVENTS:

        print()
        print(f"Event {event}")
        print(f"CH3 energy = {E3:.3f} V, CH4 energy = {E4:.3f} V")
        print(f"Δt = {dt:.1f} ps") #check if delta okay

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

print()
print("Events passing energy coincidence gate:", n_pass_energy_gate)
print("Valid timing coincidence events:", len(delta_t))

##############################################

if len(delta_t) < 20:
    print("Not enough valid coincidence events.")
    sys.stdout = original_stdout
    output_file.close()
    sys.exit()

xmin = -2000   # ps
xmax = 2000    # ps
bin_width = 20  # ps

bins = np.arange(xmin, xmax + bin_width, bin_width)

counts, edges = np.histogram(delta_t, bins=bins)
centers = (edges[:-1] + edges[1:]) / 2

peak_position = centers[np.argmax(counts)]

fit_region = (centers > peak_position - 1000) & (centers < peak_position + 1000)
fit_x = centers[fit_region]
fit_y = counts[fit_region]

p0 = [np.max(fit_y), peak_position, np.std(delta_t)]

params, covariance = curve_fit(gaussian, fit_x, fit_y, p0=p0, bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf]))

A, mu, sigma = params
CTR_FWHM = 2.355 * sigma

param_errors = np.sqrt(np.diag(covariance))
A_err, mu_err, sigma_err = param_errors
CTR_FWHM_err = 2.355 * sigma_err

print()
print("CTR RESULTS:")
print(f"Mean = {mu:.2f} ps")
print(f"Sigma = {sigma:.2f} ps")
print(f"Sigma error = {sigma_err:.2f} ps")
print(f"CTR FWHM = {CTR_FWHM:.2f} ps")
print(f"CTR FWHM error = {CTR_FWHM_err:.2f} ps")

##############################################

plt.figure(figsize=(8, 5))

plt.hist(delta_t, bins=bins, alpha=0.5, label="Measured data")

x = np.linspace(-2000, 2000, 800)
plt.plot(x, gaussian(x, *params), linewidth=2, label=f"Gaussian fit\nCTR = {CTR_FWHM:.1f} ps")
plt.axvline(mu, linestyle="--", label=f"Mean = {mu:.1f} ps")
plt.xlabel(r"$t_{CH1}-t_{CH2}$ (ps)")
plt.ylabel("Counts")
plt.title(f"{MEASUREMENT_LABEL}\n"
          f"Coincidence Timing Resolution (511 keV gated)")

plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig(plot_filename, dpi=300)
plt.show()


##############################################
print()
print("Statistics:")
print(f"Total coincidence events : {len(delta_t)}")
print(f"Mean                    : {np.mean(delta_t):.2f} ps")
print(f"Std (raw)               : {np.std(delta_t):.2f} ps")
print(f"Median                  : {np.median(delta_t):.2f} ps")
print(f"Minimum                 : {np.min(delta_t):.2f} ps")
print(f"Maximum                 : {np.max(delta_t):.2f} ps")

np.savetxt(
    "delta_t_values_gated.txt",
    delta_t,
    fmt="%.3f",
    header="CH1 - CH2 time difference (ps), energy-gated on 511 keV coincidence"
)

print()
print(f"Histogram saved as : {plot_filename}")
print("Timing values saved as : delta_t_values_gated.txt")
print(f"Results saved as : {output_filename}")

sys.stdout = original_stdout
output_file.close()
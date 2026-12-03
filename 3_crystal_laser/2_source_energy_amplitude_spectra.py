import numpy as np
import matplotlib.pyplot as plt
import os
from scipy.optimize import curve_fit
from scipy.ndimage import gaussian_filter1d

plt.rcParams.update({
    "font.size": 14,
    "axes.labelsize": 14,
    "axes.titlesize": 14,
    "xtick.labelsize": 16,
    "ytick.labelsize": 16,
    "legend.fontsize": 14,
})

filename = "3_crystal_laser/data/Na22_SiPM_Crystal_teflon_wrapped_HG_36-36V_5000cts.npz"
gates_filename = "Na22_SiPM_gates_HG_36V_bigfont"

V_INDEX = 0
CH_INDEX = 1

ENERGY_METRIC = "charge"
SAMPLE_PERIOD_S = 1e-10
WINDOW_PRE_NS = 10
WINDOW_POST_NS = 200
N_BINS = 200
SMOOTH_SIGMA = 1.0
SEARCH_FRAC = 0.3
FIT_WINDOW_FRAC = 0.1
N_SIGMA_GATE = 2.0


def baseline_subtract(signal, n_baseline=100):
    return signal - np.mean(signal[:n_baseline])


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu) ** 2 / (2 * sigma ** 2))


def integrate_charge(signal, peak_index, dt, window_pre, window_post):
    start = max(peak_index - window_pre, 0)
    end = min(peak_index + window_post, len(signal))
    return np.trapz(signal[start:end], dx=dt)


def compute_energy(amplitude, v_index, ch_index, dt, n_baseline=100,
                    window_pre_samples=1, window_post_samples=1):
    n_events = amplitude.shape[1]
    amp_energy = np.empty(n_events)
    charge_energy = np.empty(n_events)
    for event in range(n_events):
        ch = baseline_subtract(amplitude[v_index, event, :, ch_index], n_baseline)
        peak_index = np.argmax(ch)
        amp_energy[event] = ch[peak_index]
        charge_energy[event] = integrate_charge(
            ch, peak_index, dt, window_pre_samples, window_post_samples
        )
    return amp_energy, charge_energy


def find_photopeak(energy, label, n_bins=N_BINS, smooth_sigma=SMOOTH_SIGMA,
                    search_frac=SEARCH_FRAC, fit_window_frac=FIT_WINDOW_FRAC):

    bin_width = (energy.max() - energy.min()) / n_bins
    edges = np.arange(energy.min(), energy.max() + bin_width, bin_width)
    counts, edges = np.histogram(energy, bins=edges)
    centers = (edges[:-1] + edges[1:]) / 2

    smoothed = gaussian_filter1d(counts.astype(float), sigma=smooth_sigma)

    search_mask = centers > search_frac * centers.max()

    if not np.any(search_mask):
        raise RuntimeError(
            f"[{label}] Search region above {search_frac*100:.0f}% of max "
            f"is empty. Lower SEARCH_FRAC."
        )

    search_indices = np.where(search_mask)[0]
    peak_idx = search_indices[np.argmax(smoothed[search_mask])]
    peak_pos = centers[peak_idx]

    window = fit_window_frac * peak_pos
    fit_mask = (centers > peak_pos - window) & (centers < peak_pos + window)

    fit_x = centers[fit_mask]
    fit_y = counts[fit_mask]

    p0 = [np.max(fit_y), peak_pos, window / 2]

    params, _ = curve_fit(
        gaussian, fit_x, fit_y, p0=p0,
        bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf])
    )

    A, mu, sigma = params

    return {
        "mu": mu,
        "sigma": sigma,
        "centers": centers,
        "counts": counts,
        "params": params,
        "fit_x": fit_x,
    }


def plot_photopeak(result, label, xlabel, filename_suffix):
    plt.figure(figsize=(9, 5))
    plt.hist(
        result["centers"], bins=len(result["centers"]),
        weights=result["counts"], alpha=0.5, label="Energy spectrum"
    )
    x = np.linspace(result["centers"].min(), result["centers"].max(), 800)
    plt.plot(x, gaussian(x, *result["params"]), linewidth=2, label="Gaussian fit")
    mu, sigma = result["mu"], result["sigma"]
    gate_low = mu - N_SIGMA_GATE * sigma
    gate_high = mu + N_SIGMA_GATE * sigma
    plt.axvline(mu, linestyle="--", color="k")
    plt.axvline(gate_low, linestyle=":", color="r", label=f"±{N_SIGMA_GATE}σ gate")
    plt.axvline(gate_high, linestyle=":", color="r")
    plt.text(
        0.98, 0.54,
        f"mu = {mu:.4g}\nsigma = {sigma:.4g}\ngate = [{gate_low:.4g}, {gate_high:.4g}]",
        transform=plt.gca().transAxes,
        ha="right", va="top", fontsize=11,
        bbox=dict(facecolor="white", alpha=0.8),
    )
    plt.xlabel(xlabel)
    plt.ylabel("Counts")
    plt.title(label)
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(gates_filename + f"_{filename_suffix}.png", dpi=300)
    plt.show()


data = np.load(filename, allow_pickle=True)
amplitude = data["amplitude"]

print("amplitude shape:", amplitude.shape)

if "time" in data.files:
    time = data["time"]
    dt = float(time[V_INDEX, 0, 1] - time[V_INDEX, 0, 0])
    print(f"Sample period from data: {dt:.3e} s")
else:
    dt = SAMPLE_PERIOD_S
    print(f"WARNING: no time array in file, using hardcoded SAMPLE_PERIOD_S = {dt:.3e} s")

window_pre_samples = int(round(WINDOW_PRE_NS * 1e-9 / dt))
window_post_samples = int(round(WINDOW_POST_NS * 1e-9 / dt))

amp_energy, charge_energy = compute_energy(
    amplitude, V_INDEX, CH_INDEX, dt,
    window_pre_samples=window_pre_samples,
    window_post_samples=window_post_samples,
)

result_amp = find_photopeak(amp_energy, "CH2 amplitude")
result_charge = find_photopeak(charge_energy, "CH2 charge")

print()
print("CH2 amplitude photopeak: mu = {:.4f} V, sigma = {:.4f} V".format(
    result_amp["mu"], result_amp["sigma"]))
print("CH2 charge photopeak: mu = {:.4e} V*s, sigma = {:.4e} V*s".format(
    result_charge["mu"], result_charge["sigma"]))

gate_amp_low = result_amp["mu"] - N_SIGMA_GATE * result_amp["sigma"]
gate_amp_high = result_amp["mu"] + N_SIGMA_GATE * result_amp["sigma"]

gate_charge_low = result_charge["mu"] - N_SIGMA_GATE * result_charge["sigma"]
gate_charge_high = result_charge["mu"] + N_SIGMA_GATE * result_charge["sigma"]

print()
print(f"CH2 amplitude gate ({N_SIGMA_GATE} sigma): [{gate_amp_low:.4f}, {gate_amp_high:.4f}] V")
print(f"CH2 charge gate ({N_SIGMA_GATE} sigma): [{gate_charge_low:.4e}, {gate_charge_high:.4e}] V*s")

plot_photopeak(result_amp, "CH2 amplitude", "Pulse height [V]", "amplitude")
plot_photopeak(result_charge, "CH2 charge", "Integrated charge [V*s]", "charge")

np.savez(
    gates_filename + ".npz",
    mu_amp=result_amp["mu"], sigma_amp=result_amp["sigma"],
    gate_amp_low=gate_amp_low, gate_amp_high=gate_amp_high,
    mu_charge=result_charge["mu"], sigma_charge=result_charge["sigma"],
    gate_charge_low=gate_charge_low, gate_charge_high=gate_charge_high,
    window_pre_ns=WINDOW_PRE_NS, window_post_ns=WINDOW_POST_NS,
)

print()
print(f"Gates saved to {gates_filename}.npz")
print(f"Selected energy metric for gating downstream: {ENERGY_METRIC}")
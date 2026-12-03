import numpy as np
import matplotlib.pyplot as plt
import os
from scipy.optimize import curve_fit
from scipy.ndimage import gaussian_filter1d

filename = "Laser_SiPM_Crystal_teflon_wrapped_36V_OD20_8000cts_High_Gain.npz"
gates_filename = "Na22_SiPM_gates_HG_36V"

V_INDEX = 0

BIN_WIDTH_MV = 0.8        
SMOOTH_SIGMA = 1.0
SEARCH_FRAC = 0.3    #0.2 if not enough events?     
FIT_WINDOW_FRAC = 0.1     
N_SIGMA_GATE = 2.0

def baseline_subtract(signal, n_baseline=100):
    return signal - np.mean(signal[:n_baseline])


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu)**2 / (2 * sigma**2))


def compute_energy(amplitude, v_index, ch_index, n_baseline=100):
    n_events = amplitude.shape[1]
    energies = np.empty(n_events)
    for event in range(n_events):
        ch = baseline_subtract(amplitude[v_index, event, :, ch_index], n_baseline)
        energies[event] = np.max(ch)
    return energies


def find_photopeak(energy, label, bin_width_mv=BIN_WIDTH_MV, smooth_sigma=SMOOTH_SIGMA,
                    search_frac=SEARCH_FRAC, fit_window_frac=FIT_WINDOW_FRAC):

    bin_width_v = bin_width_mv * 1e-3

    edges = np.arange(energy.min(), energy.max() + bin_width_v, bin_width_v)
    counts, edges = np.histogram(energy, bins=edges)
    centers = (edges[:-1] + edges[1:]) / 2

    smoothed = gaussian_filter1d(counts.astype(float), sigma=smooth_sigma)

    search_mask = centers > search_frac * centers.max()

    if not np.any(search_mask):
        raise RuntimeError(
            f"[{label}] Search region above {search_frac*100:.0f}% of max "
            f"pulse height is empty. Lower SEARCH_FRAC."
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


def plot_photopeak(result, label):
    plt.figure(figsize=(7, 4))
    plt.hist(
        result["centers"], bins=len(result["centers"]),
        weights=result["counts"], alpha=0.5, label="Energy spectrum"
    )
    x = np.linspace(result["centers"].min(), result["centers"].max(), 800)
    plt.plot(x, gaussian(x, *result["params"]), linewidth=2, label="Gaussian fit")
    mu, sigma = result["mu"], result["sigma"]
    plt.axvline(mu, linestyle="--", color="k")
    plt.axvline(mu - N_SIGMA_GATE * sigma, linestyle=":", color="r", label=f"±{N_SIGMA_GATE}σ gate")
    plt.axvline(mu + N_SIGMA_GATE * sigma, linestyle=":", color="r")
    plt.xlabel("Pulse height [V]")
    plt.ylabel("Counts")
    plt.title(f"{label}")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(gates_filename + ".png", dpi=300)
    plt.show()


data = np.load(filename, allow_pickle=True)
amplitude = data["waveform"]

print("amplitude shape:", amplitude.shape)

energy_CH2 = compute_energy(amplitude, V_INDEX, ch_index=1)
#energy_CH4 = compute_energy(amplitude, V_INDEX, ch_index=3)

result2 = find_photopeak(energy_CH2, "CH2")
#result4 = find_photopeak(energy_CH4, "CH4")

print()
print("CH2 photopeak: mu = {:.4f} V, sigma = {:.4f} V".format(result2["mu"], result2["sigma"]))
#print("CH4 photopeak: mu = {:.4f} V, sigma = {:.4f} V".format(result4["mu"], result4["sigma"]))

gate2_low = result2["mu"] - N_SIGMA_GATE * result2["sigma"]
gate2_high = result2["mu"] + N_SIGMA_GATE * result2["sigma"]

#gate4_low = result4["mu"] - N_SIGMA_GATE * result4["sigma"]
#gate4_high = result4["mu"] + N_SIGMA_GATE * result4["sigma"]

print()
print(f"CH2 gate ({N_SIGMA_GATE} sigma): [{gate2_low:.4f}, {gate2_high:.4f}] V")
#print(f"CH4 gate ({N_SIGMA_GATE} sigma): [{gate4_low:.4f}, {gate4_high:.4f}] V")

plot_photopeak(result2, "CH2")
#plot_photopeak(result4, "CH4")

np.savez(
    gates_filename + ".npz",
    mu3=result2["mu"], sigma3=result2["sigma"],
    gate3_low=gate2_low, gate3_high=gate2_high,
)

print()
print(f"Gates saved to {os.path.join('Source', gates_filename + '.npz')}")
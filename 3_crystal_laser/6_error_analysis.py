import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

VOLTAGE = 36
OD_REFERENCE = 2.0
SIPM_THRESHOLD = 0.15
LASER_THRESHOLD = 1.25
INVERT_SIPM = False
BIN_WIDTH = 2
PLOT_RANGE_SIGMA = 14  


DATASETS = [
    dict(
        od=2.0,
        filename="3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD20_8000cts_High_Gain.npz",
        bin_width=2.0,
    ),
    dict(
        od=1.7,
        filename="3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD17_8000cts_High_Gain.npz",
        bin_width=2.0,
    ),
    dict(
        od=1.5,
        filename="3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD15_8000cts_High_Gain.npz",
        bin_width=1.5,
    ),
    dict(
        od=1.0,
        filename="3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD10_8000cts_High_Gain.npz",
        bin_width=1.0,
    ),
]

OUTPUT_SUMMARY_PLOT = "SPTR_vs_energy_summary.png"
OUTPUT_SUMMARY_DATA = "SPTR_vs_energy_summary.npz"

COLOR_PRIMARY = "#1F3864"
COLOR_SECONDARY = "#6C93B8"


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
    t_cross = (
        rising_time[i]
        + (threshold - rising[i])
        * (rising_time[i + 1] - rising_time[i])
        / (rising[i + 1] - rising[i])
    )
    return t_cross


def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu) ** 2 / (2 * sigma ** 2))


def analyse_dataset(cfg):

    od = cfg["od"]
    data = np.load(cfg["filename"], allow_pickle=True)
    waveform = data["waveform"]
    voltages = data["voltages"]

    v_index = np.where(voltages == VOLTAGE)[0][0]

    amplitudes = []
    for event in range(waveform.shape[1]):
        sipm = waveform[v_index, event, :, 1, 0]
        sipm = baseline_subtract(sipm, invert=INVERT_SIPM)
        amplitudes.append(np.max(sipm))
    amplitudes = np.array(amplitudes)

    print(f"  amplitude range: {amplitudes.min():.4f} - {amplitudes.max():.4f} V, mean={amplitudes.mean():.4f} V")

    selected_events = np.arange(waveform.shape[1])

    delta_t = []
    for event in selected_events:
        time_sipm = waveform[v_index, event, :, 0, 0]
        sipm = waveform[v_index, event, :, 1, 0]
        sipm = baseline_subtract(sipm, invert=INVERT_SIPM)

        time_laser = waveform[v_index, event, :, 0, 2]
        laser = waveform[v_index, event, :, 1, 2]
        laser = baseline_subtract(laser)

        t_sipm = find_threshold_time(time_sipm, sipm, SIPM_THRESHOLD, search_start=40e-9, search_end=90e-9)
        t_laser = find_threshold_time(time_laser, laser, LASER_THRESHOLD)

        if t_sipm is None or t_laser is None:
            continue

        delta_t.append((t_sipm - t_laser) * 1e12)

    delta_t = np.array(delta_t)
    n_valid = len(delta_t)

    print(f"OD {od}: {n_valid} valid timing events (of {len(selected_events)} selected)")

    if n_valid < 20:
        print(f"  -> not enough events")
        return None

    mean_est = np.mean(delta_t)
    std_est = np.std(delta_t)

    hist_low = mean_est - 5 * std_est
    hist_high = mean_est + 5 * std_est

    bin_width = cfg.get("bin_width", BIN_WIDTH)
    bins = np.arange(hist_low, hist_high + bin_width, bin_width)
    counts, bins = np.histogram(delta_t, bins=bins)
    centers = (bins[:-1] + bins[1:]) / 2

    peak_position = centers[np.argmax(counts)]
    fit_region = (centers > peak_position - 5 * std_est) & (centers < peak_position + 5 * std_est)
    fit_x = centers[fit_region]
    fit_y = counts[fit_region]

    p0 = [np.max(fit_y), peak_position, std_est]

    try:
        params, pcov = curve_fit(
            gaussian, fit_x, fit_y, p0=p0,
            bounds=([0, -np.inf, 0], [np.inf, np.inf, np.inf]),
            maxfev=5000,
        )
    except RuntimeError as exc:
        print(f" fit failed: {exc}")
        return None

    A, mu, sigma = params
    A_err, mu_err, sigma_err = np.sqrt(np.diag(pcov))

    FWHM = 2.355 * sigma
    FWHM_err = 2.355 * sigma_err

    print(f"  FWHM = {FWHM:.1f} +/- {FWHM_err:.1f} ps")
    print(f"  mean = {mu:.1f} +/- {mu_err:.1f} ps")

    x_low = mu - PLOT_RANGE_SIGMA * sigma
    x_high = mu + PLOT_RANGE_SIGMA * sigma

    plt.figure(figsize=(8, 5))
    plt.hist(delta_t, bins=bins, alpha=0.5, label="Timing data")

    x = np.linspace(x_low, x_high, 500)
    plt.plot(x, gaussian(x, *params), label=f"Gaussian fit\nFWHM = {FWHM:.1f} ps")
    plt.axvline(mu, linestyle="--", label=f"Mean = {mu:.1f} ps")
    plt.xlim(x_low, x_high)

    plt.xlabel("SiPM - laser time [ps]")
    plt.ylabel("Counts #")
    plt.title(f"{VOLTAGE} V, OD{od} — timing distribution")
    plt.text(
        0.98, 0.53,
        f"SiPM Threshold = {SIPM_THRESHOLD} V\nLaser Threshold = {LASER_THRESHOLD} V",
        transform=plt.gca().transAxes,
        ha="right", va="bottom", fontsize=9,
        bbox=dict(facecolor="white", alpha=0.8),
    )
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(f"SPTR_histogram_{VOLTAGE}V_OD{od}.png", dpi=300, bbox_inches="tight")
    plt.show()

    return dict(
        od=od,
        n_valid=n_valid,
        A=A, A_err=A_err,
        mu=mu, mu_err=mu_err,
        sigma=sigma, sigma_err=sigma_err,
        fwhm=FWHM, fwhm_err=FWHM_err,
        delta_t=delta_t, bins=bins, params=params,
    )


results = []
for cfg in DATASETS:
    res = analyse_dataset(cfg)
    if res is not None:
        results.append(res)

if len(results) == 0:
    raise RuntimeError("No dataset could be fit -- check filenames/paths in CONFIG.")

results.sort(key=lambda r: r["od"], reverse=True)

od_values = np.array([r["od"] for r in results])
fwhm_values = np.array([r["fwhm"] for r in results])
fwhm_errors = np.array([r["fwhm_err"] for r in results])
relative_energy = 10 ** (OD_REFERENCE - od_values)

fig, ax = plt.subplots(figsize=(7, 5))

ax.errorbar(
    relative_energy, fwhm_values, yerr=fwhm_errors,
    fmt="o", markersize=7, capsize=4, linewidth=1.5,
    color=COLOR_PRIMARY, ecolor=COLOR_SECONDARY, markerfacecolor=COLOR_PRIMARY,
)

for x, y, od in zip(relative_energy, fwhm_values, od_values):
    ax.annotate(f"OD {od}", (x, y), textcoords="offset points", xytext=(8, 6), fontsize=8)

ax.set_xlabel("Relative emulated energy (a.u.)")
ax.set_ylabel("Timing resolution FWHM [ps]")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(OUTPUT_SUMMARY_PLOT, dpi=300, bbox_inches="tight")
plt.show()

np.savez_compressed(
    OUTPUT_SUMMARY_DATA,
    od=od_values,
    relative_energy=relative_energy,
    fwhm_ps=fwhm_values,
    fwhm_err_ps=fwhm_errors,
)

print(f"\nSummary plot saved to: {OUTPUT_SUMMARY_PLOT}")
print(f"Summary data saved to: {OUTPUT_SUMMARY_DATA}")
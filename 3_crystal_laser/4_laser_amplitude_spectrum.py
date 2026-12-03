import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

filename = "3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD20_8000cts_High_Gain.npz"

data = np.load(filename, allow_pickle=True)
waveform = data["waveform"]
voltages = data["voltages"]
channels = data["channels"]

voltage_index = 0
channel_index = 1
voltage = voltages[voltage_index]
N_WAVEFORMS = waveform.shape[1]

data_ch = waveform[voltage_index, :, :, :, channel_index]
time = data_ch[:, :, 0]
signal = data_ch[:, :, 1]

N_BASELINE = int(0.10 * signal.shape[1])
baseline = np.mean(signal[:, :N_BASELINE], axis=1)
signal_corrected = signal - baseline[:, np.newaxis]

pulse_amplitude = np.max(signal_corrected, axis=1)

def gaussian(x, A, mu, sigma):
    return A * np.exp(-(x - mu)**2 / (2 * sigma**2))

N_BINS = 80
counts, bin_edges = np.histogram(pulse_amplitude, bins=N_BINS)
centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

initial_guess = [counts.max(), np.mean(pulse_amplitude), np.std(pulse_amplitude)]
params, covariance = curve_fit(gaussian, centers, counts, p0=initial_guess)

A, mu, sigma = params
sigma = abs(sigma)

print("\n" + "=" * 50)
print("LASER AMPLITUDE SPECTRUM")
print("=" * 50)
print(f"Voltage: {voltage} V")
print(f"Channel: {channels[channel_index]}")
print(f"Events: {N_WAVEFORMS}")
print(f"Gaussian mean = {mu:.6g} V")
print(f"Gaussian sigma = {sigma:.6g} V")

plt.figure(figsize=(7, 4))

plt.hist(pulse_amplitude, bins=bin_edges, alpha=0.5, label="Laser amplitude spectrum")

x = np.linspace(pulse_amplitude.min(), pulse_amplitude.max(), 800)
plt.plot(x, gaussian(x, *params), linewidth=2, label="Gaussian fit")

plt.xlabel("Pulse height [V]")
plt.ylabel("Counts")
plt.title(f"Laser amplitude spectrum — {voltage:.0f} V, OD {data['OD']}, Tune {data['tune']}")
plt.grid(alpha=0.3)
plt.legend()
plt.tight_layout()
plt.show()

plt.figure(figsize=(8, 5))

for k in range(min(20, N_WAVEFORMS)):
    plt.plot(time[k] * 1e9, signal_corrected[k], alpha=0.3)

plt.xlabel("Time [ns]")
plt.ylabel("Voltage [V]")
plt.title(f"Laser waveforms — {channels[channel_index]}")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.show()

output_filename = f"Laser_spectrum_{voltage:.0f}V_OD{data['OD']}_{channels[channel_index]}.npz"

np.savez_compressed(
    output_filename,
    voltage=voltage,
    channel=channels[channel_index],
    pulse_amplitude=pulse_amplitude,
    centers=centers,
    counts=counts,
    gaussian_params=params,
    mu=mu,
    sigma=sigma
)

print("\nSaved:", output_filename)
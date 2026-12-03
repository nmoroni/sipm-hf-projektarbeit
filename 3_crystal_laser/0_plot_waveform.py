import numpy as np
import matplotlib.pyplot as plt

FILENAME = "3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD10_8000cts_High_Gain.npz"
VOLTAGE = 36
CHANNEL_INDEX = 0
N_WAVEFORMS_TO_PLOT = 1000

data = np.load(FILENAME, allow_pickle=True)
waveform = data["waveform"]
voltages = data["voltages"]

v_index = np.where(voltages == VOLTAGE)[0][0]

n_events = waveform.shape[1]
random_events = np.random.choice(n_events, size=N_WAVEFORMS_TO_PLOT, replace=False)

plt.figure(figsize=(9, 5))

for event in random_events:
    time = waveform[v_index, event, :, 0, CHANNEL_INDEX]
    signal = waveform[v_index, event, :, 1, CHANNEL_INDEX]

    baseline = np.mean(signal[:100])
    signal_corrected = signal - baseline

    plt.plot(time * 1e9, signal_corrected, alpha=0.7, label=f"Event {event}")

plt.xlabel("Time [ns]")
plt.ylabel("Voltage [V]")
plt.title(f"Random SiPM waveforms — {VOLTAGE} V")
plt.grid(alpha=0.3)
plt.legend()
plt.tight_layout()
plt.show()
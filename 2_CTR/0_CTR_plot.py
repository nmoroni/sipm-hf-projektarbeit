import numpy as np
import matplotlib.pyplot as plt

filename = "Source/CTR_SiPM_40-40V_5000cts.npz"

data = np.load(filename, allow_pickle=True)

time_array = data["time"]
amplitude = data["amplitude"]
voltages = data["voltages"]
channels = data["channels"]

print("Voltages:", voltages)
print("Amplitude shape:", amplitude.shape)
print("Channels:", channels)


voltage_to_analyse = 44
event = 10
v_index = np.argmin(np.abs(voltages - voltage_to_analyse))

print(f"Voltage {voltages[v_index]} V")
print(f"Event {event}")


time = time_array[v_index, event, :]

plt.figure(figsize=(10,5))

for ch_idx, ch_name in enumerate(channels):
    signal = amplitude[v_index, event, :, ch_idx]
    plt.plot(time*1e9, signal, label=ch_name)

plt.xlabel("Time [ns]")
plt.ylabel("Amplitude [V]")
plt.legend()
plt.grid()
plt.show()

#channels_to_plot = [0, 1]  # time
#channels_to_plot = [2, 3]  # energy

#plt.figure(figsize=(10, 5))
#for ch_idx in channels_to_plot:
#    signal = amplitude[v_index, event, :, ch_idx]
#    plt.plot(time * 1e9, signal, label=channels[ch_idx])

#plt.xlabel("Time [ns]")
#plt.ylabel("Amplitude [V]")
#plt.legend()
#plt.grid()
#plt.show()


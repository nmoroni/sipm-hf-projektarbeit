import numpy as np
import matplotlib.pyplot as plt
import zipfile
import struct
import os

plt.rcParams.update({
    "font.size": 14,
    "axes.labelsize": 14,
    "xtick.labelsize": 13,
    "ytick.labelsize": 13,
    "legend.fontsize": 12,
})

VOLTAGE = 36
LASER_FILE = "3_crystal_laser/data/Laser_SiPM_Crystal_teflon_wrapped_36V_OD20_8000cts_High_Gain.npz"
NA22_FILE = "3_crystal_laser/data/Na22_SiPM_Crystal_teflon_wrapped_HG_36-36V_5000cts.npz"          # <-- adapt
NA22_GATES_FILE = "3_crystal_laser/Na22_SiPM_gates_HG_36V.npz"
OUTPUT_FILE = "3_crystal_laser/results_LE/na22_laser_overlay_36V_OD2.0.png"

CH_ENERGY = 1
N_BASELINE = 100
CHUNK_SIZE = 500
N_BINS = 200
X_RANGE_MV = None          # e.g. (0, 200); None = automatic

COLOR_PRIMARY = "#1E3C98"
COLOR_SECONDARY = "#5A6B7B"
COLOR_NA22 = "#DB521C"


def open_waveform(filename):
    try:
        z = zipfile.ZipFile(filename)
        info = z.getinfo("waveform.npy")
        if info.compress_type != 0:
            raise ValueError
        with open(filename, "rb") as fh:
            fh.seek(info.header_offset)
            header = fh.read(30)
            name_len, extra_len = struct.unpack("<HH", header[26:30])
            fh.seek(info.header_offset + 30 + name_len + extra_len)
            version = np.lib.format.read_magic(fh)
            if version == (1, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(fh)
            else:
                shape, fortran, dtype = np.lib.format.read_array_header_2_0(fh)
            if fortran:
                raise ValueError
            offset = fh.tell()
        return np.memmap(filename, dtype=dtype, mode="r", offset=offset, shape=shape)
    except (KeyError, ValueError, zipfile.BadZipFile):
        return np.load(filename, allow_pickle=True)["waveform"]


def energy_amplitudes(filename, voltage):
    waveform = open_waveform(filename)
    voltages = np.atleast_1d(np.load(filename, allow_pickle=True)["voltages"])
    v_index = np.where(voltages == voltage)[0][0]

    n_events = waveform.shape[1]
    amp = np.empty(n_events)
    for start in range(0, n_events, CHUNK_SIZE):
        block = np.asarray(waveform[v_index, start:start + CHUNK_SIZE, :, 1, CH_ENERGY])
        block = block - block[:, :N_BASELINE].mean(axis=1, keepdims=True)
        amp[start:start + len(block)] = block.max(axis=1)
    return amp


NA22_CH_ENERGY = 1

def load_na22_amplitudes():
    data = np.load(NA22_FILE, allow_pickle=True)
    print("Na22 channels:", data["channels"], "| voltages:", data["voltages"])

    amplitude = data["amplitude"]
    n_events = amplitude.shape[1]
    amp = np.empty(n_events)
    for start in range(0, n_events, CHUNK_SIZE):
        block = amplitude[0, start:start + CHUNK_SIZE, :, NA22_CH_ENERGY]
        block = block - block[:, :N_BASELINE].mean(axis=1, keepdims=True)
        amp[start:start + len(block)] = block.max(axis=1)
    return amp


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    laser = energy_amplitudes(LASER_FILE, VOLTAGE) * 1e3     # mV
    na22 = load_na22_amplitudes() * 1e3                      # mV

    gates = np.load(NA22_GATES_FILE)
    low, high = float(gates["gate_amp_low"]) * 1e3, float(gates["gate_amp_high"]) * 1e3

    if X_RANGE_MV is None:
        lo = min(np.percentile(laser, 0.5), np.percentile(na22, 0.5))
        hi = max(np.percentile(laser, 99.5), np.percentile(na22, 99.5))
        X_RANGE_MV = (lo, hi)
    edges = np.linspace(*X_RANGE_MV, N_BINS + 1)

    c_laser, _ = np.histogram(laser, bins=edges)
    c_na22, _ = np.histogram(na22, bins=edges)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.axvspan(low, high, color="grey", alpha=0.2,
               label=f"Na-22 $\\pm2\\sigma$ window\n[{low:.1f}, {high:.1f}] mV")
    ax.stairs(c_na22 / c_na22.max(), edges, fill=True, color=COLOR_NA22,
              alpha=0.5, label="Na-22 (511 keV)")
    ax.stairs(c_laser / c_laser.max(), edges, fill=True, color=COLOR_SECONDARY,
              alpha=0.6, label="Laser OD 2.0")
    ax.stairs(c_laser / c_laser.max(), edges, color=COLOR_PRIMARY, linewidth=1.2)

    ax.set_xlabel("Energy-channel pulse height [mV]")
    ax.set_ylabel("Counts (normalised to peak)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUTPUT_FILE, dpi=300)
    plt.show()

    print(f"Laser OD2.0 mean pulse height: {laser.mean():.1f} mV (median {np.median(laser):.1f} mV)")
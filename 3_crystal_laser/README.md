# 3 — Energy-dependent timing resolution (crystal + laser)

Studies how the timing resolution scales with the amount of detected light. A LYSO crystal (2×2×3 mm³, Teflon-wrapped) is coupled to Board I. First, a Na-22 source is used to locate the 511 keV photopeak in the energy channel. The PiLAS laser is then attenuated with neutral-density filters (OD 2.0, 1.7, 1.5, 1.0) so that its pulses produce signals equivalent to different deposited energies, and the laser–SiPM timing resolution is measured for each setting.

## Scripts

| Script | Type | Description |
|---|---|---|
| `0_plot_waveform.py` | Quick look | Overlays a number of raw waveforms from one file. |
| `1_source_scan.py` | Acquisition | Na-22 waveform acquisition (timing + energy channels). |
| `2_source_amplitude_spectrum.py` | Analysis | Amplitude spectrum and 511 keV gate (amplitude only, earlier version). |
| `2_source_energy_amplitude_spectra.py` | Analysis | Na-22 spectrum in amplitude **and** integrated charge, photopeak fit and gate → `Na22_SiPM_gates_HG_36V.npz`. |
| `3_laser_time_res_scan.py` | Acquisition | Laser waveform acquisition for one OD filter setting. |
| `4_laser_amplitude_spectrum.py` | Analysis | Amplitude spectrum of the laser pulses on the energy channel. |
| `5_laser_time_res_analysis.py` | Analysis | Timing resolution for a single OD dataset (leading-edge threshold, Gaussian fit of Δt). |
| `6_error_analysis.py` | Analysis | All four OD datasets: FWHM with fit uncertainty (FWHM_err = 2.355 σ_err) and summary plot vs. OD. |
| `7_laser_time_res_gated_analysis.py` | Analysis | **Final analysis.** Applies the Na-22 photopeak gate, uses per-OD bin widths (`BIN_WIDTHS`) and reads the large `.npz` files in chunks. Output in `results_LE/`. |
| `8_overlay.py` | Plot | Overlays the Na-22 spectrum and the laser amplitude distribution to show the equivalent energy. |

## Data layout

```
3_crystal_laser/
├── data/
│   ├── Na22_SiPM_Crystal_teflon_wrapped_HG_36-36V_5000cts.npz
│   └── Laser_SiPM_Crystal_teflon_wrapped_36V_OD{20,17,15,10}_8000cts_High_Gain.npz
├── Na22_SiPM_gates_HG_36V.npz      # written by 2_source_energy_amplitude_spectra.py
└── results_LE/                     # written by 7_laser_time_res_gated_analysis.py and 8_overlay.py
```

Channels: `CH_SIPM = 0` (timing), `CH_ENERGY = 1`, `CH_LASER = 2` (laser trigger).

## Key parameters

`SIPM_THRESHOLD`, `LASER_THRESHOLD` (V), `SIPM_SEARCH_WINDOW`, `N_SIGMA_GATE`, and `BIN_WIDTHS` (ps per OD: a fixed bin width inflates the fitted width for the narrower, high-light peaks).

## Run

From the repository root:

```bash
python 3_crystal_laser/2_source_energy_amplitude_spectra.py
python 3_crystal_laser/7_laser_time_res_gated_analysis.py
python 3_crystal_laser/8_overlay.py
```

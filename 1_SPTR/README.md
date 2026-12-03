# 1 — Single-photon time resolution (SPTR)

Measures the SPTR of the bare SiPM on the HF readout board with the PiLAS pulsed laser. The laser is attenuated so that most events contain a single detected photon. The time difference between the laser trigger and the SiPM signal is histogrammed, restricted to events with a 1 p.e. amplitude. If needed, a scan can be performed to find the ideal focal position of the SiPM for the experiment.

## Scripts (run in this order)

| Script | Type | Description |
|---|---|---|
| `0_focal_scan/xzscanfaster2.py` | Acquisition | XZ/YZ scan of the laser spot with the Corvus stage to find the focal position on the SiPM. Saves amplitude maps as `.svg`/`.png`. Taken unchanged from the lab computer. |
| `1_SPTR_scan.py` | Acquisition | Ramps the bias voltage and records `N_WAVEFORMS` oscilloscope waveforms per voltage (SiPM on CH1, laser trigger on CH3). |
| `2_SPTR_1pe.py` | Analysis | Builds the amplitude spectrum, finds the 1 p.e. peak and stores the amplitude window used to select single-photon events. |
| `3_SPTR_analysis.py` | Analysis | Applies the 1 p.e. window, extracts SiPM (CFD) and laser (threshold) timestamps, fits the Δt distribution and reports the SPTR (FWHM). |

## Data layout

Expected folders (relative to the repository root):

```
1_SPTR/
├── data/            # raw .npz files from 1_SPTR_scan.py
├── 1pe_windows/     # written by 2_SPTR_1pe.py
└── sptr_results/    # written by 3_SPTR_analysis.py
```

The focus state (`focused` / `defocused`) and gain (`HG` / `LG`) are parsed from the file name. `1_SPTR_scan.py` adds both to the file name and the metadata from the variables `alignment` and `gain`, which have to be set by hand before each run (`focused` or `defocused`; `HG` or `LG`), e.g. `SiPM_34-50V_Tune20_OD6_1500cts_Z20.165mm_focused_HG.npz`.

Each raw `.npz` contains `waveform` with shape `[n_voltages, n_events, n_samples, 2 (time/amplitude), 2 (channel)]` together with the metadata `voltages`, `channels`, `OD`, `z_position`, `alignment`, `frequency`.

## Key parameters

In `3_SPTR_analysis.py`: `SIPM_CFD` (constant fraction for the SiPM timestamp, default 0.5), `LASER_THRESHOLD` (V) and the plotting switches `PLOT_EXAMPLE_EVENTS` and `PLOT_SPTR_HIST`.

## Run

```bash
PYTHONPATH=. python 1_SPTR/1_SPTR_scan.py      # lab PC only
python 1_SPTR/2_SPTR_1pe.py
python 1_SPTR/3_SPTR_analysis.py
```

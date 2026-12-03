# 2 — Coincidence time resolution (CTR)

Measures the CTR between pairs of detector boards, using back-to-back 511 keV photons from a Na-22 source. Each board provides a timing channel (HF output) and an energy channel.

## Scripts

| Script | Type | Description |
|---|---|---|
| `0_CTR_plot.py` | Quick look | Plots example waveforms from a raw file (edit `filename`). |
| `1_CTR_scan.py` | Acquisition | Records coincidence waveforms (2 timing + 2 energy channels) at the set bias voltages. |
| `2_CTR_photopeaks.py` | Analysis | Finds the 511 keV photopeak in the energy spectrum of each board and stores a ±2σ gate. |
| `3_CTR_analysis_gated.py` | Analysis | Single-file version of the CTR analysis (file names set at the top of the script). |
| `4_CTR_analysis_gated_2.py` | Analysis | **Batch version used for the final results.** Processes all files in `data/`, applies the photopeak gates, determines timestamps by leading-edge threshold, fits the Δt histogram with a Gaussian and writes a summary of all CTR values. |

## Data layout

```
2_CTR/
├── data/              # raw .npz, e.g. CTR_SiPM_High_Gain_40-40V_8000cts_II_IV.npz
├── 511_kev_events/    # photopeak gates and spectra (written by 2_CTR_photopeaks.py)
└── results/           # Δt values, histograms and CTR_results_gated_ALL.txt
```

File names have to end in `<board>_<board>.npz` (e.g. `II_IV.npz`) and contain `High_Gain` or `Low_Gain`; the board pair and gain are parsed from them.

Raw `.npz` files contain `time` `[n_voltages, n_events, n_samples]`, `amplitude` `[n_voltages, n_events, n_samples, n_channels]`, and metadata (`voltages`, `channels`, `detector`, …).

## Method (summary)

1. Energy per event from the baseline-subtracted amplitude of the energy channel.
2. Gaussian fit to the 511 keV photopeak; events within 2σ in **both** boards are kept.
3. Leading-edge threshold timestamp on each timing channel, searched in a window before the pulse maximum (`WINDOW_BEFORE_PEAK_NS`).
4. Gaussian fit to the Δt histogram (`XMIN`, `XMAX`, `BIN_WIDTH` in ps); CTR = 2.355 σ.

## Run

```bash
python 2_CTR/2_CTR_photopeaks.py
python 2_CTR/4_CTR_analysis_gated_2.py
```

`2_CTR_photopeaks.py` and `4_CTR_analysis_gated_2.py` resolve paths relative to their own location and can be run from anywhere. `3_CTR_analysis_gated.py` uses paths relative to the working directory and has to be run from inside `2_CTR/`.

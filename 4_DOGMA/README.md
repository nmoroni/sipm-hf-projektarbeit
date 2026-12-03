# 4 — DOGMA readout

Plotting scripts for the DOGMA measurements with the HF boards. They read the 2D histogram `Histograms/TEST/TEST_RawToTAllChannels` (channel vs. ToT) from the `batch_0.root` file written by the DOGMA DAQ. ROOT itself is not needed: the files are read with `uproot`.

The HF board was connected to DOGMA through a provisional SMA-to-pin-header adapter. The ToT spectra show a periodic peak structure that does not change with bias voltage and is most likely caused by this connection (see report, Discussion).

## Scripts

| Script | Description |
|---|---|
| `plot_tot.py` | 2D channel-vs-ToT plot plus ToT projections for channels 1, 16, 18, 32 of one run. Written by Felix Ulrich-Pur; full documentation in [`README_plot_tot.md`](README_plot_tot.md). |
| `plot_tot_interactive.py` | One interactive window per channel for a given run. |
| `overlay_bias/plot_bias_overlay_bigfont.py` | Overlay of the ToT spectrum of one channel at 34.5 V and 40 V bias (dark-count runs), with fonts sized for the report. |
| `raw_tot_panels/plot_raw_tot_panels.py` | Raw ToT panels (source and dark runs) for the report. |
| `raw_tot_comparison/plot_raw_tot_comparison.py` | Source vs. dark-count comparison per channel, in several zoom views. |
| `raw_tot_comparison/preview_log/plot_timing_log_preview.py` | Log-scale preview of the timing channels. |

Channel mapping: 1 and 32 are energy channels, 16 and 18 are timing channels.

## Data layout

```
4_DOGMA/
└── results/
    └── <run_name>/
        └── batch_0.root
```

Run names encode the threshold, bias voltage, trigger channel, date, boards and source/dark condition, e.g. `thresh1000_ene_0fast_34_5V_trgch1ene_27_08_26_board1_3_source_0000`. The scripts in the subfolders find `results/` relative to their own location; run names are set in the `RUNS` / `SOURCE_RUN` / `DARK_RUN` constants.

## Run

```bash
python 4_DOGMA/plot_tot.py 4_DOGMA/results/<run_name>/batch_0.root            # plots go to <run_name>/plots/
python 4_DOGMA/plot_tot.py 4_DOGMA/results/<run_name>/batch_0.root --output-dir my_plots
python 4_DOGMA/overlay_bias/plot_bias_overlay_bigfont.py
```


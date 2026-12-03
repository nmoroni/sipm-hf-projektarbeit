# HF-SiPM — Projektarbeit 2026

This repository contains the code for my Projektarbeit (Technical Physics, TU Wien), carried out at the Marietta Blau Institute for Particle Physics (MBI) of the Austrian Academy of Sciences under the supervision of Dr. Stefan Gundacker and Dr. Thomas Bergauer.

The project characterises the timing performance of a high-frequency (HF) SiPM readout board (Broadcom AFBR-S4N22P014M NUV-MT SiPM), read out with oscilloscopes and with the DOGMA readout system.

## Repository layout

| Folder | Measurement | What it contains |
|---|---|---|
| [`devices/`](devices/) | — | Python drivers for the lab instruments (oscilloscopes, bias supply, laser, XYZ stage, power meter) |
| [`1_SPTR/`](1_SPTR/) | Single-photon time resolution | Laser focal scan, SPTR waveform acquisition, 1 p.e. selection and SPTR analysis |
| [`2_CTR/`](2_CTR/) | Coincidence time resolution | Na-22 coincidence acquisition, 511 keV photopeak, CTR analysis for each board pair |
| [`3_crystal_laser/`](3_crystal_laser/) | Energy-dependent timing resolution | Na-22 photopeak, laser OD scan, timing resolution vs. equivalent energy |
| [`4_DOGMA/`](4_DOGMA/) | DOGMA readout | Time-over-threshold (ToT) plots from DOGMA ROOT histograms |

Each folder has its own README describing the scripts, their inputs and outputs, and the order in which to run them. 

## Data

The raw data are **not** included in this repository. The oscilloscope waveform files (`.npz`) add up to roughly 30 GB. Each README states which files the scripts expect and where they should be placed. 

## Installation

Python ≥ 3.10 (developed with Anaconda, Python 3.13).

```bash
pip install -r requirements.txt
```

The analysis scripts only need `numpy`, `scipy`, `matplotlib` and `uproot`. The acquisition scripts also need `RsInstrument`, `pyvisa`, `pyserial`, `ThorlabsPM100` and `tqdm`, and only run on the lab PC with the instruments connected.

## Run

Run the scripts from the top folder of the repository, since the file paths inside them are relative to it:

```bash
python 3_crystal_laser/7_laser_time_res_gated_analysis.py
```

Settings such as file names, thresholds and bin widths are the upper-case constants at the top of each script.

## Sources

The acquisition scripts in `1_SPTR/`, `2_CTR/` and `3_crystal_laser/` and the SPTR analysis in `1_SPTR/` are adapted from existing code for the purposes of this project. `1_SPTR/0_focal_scan/xzscanfaster2.py` is used unchanged. The instrument drivers in `devices/` were provided by the group.

`4_DOGMA/plot_tot.py` and its documentation (`4_DOGMA/README_plot_tot.md`) were written by Felix Ulrich-Pur (MBI).

Parts of the code were developed with the help of the AI assistant Claude (Anthropic).

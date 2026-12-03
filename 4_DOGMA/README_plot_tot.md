# Channel-by-channel ToT plots

This simple script reads an existing **2D ROOT histogram** and creates:

- `tot_2d.png`: channel (X) versus time-over-threshold, ToT (Y).
- `tot_projections.png`: four ToT distributions, for channels **1, 16, 18 and 32**.

It reads the histogram at:

`Histograms/TEST/TEST_RawToTAllChannels`

Each projection selects **exactly one X bin** (the bin containing that channel number), then plots the counts in its Y bins. The displayed ToT range is **0–100**.

## Installation

Use Python 3 and install three packages:

```bash
python3 -m pip install uproot numpy matplotlib
```

No ROOT or PyROOT installation is required.

## Running the script

From the folder containing `plot_tot.py`:

```bash
python3 plot_tot.py /path/to/results/MEASUREMENT_NAME/batch_0.root
```

The two PNG images will be saved in a new `plots/` folder next to that ROOT file. To choose another output folder:

```bash
python3 plot_tot.py /path/to/batch_0.root --output-dir ./my_plots
```

## How it works

1. `uproot.open(...)` opens the ROOT file and retrieves the 2D histogram.
2. `histogram.to_numpy(flow=False)` returns `counts`, `x_edges`, and `y_edges`. The array is indexed as `counts[x_bin, y_bin]`; underflow and overflow bins are excluded.
3. The script selects the original ToT bins whose **centers** are between 0 and 100, without rebinning.
4. `pcolormesh(...)` plots the full 2D histogram. The `.T` transposes the array into the orientation expected by Matplotlib.
5. For each requested channel, `np.searchsorted(...)` finds its X bin. `tot_counts[x_bin, :]` takes all selected Y bins from **that single X bin**. `ax.stairs(...)` plots the resulting distribution using the original bin edges.

## Changing the channels

Near the top of `plot_tot.py`, change:

```python
CHANNELS = (1, 16, 18, 32)
```

The current layout is 2 × 2, so keep four channels unless you also change the subplot layout.

## Important assumptions

- The X axis uses **channel numbers as coordinates**, so coordinate `1` means channel 1. The script prints the actual selected X-bin edges for verification. If the histogram uses a different numbering convention, adjust the mapping.
- The script selects **one existing X bin per channel**, not a range of neighboring bins. It does not change the ToT bin width.
- The ToT selection uses **bin centers** in 0–100. If a histogram has a bin crossing 0 or 100, the entire bin is included or excluded based on its center; the 2D figure's visible axis is still limited to 0–100.
- These are histogram **counts**, not raw event-by-event data.

## Output example

```text
results/
└── MEASUREMENT_NAME/
    ├── batch_0.root
    └── plots/
        ├── tot_2d.png
        └── tot_projections.png
```

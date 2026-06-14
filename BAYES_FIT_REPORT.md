# Bayes_FIT Technical Report

This report summarizes the `Bayes_FIT` folder, the intent from the accompanying
email, and the runtime checks performed in this workspace.

## Email Context

The author said the shared folder contained:

- OAS model folders
- a Linux AppImage solver
- Python control files used for fitting
- experimental curves

He identified `run_models.py` as the main file. It launches the 8 simulations
for one material parameter set. He also noted that the LHS workflow was used to
generate data for a neural network and could be reused for the same purpose.

## Workflow Summary

`Bayes_FIT` is a calibration and data-generation wrapper around OAS models for
three-point bending test simulations. The baseline templates are named
`TPBT_00` through `TPBT_07`; they appear to be 8 stochastic realizations of the
same specimen/setup.

For each candidate parameter set, the workflow:

- copies every baseline template to a runtime folder with a suffix
- rewrites `materials.inp` with one `CSLMaterial` definition
- launches OAS on `master.inp`
- reads `results/LD.out`
- computes initial slope, peak load, and area up to 0.6 mm deflection

The material parameters used by the Python scripts are engineering-scale
`E`, `ft`, and `Gt`, with fixed Poisson ratio `nu = 0.2`. They are converted to
OAS fields as:

- `E0 = E / (1 - 2*nu)`
- `alpha = (1 - 4*nu) / (1 + nu)`
- `ft = ft`
- `Gt = Gt`

## File Map

`Bayes_FIT/run_models.py`

- Primary OAS runner.
- Exposes known presets `45David`, `65David`, `45LM`, and `65LM`.
- Preserves the legacy `runAll(material, suffix)` function for older scripts.
- Runs each OAS process with `OMP_NUM_THREADS=1` and `MKL_NUM_THREADS=1`.

`Bayes_FIT/response_metrics.py`

- Shared helpers for reading OAS `LD.out` files.
- Converts simulation columns to deflection [mm], CMOD [mm], and load [kN].
- Computes the legacy slope, peak, and area metrics.

`Bayes_FIT/identify.py`

- Parameter identification script for concrete `45` or `65`.
- Uses SciPy Nelder-Mead, not Levenberg-Marquardt in this cleaned snapshot.
- Logs evaluations to `log_45.npy` or `log_65.npy`.

`Bayes_FIT/run_LHS.py`

- Reads the 100 rows in `LHS_data/LHS_data.txt`.
- Converts `E` from GPa to Pa and `ft` from MPa to Pa.
- Runs the 8-model batch for each sample.
- Appends aggregate responses to `log_LHS.npy`.
- Optionally copies each realization's `LD.out` into `LHS_data/*.out`.

`Bayes_FIT/process_LHS_results.py`

- Converts `log_LHS.npy` into `LHS_data/LHS_results.txt`.
- Emits columns suitable for surrogate training:
  `E_GPa`, `ft_MPa`, `Gt_J_per_m2`, slope, peak, area, and valid count.

`Bayes_FIT/plot_models.py`

- Plots experimental curves against generated simulation curves.
- Requires external `experiments/DEFL` and `experiments/CMOD` folders.
- Writes `fit.pdf` by default.

`Bayes_FIT/OAS/run_oas.sh`

- Wrapper around the external OAS AppImage.
- Handles AppImage extraction for systems without direct FUSE support.
- Creates a local `libomp.so.5` symlink if a compatible system library exists.

## External Data Boundary

The repository intentionally excludes large artifacts. To run everything,
restore:

- `Bayes_FIT/OAS/OAS-2026-01-28_e005e079b1-x86_64.AppImage`
- `Bayes_FIT/models/TPBT_00` through `Bayes_FIT/models/TPBT_07`
- `Bayes_FIT/experiments/DEFL`
- `Bayes_FIT/experiments/CMOD`

The expected model files inside each `TPBT_*` folder are:

- `master.inp`
- `materials.inp`
- `solver.inp`
- `exporters.inp`
- `bc.inp`
- `functions.inp`
- `regions.inp`
- `gov_nodes.inp`
- `constraint.inp`
- `nodes.inp`
- `auxnodes.inp`
- `elems.inp`

The largest files are the mesh/connectivity inputs, especially `auxnodes.inp`.
They are data artifacts, not source code.

## Runtime Checks

The AppImage did not launch directly on this machine because FUSE was missing:

```text
dlopen(): error loading libfuse.so.2
AppImages require FUSE to run.
```

The extracted payload did run successfully through `Bayes_FIT/OAS/run_oas.sh`.
The produced `LD.out` format matched the Python readers:

```text
#step  time  bot_displ[m]  CMOD[m]  top_displ[m]  load[N]
```

A complete 8-realization batch was run for the first LHS row:

- input sample: `E = 32.08 GPa`, `ft = 2.388 MPa`, `Gt = 45.3 J/m2`
- suffix: `BENCH00`
- parallel wall time: `1671.7 s` (`27 min 51.7 s`)
- all 8 outputs reached simulation time `1.0`
- each `LD.out` had `168` rows

Aggregate metrics from that batch:

- mean slope: `166.6284 kN/mm`
- mean peak load: `4.4958 kN`
- mean area: `0.7988 kN mm`
- valid area count: `8`

Per-realization elapsed times:

- `TPBT_00_BENCH00`: `881.1 s`
- `TPBT_01_BENCH00`: `1671.6 s`
- `TPBT_02_BENCH00`: `1302.1 s`
- `TPBT_03_BENCH00`: `1127.3 s`
- `TPBT_04_BENCH00`: `1459.1 s`
- `TPBT_05_BENCH00`: `1142.5 s`
- `TPBT_06_BENCH00`: `1159.9 s`
- `TPBT_07_BENCH00`: `1115.6 s`

The sum of those times is about `9859 s` (`2 h 44 min`), which estimates a
serial run if each model were forced to run one after another.

## Plotting Status

The plotting code is ready, but the full figure cannot be regenerated from the
git-tracked files alone. It needs:

- restored experimental curves in `experiments/DEFL` and `experiments/CMOD`
- generated simulation outputs in `models/*/results/LD.out`

Once those are present, run:

```bash
python3 Bayes_FIT/plot_models.py --output Bayes_FIT/fit.pdf
```

## Notes For Future Agents

- Keep the repo small; do not force-add ignored data.
- Prefer `run_LHS.py --limit 1` for a smoke test before launching a full 100-row
  LHS run.
- A full LHS run is expensive: roughly 100 batches, each around the observed
  28-minute order of magnitude on this machine when 8 realizations run in
  parallel.
- The code currently has no neural-network training script; `run_LHS.py` only
  generates simulation data that could feed one.

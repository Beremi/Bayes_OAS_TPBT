# Bayes_FIT Handoff

This repository contains the small, publishable control layer for the
`Bayes_FIT` OAS calibration workflow. Large solver/model/experiment artifacts
are intentionally kept outside git and must be restored separately.

## What This Project Does

`Bayes_FIT` drives 8 OAS model realizations of a three-point bending test
(`TPBT_00` through `TPBT_07`) for a candidate concrete material parameter set.
The scripts then reduce each `results/LD.out` response curve to:

- initial slope
- peak load
- area under the load-deflection curve up to 0.6 mm

The workflow supports three use cases:

- `run_models.py`: run the 8 models for one known or custom parameter set.
- `identify.py`: fit parameters for concrete `45` or `65` with Nelder-Mead.
- `run_LHS.py`: evaluate the 100-point Latin hypercube table for surrogate or
  neural-network training data.

The original accompanying email said the shared folder contained OAS models, a
Linux AppImage, Python control scripts, and experimental curves. It also named
`run_models.py` as the main entry point and described `run_LHS.py` as the data
generator used for a neural-network dataset.

## Repository Layout

- `Bayes_FIT/run_models.py`: copies model templates, rewrites
  `materials.inp`, and launches OAS.
- `Bayes_FIT/response_metrics.py`: shared `LD.out` readers and curve metrics.
- `Bayes_FIT/identify.py`: parameter identification against concrete `45` and
  `65` aggregate targets.
- `Bayes_FIT/run_LHS.py`: batch evaluator for `LHS_data/LHS_data.txt`.
- `Bayes_FIT/process_LHS_results.py`: converts `log_LHS.npy` to
  `LHS_data/LHS_results.txt`.
- `Bayes_FIT/plot_models.py`: recreates the experiment-vs-simulation plot once
  the external experiment curves and generated model outputs exist.
- `Bayes_FIT/OAS/run_oas.sh`: wrapper around the external OAS AppImage. It
  handles extraction for systems where direct AppImage/FUSE launch is not
  available.
- `BAYES_FIT_REPORT.md`: more detailed technical notes from code inspection and
  runtime checks.

## External Artifacts Not In Git

Restore these from the original shared BayesFit data package before running the
full workflow:

- `Bayes_FIT/OAS/OAS-2026-01-28_e005e079b1-x86_64.AppImage`
- `Bayes_FIT/models/TPBT_00` through `Bayes_FIT/models/TPBT_07`
- `Bayes_FIT/experiments/DEFL`
- `Bayes_FIT/experiments/CMOD`

The model folders are large because they include mesh files such as
`auxnodes.inp`, `nodes.inp`, and `elems.inp`. Generated runtime folders such as
`TPBT_00_LHS`, solver logs, copied LHS response curves, plots, and extracted
AppImage payloads are also ignored.

## Environment

Minimal Python dependencies:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

PyTorch is not imported by the current scripts. A previous machine check found a
working GPU PyTorch install (`torch 2.10.0`, CUDA build `13.1`, NVIDIA RTX
5090), but that is optional unless new neural-surrogate training code is added.

## Running

Smoke-test the OAS wrapper after restoring the AppImage and model templates:

```bash
Bayes_FIT/OAS/run_oas.sh -f Bayes_FIT/models/TPBT_00/master.inp
```

Run one fitted parameter batch, using 8 concurrent single-threaded OAS
processes:

```bash
python3 Bayes_FIT/run_models.py --preset 65David --processes 8
```

Run the first Latin hypercube sample only:

```bash
python3 Bayes_FIT/run_LHS.py --start 0 --limit 1 --processes 8
```

Convert completed LHS log rows to a text table:

```bash
python3 Bayes_FIT/process_LHS_results.py
```

Recreate the final plot after experiment curves and simulation outputs exist:

```bash
python3 Bayes_FIT/plot_models.py --output Bayes_FIT/fit.pdf
```

## Known Runtime

A full 8-model batch for the first LHS sample
(`E = 32.08 GPa`, `ft = 2.388 MPa`, `Gt = 45.3 J/m2`) was run successfully in
this workspace.

- Parallel wall time with `--processes 8`: `1671.7 s` (`27 min 51.7 s`).
- Every realization reached simulation time `1.0` with `168` `LD.out` rows.
- Slowest realization: `TPBT_01_BENCH00`, `1671.6 s`.
- Fastest realization: `TPBT_00_BENCH00`, `881.1 s`.
- Sum of per-model elapsed times was about `9859 s` (`2 h 44 min`), which is a
  useful estimate for a forced serial run, but not a separately measured serial
  wall time.

Computed aggregate metrics for that batch:

- mean slope: `166.6284 kN/mm`
- mean peak load: `4.4958 kN`
- mean area: `0.7988 kN mm`
- valid area count: `8/8`

## Git Policy

This repo should stay small. Do not commit:

- OAS AppImages or extracted `squashfs-root/`
- full `models/` mesh templates or generated runtime folders
- `experiments/` raw curves
- `log_*.npy`, `*.out`, `fit.pdf`, plots, or benchmark logs

The `.gitignore` is intentionally conservative. If a future task needs to share
large artifacts, publish them as a separate data package and document the exact
restore path here.

#!/usr/bin/env python3
"""Convert `log_LHS.npy` into a text table suitable for surrogate training."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from run_models import BASE_DIR, DEFAULT_NU, MODEL_COUNT

LHS_DIR = BASE_DIR / "LHS_data"
DEFAULT_LOG = BASE_DIR / "log_LHS.npy"
DEFAULT_OUTPUT = LHS_DIR / "LHS_results.txt"


def as_2d(array: np.ndarray, columns: int) -> np.ndarray:
    if array.size == 0:
        return np.empty((0, columns))
    array = np.asarray(array)
    if array.ndim == 1:
        return array.reshape(1, -1)
    return array


def convert_log(log: np.ndarray, poisson_ratio: float = DEFAULT_NU) -> np.ndarray:
    """Return E [GPa], ft [MPa], Gt, slope, peak, area, valid count."""
    log = as_2d(log, 8)
    elastic_modulus_gpa = log[:, 0] * (1.0 - 2.0 * poisson_ratio) / 1e9
    tensile_strength_mpa = log[:, 2] / 1e6
    fracture_energy = log[:, 3]
    return np.column_stack(
        (
            elastic_modulus_gpa,
            tensile_strength_mpa,
            fracture_energy,
            log[:, 4],
            log[:, 5],
            log[:, 6],
            log[:, 7],
        )
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="Path to log_LHS.npy.")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output text file. Defaults to LHS_data/LHS_results.txt.",
    )
    parser.add_argument(
        "--include-incomplete",
        action="store_true",
        help="Keep rows where fewer than 8 realizations reached the area threshold.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.log.is_file():
        raise FileNotFoundError(f"Missing LHS log file: {args.log}")

    log = as_2d(np.load(args.log), 8)
    if not args.include_incomplete:
        log = log[log[:, -1] == MODEL_COUNT]
    output = convert_log(log)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(
        args.output,
        output,
        header=(
            "E_GPa ft_MPa Gt_J_per_m2 "
            "initial_slope_kN_per_mm peak_force_kN area_kNmm valid_area_count"
        ),
        fmt="%.8e",
        comments="",
    )
    print(f"Wrote {len(output)} rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

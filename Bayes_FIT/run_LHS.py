#!/usr/bin/env python3
"""Evaluate the Latin hypercube material samples with the OAS TPBT models."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path
from typing import Sequence

import numpy as np

from response_metrics import summarize_ld_file
from run_models import (
    BASE_DIR,
    MODEL_COUNT,
    MODELS_DIR,
    engineering_to_oas_material,
    run_all,
    template_name,
)

CONCRETE_TYPE = "LHS"
LHS_DIR = BASE_DIR / "LHS_data"
LHS_INPUT = LHS_DIR / "LHS_data.txt"
LOG_PATH = BASE_DIR / f"log_{CONCRETE_TYPE}.npy"


def as_2d(array: np.ndarray, columns: int) -> np.ndarray:
    if array.size == 0:
        return np.empty((0, columns))
    array = np.asarray(array)
    if array.ndim == 1:
        return array.reshape(1, -1)
    return array


def load_lhs_samples(path: Path = LHS_INPUT) -> np.ndarray:
    """Load LHS samples as E [Pa], ft [Pa], Gt [J/m2]."""
    samples = np.loadtxt(path)
    samples = as_2d(samples, 3)
    samples[:, 0] *= 1e9
    samples[:, 1] *= 1e6
    return samples


def load_log(path: Path = LOG_PATH) -> np.ndarray:
    if not path.is_file():
        return np.empty((0, 8))
    return as_2d(np.load(path), 8)


def already_evaluated(material: Sequence[float], log: np.ndarray) -> bool:
    if len(log) == 0:
        return False
    mask = np.ones(len(log), dtype=bool)
    for index, value in enumerate(material):
        mask &= np.isclose(log[:, index], value)
    return bool(np.any(mask))


def copy_response_curve(sample: Sequence[float], model_index: int, suffix: str) -> None:
    runtime_name = f"{template_name(model_index)}_{suffix}"
    source = MODELS_DIR / runtime_name / "results" / "LD.out"
    target = LHS_DIR / (
        f"{sample[0] / 1e9:.3f}_{sample[1] / 1e6:.4f}_{sample[2]:.3f}_{model_index:02d}.out"
    )
    shutil.copyfile(source, target)


def evaluate_sample(
    sample: Sequence[float],
    suffix: str = CONCRETE_TYPE,
    processes: int = MODEL_COUNT,
    copy_curves: bool = True,
) -> np.ndarray | None:
    """Run one LHS sample and append a row to `log_LHS.npy`."""
    material = engineering_to_oas_material(sample[0], sample[1], sample[2])
    log = load_log()
    if already_evaluated(material, log):
        return None

    run_all(material, suffix=suffix, processes=processes)

    slopes: list[float] = []
    peaks: list[float] = []
    areas: list[float] = []
    for model_index in range(MODEL_COUNT):
        runtime_name = f"{template_name(model_index)}_{suffix}"
        ld_path = MODELS_DIR / runtime_name / "results" / "LD.out"
        metrics = summarize_ld_file(ld_path)
        slopes.append(metrics["slope"])
        peaks.append(metrics["peak"])
        if metrics["area"] > 0:
            areas.append(metrics["area"])
        if copy_curves:
            copy_response_curve(sample, model_index, suffix)

    row = np.array(
        [
            material[0],
            material[1],
            material[2],
            material[3],
            np.nanmean(slopes),
            np.nanmean(peaks),
            np.nanmean(areas) if areas else np.nan,
            len(areas),
        ]
    )
    np.save(LOG_PATH, np.vstack((log, row)))
    return row


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0, help="Zero-based sample index to start from.")
    parser.add_argument("--limit", type=int, help="Maximum number of samples to evaluate.")
    parser.add_argument("--suffix", default=CONCRETE_TYPE, help="Runtime folder suffix.")
    parser.add_argument(
        "--processes",
        type=int,
        default=MODEL_COUNT,
        help="Number of concurrent OAS processes. Use 1 for serial execution.",
    )
    parser.add_argument(
        "--no-copy-curves",
        action="store_true",
        help="Do not copy per-realization LD.out files into LHS_data/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    samples = load_lhs_samples()
    selected = samples[args.start :]
    if args.limit is not None:
        selected = selected[: args.limit]

    for sample in selected:
        evaluate_sample(
            sample,
            suffix=args.suffix,
            processes=args.processes,
            copy_curves=not args.no_copy_curves,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

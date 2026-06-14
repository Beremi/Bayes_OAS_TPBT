#!/usr/bin/env python3
"""Identify OAS material parameters by matching aggregate TPBT responses."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import numpy as np
from scipy.optimize import minimize

from response_metrics import summarize_ld_file
from run_models import (
    BASE_DIR,
    MODEL_COUNT,
    MODELS_DIR,
    engineering_to_oas_material,
    run_all,
    template_name,
)

GOALS = {
    "45": {
        "slope": 190.88303846383462,
        "peak": 4.477288746,
        "area": 0.7038448504524565,
    },
    "65": {
        "slope": 226.02605164878258,
        "peak": 6.217965210000001,
        "area": 0.815265795460262,
    },
}

INITIAL_GUESSES = {
    "45": [37e9, 2.3e6, 36.0],
    "65": [44e9, 3.4e6, 45.0],
}


def as_2d(array: np.ndarray, columns: int) -> np.ndarray:
    if array.size == 0:
        return np.empty((0, columns))
    array = np.asarray(array)
    if array.ndim == 1:
        return array.reshape(1, -1)
    return array


def log_path(concrete_type: str) -> Path:
    return BASE_DIR / f"log_{concrete_type}.npy"


def load_log(concrete_type: str) -> np.ndarray:
    path = log_path(concrete_type)
    if not path.is_file():
        return np.empty((0, 9))
    return as_2d(np.load(path), 9)


def cached_error(material: Sequence[float], log: np.ndarray) -> float | None:
    if len(log) == 0:
        return None
    mask = np.ones(len(log), dtype=bool)
    for index, value in enumerate(material):
        mask &= np.isclose(log[:, index], value)
    matches = log[mask]
    if len(matches) == 1:
        return float(matches[0, 8])
    return None


def aggregate_metrics(suffix: str) -> dict[str, float]:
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
    return {
        "slope": float(np.nanmean(slopes)),
        "peak": float(np.nanmean(peaks)),
        "area": float(np.nanmean(areas)) if areas else float("nan"),
        "valid_area_count": float(len(areas)),
    }


def objective(
    parameters: Sequence[float],
    concrete_type: str,
    processes: int = MODEL_COUNT,
) -> float:
    """Run one parameter set and return normalized aggregate response error."""
    material = engineering_to_oas_material(parameters[0], parameters[1], parameters[2])
    log = load_log(concrete_type)
    cached = cached_error(material, log)
    if cached is not None:
        return cached

    run_all(material, suffix=concrete_type, processes=processes)
    metrics = aggregate_metrics(concrete_type)
    goal = GOALS[concrete_type]

    slope_error = (metrics["slope"] - goal["slope"]) / goal["slope"]
    peak_error = (metrics["peak"] - goal["peak"]) / goal["peak"]
    area_error = (metrics["area"] - goal["area"]) / goal["area"]
    error = float(np.sqrt(slope_error**2 + peak_error**2 + area_error**2))

    row = np.array(
        [
            material[0],
            material[1],
            material[2],
            material[3],
            slope_error,
            peak_error,
            area_error,
            metrics["valid_area_count"],
            error,
        ]
    )
    np.save(log_path(concrete_type), np.vstack((log, row)))
    return error


def initial_simplex(
    guess: Sequence[float],
    concrete_type: str,
    processes: int,
    scale: float = 0.9,
) -> list[np.ndarray]:
    simplex = [(objective(guess, concrete_type, processes), np.array(guess, dtype=float))]
    for index in range(len(guess)):
        candidate = np.array(guess, dtype=float)
        candidate[index] *= scale
        simplex.append((objective(candidate, concrete_type, processes), candidate))
    simplex.sort(key=lambda item: item[0])
    return [item[1] for item in simplex]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concrete", choices=sorted(GOALS), default="45")
    parser.add_argument(
        "--processes",
        type=int,
        default=MODEL_COUNT,
        help="Number of concurrent OAS processes. Use 1 for serial execution.",
    )
    parser.add_argument("--maxiter", type=int, help="Optional Nelder-Mead iteration cap.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    guess = INITIAL_GUESSES[args.concrete]
    options: dict[str, object] = {
        "initial_simplex": initial_simplex(guess, args.concrete, args.processes)
    }
    if args.maxiter is not None:
        options["maxiter"] = args.maxiter
    result = minimize(
        lambda values: objective(values, args.concrete, args.processes),
        guess,
        method="Nelder-Mead",
        options=options,
    )
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

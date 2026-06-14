#!/usr/bin/env python3
"""Shared readers and response metrics for OAS `LD.out` files."""

from __future__ import annotations

from pathlib import Path

import numpy as np

DEFAULT_THRESHOLD_MM = 0.6


def read_ld_file(path: str | Path) -> np.ndarray:
    """Read an OAS `LD.out` file and prepend the zero state used by legacy code."""
    path = Path(path)
    data = np.loadtxt(path, skiprows=1)
    if data.size == 0:
        return np.empty((0, 6))
    data = np.atleast_2d(data)
    data = np.vstack((np.zeros((1, data.shape[1])), data))
    return data[~np.isnan(data).any(axis=1)]


def simulation_deflection_curve(path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Return bottom deflection [mm] and load [kN] from simulation output."""
    data = read_ld_file(path)
    if data.size == 0:
        return np.array([]), np.array([])
    return -data[:, 2] * 1000.0, -data[:, 5] / 1000.0


def simulation_cmod_curve(path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Return CMOD [mm] and load [kN] from simulation output."""
    data = read_ld_file(path)
    if data.size == 0:
        return np.array([]), np.array([])
    return -data[:, 3] * 1000.0, -data[:, 5] / 1000.0


def compute_area(
    x: np.ndarray,
    y: np.ndarray,
    threshold: float = DEFAULT_THRESHOLD_MM,
) -> float:
    """Area under `y(x)` up to `threshold`, using the legacy trapezoid rule."""
    x = np.asarray(x)
    y = np.asarray(y)
    if len(x) < 2 or len(y) < 2:
        return -1.0

    crossing = np.where(x > threshold)[0]
    if len(crossing) == 0:
        return -1.0
    index = int(crossing[0])
    if index == 0:
        return -1.0

    dx = x[1:index] - x[: index - 1]
    average_y = (y[1:index] + y[: index - 1]) / 2.0
    area = float(dx.dot(average_y))

    if x[index] == x[index - 1]:
        return area
    interpolated_y = y[index - 1] + (
        (y[index] - y[index - 1]) / (x[index] - x[index - 1])
    ) * (threshold - x[index - 1])
    final_dx = threshold - x[index - 1]
    final_average_y = (y[index - 1] + interpolated_y) / 2.0
    return float(area + final_dx * final_average_y)


def compute_slope(x: np.ndarray, y: np.ndarray) -> float:
    """Initial slope estimate at one third of the peak load."""
    x = np.asarray(x)
    y = np.asarray(y)
    if len(x) < 2 or len(y) < 2:
        return float("nan")

    peak = float(np.max(y)) / 3.0
    if peak <= 0:
        return float("nan")

    crossing = np.where(y > peak)[0]
    if len(crossing) == 0:
        return float("nan")
    index = int(crossing[0])
    if index == 0 or y[index] == y[index - 1]:
        return float("nan")

    x_at_peak_third = x[index - 1] + (
        (x[index] - x[index - 1]) / (y[index] - y[index - 1])
    ) * (peak - y[index - 1])
    if x_at_peak_third == 0:
        return float("nan")
    return float(peak / x_at_peak_third)


def summarize_ld_file(path: str | Path) -> dict[str, float]:
    """Compute slope, peak load, and area for one simulation `LD.out` file."""
    x, y = simulation_deflection_curve(path)
    if len(x) == 0:
        return {"slope": float("nan"), "peak": float("nan"), "area": -1.0}
    return {
        "slope": compute_slope(x, y),
        "peak": float(np.max(y)),
        "area": compute_area(x, y),
    }

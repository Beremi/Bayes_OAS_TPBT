#!/usr/bin/env python3
"""Plot experimental TPBT curves against fitted OAS simulations."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from response_metrics import (
    compute_area,
    compute_slope,
    simulation_deflection_curve,
)
from run_models import BASE_DIR, MODELS_DIR

EXPERIMENTS_DIR = BASE_DIR / "experiments"
DEFAULT_OUTPUT = BASE_DIR / "fit.pdf"

FITTED_MATERIALS = {
    "45": np.array([[0.2, 0.2], [36.81, 36.75], [2.41, 2.43], [37.97, 38.39]]),
    "65": np.array([[0.2, 0.2], [42.48, 42.43], [4.17, 4.21], [40.84, 40.34]]),
}


def configure_matplotlib(use_tex: bool) -> None:
    plt.rcParams.update(
        {
            "font.size": 18,
            "axes.linewidth": 2,
            "text.usetex": use_tex,
            "font.family": "serif",
            "font.serif": ["DejaVu Serif"],
        }
    )


def require_experiment_dirs() -> None:
    missing = [
        path
        for path in [EXPERIMENTS_DIR / "DEFL", EXPERIMENTS_DIR / "CMOD"]
        if not path.is_dir()
    ]
    if missing:
        joined = "\n  - ".join(str(path) for path in missing)
        raise FileNotFoundError(
            "Missing external experimental curve folders. Restore them before plotting:\n"
            f"  - {joined}"
        )


def read_experiment_curve(kind: str, name: str) -> np.ndarray:
    return np.loadtxt(EXPERIMENTS_DIR / kind / name, usecols=[1, 2])


def experiment_files(kind: str, concrete_type: str) -> list[str]:
    folder = EXPERIMENTS_DIR / kind
    return sorted(path.name for path in folder.iterdir() if path.name.startswith(concrete_type))


def simulation_folders(suffix: str) -> list[Path]:
    if not MODELS_DIR.is_dir():
        return []
    return sorted(
        path
        for path in MODELS_DIR.iterdir()
        if path.is_dir() and path.name.endswith(suffix) and (path / "results" / "LD.out").is_file()
    )


def mean_or_nan(values: list[float]) -> float:
    return float(np.nanmean(values)) if values else float("nan")


def plot_experiments(axis: plt.Axes, concrete_type: str) -> dict[str, float]:
    peaks: list[float] = []
    areas: list[float] = []
    slopes: list[float] = []
    for index, filename in enumerate(experiment_files("DEFL", concrete_type)):
        data = read_experiment_curve("DEFL", filename)
        label = "experiments" if index == 0 else None
        axis.plot(data[:, 1], data[:, 0], color="gray", lw=3, label=label)
        peaks.append(float(np.max(data[:, 0])))
        area = compute_area(data[:, 1], data[:, 0])
        if area > 0:
            areas.append(area)
        slopes.append(compute_slope(data[:, 1], data[:, 0]))
    return {
        "slope": mean_or_nan(slopes),
        "peak": mean_or_nan(peaks),
        "area": mean_or_nan(areas),
    }


def plot_simulations(
    axis: plt.Axes,
    concrete_type: str,
    david: bool = False,
) -> dict[str, float]:
    suffix = f"{concrete_type}David" if david else concrete_type
    label = "simulations (NN fit)" if david else "simulations (Nelder-Mead fit)"
    color = "black" if david else "red"
    linestyle = ":" if david else "-"

    peaks: list[float] = []
    areas: list[float] = []
    slopes: list[float] = []
    for index, folder in enumerate(simulation_folders(suffix)):
        ld_path = folder / "results" / "LD.out"
        x, y = simulation_deflection_curve(ld_path)
        if len(x) == 0:
            continue
        axis.plot(
            x,
            y,
            color=color,
            ls=linestyle,
            lw=1,
            label=label if index == 0 else None,
        )
        peaks.append(float(np.max(y)))
        area = compute_area(x, y)
        if area > 0:
            areas.append(area)
        slopes.append(compute_slope(x, y))
    return {
        "slope": mean_or_nan(slopes),
        "peak": mean_or_nan(peaks),
        "area": mean_or_nan(areas),
    }


def annotate_panel(axis: plt.Axes, concrete_type: str) -> None:
    material = FITTED_MATERIALS[concrete_type]
    axis.text(0.5, 0.98, rf"concrete {concrete_type}\,MPa", ha="center", va="top", transform=axis.transAxes)
    axis.text(0.6, 0.9, r"Poisson's ratio $\nu$", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.6, 0.84, r"elastic mod. $E$", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.6, 0.78, r"mesoscale $f_{\mathrm{t}}$", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.6, 0.72, r"mesoscale $G_{\mathrm{t}}$", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.76, 0.9, rf"{material[0, 0]:.1f}", ha="right", va="top", transform=axis.transAxes, color="red")
    axis.text(0.76, 0.84, rf"{material[1, 0]:.2f}", ha="right", va="top", transform=axis.transAxes, color="red")
    axis.text(0.76, 0.78, rf"{material[2, 0]:.2f}", ha="right", va="top", transform=axis.transAxes, color="red")
    axis.text(0.76, 0.72, rf"{material[3, 0]:.2f}", ha="right", va="top", transform=axis.transAxes, color="red")
    axis.text(0.87, 0.9, rf"{material[0, 1]:.1f}", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.87, 0.84, rf"{material[1, 1]:.2f}", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.87, 0.78, rf"{material[2, 1]:.2f}", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.87, 0.72, rf"{material[3, 1]:.2f}", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.98, 0.84, "GPa", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.98, 0.78, "MPa", ha="right", va="top", transform=axis.transAxes)
    axis.text(0.98, 0.72, r"J/m$^2$", ha="right", va="top", transform=axis.transAxes)


def print_stats(concrete_type: str, experiments: dict[str, float], simulations: dict[str, float]) -> None:
    print(f"CONCRETE {concrete_type} --------")
    print("mean slope:", experiments["slope"], simulations["slope"])
    print("mean peak:", experiments["peak"], simulations["peak"])
    print("mean area:", experiments["area"], simulations["area"])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--show", action="store_true", help="Open an interactive plot window.")
    parser.add_argument("--tex", action="store_true", help="Use LaTeX text rendering.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    configure_matplotlib(args.tex)
    require_experiment_dirs()

    figure = plt.figure(figsize=(12, 5))
    axes = [
        figure.add_axes([0.045, 0.125, 0.44, 0.85]),
        figure.add_axes([0.545, 0.125, 0.44, 0.85]),
    ]
    for axis in axes:
        axis.set_xlabel("deflection [mm]")
        axis.set_ylabel("load [kN]")
        axis.set_xlim([-0.6 / 40, 0.6])
        axis.tick_params(which="both", direction="in", bottom=True, top=True, left=True, right=True, pad=5)
        axis.axhline(y=0, lw=0.5, ls=":", color="gray")
        axis.axvline(x=0, lw=0.5, ls=":", color="gray")

    for axis, concrete_type in zip(axes, ["45", "65"], strict=True):
        axis.set_ylim([-5 / 40, 5] if concrete_type == "45" else [-7 / 40, 7])
        experiment_stats = plot_experiments(axis, concrete_type)
        simulation_stats = plot_simulations(axis, concrete_type, david=False)
        plot_simulations(axis, concrete_type, david=True)
        annotate_panel(axis, concrete_type)
        axis.legend(frameon=False, loc=[0.3, 0.35])
        print_stats(concrete_type, experiment_stats, simulation_stats)

    figure.savefig(args.output)
    if args.show:
        plt.show()
    else:
        plt.close(figure)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

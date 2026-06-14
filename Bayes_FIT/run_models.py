#!/usr/bin/env python3
"""Run the 8 OAS TPBT model realizations for one material parameter set."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from multiprocessing import Pool
from pathlib import Path
from typing import Sequence

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
OAS_RUNNER = BASE_DIR / "OAS" / "run_oas.sh"
MODEL_COUNT = 8
DEFAULT_NU = 0.2


def engineering_to_oas_material(
    elastic_modulus: float,
    tensile_strength: float,
    fracture_energy: float,
    poisson_ratio: float = DEFAULT_NU,
) -> list[float]:
    """Convert engineering material parameters to the OAS CSLMaterial fields."""
    e0 = elastic_modulus / (1.0 - 2.0 * poisson_ratio)
    alpha = (1.0 - 4.0 * poisson_ratio) / (1.0 + poisson_ratio)
    return [e0, alpha, tensile_strength, fracture_energy]


def material_line(material: Sequence[float]) -> str:
    if len(material) != 4:
        raise ValueError("material must contain [E0, alpha, ft, Gt]")
    return (
        "CSLMaterial "
        f"E0\t{material[0]:e}\t"
        f"alpha\t{material[1]:e}  "
        f"density 1000 ft {material[2]:e} Gt {material[3]:e} "
        "damage_residuum 0.1\n"
    )


def template_name(index: int) -> str:
    return f"TPBT_{index:02d}"


def check_runtime_inputs(models_dir: Path = MODELS_DIR, oas_runner: Path = OAS_RUNNER) -> None:
    missing: list[str] = []
    if not oas_runner.is_file():
        missing.append(str(oas_runner))
    for index in range(MODEL_COUNT):
        model_dir = models_dir / template_name(index)
        if not (model_dir / "master.inp").is_file():
            missing.append(str(model_dir))
    if missing:
        joined = "\n  - ".join(missing)
        raise FileNotFoundError(
            "Missing external runtime inputs. Restore the OAS AppImage and "
            f"model templates before running simulations:\n  - {joined}"
        )


def run(
    template: str,
    runtime_name: str,
    material: Sequence[float],
    models_dir: Path = MODELS_DIR,
    oas_runner: Path = OAS_RUNNER,
) -> Path:
    """Copy one template, rewrite its material file, and run OAS."""
    template_dir = models_dir / template
    runtime_dir = models_dir / runtime_name
    if not template_dir.is_dir():
        raise FileNotFoundError(f"Missing model template: {template_dir}")

    if runtime_dir.exists():
        shutil.rmtree(runtime_dir)
    shutil.copytree(template_dir, runtime_dir)
    (runtime_dir / "materials.inp").write_text(material_line(material), encoding="ascii")

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    subprocess.run(
        [str(oas_runner), "-f", str(runtime_dir / "master.inp")],
        cwd=BASE_DIR,
        env=env,
        check=True,
    )
    return runtime_dir


def _run_job(job: tuple[str, str, Sequence[float]]) -> Path:
    template, runtime_name, material = job
    return run(template, runtime_name, material)


def run_all(
    material: Sequence[float],
    suffix: str,
    processes: int = MODEL_COUNT,
    model_count: int = MODEL_COUNT,
) -> list[Path]:
    """Run all TPBT realizations for one material parameter set."""
    if processes < 1:
        raise ValueError("processes must be at least 1")

    check_runtime_inputs()
    jobs = [
        (template_name(index), f"{template_name(index)}_{suffix}", list(material))
        for index in range(model_count)
    ]
    if processes == 1:
        return [_run_job(job) for job in jobs]
    with Pool(processes=processes) as pool:
        return pool.map(_run_job, jobs)


def runAll(material: Sequence[float], suffix: str) -> list[Path]:
    """Backward-compatible alias used by the original scripts."""
    return run_all(material, suffix)


def preset_parameters(name: str) -> tuple[float, float, float, str]:
    """Return E [Pa], ft [Pa], Gt [J/m2], suffix for known fitted presets."""
    presets = {
        "45David": (36.754e9, 2.429e6, 38.391, "45David"),
        "65David": (42.431e9, 4.209e6, 40.344, "65David"),
        "45LM": (36.810681180e9, 2.41004820e6, 37.9735612, "45"),
        "65LM": (42.475536960e9, 4.16785083e6, 40.8381403, "65"),
    }
    try:
        return presets[name]
    except KeyError as exc:
        choices = ", ".join(sorted(presets))
        raise ValueError(f"Unknown preset {name!r}. Choose one of: {choices}") from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preset",
        default="65David",
        choices=["45David", "65David", "45LM", "65LM"],
        help="Known material parameter set to run.",
    )
    parser.add_argument("--suffix", help="Override the runtime folder suffix.")
    parser.add_argument("--E-GPa", type=float, help="Elastic modulus in GPa.")
    parser.add_argument("--ft-MPa", type=float, help="Tensile strength in MPa.")
    parser.add_argument("--Gt", type=float, help="Fracture energy in J/m2.")
    parser.add_argument("--nu", type=float, default=DEFAULT_NU, help="Poisson ratio.")
    parser.add_argument(
        "--processes",
        type=int,
        default=MODEL_COUNT,
        help="Number of OAS processes to run concurrently. Use 1 for serial runs.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.E_GPa is None or args.ft_MPa is None or args.Gt is None:
        elastic_modulus, tensile_strength, fracture_energy, preset_suffix = preset_parameters(args.preset)
    else:
        elastic_modulus = args.E_GPa * 1e9
        tensile_strength = args.ft_MPa * 1e6
        fracture_energy = args.Gt
        preset_suffix = "custom"

    suffix = args.suffix or preset_suffix
    material = engineering_to_oas_material(
        elastic_modulus,
        tensile_strength,
        fracture_energy,
        poisson_ratio=args.nu,
    )
    run_all(material, suffix=suffix, processes=args.processes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

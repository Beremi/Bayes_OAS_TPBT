#!/usr/bin/env python3
"""Compatibility wrapper for the top-level LHS postprocessor."""

from __future__ import annotations

import sys
from pathlib import Path

BAYES_FIT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BAYES_FIT_DIR))

from process_LHS_results import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())

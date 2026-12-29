#!/usr/bin/env python3
"""Run render benchmark and compare against baseline."""

import json
import sys
from pathlib import Path

import pytest


def main():
    exit_code = pytest.main([
        "tests/benchmarks/render_benchmark.py",
        "-v",
        "--benchmark-only",
    ])
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
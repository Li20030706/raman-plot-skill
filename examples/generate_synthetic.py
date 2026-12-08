# -*- coding: utf-8 -*-
"""Generate a deterministic carbon D/G band spectrum for backend smoke tests."""
from pathlib import Path

import numpy as np


def gaussian(x, height, center, fwhm):
    return height * np.exp(-4.0 * np.log(2.0) * ((x - center) / fwhm) ** 2)


def main():
    x = np.linspace(1000.0, 2000.0, 2001)
    rng = np.random.default_rng(20261208)
    y = (
        120.0
        + 0.012 * (x - 1000.0)
        + gaussian(x, 680.0, 1350.0, 180.0)
        + gaussian(x, 1000.0, 1580.0, 90.0)
        + rng.normal(0.0, 6.0, len(x))
    )
    out = Path(__file__).with_name("synthetic_raman_1350_1580.txt")
    np.savetxt(out, np.column_stack((x, y)), fmt="%.4f", delimiter="\t")
    print(out)


if __name__ == "__main__":
    main()

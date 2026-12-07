# -*- coding: utf-8 -*-
"""JSON bridge for the MATLAB backend.

The MATLAB renderer deliberately calls the existing Python/SciPy implementation
instead of reimplementing the fit.  This keeps recipe_A, its bounds, and sig2
as the single source of truth for I_D/I_G.

Usage:
    python matlab_fit_bridge.py <two-column-data.txt>
"""
import json
import sys

import numpy as np

from raman_fit import load, recipe_A, sig2


def main(argv):
    if len(argv) != 2:
        print("usage: matlab_fit_bridge.py <two-column-data.txt>", file=sys.stderr)
        return 2

    x, y = load(argv[1])
    fit = recipe_A(x, y)
    h_d = float(fit["popt"][0])
    h_g = float(fit["popt"][3])
    ratio = h_d / h_g
    if not np.isfinite(ratio) or h_g <= 0:
        raise ValueError("fit produced an invalid I_D/I_G ratio")

    payload = {
        "method": "raman_fit.recipe_A",
        "ratio_raw": ratio,
        "ratio_sig2": sig2(ratio),
        "h_d": h_d,
        "h_g": h_g,
        "popt": [float(v) for v in fit["popt"]],
        "r2": float(fit["r2"]),
        "n_points": int(len(x)),
    }
    print(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

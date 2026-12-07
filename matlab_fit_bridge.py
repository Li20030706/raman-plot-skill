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


def estimate_noise(y):
    """Robust noise estimate from second differences."""
    if len(y) < 5:
        return 0.0
    d2 = np.diff(y, n=2)
    mad = np.median(np.abs(d2 - np.median(d2)))
    return max(0.0, float(1.4826 * mad / np.sqrt(6.0)))


def validate_peaks(fit, y):
    """Reject spectra where either target peak is absent or unresolved."""
    h_d = float(fit["popt"][0])
    h_g = float(fit["popt"][3])
    span = float(np.ptp(y))
    threshold = max(10.0 * estimate_noise(y), 1e-6 * span, np.finfo(float).eps)
    missing = []
    if not np.isfinite(h_d) or h_d < threshold:
        missing.append("D")
    if not np.isfinite(h_g) or h_g < threshold:
        missing.append("G")
    if missing:
        raise ValueError(
            "missing or unresolved D/G peak(s): "
            + ", ".join(missing)
            + f"; fitted heights h_D={h_d:.6g}, h_G={h_g:.6g}, "
            + f"minimum={threshold:.6g}"
        )
    return threshold


def main(argv):
    if len(argv) != 2:
        print("usage: matlab_fit_bridge.py <two-column-data.txt>", file=sys.stderr)
        return 2

    x, y = load(argv[1])
    fit = recipe_A(x, y)
    h_d = float(fit["popt"][0])
    h_g = float(fit["popt"][3])
    threshold = validate_peaks(fit, y)
    ratio = h_d / h_g
    if not np.isfinite(ratio) or h_g <= 0:
        raise ValueError("fit produced an invalid I_D/I_G ratio")

    payload = {
        "method": "raman_fit.recipe_A",
        "ratio_raw": ratio,
        "ratio_sig2": sig2(ratio),
        "h_d": h_d,
        "h_g": h_g,
        "peak_height_threshold": threshold,
        "popt": [float(v) for v in fit["popt"]],
        "r2": float(fit["r2"]),
        "n_points": int(len(x)),
    }
    print(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

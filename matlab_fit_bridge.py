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
from scipy.signal import find_peaks

from raman_fit import load, recipe_A, sig2


GUARD_BANDS = (
    (1100.0, 1279.999),
    (1450.001, 1499.999),
    (1660.001, 1800.0),
)
MIN_AMPLITUDE_SNR = 5.0


def estimate_noise(y):
    """Robust noise estimate from second differences."""
    if len(y) < 5:
        return 0.0
    d2 = np.diff(y, n=2)
    mad = np.median(np.abs(d2 - np.median(d2)))
    return max(0.0, float(1.4826 * mad / np.sqrt(6.0)))


def validate_peaks(fit, y):
    """Reject absent peaks while retaining weak but statistically resolved peaks."""
    h_d = float(fit["popt"][0])
    h_g = float(fit["popt"][3])
    err_d = float(fit["perr"][0])
    err_g = float(fit["perr"][3])
    span = float(np.ptp(y))
    scale = max(1.0, float(np.max(np.abs(y))))
    numeric_floor = max(1e-6 * span, 1e-9 * scale, np.finfo(float).eps)
    snr_d = h_d / err_d if err_d > 0 else np.inf
    snr_g = h_g / err_g if err_g > 0 else np.inf
    missing = []
    if not np.isfinite(h_d) or h_d < numeric_floor or np.isnan(snr_d) or snr_d < MIN_AMPLITUDE_SNR:
        missing.append("D")
    if not np.isfinite(h_g) or h_g < numeric_floor or np.isnan(snr_g) or snr_g < MIN_AMPLITUDE_SNR:
        missing.append("G")
    if missing:
        raise ValueError(
            "missing or unresolved D/G peak(s): "
            + ", ".join(missing)
            + f"; fitted heights h_D={h_d:.6g}, h_G={h_g:.6g}, "
            + f"amplitude SNR D={snr_d:.3g}, G={snr_g:.3g}, "
            + f"minimum SNR={MIN_AMPLITUDE_SNR:g}, numeric floor={numeric_floor:.6g}"
        )
    return {
        "numeric_floor": numeric_floor,
        "amplitude_snr_threshold": MIN_AMPLITUDE_SNR,
        "amplitude_snr_d": float(snr_d),
        "amplitude_snr_g": float(snr_g),
        "noise_estimate": estimate_noise(y),
    }


def validate_model_scope(fit, x, y):
    """Reject a prominent extra peak in the D/G guard bands.

    The two-Gaussian model is only used when no additional resolved peak sits
    between or immediately outside the allowed D and G windows.  The threshold
    combines a noise floor with a fraction of the smaller target peak, so weak
    noisy spectra are not rejected merely because random local maxima exist.
    """
    h_min = min(float(fit["popt"][0]), float(fit["popt"][3]))
    threshold = max(10.0 * estimate_noise(y), 0.2 * h_min, 1e-6 * float(np.ptp(y)))
    peaks, props = find_peaks(y, prominence=0.0)
    prominences = props["prominences"]
    for lo, hi in GUARD_BANDS:
        idx = np.where((x[peaks] >= lo) & (x[peaks] <= hi))[0]
        if idx.size == 0:
            continue
        best = idx[np.argmax(prominences[idx])]
        if prominences[best] > threshold:
            raise ValueError(
                "ambiguous spectrum: prominent extra peak at "
                f"{x[peaks[best]]:.1f} cm^-1 (prominence {prominences[best]:.3g} "
                f"> threshold {threshold:.3g}); two-Gaussian D/G attribution is unsafe"
            )
    return {
        "guard_bands_cm1": [list(band) for band in GUARD_BANDS],
        "guard_peak_threshold": float(threshold),
    }


def main(argv):
    if len(argv) != 2:
        print("usage: matlab_fit_bridge.py <two-column-data.txt>", file=sys.stderr)
        return 2

    x, y = load(argv[1])
    fit = recipe_A(x, y)
    h_d = float(fit["popt"][0])
    h_g = float(fit["popt"][3])
    peak_validation = validate_peaks(fit, y)
    scope_validation = validate_model_scope(fit, x, y)
    ratio = h_d / h_g
    if not np.isfinite(ratio) or h_g <= 0:
        raise ValueError("fit produced an invalid I_D/I_G ratio")

    payload = {
        "method": "raman_fit.recipe_A",
        "ratio_raw": ratio,
        "ratio_sig2": sig2(ratio),
        "h_d": h_d,
        "h_g": h_g,
        "peak_validation": peak_validation,
        "scope_validation": scope_validation,
        "popt": [float(v) for v in fit["popt"]],
        "r2": float(fit["r2"]),
        "n_points": int(len(x)),
    }
    print(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

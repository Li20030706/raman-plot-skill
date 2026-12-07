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
from scipy.signal import find_peaks, peak_widths

from raman_fit import load, recipe_A, sig2


MIN_AMPLITUDE_SNR = 5.0
ANALYSIS_RANGE = (1000.0, 2000.0)
RESIDUAL_PROMINENCE_SIGMA = 50.0
RESIDUAL_PROMINENCE_HEIGHT_FRACTION = 0.05
RESIDUAL_MIN_WIDTH_CM1 = 5.0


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
    """Reject structured residual peaks left by the two-Gaussian model.

    Raw-spectrum peak positions are intentionally not used: broad overlapping
    D/G peaks can shift their combined maximum into a former guard band.  Instead,
    inspect the fitted residual over 1000-2000 cm^-1 and require a locally broad
    peak whose prominence exceeds both a high noise multiple and a fraction of
    the smaller target peak.  Narrow noise spikes and broad-peak overlap do not
    meet this rule, while an unresolved extra Gaussian leaves a wide residual.
    """
    residual = y - fit["model"](x, *fit["popt"])
    mask = (x >= ANALYSIS_RANGE[0]) & (x <= ANALYSIS_RANGE[1])
    xa = x[mask]
    ra = residual[mask]
    if len(xa) < 5:
        raise ValueError("insufficient data in the 1000-2000 cm^-1 analysis range")

    noise = estimate_noise(ra)
    h_min = min(float(fit["popt"][0]), float(fit["popt"][3]))
    threshold = max(
        RESIDUAL_PROMINENCE_SIGMA * noise,
        RESIDUAL_PROMINENCE_HEIGHT_FRACTION * h_min,
        1e-6 * float(np.ptp(y)),
    )
    peaks, props = find_peaks(ra, prominence=0.0)
    prominences = props["prominences"]
    max_prominence = 0.0
    max_peak_x = np.nan
    max_width = 0.0
    if len(peaks):
        widths = peak_widths(ra, peaks, rel_height=0.5)[0] * float(np.median(np.diff(xa)))
        structured = widths >= RESIDUAL_MIN_WIDTH_CM1
        if np.any(structured):
            idx = np.where(structured)[0]
            best = idx[np.argmax(prominences[idx])]
            max_prominence = float(prominences[best])
            max_peak_x = float(xa[peaks[best]])
            max_width = float(widths[best])
            if max_prominence > threshold:
                raise ValueError(
                    "ambiguous spectrum: structured residual peak at "
                    f"{max_peak_x:.1f} cm^-1 (prominence {max_prominence:.3g}, "
                    f"width {max_width:.3g} cm^-1 > threshold {threshold:.3g}); "
                    "two-Gaussian D/G attribution is unsafe"
                )

    return {
        "analysis_range_cm1": list(ANALYSIS_RANGE),
        "residual_noise": float(noise),
        "residual_peak_threshold": float(threshold),
        "residual_min_width_cm1": RESIDUAL_MIN_WIDTH_CM1,
        "max_structured_residual_prominence": max_prominence,
        "max_structured_residual_peak_cm1": max_peak_x,
        "max_structured_residual_width_cm1": max_width,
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

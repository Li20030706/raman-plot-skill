# MATLAB headless backend

The repository includes a headless MATLAB renderer while keeping the existing Python/SciPy fit as the only source of `I_D/I_G`.

## Run

```bat
D:\MATLAB\R2026a\bin\matlab.exe -batch "addpath('D:\project\raman-plot-skill'); matlab_raman_plot('C:\path\to\20261023-1-a.txt','20261023-1-a','OutputDir','D:\path\to\out','PythonExe','C:\path\to\python.exe')"
```

Outputs:

- `<stem>.tif`: 300 dpi, 2470 x 2093 px for the calibrated reference style
- `<stem>.fig`: editable MATLAB figure with the raw curve, axes, legend, and `I_D/I_G` text

Existing `.tif` or `.fig` files are rejected before fitting. `Force`,true is available for explicit overwrite tests, but normal runs must use a new output stem or directory.

## Fit contract

`matlab_raman_plot.m` calls `matlab_fit_bridge.py`. The bridge calls the unchanged `raman_fit.recipe_A` and `raman_fit.sig2` functions:

- full spectrum
- free constant baseline
- two Gaussians
- D center 1280-1450 cm^-1, FWHM 40-400
- G center 1500-1650 cm^-1, FWHM 30-200
- `I_D/I_G = h_D / h_G`
- two significant digits, round-half-even

No fitted curve is drawn.

The bridge applies two explicit scientific guards before rendering:

- a target peak must exceed a numerical noise floor and have fitted amplitude SNR >= 5;
- after fitting, the 1000-2000 cm^-1 residual is scanned for structured local peaks. A residual peak rejects the spectrum when its width is at least 5 cm^-1 and its prominence exceeds `max(50*residual_noise, 0.05*min(h_D,h_G), 1e-6*data_span)`.

The residual rule replaces raw-spectrum guard bands. It retains broad overlapping D/G peaks and weak noisy spectra while rejecting unresolved extra peaks anywhere in the analysis interval, including inside the D and G windows. It does not promise detection of shoulder components that have no independent local maximum.

## Reference-calibrated style

The user-provided Origin TIFs differ from the older Origin-script style. The MATLAB backend follows the actual TIFs:

| Item | Calibrated value |
|---|---|
| Canvas | 2470 x 2093 px at 300 dpi |
| Axes frame centers | x=167/2361 px, y=8/1774 px |
| Axis/frame width | about 2 pt |
| Font | Arial 22 pt |
| X label | `Raman Shift (cm^-1)` |
| Y label | `Intensity (a.u.)` |
| X limits | 1000-2000 cm^-1 |
| X major ticks | 1000, 1500, 2000; outward; about 30 px |
| X minor ticks | 1250, 1750; outward; about 12 px |
| Y ticks/labels | hidden |
| Top/right ticks | hidden; frame retained |
| Curve width | 2.0 pt, matching the Origin line-width property |
| Curve colors | `#FF44AB`, `#8E9CFF`, `#82D0FF` |
| Legend | upper right, no border, filename stem |
| ID/IG | Arial 22 pt with subscripts, two significant digits |
| Export | `exportgraphics`, 300 dpi, full calibrated canvas, TIFF LZW |

The exact per-sample colors, Y limits, and annotation heights measured from the five reference TIFs are stored in `matlab_style_spec.json`. Unknown samples use the first palette color and automatic padded Y limits; `ColorIndex` and `YLim` can override them.

## Visual overlap check

Before export, the renderer hides the legend and `I_D/I_G` text, renders a probe image, and counts dark pixels under their original bounding boxes. It tries calibrated/automatic annotation heights and stops with an error if all candidates overlap the curve or axes. The check is fail-closed: a missing probe or failed render is an error.

## P1 fixes from independent acceptance

- Default output directory now uses `[outputDir, ~] = fileparts(dataFile)` and falls back to the current folder for a bare filename.
- The temporary FIG is reopened invisibly, switched to `Visible='on'`, and saved again so default `openfig` presents an editable figure.
- The Python bridge estimates robust noise and rejects a missing/unresolved D or G peak before MATLAB creates any output. The error reports the missing peak and fitted heights.
- TIFF output is rewritten with LZW compression and 300 dpi metadata.
- X-title capitalization, per-sample legend offsets, the 2-a annotation height, and the 2.0 pt curve-width property are aligned with the references.

### v4 boundary fixes

- **Weak SNR:** replaced the fixed 10-sigma peak-height cutoff with numerical-floor plus fitted-amplitude SNR validation. The independent weak spectrum now renders as `0.49`.
- **Three-peak ambiguity:** added raw-spectrum guard-band detection. `edge_three_peaks.txt` was rejected at 1212 cm^-1 before any TIF/FIG was written.
- **Long filenames:** legend layout now tries the original text first, then deterministic wraps at `_`/`-`, then font sizes 20/18/16/14 pt. `edge_duplicate_x` succeeds with a two-line 22 pt legend; real reference samples keep their original legend path.

### v5 residual-rule fixes

- **Residual-structure replacement:** replaced the v4 raw-spectrum guard bands with fitted-residual scanning. `edge_three_peaks.txt` is now rejected at its 1205 cm^-1 residual peak.
- **Broad D/G overlap:** the valid wide-D spectrum now renders `I_D/I_G=4.3`. Its largest structured residual prominence is 142 versus a 1249 threshold.
- **Inside-window three peaks:** D-window and G-window extra peaks leave 35.4/34.0 cm^-1 residual peaks with prominence 99.1/119.0, above thresholds 37.1/34.1, and are rejected.
- **Real-spectrum byte stability:** all five reference TIFs have identical SHA-256 hashes before and after the residual-rule change.

## Verification

```bat
python -m unittest discover -s tests -v
```

The integration test checks:

- Python/SciPy bridge returns `0.68` for the deterministic synthetic spectrum
- MATLAB runs headlessly and writes TIF + FIG
- TIF is 2470 x 2093 px at 300 dpi
- expected curve color is present
- visual overlap check passes
- existing outputs are unchanged when overwrite is attempted
- default output goes to the data directory and preflights existing files there
- missing D-only/G-only spectra fail without leaving TIF/FIG files
- weak SNR positive spectrum renders as `0.49`
- original, D-window, and G-window three-peak spectra are rejected without leaving TIF/FIG files
- broad overlapping D/G positive spectrum renders as `4.3`
- 16-character default filename succeeds through deterministic legend wrapping
- saved FIG opens with `Visible='on'`, `Raman Shift` label, and 2.0 pt curve width
- all five real reference samples render with the expected ratios and colors

Latest local self-test: `8 tests, 234.946 s, OK`. This is developer self-test evidence, not independent acceptance.

| Sample | Python/SciPy raw ratio | Reported | Approx. reference curve pixels within 2 px |
|---|---:|---:|---:|
| 20261023-1-a | 0.678963 | 0.68 | 98.2% |
| 20261023-1-b | 0.664138 | 0.66 | 97.0% |
| 20261029-1-a | 0.934792 | 0.93 | 97.7% |
| 20261029-1-b | 0.900151 | 0.90 | 97.9% |
| 20261029-2-a | 0.416281 | 0.42 | 98.1% |

Proximity values are approximate: each reference exact-core-color mask pixel is counted when its nearest Euclidean distance to the MATLAB exact-core-color mask is <= 2 px. Independent reruns may differ slightly.

All five MATLAB TIFs are 2470 x 2093 px at 300 dpi with LZW compression. Measured ink margins are `[25, 3, 10, 9]` px (left, top, right, bottom), versus `[26, 4, 11, 9]` px in the references. Legend right edges match exactly for four samples; `20261029-1-a` uses a safe fallback 15 px left of the reference to avoid curve overlap. The no-reference sample `20261029-2-b` also renders successfully with `I_D/I_G=0.55`.

## Current limitations

- Independent acceptance v6 passed for the current two-Gaussian + structured-residual scope; the remaining boundaries below still apply.
- MATLAB and Origin use different text rasterizers; Arial metrics and anti-aliasing can differ slightly even at the same nominal point size.
- The five reference Y limits, annotation heights, and horizontal legend offsets are calibrated per sample. New spectra use documented fallbacks until more references are available.
- `20261029-1-a` keeps a safe legend fallback because the exact reference position overlaps the curve in MATLAB's renderer.
- The residual rule is intentionally conservative and does not promise detection of shoulder components without an independent local maximum. Materials with genuine extra peaks that leave structured residuals require a different model.
- Legend fallback is deterministic but glyph-width dependent. A 32-character separator-free name was verified through a two-line 18 pt legend; a 64-character name still fails safely with no TIF/FIG. There is no hard character-length guarantee beyond the tested cases.
- The editable source file is `.fig`; this backend does not create or modify `.opju` projects.

# -*- coding: utf-8 -*-
"""Integration tests for the headless MATLAB Raman backend."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
MATLAB_EXE = Path(os.environ.get("MATLAB_EXE", r"D:\MATLAB\R2026a\bin\matlab.exe"))
FIXTURES = Path(
    os.environ.get(
        "RAMAN_FIXTURES",
        r"C:\Users\lunar\.dsh\bot\workspace\raman-matlab\fixtures\20261113-raman",
    )
)
EDGE_FIXTURES = Path(
    os.environ.get(
        "RAMAN_EDGE_FIXTURES",
        r"D:\project\raman-acceptance-evidence\fixtures",
    )
)
EXPECTED = {
    "20261023-1-a": ("0.68", [255, 68, 171]),
    "20261023-1-b": ("0.66", [142, 156, 255]),
    "20261029-1-a": ("0.93", [142, 156, 255]),
    "20261029-1-b": ("0.90", [130, 208, 255]),
    "20261029-2-a": ("0.42", [130, 208, 255]),
}


def mquote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def run_matlab(
    code: str, timeout: int = 180, cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(MATLAB_EXE), "-batch", code],
        cwd=cwd or ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def parse_result(stdout: str) -> dict:
    for line in stdout.splitlines():
        if line.startswith("MATLAB_RESULT_JSON="):
            return json.loads(line.split("=", 1)[1])
    raise AssertionError(f"MATLAB result JSON not found in output:\n{stdout}")


def render(data: Path, stem: str, out_dir: Path, force: bool = True) -> dict:
    code = (
        f"addpath({mquote(str(ROOT))}); "
        f"r=matlab_raman_plot({mquote(str(data))},{mquote(stem)},"
        f"'OutputDir',{mquote(str(out_dir))},"
        f"'PythonExe',{mquote(sys.executable)},'Force',{str(force).lower()});"
    )
    proc = run_matlab(code)
    if proc.returncode != 0:
        raise AssertionError(f"MATLAB failed:\n{proc.stdout}\n{proc.stderr}")
    return parse_result(proc.stdout)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MatlabBackendTests(unittest.TestCase):
    def test_synthetic_fit_bridge(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            data = Path(tmp) / "synthetic_raman_1350_1580.txt"
            x = np.linspace(1000.0, 2000.0, 2001)
            rng = np.random.default_rng(20261208)
            y = (
                120.0
                + 0.012 * (x - 1000.0)
                + 680.0 * np.exp(-4.0 * np.log(2.0) * ((x - 1350.0) / 180.0) ** 2)
                + 1000.0 * np.exp(-4.0 * np.log(2.0) * ((x - 1580.0) / 90.0) ** 2)
                + rng.normal(0.0, 6.0, len(x))
            )
            np.savetxt(data, np.column_stack((x, y)), fmt="%.4f", delimiter="\t")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "matlab_fit_bridge.py"), str(data)],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["ratio_sig2"], "0.68")
            self.assertEqual(payload["method"], "raman_fit.recipe_A")

    def test_synthetic_render_and_overwrite_guard(self):
        data = ROOT / "examples" / "synthetic_raman_1350_1580.txt"
        self.assertTrue(data.is_file(), "Run examples/generate_synthetic.py first")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out_dir = Path(tmp)
            result = render(data, "synthetic", out_dir)
            self.assertEqual(result["ratio_sig2"], "0.68")
            self.assertEqual(result["pixels"], [2470, 2093])
            self.assertEqual(result["dpi"], [300, 300])
            self.assertTrue(result["overlap_ok"])

            tif = out_dir / "synthetic.tif"
            fig = out_dir / "synthetic.fig"
            self.assertTrue(tif.is_file())
            self.assertTrue(fig.is_file())
            self.assertTrue(fig.read_bytes().startswith(b"MATLAB"))

            with Image.open(tif) as im:
                self.assertEqual(im.size, (2470, 2093))
                self.assertEqual(tuple(round(v) for v in im.info["dpi"]), (300, 300))
                self.assertEqual(im.info.get("compression"), "tiff_lzw")
                arr = np.array(im.convert("RGB"))
            self.assertGreater(np.all(arr == [255, 68, 171], axis=2).sum(), 10000)

            fig_proc = run_matlab(
                f"f=openfig({mquote(str(fig))}); "
                "ax=findall(f,'Type','axes','Visible','on'); "
                "lines=findall(ax,'Type','line'); "
                "counts=arrayfun(@(h)numel(h.XData),lines); "
                "curve=lines(counts==max(counts)); "
                "fprintf('FIG_CHECK visible=%s xlabel=%s linewidth=%.1f\\n',"
                "f.Visible,ax.XLabel.String,curve(1).LineWidth); close(f);"
            )
            self.assertEqual(fig_proc.returncode, 0, fig_proc.stdout + fig_proc.stderr)
            self.assertIn("visible=on", fig_proc.stdout)
            self.assertIn("xlabel=Raman Shift (cm^{-1})", fig_proc.stdout)
            self.assertIn("linewidth=2.0", fig_proc.stdout)

            before = (digest(tif), digest(fig))
            proc = run_matlab(
                f"addpath({mquote(str(ROOT))}); "
                f"matlab_raman_plot({mquote(str(data))},'synthetic',"
                f"'OutputDir',{mquote(str(out_dir))},"
                f"'PythonExe',{mquote(sys.executable)});"
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("Refusing to overwrite", proc.stdout + proc.stderr)
            self.assertEqual(before, (digest(tif), digest(fig)))

            forced = render(data, "synthetic", out_dir, force=True)
            self.assertEqual(forced["ratio_sig2"], "0.68")

    def test_default_output_dir_and_overwrite_preflight(self):
        data = ROOT / "examples" / "synthetic_raman_1350_1580.txt"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            data_dir = root / "data"
            work_dir = root / "work"
            data_dir.mkdir()
            work_dir.mkdir()
            local_data = data_dir / "synthetic.txt"
            local_data.write_bytes(data.read_bytes())

            proc = run_matlab(
                f"addpath({mquote(str(ROOT))}); "
                f"matlab_raman_plot({mquote(str(local_data))});",
                cwd=work_dir,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue((data_dir / "synthetic.tif").is_file())
            self.assertTrue((data_dir / "synthetic.fig").is_file())
            self.assertFalse((work_dir / "synthetic").exists())

            before = (digest(data_dir / "synthetic.tif"), digest(data_dir / "synthetic.fig"))
            blocked = run_matlab(
                f"addpath({mquote(str(ROOT))}); "
                f"matlab_raman_plot({mquote(str(local_data))});",
                cwd=work_dir,
            )
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn("Refusing to overwrite", blocked.stdout + blocked.stderr)
            self.assertEqual(before, (digest(data_dir / "synthetic.tif"), digest(data_dir / "synthetic.fig")))

    @unittest.skipUnless(EDGE_FIXTURES.is_dir(), "Independent edge fixtures are not available")
    def test_missing_peak_rejected_without_outputs(self):
        for name, missing in (
            ("edge_g_only.txt", "D"),
            ("edge_d_only.txt", "G"),
            ("edge_pure_noise.txt", "D, G"),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                root = Path(tmp)
                data_dir = root / "data"
                work_dir = root / "work"
                data_dir.mkdir()
                work_dir.mkdir()
                local_data = data_dir / name
                local_data.write_bytes((EDGE_FIXTURES / name).read_bytes())

                proc = run_matlab(
                    f"addpath({mquote(str(ROOT))}); "
                    f"matlab_raman_plot({mquote(str(local_data))});",
                    cwd=work_dir,
                )
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("missing or unresolved D/G peak", proc.stdout + proc.stderr)
                self.assertIn(missing, proc.stdout + proc.stderr)
                self.assertEqual(sorted(p.name for p in data_dir.iterdir()), [name])
                self.assertFalse((work_dir / local_data.stem).exists())

    @unittest.skipUnless(EDGE_FIXTURES.is_dir(), "Independent edge fixtures are not available")
    def test_weak_snr_positive_and_three_peak_rejection(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out_dir = Path(tmp)
            weak = render(EDGE_FIXTURES / "edge_weak_snr.txt", "weak", out_dir)
            self.assertEqual(weak["ratio_sig2"], "0.49")
            self.assertGreater(weak["peak_validation"]["amplitude_snr_d"], 5.0)
            self.assertGreater(weak["peak_validation"]["amplitude_snr_g"], 5.0)
            self.assertTrue((out_dir / "weak.tif").is_file())
            self.assertTrue((out_dir / "weak.fig").is_file())

            proc = run_matlab(
                f"addpath({mquote(str(ROOT))}); "
                f"matlab_raman_plot({mquote(str(EDGE_FIXTURES / 'edge_three_peaks.txt'))},'three',"
                f"'OutputDir',{mquote(str(out_dir))},"
                f"'PythonExe',{mquote(sys.executable)},'Force',true);"
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("ambiguous spectrum", proc.stdout + proc.stderr)
            self.assertIn("structured residual peak", proc.stdout + proc.stderr)
            self.assertIn("1205.0", proc.stdout + proc.stderr)
            self.assertFalse((out_dir / "three.tif").exists())
            self.assertFalse((out_dir / "three.fig").exists())

    @unittest.skipUnless(EDGE_FIXTURES.is_dir(), "Independent edge fixtures are not available")
    def test_broad_overlap_positive_and_inside_three_peak_rejection(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out_dir = Path(tmp)
            broad = render(
                EDGE_FIXTURES / "edge_valid_two_peak_guard_reject_68.txt",
                "broad",
                out_dir,
            )
            self.assertEqual(broad["ratio_sig2"], "4.3")
            self.assertTrue((out_dir / "broad.tif").is_file())
            self.assertTrue((out_dir / "broad.fig").is_file())

            for name, peak_x in (
                ("edge_three_peak_inside_d.txt", "1402.0"),
                ("edge_three_peak_inside_g.txt", "1621.0"),
            ):
                with self.subTest(name=name):
                    proc = run_matlab(
                        f"addpath({mquote(str(ROOT))}); "
                        f"matlab_raman_plot({mquote(str(EDGE_FIXTURES / name))},'inside',"
                        f"'OutputDir',{mquote(str(out_dir))},"
                        f"'PythonExe',{mquote(sys.executable)},'Force',true);"
                    )
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("structured residual peak", proc.stdout + proc.stderr)
                    self.assertIn(peak_x, proc.stdout + proc.stderr)
                    self.assertFalse((out_dir / "inside.tif").exists())
                    self.assertFalse((out_dir / "inside.fig").exists())

    @unittest.skipUnless(EDGE_FIXTURES.is_dir(), "Independent edge fixtures are not available")
    def test_long_filename_legend_fallback(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out_dir = Path(tmp)
            result = render(EDGE_FIXTURES / "edge_duplicate_x.txt", "edge_duplicate_x", out_dir)
            self.assertEqual(result["ratio_sig2"], "0.68")
            self.assertIn("\n", result["legend_text"])
            self.assertEqual(result["legend_font_size"], 22)
            self.assertTrue(result["overlap_ok"])
            self.assertTrue((out_dir / "edge_duplicate_x.tif").is_file())
            self.assertTrue((out_dir / "edge_duplicate_x.fig").is_file())

    @unittest.skipUnless(FIXTURES.is_dir(), "Real Raman fixtures are not available")
    def test_real_reference_samples(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out_dir = Path(tmp)
            for stem, (ratio, color) in EXPECTED.items():
                with self.subTest(stem=stem):
                    result = render(FIXTURES / f"{stem}.txt", stem, out_dir)
                    self.assertEqual(result["ratio_sig2"], ratio)
                    self.assertEqual(result["pixels"], [2470, 2093])
                    self.assertEqual(result["dpi"], [300, 300])
                    self.assertTrue(result["overlap_ok"])
                    with Image.open(out_dir / f"{stem}.tif") as im:
                        arr = np.array(im.convert("RGB"))
                    self.assertGreater(np.all(arr == color, axis=2).sum(), 10000)


if __name__ == "__main__":
    unittest.main()

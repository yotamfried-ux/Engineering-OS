"""
UX Quality Engine V0.9 — Render Fidelity Investigation & Classification.

Diagnoses why Apple RLDF offline Playwright renders had -0.0075 gray_corr in V0.8:
  - External CDN Tailwind/CSS/Fonts/JS/Images blocked by offline security policy
  - Viewport mismatch (1280x800 vs original ~512x1108 full-page mobile/tall renders)
Tests matched-width full-page rendering + calibrates RENDER_VERIFIED / RENDER_PARTIAL / RENDER_INVALID / RENDER_NOT_AVAILABLE
using known-good self-contained renders vs corrupted renders.
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyarrow as pa
import pyarrow.ipc as ipc
from PIL import Image

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v09"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from ocr_extractor_v08 import extract_ocr_features
from structural_extractor_v08 import IsolatedStructuralExtractor

ARROW_BASE = Path(r"C:\Users\Yotam\uxqe-data\apple_rldf_data_nc\rldf_suppl_new\rldf_dataset")


def load_arrow(folder: Path) -> pa.Table:
    tables = []
    for fn in sorted(os.listdir(folder)):
        if fn.endswith(".arrow"):
            with pa.memory_map(str(folder / fn), "r") as src:
                try:
                    tables.append(ipc.open_stream(src).read_all())
                except Exception:
                    tables.append(ipc.open_file(src).read_all())
    return pa.concat_tables(tables) if len(tables) > 1 else tables[0]


def ssim_gray(img_a: Image.Image, img_b: Image.Image) -> float:
    a = np.asarray(img_a.convert("L").resize((256, 256), Image.Resampling.BILINEAR), dtype=np.float64)
    b = np.asarray(img_b.convert("L").resize((256, 256), Image.Resampling.BILINEAR), dtype=np.float64)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    mu_a = cv2.GaussianBlur(a, (11, 11), 1.5)
    mu_b = cv2.GaussianBlur(b, (11, 11), 1.5)
    sig_a2 = cv2.GaussianBlur(a * a, (11, 11), 1.5) - mu_a * mu_a
    sig_b2 = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mu_b * mu_b
    sig_ab = cv2.GaussianBlur(a * b, (11, 11), 1.5) - mu_a * mu_b
    num = (2 * mu_a * mu_b + c1) * (2 * sig_ab + c2)
    den = (mu_a * mu_a + mu_b * mu_b + c1) * (sig_a2 + sig_b2 + c2)
    return float(np.mean(num / den))


def classify_render(ssim_val: float, pixel_mae: float, external_deps: int) -> str:
    if ssim_val >= 0.85 and pixel_mae <= 0.08:
        return "RENDER_VERIFIED"
    if ssim_val >= 0.45 and external_deps == 0:
        return "RENDER_PARTIAL"
    return "RENDER_INVALID"


def main():
    t0 = time.time()
    tbl = load_arrow(ARROW_BASE / "ranking_training_dataset_hf")
    n_sample = 25

    ext_cdn_counts = {"tailwind_cdn": 0, "external_script": 0, "external_css": 0, "external_img": 0, "google_fonts": 0}
    apple_records = []

    with IsolatedStructuralExtractor(512, 800) as ext:
        for i in range(n_sample):
            html = tbl["chosen_html"][i].as_py() or ""
            orig_bytes = tbl["chosen_image"][i].as_py()["bytes"]
            orig_img = Image.open(io.BytesIO(orig_bytes)).convert("RGB")
            ow, oh = orig_img.size

            has_tw = bool(re.search(r"tailwindcss|cdn\.tailwind", html, re.I))
            has_js = bool(re.search(r"<script[^>]+src=['\"]https?://", html, re.I))
            has_css = bool(re.search(r"<link[^>]+href=['\"]https?://", html, re.I))
            has_img = bool(re.search(r"<img[^>]+src=['\"]https?://", html, re.I))
            has_gf = bool(re.search(r"fonts\.googleapis|fonts\.gstatic", html, re.I))
            ext_cdn_counts["tailwind_cdn"] += int(has_tw)
            ext_cdn_counts["external_script"] += int(has_js)
            ext_cdn_counts["external_css"] += int(has_css)
            ext_cdn_counts["external_img"] += int(has_img)
            ext_cdn_counts["google_fonts"] += int(has_gf)
            ext_deps = int(has_tw) + int(has_js) + int(has_css) + int(has_img)

            # Match width to original screenshot width
            ext._page.set_viewport_size({"width": ow, "height": min(oh, 1400)})
            ext._page.set_content(html, wait_until="domcontentloaded")
            pw_bytes = ext._page.screenshot(full_page=True)
            pw_img = Image.open(io.BytesIO(pw_bytes)).convert("RGB")

            a = np.asarray(orig_img.resize((256, 256), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
            b = np.asarray(pw_img.resize((256, 256), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
            mae = float(np.mean(np.abs(a - b)))
            ssim_v = ssim_gray(orig_img, pw_img)
            status = classify_render(ssim_v, mae, ext_deps)

            apple_records.append({
                "pair_idx": i,
                "orig_size": [ow, oh],
                "pw_size": list(pw_img.size),
                "external_deps": ext_deps,
                "ssim": round(ssim_v, 4),
                "pixel_mae": round(mae, 4),
                "status": status,
            })

    # Calibrate known-good self-contained render (UXQE Independent Benchmark) vs corrupted render
    bm_html = (RESEARCH_DIR / "independent-benchmark/html/UXQE-BM-001__clean_balanced.html").read_text(encoding="utf-8")
    bm_png = Image.open(RESEARCH_DIR / "independent-benchmark/renders/UXQE-BM-001__clean_balanced.png").convert("RGB")
    with IsolatedStructuralExtractor(1280, 800) as ext:
        ext._page.set_content(bm_html, wait_until="domcontentloaded")
        re_png = Image.open(io.BytesIO(ext._page.screenshot(full_page=False))).convert("RGB")
        a = np.asarray(bm_png.resize((256, 256)), dtype=np.float32) / 255.0
        b = np.asarray(re_png.resize((256, 256)), dtype=np.float32) / 255.0
        good_mae = float(np.mean(np.abs(a - b)))
        good_ssim = ssim_gray(bm_png, re_png)

        # Corrupted render (strip <style>)
        bad_html = re.sub(r"<style>.*?</style>", "", bm_html, flags=re.S)
        ext._page.set_content(bad_html, wait_until="domcontentloaded")
        bad_png = Image.open(io.BytesIO(ext._page.screenshot(full_page=False))).convert("RGB")
        c = np.asarray(bad_png.resize((256, 256)), dtype=np.float32) / 255.0
        bad_mae = float(np.mean(np.abs(a - c)))
        bad_ssim = ssim_gray(bm_png, bad_png)

    status_counts = {}
    for r in apple_records:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1

    out = {
        "schema_version": "0.9.0",
        "apple_rldf_sample_size": n_sample,
        "external_dependency_counts": ext_cdn_counts,
        "apple_rldf_matched_width_ssim_mean": round(float(np.mean([r["ssim"] for r in apple_records])), 4),
        "apple_rldf_matched_width_mae_mean": round(float(np.mean([r["pixel_mae"] for r in apple_records])), 4),
        "apple_rldf_status_counts": status_counts,
        "calibration_known_good_self_contained": {
            "ssim": round(good_ssim, 4),
            "pixel_mae": round(good_mae, 4),
            "status": classify_render(good_ssim, good_mae, 0),
        },
        "calibration_known_broken_css_stripped": {
            "ssim": round(bad_ssim, 4),
            "pixel_mae": round(bad_mae, 4),
            "status": classify_render(bad_ssim, bad_mae, 0),
        },
        "policy_decision": "Apple RLDF HTML offline renders are classified RENDER_INVALID/RENDER_PARTIAL due to blocked external CDN Tailwind/JS/images; do NOT treat offline-rendered Apple RLDF visual metrics as ground-truth renders. Use original Arrow screenshots + static HTML/OCR instead.",
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RES_DIR / "render_fidelity_v09.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "policy_decision"}, indent=2))


if __name__ == "__main__":
    main()

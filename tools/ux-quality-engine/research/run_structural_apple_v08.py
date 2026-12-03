"""Run isolated Playwright DOM/CSS extraction on Apple RLDF HTML datasets + render parity check."""

import io
import json
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.ipc as ipc
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from structural_extractor_v08 import (
    IsolatedStructuralExtractor,
    STRUCTURAL_FEATURE_NAMES,
)

ARROW_BASE = Path(r"C:\Users\Yotam\uxqe-data\apple_rldf_data_nc\rldf_suppl_new\rldf_dataset")
OUT_DIR = Path(r"C:\Users\Yotam\uxqe-data\processed_v05_nc")
RES_DIR = Path(__file__).resolve().parent / "results_v08"
RES_DIR.mkdir(parents=True, exist_ok=True)


def load_arrow_folder(folder: Path) -> pa.Table:
    tables = []
    for fn in sorted(os.listdir(folder)):
        if fn.endswith(".arrow"):
            p = folder / fn
            with pa.memory_map(str(p), "r") as source:
                try:
                    tbl = ipc.open_stream(source).read_all()
                except Exception:
                    tbl = ipc.open_file(source).read_all()
                tables.append(tbl)
    return pa.concat_tables(tables) if len(tables) > 1 else tables[0]


def img_from_arrow(cell) -> Image.Image:
    if isinstance(cell, dict) and "bytes" in cell and cell["bytes"]:
        return Image.open(io.BytesIO(cell["bytes"])).convert("RGB")
    if isinstance(cell, bytes):
        return Image.open(io.BytesIO(cell)).convert("RGB")
    raise ValueError(f"Unsupported image cell: {type(cell)}")


def compute_image_parity(orig_img: Image.Image, pw_png_bytes: bytes) -> dict:
    pw_img = Image.open(io.BytesIO(pw_png_bytes)).convert("RGB")
    ow, oh = orig_img.size
    pw, ph = pw_img.size
    orig_resized = orig_img.resize((320, 200), Image.Resampling.BILINEAR)
    pw_resized = pw_img.resize((320, 200), Image.Resampling.BILINEAR)
    a = np.asarray(orig_resized, dtype=np.float32) / 255.0
    b = np.asarray(pw_resized, dtype=np.float32) / 255.0
    mae_rgb = float(np.mean(np.abs(a - b)))
    ga = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    gb = cv2.cvtColor((b * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    std_a, std_b = float(np.std(ga)), float(np.std(gb))
    corr = float(np.corrcoef(ga.flatten(), gb.flatten())[0, 1]) if std_a > 1e-6 and std_b > 1e-6 else 0.0
    return {
        "orig_size": [ow, oh],
        "pw_size": [pw, ph],
        "mae_rgb": round(mae_rgb, 4),
        "gray_corr": round(corr, 4),
    }


def main():
    t0 = time.time()
    # 1. Ranking dataset (1,098 pairs)
    rank_tbl = load_arrow_folder(ARROW_BASE / "ranking_training_dataset_hf")
    n_rank = rank_tbl.num_rows
    print(f"Loaded ranking_training_dataset_hf: {n_rank} pairs")

    parity_samples = []
    rank_rows = []
    with IsolatedStructuralExtractor(width=1280, height=800) as ext:
        for i in range(n_rank):
            uid = rank_tbl["userid"][i].as_py()
            sid = rank_tbl["screenid"][i].as_py()
            ch_html = rank_tbl["chosen_html"][i].as_py() or ""
            rj_html = rank_tbl["rejected_html"][i].as_py() or ""

            ch_m = ext.extract_html(ch_html)
            rj_m = ext.extract_html(rj_html)

            if i < 30:
                try:
                    ch_png = ext._page.screenshot(full_page=False) if False else None
                    # Re-render chosen/rejected briefly for parity on first 30 pairs
                    ext._page.set_content(ch_html or "<html></html>", wait_until="domcontentloaded")
                    ch_png = ext._page.screenshot(full_page=False)
                    ext._page.set_content(rj_html or "<html></html>", wait_until="domcontentloaded")
                    rj_png = ext._page.screenshot(full_page=False)
                    p_ch = compute_image_parity(img_from_arrow(rank_tbl["chosen_image"][i].as_py()), ch_png)
                    p_rj = compute_image_parity(img_from_arrow(rank_tbl["rejected_image"][i].as_py()), rj_png)
                    parity_samples.append({"pair_idx": i, "chosen": p_ch, "rejected": p_rj})
                except Exception as e:
                    parity_samples.append({"pair_idx": i, "error": str(e)})

            row = {"pair_idx": i, "userid": uid, "screenid": sid}
            for k in STRUCTURAL_FEATURE_NAMES:
                row[f"chosen_{k}"] = ch_m[k]
                row[f"rejected_{k}"] = rj_m[k]
            rank_rows.append(row)
            if (i + 1) % 250 == 0:
                print(f"  ranking progress: {i+1}/{n_rank} ({time.time()-t0:.1f}s)")

    df_rank = pd.DataFrame(rank_rows)
    df_rank.to_csv(OUT_DIR / "apple_rldf_ranking_structural_v08.csv", index=False)
    print(f"Saved ranking structural CSV: {df_rank.shape}")

    # 2. Comment-improved & Sketch-improved datasets
    for ds_name, out_csv in [
        ("comment_improved_dataset_hf", "apple_rldf_comment_structural_v08.csv"),
        ("sketch_improved_dataset_hf", "apple_rldf_sketch_structural_v08.csv"),
    ]:
        tbl = load_arrow_folder(ARROW_BASE / ds_name)
        n = tbl.num_rows
        rows = []
        with IsolatedStructuralExtractor(width=1280, height=800) as ext:
            for i in range(n):
                uid = tbl["userid"][i].as_py()
                sid = tbl["screenid"][i].as_py()
                orig_html = tbl["html_code"][i].as_py() or ""
                imp_html = tbl["improved_html"][i].as_py() or ""
                m_orig = ext.extract_html(orig_html)
                m_imp = ext.extract_html(imp_html)
                row = {"pair_idx": i, "userid": uid, "screenid": sid}
                for k in STRUCTURAL_FEATURE_NAMES:
                    row[f"rejected_{k}"] = m_orig[k]
                    row[f"chosen_{k}"] = m_imp[k]
                rows.append(row)
        df_sub = pd.DataFrame(rows)
        df_sub.to_csv(OUT_DIR / out_csv, index=False)
        print(f"Saved {out_csv}: {df_sub.shape}")

    # 3. Render parity summary
    valid_p = [p for p in parity_samples if "chosen" in p]
    if valid_p:
        ch_mae = [p["chosen"]["mae_rgb"] for p in valid_p]
        rj_mae = [p["rejected"]["mae_rgb"] for p in valid_p]
        ch_corr = [p["chosen"]["gray_corr"] for p in valid_p]
        rj_corr = [p["rejected"]["gray_corr"] for p in valid_p]
        parity_summary = {
            "sample_pairs": len(valid_p),
            "viewport": [1280, 800],
            "orig_image_sizes_sample": [valid_p[0]["chosen"]["orig_size"], valid_p[1]["chosen"]["orig_size"]],
            "chosen_mae_rgb_mean": round(float(np.mean(ch_mae)), 4),
            "rejected_mae_rgb_mean": round(float(np.mean(rj_mae)), 4),
            "chosen_gray_corr_mean": round(float(np.mean(ch_corr)), 4),
            "rejected_gray_corr_mean": round(float(np.mean(rj_corr)), 4),
            "note": "Offline Playwright blocks external CDN images/fonts/JS; DOM layout/typography/contrast remain deterministic.",
            "samples": parity_samples[:10],
        }
    else:
        parity_summary = {"sample_pairs": 0, "samples": parity_samples}
    (RES_DIR / "render_parity_v08.json").write_text(json.dumps(parity_summary, indent=2), encoding="utf-8")

    # 4. Structural feature registry
    registry = {
        "schema_version": "0.8.0",
        "extractor": "tools/ux-quality-engine/research/structural_extractor_v08.py",
        "isolation": {
            "java_script_enabled": False,
            "service_workers": "block",
            "network_policy": "abort_all",
        },
        "feature_count": len(STRUCTURAL_FEATURE_NAMES),
        "features": STRUCTURAL_FEATURE_NAMES,
        "categories": {
            "layout_viewport": STRUCTURAL_FEATURE_NAMES[0:9],
            "dom_complexity": STRUCTURAL_FEATURE_NAMES[9:21],
            "typography": STRUCTURAL_FEATURE_NAMES[21:29],
            "spacing_density": STRUCTURAL_FEATURE_NAMES[29:36],
            "contrast_color": STRUCTURAL_FEATURE_NAMES[36:41],
            "wcag22_accessibility": STRUCTURAL_FEATURE_NAMES[41:49],
        },
    }
    (Path(__file__).resolve().parent / "structural-feature-registry-v0.8.json").write_text(
        json.dumps(registry, indent=2), encoding="utf-8"
    )
    print(f"Done in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()

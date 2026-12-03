"""Benchmark RapidOCR vs DOM ground truth on Apple RLDF + synthetic EN/HE/AR fixtures."""

import io
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.ipc as ipc
from PIL import Image
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ocr_extractor_v08 import OCR_FEATURE_NAMES, extract_ocr_features
from structural_extractor_v08 import IsolatedStructuralExtractor

ARROW_BASE = Path(r"C:\Users\Yotam\uxqe-data\apple_rldf_data_nc\rldf_suppl_new\rldf_dataset")
OUT_DIR = Path(r"C:\Users\Yotam\uxqe-data\processed_v05_nc")
RES_DIR = Path(__file__).resolve().parent / "results_v08"
RES_DIR.mkdir(parents=True, exist_ok=True)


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


def main():
    t0 = time.time()
    tbl = load_arrow(ARROW_BASE / "ranking_training_dataset_hf")
    df_struct = pd.read_csv(OUT_DIR / "apple_rldf_ranking_structural_v08.csv")

    # Run OCR on first 220 pairs (440 images) for fast, solid benchmark & pairwise experiment
    # Check speed first on 10 pairs
    n_sample = min(220, tbl.num_rows)
    rows = []
    for i in range(n_sample):
        ch_bytes = tbl["chosen_image"][i].as_py()["bytes"]
        rj_bytes = tbl["rejected_image"][i].as_py()["bytes"]
        ch_ocr = extract_ocr_features(ch_bytes, max_side=896)
        rj_ocr = extract_ocr_features(rj_bytes, max_side=896)
        row = {"pair_idx": i, "userid": tbl["userid"][i].as_py(), "screenid": tbl["screenid"][i].as_py()}
        for k in OCR_FEATURE_NAMES:
            row[f"chosen_{k}"] = ch_ocr[k]
            row[f"rejected_{k}"] = rj_ocr[k]
        rows.append(row)
        if (i + 1) % 50 == 0:
            print(f"  OCR progress: {i+1}/{n_sample} ({time.time()-t0:.1f}s)")

    df_ocr = pd.DataFrame(rows)
    df_ocr.to_csv(OUT_DIR / "apple_rldf_ranking_ocr_sample_v08.csv", index=False)

    # Compare OCR vs DOM ground truth on those 220 pairs (440 screens)
    sub_s = df_struct.iloc[:n_sample]
    dom_words = np.concatenate([sub_s["chosen_word_count"].values, sub_s["rejected_word_count"].values])
    ocr_words = np.concatenate([df_ocr["chosen_ocr_word_count"].values, df_ocr["rejected_ocr_word_count"].values])
    dom_chars = np.concatenate([sub_s["chosen_char_count"].values, sub_s["rejected_char_count"].values])
    ocr_chars = np.concatenate([df_ocr["chosen_ocr_char_count"].values, df_ocr["rejected_ocr_char_count"].values])
    dom_x = np.concatenate([sub_s["chosen_x_alignment_clusters"].values, sub_s["rejected_x_alignment_clusters"].values])
    ocr_x = np.concatenate([df_ocr["chosen_ocr_x_align_clusters"].values, df_ocr["rejected_ocr_x_align_clusters"].values])

    # Synthetic EN / HE / AR multilingual benchmark via Playwright screenshots
    lang_cases = {
        "en_ltr": "<html dir='ltr'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>Analytics Dashboard</h1><p>Monthly active users grew by 24% this quarter across all enterprise accounts.</p><button>Export Report</button></body></html>",
        "he_rtl": "<html dir='rtl' lang='he'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>לוח בקרה למנהלים</h1><p>מספר המשתמשים הפעילים עלה ב־24 אחוזים ברבעון האחרון.</p><button>ייצוא דוח</button></body></html>",
        "ar_rtl": "<html dir='rtl' lang='ar'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>لوحة التحكم الرئيسية</h1><p>ارتفع عدد المستخدمين النشطين بنسبة 24 بالمئة خلال الربع الأخير.</p><button>تصدير التقرير</button></body></html>",
    }
    lang_results = {}
    with IsolatedStructuralExtractor(800, 450) as ext:
        for name, html in lang_cases.items():
            ext._page.set_content(html, wait_until="domcontentloaded")
            png = ext._page.screenshot()
            m_dom = ext.extract_html(html)
            m_ocr = extract_ocr_features(png, max_side=800)
            lang_results[name] = {
                "dom_word_count": m_dom["word_count"],
                "ocr_word_count": m_ocr["ocr_word_count"],
                "ocr_char_count": m_ocr["ocr_char_count"],
                "ocr_mean_conf": m_ocr["ocr_mean_conf"],
                "ocr_rtl_char_ratio": m_ocr["ocr_rtl_char_ratio"],
                "dom_is_rtl": m_dom["is_rtl"],
            }

    bench = {
        "schema_version": "0.8.0",
        "engine": "rapidocr_onnxruntime (CPU, no LLM)",
        "apple_rldf_sample_pairs": n_sample,
        "apple_rldf_sample_screens": n_sample * 2,
        "elapsed_sec": round(time.time() - t0, 2),
        "dom_vs_ocr_correlation": {
            "word_count_spearman": round(float(spearmanr(dom_words, ocr_words).statistic), 4),
            "char_count_spearman": round(float(spearmanr(dom_chars, ocr_chars).statistic), 4),
            "x_align_clusters_spearman": round(float(spearmanr(dom_x, ocr_x).statistic), 4),
            "mean_ocr_conf": round(float(np.mean(np.concatenate([df_ocr["chosen_ocr_mean_conf"].values, df_ocr["rejected_ocr_mean_conf"].values]))), 4),
        },
        "multilingual_en_he_ar_probe": lang_results,
        "honest_limitation": "RapidOCR default PP-OCRv4 English/Chinese model detects Latin text accurately; Hebrew/Arabic scripts show lower recognition recall without dedicated RTL language packs.",
    }
    (RES_DIR / "dom_ocr_benchmark_v08.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")
    print("DOM-OCR benchmark saved:", json.dumps(bench["dom_vs_ocr_correlation"], indent=2))
    print("Multilingual probe:", json.dumps(lang_results, indent=2))


if __name__ == "__main__":
    main()

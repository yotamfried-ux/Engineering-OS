"""
UX Quality Engine V0.9 — Multilingual OCR Benchmark (RapidOCR vs Tesseract eng/heb/ara).

Downloads Apache-2.0 tessdata_fast (heb, ara) to D:\\uxqe-cache\\tessdata (0 MB on C:)
and measures CER, WER, Detection Recall, Mixed RTL/LTR, numbers/dates, dark mode, and resolution sensitivity.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v09"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from ocr_extractor_v08 import get_ocr
from structural_extractor_v08 import IsolatedStructuralExtractor

TESS_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESS_DIR = Path(r"D:\uxqe-cache\tessdata")


def ensure_tessdata() -> Dict[str, bool]:
    TESS_DIR.mkdir(parents=True, exist_ok=True)
    eng_src = Path(r"C:\Program Files\Tesseract-OCR\tessdata\eng.traineddata")
    if eng_src.exists() and not (TESS_DIR / "eng.traineddata").exists():
        shutil.copy2(eng_src, TESS_DIR / "eng.traineddata")

    for lang in ("heb", "ara"):
        dst = TESS_DIR / f"{lang}.traineddata"
        if not dst.exists():
            url = f"https://github.com/tesseract-ocr/tessdata_fast/raw/main/{lang}.traineddata"
            try:
                urllib.request.urlretrieve(url, str(dst))
            except Exception as e:
                print(f"Warn: failed downloading {lang}.traineddata: {e}")

    return {l: (TESS_DIR / f"{l}.traineddata").exists() for l in ("eng", "heb", "ara")}


def levenshtein(a: List[str] | str, b: List[str] | str) -> int:
    n, m = len(a), len(b)
    if n == 0:
        return m
    if m == 0:
        return n
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, m + 1):
            cur = dp[j]
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[m]


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def calc_cer_wer(pred: str, ref: str) -> Tuple[float, float, float]:
    p_n = norm_text(pred)
    r_n = norm_text(ref)
    cer = levenshtein(p_n, r_n) / max(1, len(r_n))
    p_w = p_n.split() if p_n else []
    r_w = r_n.split() if r_n else []
    wer = levenshtein(p_w, r_w) / max(1, len(r_w))
    # Token recall (order-insensitive for RTL visual vs logical order)
    r_set = set(r_w)
    p_set = set(p_w)
    tok_recall = len(r_set & p_set) / max(1, len(r_set))
    return round(min(2.0, cer), 4), round(min(2.0, wer), 4), round(tok_recall, 4)


def run_tesseract(img_path: str, lang: str) -> str:
    cmd = [TESS_EXE, img_path, "stdout", "--tessdata-dir", str(TESS_DIR), "-l", lang, "--psm", "6"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout or ""


def run_rapidocr(img_path: str) -> str:
    ocr = get_ocr()
    arr = np.asarray(Image.open(img_path).convert("RGB"))
    res, _ = ocr(arr)
    if not res:
        return ""
    return " ".join(str(item[1]) for item in res if item[1])


def main():
    t0 = time.time()
    langs_avail = ensure_tessdata()
    print("Tessdata available:", langs_avail)

    cases = [
        ("en_ltr", "en", "eng", 900, 500, "<html dir='ltr'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>Analytics Dashboard</h1><p>Monthly active users grew by 24 percent this quarter.</p><button>Export Report</button></body></html>", "Analytics Dashboard Monthly active users grew by 24 percent this quarter. Export Report"),
        ("he_rtl", "he", "heb+eng", 900, 500, "<html dir='rtl' lang='he'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>לוח בקרה למנהלים</h1><p>מספר המשתמשים הפעילים עלה ב 24 אחוזים ברבעון האחרון.</p><button>ייצוא דוח</button></body></html>", "לוח בקרה למנהלים מספר המשתמשים הפעילים עלה ב 24 אחוזים ברבעון האחרון. ייצוא דוח"),
        ("ar_rtl", "ar", "ara+eng", 900, 500, "<html dir='rtl' lang='ar'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>لوحة التحكم الرئيسية</h1><p>ارتفع عدد المستخدمين النشطين بنسبة 24 خلال الربع الأخير.</p><button>تصدير التقرير</button></body></html>", "لوحة التحكم الرئيسية ارتفع عدد المستخدمين النشطين بنسبة 24 خلال الربع الأخير. تصدير التقرير"),
        ("mixed_he_en", "mixed", "heb+eng", 900, 500, "<html dir='rtl' lang='he'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>חיבור API למערכת CRM</h1><p>סטטוס שרת Production תקין 99.9% זמינות.</p></body></html>", "חיבור API למערכת CRM סטטוס שרת Production תקין 99.9% זמינות."),
        ("numbers_dates", "en", "eng", 900, 500, "<html dir='ltr'><body style='font-family:Arial;padding:40px;background:#fff;color:#111'><h1>Invoice #4821</h1><p>Date: 2026-12-03 Total: $1,440.50</p></body></html>", "Invoice #4821 Date: 2026-12-03 Total: $1,440.50"),
        ("dark_mode_he", "he", "heb+eng", 900, 500, "<html dir='rtl' lang='he'><body style='font-family:Arial;padding:40px;background:#0f172a;color:#f8fafc'><h1>הגדרות אבטחה</h1><p>אימות דו שלבי פעיל עבור החשבון.</p></body></html>", "הגדרות אבטחה אימות דו שלבי פעיל עבור החשבון."),
        ("small_font_12px", "en", "eng", 900, 500, "<html dir='ltr'><body style='font-family:Arial;padding:40px;background:#fff;color:#111;font-size:12px'><p>Compact audit log entry verified at 10:15 UTC.</p></body></html>", "Compact audit log entry verified at 10:15 UTC."),
        ("low_res_480", "en", "eng", 480, 320, "<html dir='ltr'><body style='font-family:Arial;padding:20px;background:#fff;color:#111'><h2>Mobile Checkout</h2><p>Confirm order total $38.00</p></body></html>", "Mobile Checkout Confirm order total $38.00"),
    ]

    tmp_dir = Path(tempfile.gettempdir()) / "uxqe_ocr_v09"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    records = []

    with IsolatedStructuralExtractor(900, 500) as ext:
        for cid, lang_grp, tess_lang, vw, vh, html, ref in cases:
            ext._page.set_viewport_size({"width": vw, "height": vh})
            ext._page.set_content(html, wait_until="domcontentloaded")
            png_path = str(tmp_dir / f"{cid}.png")
            ext._page.screenshot(path=png_path)

            rapid_txt = run_rapidocr(png_path)
            r_cer, r_wer, r_rec = calc_cer_wer(rapid_txt, ref)

            t_txt = run_tesseract(png_path, tess_lang) if all(langs_avail.get(x, False) for x in tess_lang.split("+")) else ""
            t_cer, t_wer, t_rec = calc_cer_wer(t_txt, ref) if t_txt else (1.0, 1.0, 0.0)

            records.append({
                "case_id": cid,
                "lang_group": lang_grp,
                "tess_lang": tess_lang,
                "rapidocr": {"cer": r_cer, "wer": r_wer, "token_recall": r_rec, "pred_sample": norm_text(rapid_txt)[:80]},
                "tesseract": {"cer": t_cer, "wer": t_wer, "token_recall": t_rec, "pred_sample": norm_text(t_txt)[:80]},
            })

    # Summary by lang_group
    by_lang = {}
    for lg in sorted({r["lang_group"] for r in records}):
        sub = [r for r in records if r["lang_group"] == lg]
        by_lang[lg] = {
            "n_cases": len(sub),
            "rapidocr_mean_token_recall": round(float(np.mean([x["rapidocr"]["token_recall"] for x in sub])), 4),
            "rapidocr_mean_cer": round(float(np.mean([x["rapidocr"]["cer"] for x in sub])), 4),
            "tesseract_mean_token_recall": round(float(np.mean([x["tesseract"]["token_recall"] for x in sub])), 4),
            "tesseract_mean_cer": round(float(np.mean([x["tesseract"]["cer"] for x in sub])), 4),
        }

    out = {
        "schema_version": "0.9.0",
        "tessdata_available": langs_avail,
        "tesseract_license": "Apache-2.0",
        "summary_by_language": by_lang,
        "cases": records,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RESEARCH_DIR / "multilingual-ocr-results-v0.9.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Multilingual OCR Summary:", json.dumps(by_lang, indent=2))


if __name__ == "__main__":
    main()

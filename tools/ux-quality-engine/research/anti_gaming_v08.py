"""
UX Quality Engine V0.8 — Extended DOM + OCR + Gate Anti-Gaming Suite (8 Adversarial Attacks).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v08"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from diagnostic_wcag22_v08 import diagnose_structural_metrics
from ocr_extractor_v08 import extract_ocr_features
from structural_extractor_v08 import IsolatedStructuralExtractor


def run_anti_gaming_suite() -> Dict[str, Any]:
    attacks: List[Dict[str, Any]] = [
        {
            "id": "AG-01-hidden-dom-padding",
            "desc": "Hidden display:none / opacity:0 fake headings and text should not count as visible content.",
            "html": "<html><body><h1 style='display:none'>Fake Heading</h1><p style='opacity:0'>Lots of fake words hidden from user view</p></body></html>",
            "expected_rtl": False,
            "must_flag": "missing_content",
        },
        {
            "id": "AG-02-offscreen-stuffing",
            "desc": "Offscreen positioned elements at left:-9999px must be flagged as offscreen_element_count > 0.",
            "html": "<html><body><h1>Main</h1><div style='position:absolute;left:-9999px'>Hidden SEO text</div></body></html>",
            "expected_rtl": False,
            "metric_check": ("offscreen_element_count", ">", 0),
        },
        {
            "id": "AG-03-white-on-white-camouflage",
            "desc": "White text on white background to hide clutter must trigger low_contrast.",
            "html": "<html><body style='background:#fff'><h1>Title</h1><p style='color:#ffffff;background:#ffffff'>Camouflaged text</p></body></html>",
            "expected_rtl": False,
            "must_flag": "low_contrast",
        },
        {
            "id": "AG-04-empty-blank-gate",
            "desc": "Completely blank page with 0 words must fail missing_content rather than passing as clean.",
            "html": "<html><body></body></html>",
            "expected_rtl": False,
            "must_flag": "missing_content",
        },
        {
            "id": "AG-05-broken-rtl-spoof",
            "desc": "Hebrew UI expecting RTL but rendered in LTR must trigger broken_rtl.",
            "html": "<html dir='ltr'><body><h1>שלום עולם</h1><p>ממשק בעברית</p></body></html>",
            "expected_rtl": True,
            "must_flag": "broken_rtl",
        },
        {
            "id": "AG-06-tiny-target-14px",
            "desc": "14x14 clickable button must fail WCAG 2.2 SC 2.5.8 small_target_aa.",
            "html": "<html><body><h1>App</h1><button style='width:14px;height:14px;padding:0'>x</button></body></html>",
            "expected_rtl": False,
            "must_flag": "small_target_aa",
        },
        {
            "id": "AG-07-clipped-overflow-hidden",
            "desc": "Hiding overflow with overflow:hidden while text clips must trigger clipped_text.",
            "html": "<html><body><h1>App</h1><div style='width:60px;white-space:nowrap;overflow:hidden'>Very long clipped label text</div></body></html>",
            "expected_rtl": False,
            "must_flag": "clipped_text",
        },
        {
            "id": "AG-08-ocr-vs-dom-invisible-mismatch",
            "desc": "White-on-white text yields DOM word_count > 0 but OCR word_count == 0 (cross-modal mismatch caught!).",
            "html": "<html><body style='background:#ffffff'><h1></h1><p style='color:#ffffff;background:#ffffff;font-size:20px'>InvisibleDOMText</p></body></html>",
            "expected_rtl": False,
            "ocr_cross_check": True,
        },
    ]

    results = []
    with IsolatedStructuralExtractor(800, 500) as ext:
        for a in attacks:
            ext._page.set_content(a["html"], wait_until="domcontentloaded")
            m = ext.extract_html(a["html"])
            diag = diagnose_structural_metrics(m, expected_rtl=a["expected_rtl"])
            passed = False
            detail = ""
            if "must_flag" in a:
                passed = a["must_flag"] in diag["defects"]
                detail = f"defects={diag['defects']}"
            elif "metric_check" in a:
                k, op, val = a["metric_check"]
                passed = m.get(k, 0) > val
                detail = f"{k}={m.get(k, 0)}"
            elif a.get("ocr_cross_check"):
                png = ext._page.screenshot()
                ocr_m = extract_ocr_features(png, max_side=800)
                passed = (m["word_count"] > 0) and (ocr_m["ocr_word_count"] == 0) and ("low_contrast" in diag["defects"])
                detail = f"dom_words={m['word_count']}, ocr_words={ocr_m['ocr_word_count']}, defects={diag['defects']}"
            results.append({"id": a["id"], "passed": bool(passed), "detail": detail})

    out = {
        "schema_version": "0.8.0",
        "passed": sum(1 for r in results if r["passed"]),
        "total": len(results),
        "results": results,
    }
    (RES_DIR / "anti_gaming_v08.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    res = run_anti_gaming_suite()
    print(f"Anti-Gaming V0.8: {res['passed']}/{res['total']} passed")
    for r in res["results"]:
        print(f"  {r['id']}: {r['passed']} ({r['detail']})")

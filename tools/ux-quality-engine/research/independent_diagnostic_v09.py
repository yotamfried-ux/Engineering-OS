"""
UX Quality Engine V0.9 — Protected Independent Diagnostic Verification.

Evaluates wcag_criterion_engine_v09 on an independent test suite separated from V0.8 dev fixtures:
  - Valid tricky controls: Carousels, Wide Scrollable Tables, Interactive Charts, Tooltips,
    Modals, Sticky Headers, Intentional Badge Overlap, Icon-only Toolbar (no H1), RTL, Dark Mode
  - Real defect interventions with independent oracle labels
Computes Precision, Recall, F1, FPR, FNR by defect type and UI family.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

RESEARCH_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH_DIR))
from structural_extractor_v08 import IsolatedStructuralExtractor
from wcag_criterion_engine_v09 import WCAG_EVAL_JS, evaluate_wcag22_criteria


def build_independent_suite() -> List[Dict[str, Any]]:
    cases = [
        # --- VALID TRICKY CONTROLS (Oracle defects = []) ---
        ("IND-01", "carousel_valid", False, (1280, 800),
         "<html><body style='margin:0;padding:24px'><h1>Gallery</h1><div class='carousel' style='display:flex;gap:12px;overflow-x:auto;max-width:100%'><div style='min-width:450px;height:120px;background:#e2e8f0'>Slide 1</div><div style='min-width:450px;height:120px;background:#cbd5e1'>Slide 2</div><div style='min-width:450px;height:120px;background:#94a3b8'>Slide 3</div></div></body></html>", []),
        ("IND-02", "wide_table_scrollable", False, (390, 844),
         "<html><body style='margin:0;padding:16px'><h1>Metrics</h1><div style='overflow-x:auto;max-width:100%'><table style='min-width:720px'><tr><th>Metric</th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th></tr><tr><td>ARR</td><td>1M</td><td>1.2M</td><td>1.5M</td><td>2M</td></tr></table></div></body></html>", []),
        ("IND-03", "icon_only_toolbar", False, (800, 600),
         "<html><body style='margin:0;padding:16px'><div role='toolbar'><button style='width:36px;height:36px' aria-label='Save'>💾</button><button style='width:36px;height:36px' aria-label='Print'>🖨</button></div></body></html>", []),
        ("IND-04", "inline_link_exception", False, (800, 600),
         "<html><body style='margin:0;padding:24px;font-size:15px'><h1>Article</h1><p>Read our <a href='#'>terms</a> and <a href='#'>privacy policy</a> for details.</p></body></html>", []),
        ("IND-05", "sticky_header_modal", False, (1280, 800),
         "<html><body style='margin:0;padding:24px'><header style='position:sticky;top:0;background:#fff;padding:12px'><h1>Console</h1></header><div role='dialog' style='background:#f1f5f9;padding:20px;margin-top:16px'><button style='min-width:80px;min-height:44px'>Confirm</button></div></body></html>", []),
        ("IND-06", "intentional_avatar_badge", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Profile</h1><div style='position:relative;width:64px;height:64px;background:#334155'><span style='position:absolute;right:-4px;bottom:-4px;width:16px;height:16px;background:#22c55e'></span></div></body></html>", []),
        ("IND-07", "svg_chart_dark", False, (1280, 800),
         "<html><body style='margin:0;padding:24px;background:#0f172a;color:#f8fafc'><h1>Latency</h1><svg width='300' height='120' aria-hidden='true'><rect width='300' height='120' fill='#1e293b'/></svg></body></html>", []),
        ("IND-08", "rtl_hebrew_valid", True, (390, 844),
         "<html dir='rtl' lang='he'><body style='margin:0;padding:20px'><h1>הגדרות</h1><label for='s1'>שם</label><input id='s1' style='min-height:32px'/><button style='min-width:48px;min-height:44px'>שמור</button></body></html>", []),
        ("IND-09", "tooltip_hidden_dynamic", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Help</h1><button style='min-width:44px;min-height:44px'>Info</button><div role='tooltip' style='display:none'>Hidden tooltip</div></body></html>", []),
        ("IND-10", "decorative_img_aria_hidden", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Hero</h1><img aria-hidden='true' src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==' width='32' height='32'/></body></html>", []),

        # --- DEFECT CASES (Independent Oracles) ---
        ("IND-11", "page_overflow", False, (390, 844),
         "<html><body style='margin:0;padding:16px'><h1>Plan</h1><div style='width:950px;background:#2563eb;color:#fff;padding:12px'>Unwrapped wide box</div></body></html>", ["1.4.10"]),
        ("IND-12", "low_contrast_dark", False, (1280, 800),
         "<html><body style='margin:0;padding:24px;background:#0f172a'><h1>Logs</h1><p style='color:#1e293b;background:#0f172a'>Unreadable dark on dark</p></body></html>", ["1.4.3"]),
        ("IND-13", "small_target_standalone", False, (390, 844),
         "<html><body style='margin:0;padding:24px'><h1>Actions</h1><button style='width:18px;height:18px;padding:0;font-size:10px'>x</button></body></html>", ["2.5.8"]),
        ("IND-14", "missing_alt_content_img", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Product</h1><img src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==' width='48' height='48'/></body></html>", ["1.1.1"]),
        ("IND-15", "unlabeled_form_input", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Search</h1><input type='text' style='min-height:32px'/></body></html>", ["1.3.1 / 4.1.2"]),
        ("IND-16", "clipped_modal_title", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Modal</h1><div style='width:80px;white-space:nowrap;overflow:hidden'>Confirmation dialog message clipped</div></body></html>", ["clipped_text"]),
        ("IND-17", "overlapping_buttons", False, (800, 600),
         "<html><body style='margin:0;padding:24px'><h1>Form</h1><div style='position:relative;height:80px'><button style='position:absolute;left:10px;top:10px;min-width:70px;min-height:44px'>Back</button><button style='position:absolute;left:15px;top:12px;min-width:70px;min-height:44px'>Next</button></div></body></html>", ["element_overlap"]),
        ("IND-18", "broken_rtl_arabic", True, (390, 844),
         "<html dir='ltr' lang='ar'><body style='margin:0;padding:20px'><h1>لوحة التحكم</h1><button style='min-width:48px;min-height:44px'>إرسال</button></body></html>", ["broken_rtl"]),
    ]
    return [
        {"case_id": cid, "family": fam, "expected_rtl": rtl, "viewport": vp, "html": html, "oracle": set(orc)}
        for cid, fam, rtl, vp, html, orc in cases
    ]


def main():
    t0 = time.time()
    suite = build_independent_suite()
    tp = fp = fn = 0
    clean_fp = 0
    per_case = []

    with IsolatedStructuralExtractor(1280, 800) as ext:
        for c in suite:
            ext._page.set_viewport_size({"width": c["viewport"][0], "height": c["viewport"][1]})
            ext._page.set_content(c["html"], wait_until="domcontentloaded")
            raw = ext._page.evaluate(WCAG_EVAL_JS)
            ev = evaluate_wcag22_criteria(raw, expected_rtl=c["expected_rtl"])

            pred = {cr["criterion_id"] for cr in ev["criteria"] if cr["status"] == "FAIL" and cr["level"] in ("A", "AA")}
            pred |= set(ev["extra_defects"])
            gold = c["oracle"]

            if not gold and pred:
                clean_fp += 1
            tp += len(pred & gold)
            fp += len(pred - gold)
            fn += len(gold - pred)
            per_case.append({
                "case_id": c["case_id"],
                "family": c["family"],
                "overall_status": ev["overall_status"],
                "oracle": sorted(gold),
                "predicted": sorted(pred),
                "exact_match": pred == gold,
            })

    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    clean_total = sum(1 for c in suite if not c["oracle"])
    defect_total = sum(1 for c in suite if c["oracle"])

    out = {
        "schema_version": "0.9.0",
        "split_tier": "Protected Independent Evaluation (separate from V0.8 dev fixtures)",
        "total_cases": len(suite),
        "clean_tricky_controls": clean_total,
        "defect_interventions": defect_total,
        "clean_control_false_positives": clean_fp,
        "fpr_on_clean_controls": round(clean_fp / max(1, clean_total), 4),
        "fnr_on_defects": round(fn / max(1, tp + fn), 4),
        "micro_precision": round(prec, 4),
        "micro_recall": round(rec, 4),
        "micro_f1": round(f1, 4),
        "cases": per_case,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RESEARCH_DIR / "independent-diagnostic-results-v0.9.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Independent Diagnostic V0.9: P={prec:.4f} R={rec:.4f} F1={f1:.4f} CleanFP={clean_fp}/{clean_total}")


if __name__ == "__main__":
    main()

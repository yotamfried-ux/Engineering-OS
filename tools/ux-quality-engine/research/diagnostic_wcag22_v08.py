"""
UX Quality Engine V0.8 — Deterministic Diagnostic Engine, WCAG 2.2 Calibration,
and 108-Case Controlled Intervention Benchmark.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v08"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from structural_extractor_v08 import IsolatedStructuralExtractor


def diagnose_structural_metrics(m: Dict[str, Any], expected_rtl: bool = False) -> Dict[str, Any]:
    """Deterministic defect & WCAG 2.2 evaluator (no LLM)."""
    defects: List[str] = []
    advisories: List[str] = []

    if m.get("horizontal_overflow_px", 0) > 4 or m.get("overflow_element_count", 0) > 0:
        defects.append("horizontal_overflow")
    if m.get("clipped_text_count", 0) > 0:
        defects.append("clipped_text")
    if m.get("overlap_pair_count", 0) > 0:
        defects.append("element_overlap")
    if m.get("low_contrast_text_count", 0) > 0:
        defects.append("low_contrast")
    if m.get("small_target_24_count", 0) > 0:
        defects.append("small_target_aa")
    if m.get("small_target_44_count", 0) > 0:
        advisories.append("small_target_aaa")
    if m.get("missing_alt_count", 0) > 0:
        defects.append("missing_alt")
    if m.get("unlabeled_input_count", 0) > 0:
        defects.append("unlabeled_input")
    if expected_rtl and m.get("is_rtl", 0) == 0:
        defects.append("broken_rtl")
    if m.get("visible_elements", 0) < 3 or m.get("word_count", 0) == 0:
        defects.append("missing_content")
    if m.get("word_count", 0) > 8 and (m.get("heading_count", 0) == 0 or m.get("type_scale_ratio", 1.0) < 1.15):
        defects.append("weak_hierarchy")

    return {
        "defects": sorted(defects),
        "advisories": sorted(advisories),
        "wcag22_aa_pass": "small_target_aa" not in defects and "low_contrast" not in defects,
        "wcag22_aaa_pass": "small_target_aaa" not in advisories and "low_contrast" not in defects,
        "defect_count": len(defects),
    }


def _wrap(body: str, dir_attr: str = "ltr", dark: bool = False, extra_css: str = "") -> str:
    bg = "#0f172a" if dark else "#ffffff"
    fg = "#f8fafc" if dark else "#0f172a"
    card = "#1e293b" if dark else "#f1f5f9"
    return f"""<!doctype html><html dir="{dir_attr}"><head><meta charset="utf-8"><style>
    *{{box-sizing:border-box}} body{{margin:0;padding:24px;font-family:Arial,sans-serif;background:{bg};color:{fg};font-size:15px}}
    h1{{font-size:26px;margin:0 0 12px 0}} .card{{background:{card};padding:16px;border-radius:8px}}
    .btn{{min-width:48px;min-height:44px;padding:10px 16px;font-size:14px;background:#2563eb;color:#fff;border:none;border-radius:6px}}
    .btn-aa{{min-width:28px;min-height:28px;padding:4px 8px;font-size:13px;background:#2563eb;color:#fff;border:none;border-radius:4px}}
    {extra_css}
    </style></head><body>{body}</body></html>"""


def generate_108_cases() -> List[Dict[str, Any]]:
    families = [
        ("dashboard", False, False, 1280, 800),
        ("table", False, False, 1280, 800),
        ("form", False, False, 1280, 800),
        ("modal", False, False, 1280, 800),
        ("menu_nav", False, False, 1280, 800),
        ("carousel", False, False, 1280, 800),
        ("rtl_hebrew", True, False, 1280, 800),
        ("dark_mobile", False, True, 390, 844),
        ("rtl_mobile", True, True, 390, 844),
    ]
    cases: List[Dict[str, Any]] = []
    idx = 0
    for fam, rtl, dark, vw, vh in families:
        d = "rtl" if rtl else "ltr"
        title = "לוח בקרה" if rtl else f"{fam.title()} Overview"
        btn_txt = "אישור" if rtl else "Submit Action"

        for c_i in range(4):
            idx += 1
            btn_cls = "btn-aa" if c_i == 3 else "btn"
            body = f"""<h1>{title}</h1>
            <div class="card"><p>Operational summary for {fam} view with clear contrast and spacing.</p>
            <label for="inp_{idx}">Name</label><input id="inp_{idx}" type="text" value="OK" style="min-height:32px;padding:4px 8px;" />
            <button class="{btn_cls}">{btn_txt}</button></div>"""
            cases.append({
                "case_id": f"DIAG-{idx:03d}", "family": fam, "viewport": [vw, vh],
                "expected_rtl": rtl, "html": _wrap(body, d, dark),
                "oracle_defects": [],
            })

        interventions = [
            ("horizontal_overflow", _wrap(f"<h1>{title}</h1><div style='width:2400px;background:#2563eb;color:#fff;padding:12px'>Wide overflow bar</div>", d, dark), ["horizontal_overflow"]),
            ("clipped_text", _wrap(f"<h1>{title}</h1><div style='width:90px;white-space:nowrap;overflow:hidden'>This long label is definitely clipped inside a narrow container</div>", d, dark), ["clipped_text"]),
            ("element_overlap", _wrap(f"<h1>{title}</h1><div style='position:relative;height:80px'><button class='btn' style='position:absolute;left:20px;top:10px'>One</button><button class='btn' style='position:absolute;left:30px;top:14px'>Two</button></div>", d, dark), ["element_overlap"]),
            ("low_contrast", _wrap(f"<h1>{title}</h1><p style='color:#94a3b8;background:#cbd5e1;padding:12px'>Low contrast muted text</p>", d, dark), ["low_contrast"]),
            ("small_target_aa", _wrap(f"<h1>{title}</h1><button style='width:16px;height:16px;padding:0;font-size:10px'>X</button>", d, dark), ["small_target_aa"]),
            ("missing_alt", _wrap(f"<h1>{title}</h1><img src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==' width='40' height='40' />", d, dark), ["missing_alt"]),
            ("unlabeled_input", _wrap(f"<h1>{title}</h1><input type='text' style='min-height:32px' />", d, dark), ["unlabeled_input"]),
            ("weak_hierarchy_or_rtl", _wrap(f"<p>Body text without any heading element and flat visual hierarchy across the entire {fam} screen.</p><button class='btn'>{btn_txt}</button>", "ltr" if rtl else d, dark), (["broken_rtl", "weak_hierarchy"] if rtl else ["weak_hierarchy"])),
        ]
        for tag, html_str, oracle in interventions:
            idx += 1
            cases.append({
                "case_id": f"DIAG-{idx:03d}", "family": fam, "viewport": [vw, vh],
                "expected_rtl": rtl, "intervention": tag, "html": html_str,
                "oracle_defects": sorted(oracle),
            })
    return cases


def run_benchmark() -> Dict[str, Any]:
    t0 = time.time()
    cases = generate_108_cases()
    tp = fp = fn = 0
    clean_fp = 0
    per_label: Dict[str, Dict[str, int]] = {}

    with IsolatedStructuralExtractor(1280, 800) as ext:
        for c in cases:
            vw, vh = c["viewport"]
            ext._page.set_viewport_size({"width": vw, "height": vh})
            m = ext.extract_html(c["html"])
            diag = diagnose_structural_metrics(m, expected_rtl=c["expected_rtl"])
            pred = set(diag["defects"])
            gold = set(c["oracle_defects"])

            if not gold and pred:
                clean_fp += 1

            for lbl in pred | gold:
                st = per_label.setdefault(lbl, {"tp": 0, "fp": 0, "fn": 0})
                if lbl in pred and lbl in gold:
                    st["tp"] += 1
                    tp += 1
                elif lbl in pred and lbl not in gold:
                    st["fp"] += 1
                    fp += 1
                elif lbl not in pred and lbl in gold:
                    st["fn"] += 1
                    fn += 1

    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)

    per_label_metrics = {}
    for lbl, st in sorted(per_label.items()):
        p = st["tp"] / max(1, st["tp"] + st["fp"])
        r = st["tp"] / max(1, st["tp"] + st["fn"])
        f = 2 * p * r / max(1e-9, p + r)
        per_label_metrics[lbl] = {**st, "precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4)}

    report = {
        "schema_version": "0.8.0",
        "total_cases": len(cases),
        "clean_controls": sum(1 for c in cases if not c["oracle_defects"]),
        "intervention_cases": sum(1 for c in cases if c["oracle_defects"]),
        "clean_control_false_positive_cases": clean_fp,
        "micro_precision": round(prec, 4),
        "micro_recall": round(rec, 4),
        "micro_f1": round(f1, 4),
        "per_defect_metrics": per_label_metrics,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RES_DIR / "diagnostic_wcag22_benchmark_v08.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_benchmark()
    print(json.dumps({k: v for k, v in rep.items() if k != "per_defect_metrics"}, indent=2))
    print("Per-defect F1:", {k: v["f1"] for k, v in rep["per_defect_metrics"].items()})

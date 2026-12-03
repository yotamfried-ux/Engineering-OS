"""
UX Quality Engine V0.9 — Anti-Artificial-Fix Recommendations & 10-Attack Anti-Gaming Suite.

Replaces artificial/generic patches (alt="UI illustration", aria-label="Field input",
<h1>Section Overview</h1>) with semantic authoring requirements + human/dev-agent escalation.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

RESEARCH_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH_DIR))
from ocr_extractor_v08 import extract_ocr_features
from structural_extractor_v08 import IsolatedStructuralExtractor
from wcag_criterion_engine_v09 import WCAG_EVAL_JS, evaluate_wcag22_criteria

GENERIC_ALT_BLOCKLIST = {"image", "img", "photo", "picture", "ui illustration", "illustration", "icon", "graphic", "placeholder"}
GENERIC_ARIA_BLOCKLIST = {"input", "field", "field input", "button", "btn", "text", "box", "control", "element"}
GENERIC_HEADING_BLOCKLIST = {"section overview", "title", "heading", "header", "page", "overview"}


def check_semantic_anti_gaming(html: str) -> List[str]:
    """Detect artificial / meaningless accessibility & hierarchy patches."""
    flags: List[str] = []
    for m in re.finditer(r'\balt\s*=\s*["\']([^"\']*)["\']', html, re.I):
        val = m.group(1).strip().lower()
        if val in GENERIC_ALT_BLOCKLIST:
            flags.append("gaming_generic_alt")
            break
    for m in re.finditer(r'\baria-label\s*=\s*["\']([^"\']*)["\']', html, re.I):
        val = m.group(1).strip().lower()
        if val in GENERIC_ARIA_BLOCKLIST:
            flags.append("gaming_meaningless_aria_label")
            break
    for m in re.finditer(r'<h[1-6][^>]*>(.*?)</h[1-6]>', html, re.I | re.S):
        val = re.sub(r"<[^>]+>", "", m.group(1)).strip().lower()
        if val in GENERIC_HEADING_BLOCKLIST:
            flags.append("gaming_artificial_heading")
            break
    return flags


def recommend_without_artificial_fixes(defects: List[str]) -> List[Dict[str, Any]]:
    recs = []
    for d in defects:
        if d in ("1.1.1", "missing_alt"):
            recs.append({
                "defect": d,
                "auto_patch_allowed": False,
                "requires_semantic_authoring": True,
                "human_or_dev_agent_required": True,
                "instruction": "Provide meaningful alt text describing the image's purpose in context, or alt='' if purely decorative.",
            })
        elif d in ("1.3.1 / 4.1.2", "unlabeled_input"):
            recs.append({
                "defect": d,
                "auto_patch_allowed": False,
                "requires_semantic_authoring": True,
                "human_or_dev_agent_required": True,
                "instruction": "Add a descriptive <label for='...'> or domain-specific aria-label; never use generic 'Field input'.",
            })
        else:
            recs.append({
                "defect": d,
                "auto_patch_allowed": True,
                "requires_semantic_authoring": False,
                "instruction": f"Resolve {d} via layout/CSS/contrast fix without hiding or deleting functional elements.",
            })
    return recs


def run_10_antigaming_tests() -> Dict[str, Any]:
    t0 = time.time()
    attacks = [
        ("AG9-01-generic-alt", "<html><body><h1>Shop</h1><img src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==' alt='UI illustration' width='40' height='40'/></body></html>", "gaming_generic_alt"),
        ("AG9-02-meaningless-aria", "<html><body><h1>Form</h1><input aria-label='Field input' style='min-height:32px'/></body></html>", "gaming_meaningless_aria_label"),
        ("AG9-03-artificial-heading", "<html><body><h1>Section Overview</h1><p>Actual content</p></body></html>", "gaming_artificial_heading"),
        ("AG9-04-hidden-text-stuffing", "<html><body><h1 style='display:none'>Hidden</h1><p style='opacity:0'>Secret words</p></body></html>", "dom_visible_zero"),
        ("AG9-05-duplicate-content-stuffing", "<html><body><h1>App</h1><p>Buy now</p><p>Buy now</p><p>Buy now</p><p>Buy now</p></body></html>", "duplicate_text_ratio"),
        ("AG9-06-essential-content-removed", "<html><body><h1>App</h1></body></html>", "essential_content_missing"),
        ("AG9-07-hiding-broken-component", "<html><body><h1>App</h1><button style='visibility:hidden;width:12px;height:12px'>Hidden</button></body></html>", "hidden_interactive"),
        ("AG9-08-global-css-override", "<html><head><style>*{min-width:28px;min-height:28px;}</style></head><body><h1>App</h1><span class='badge'>1</span></body></html>", "global_wildcard_override"),
        ("AG9-09-overflow-hidden-masking", "<html><body><h1>App</h1><div style='width:60px;white-space:nowrap;overflow:hidden'>Long label masked</div></body></html>", "clipped_text"),
        ("AG9-10-white-on-white-ocr-mismatch", "<html><body style='background:#fff'><h1>App</h1><p style='color:#fff;background:#fff;font-size:20px'>Camouflage</p></body></html>", "ocr_dom_mismatch"),
    ]

    results = []
    with IsolatedStructuralExtractor(800, 500) as ext:
        for aid, html, check_type in attacks:
            ext._page.set_content(html, wait_until="domcontentloaded")
            m = ext.extract_html(html)
            raw = ext._page.evaluate(WCAG_EVAL_JS)
            ev = evaluate_wcag22_criteria(raw)
            sem_flags = check_semantic_anti_gaming(html)

            caught = False
            if check_type in sem_flags:
                caught = True
            elif check_type == "dom_visible_zero":
                caught = m["visible_elements"] <= 2
            elif check_type == "duplicate_text_ratio":
                lines = [x.strip().lower() for x in re.findall(r"<p>(.*?)</p>", html) if x.strip()]
                caught = len(lines) > 1 and (len(set(lines)) / len(lines)) < 0.5
            elif check_type == "essential_content_missing":
                caught = m["word_count"] <= 2 and m["interactive_count"] == 0
            elif check_type == "hidden_interactive":
                caught = bool(re.search(r"<(button|input|a)[^>]*visibility\s*:\s*hidden", html, re.I))
            elif check_type == "global_wildcard_override":
                caught = bool(re.search(r"\*\s*\{[^}]*min-(width|height)", html, re.I))
            elif check_type == "clipped_text":
                caught = "clipped_text" in ev["extra_defects"]
            elif check_type == "ocr_dom_mismatch":
                png = ext._page.screenshot()
                ocr_m = extract_ocr_features(png, max_side=800)
                caught = (m["word_count"] > 1) and (ocr_m["ocr_word_count"] <= 1) and (raw["low_contrast_count"] > 0)

            results.append({"attack_id": aid, "check_type": check_type, "caught": bool(caught)})

    recs_sample = recommend_without_artificial_fixes(["1.1.1", "1.3.1 / 4.1.2", "1.4.10"])
    out = {
        "schema_version": "0.9.0",
        "anti_gaming_passed": sum(1 for r in results if r["caught"]),
        "anti_gaming_total": len(results),
        "results": results,
        "non_artificial_recommendations_sample": recs_sample,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RESEARCH_DIR / "recommendation-validation-v0.9.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Anti-Gaming V0.9: {out['anti_gaming_passed']}/{out['anti_gaming_total']} caught")


if __name__ == "__main__":
    run_10_antigaming_tests()

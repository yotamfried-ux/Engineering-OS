"""
UX Quality Engine V0.9 — WCAG 2.2 Success-Criterion-Level Evaluation Engine.

Replaces coarse wcag22_aa_pass / wcag22_aaa_pass flags with per-Success-Criterion outputs:
  Criterion ID, Level, Applicability, Evidence, Status, Exceptions, Manual Review Required, Affected Components.
Respects WCAG 2.2 exceptions (inline targets, 2D tables/charts/scrollable carousels) and never
claims full accessibility PASS when keyboard/dynamic criteria require manual review.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

RESEARCH_DIR = Path(__file__).resolve().parent

WCAG_EVAL_JS = r"""
() => {
  const vw = window.innerWidth || 1280;
  const vh = window.innerHeight || 800;
  const root = document.documentElement;
  const body = document.body || root;

  const parseColor = (str) => {
    if (!str) return null;
    const m = str.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/i);
    if (!m) return null;
    return { r: +m[1], g: +m[2], b: +m[3], a: m[4] !== undefined ? +m[4] : 1.0 };
  };
  const relLum = (c) => {
    const ch = [c.r, c.g, c.b].map((v) => {
      const s = v / 255.0;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  };
  const contrastRatio = (fg, bg) => {
    const l1 = relLum(fg), l2 = relLum(bg);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  };
  const getBg = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = parseColor(getComputedStyle(cur).backgroundColor);
      if (bg && bg.a > 0.15) return bg;
      cur = cur.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1.0 };
  };

  const isVisible = (el) => {
    const st = getComputedStyle(el);
    if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity || "1") === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  // 1.1.1 Non-text Content (imgs without alt, excluding aria-hidden/decorative)
  const imgs = Array.from(document.querySelectorAll("img")).filter(isVisible);
  const missingAlt = imgs.filter(i => i.getAttribute("alt") === null && i.getAttribute("aria-hidden") !== "true");

  // 1.3.1 / 4.1.2 Unlabeled inputs
  const inputs = Array.from(document.querySelectorAll("input,select,textarea")).filter(isVisible);
  const unlabeledInputs = inputs.filter(el => !(
    el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") ||
    el.getAttribute("placeholder") || el.closest("label") ||
    (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`))
  ));

  // 1.4.3 Contrast (Minimum AA)
  let textChecked = 0;
  const lowContrastEls = [];
  for (const el of Array.from(document.querySelectorAll("*"))) {
    const tag = (el.tagName || "").toLowerCase();
    if (["script","style","meta","link","head","title"].includes(tag) || !isVisible(el)) continue;
    const hasText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent && n.textContent.trim().length > 0);
    if (!hasText) continue;
    const st = getComputedStyle(el);
    const fs = parseFloat(st.fontSize || "16");
    const fg = parseColor(st.color);
    const bg = getBg(el);
    if (fg && bg) {
      textChecked++;
      const cr = contrastRatio(fg, bg);
      const isLarge = fs >= 24 || (parseInt(st.fontWeight || "400", 10) >= 700 && fs >= 18.66);
      if (cr < (isLarge ? 3.0 : 4.5)) {
        lowContrastEls.push(tag);
      }
    }
  }

  // 1.4.10 Reflow (distinguish 2D-scroll containers like tables/carousels/charts from page-level overflow)
  const docScrollW = Math.max(root.scrollWidth || 0, body.scrollWidth || 0);
  const has2DContainer = Boolean(document.querySelector("table, svg, canvas, [data-carousel], .carousel"));
  const scrollable2D = Array.from(document.querySelectorAll("*")).some(el => {
    const st = getComputedStyle(el);
    return (st.overflowX === "auto" || st.overflowX === "scroll") && el.scrollWidth > el.clientWidth;
  });
  const pageOverflowPx = Math.max(0, docScrollW - vw);

  // 2.5.8 Target Size (AA 24x24) & 2.5.5 (AAA 44x44) with inline-link exception
  const interactive = Array.from(document.querySelectorAll("a,button,input,select,textarea,[role='button'],[role='link']")).filter(isVisible);
  const fail24 = [];
  const fail44 = [];
  const inlineExceptions = [];
  for (const el of interactive) {
    const tag = el.tagName.toLowerCase();
    const st = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    // WCAG 2.2 Inline exception: <a> constrained by line-height inside <p>/<li>/<span>
    const isInlineLink = tag === "a" && st.display === "inline" && Boolean(el.closest("p,li,span"));
    if (isInlineLink) {
      inlineExceptions.push("inline_link");
      continue;
    }
    if (r.width < 24 || r.height < 24) fail24.push(tag);
    if (r.width < 44 || r.height < 44) fail44.push(tag);
  }

  // Clipped text & interactive overlap
  let clippedCount = 0;
  for (const el of Array.from(document.querySelectorAll("*"))) {
    if (!isVisible(el)) continue;
    const hasText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent && n.textContent.trim().length > 0);
    if (!hasText) continue;
    const st = getComputedStyle(el);
    if ((st.overflowX === "hidden" || st.overflowY === "hidden") && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2)) {
      clippedCount++;
    }
  }

  let overlapInteractive = 0;
  const iBoxes = interactive.slice(0, 100).map(e => e.getBoundingClientRect());
  for (let i = 0; i < iBoxes.length; i++) {
    for (let j = i + 1; j < iBoxes.length; j++) {
      const a = iBoxes[i], b = iBoxes[j];
      const ix = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
      const iy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
      if (ix > 2 && iy > 2) {
        const minA = Math.min(a.width * a.height, b.width * b.height);
        if (minA > 0 && (ix * iy) / minA > 0.25) overlapInteractive++;
      }
    }
  }

  const dir = (getComputedStyle(root).direction || getComputedStyle(body).direction || "ltr").toLowerCase();

  return {
    img_count: imgs.length,
    missing_alt_count: missingAlt.length,
    input_count: inputs.length,
    unlabeled_input_count: unlabeledInputs.length,
    text_checked: textChecked,
    low_contrast_count: lowContrastEls.length,
    low_contrast_tags: lowContrastEls.slice(0, 5),
    page_overflow_px: pageOverflowPx,
    has_2d_container: has2DContainer,
    scrollable_2d_container: scrollable2D,
    interactive_count: interactive.length,
    fail24_count: fail24.length,
    fail44_count: fail44.length,
    inline_exceptions: inlineExceptions.length,
    clipped_count: clippedCount,
    overlap_interactive: overlapInteractive,
    dir,
  };
}
"""


def evaluate_wcag22_criteria(raw: Dict[str, Any], expected_rtl: bool = False) -> Dict[str, Any]:
    """Produce criterion-level WCAG 2.2 evaluation without false global PASS."""
    criteria: List[Dict[str, Any]] = [
        {
            "criterion_id": "1.1.1",
            "name": "Non-text Content",
            "level": "A",
            "applicability": "APPLICABLE" if raw["img_count"] > 0 else "NOT_APPLICABLE",
            "status": "NOT_APPLICABLE" if raw["img_count"] == 0 else ("FAIL" if raw["missing_alt_count"] > 0 else "PASS"),
            "evidence": f"imgs={raw['img_count']}, missing_alt={raw['missing_alt_count']}",
            "exceptions": ["aria-hidden='true' decorative images excluded"],
            "manual_review_required": raw["img_count"] > 0,
            "affected_components": ["img"] if raw["missing_alt_count"] > 0 else [],
        },
        {
            "criterion_id": "1.3.1 / 4.1.2",
            "name": "Info, Relationships & Name/Role/Value",
            "level": "A",
            "applicability": "APPLICABLE" if raw["input_count"] > 0 else "NOT_APPLICABLE",
            "status": "NOT_APPLICABLE" if raw["input_count"] == 0 else ("FAIL" if raw["unlabeled_input_count"] > 0 else "PASS"),
            "evidence": f"inputs={raw['input_count']}, unlabeled={raw['unlabeled_input_count']}",
            "exceptions": [],
            "manual_review_required": False,
            "affected_components": ["input/select/textarea"] if raw["unlabeled_input_count"] > 0 else [],
        },
        {
            "criterion_id": "1.4.3",
            "name": "Contrast (Minimum)",
            "level": "AA",
            "applicability": "APPLICABLE" if raw["text_checked"] > 0 else "NOT_APPLICABLE",
            "status": "NOT_APPLICABLE" if raw["text_checked"] == 0 else ("FAIL" if raw["low_contrast_count"] > 0 else "PASS"),
            "evidence": f"text_nodes={raw['text_checked']}, low_contrast={raw['low_contrast_count']}",
            "exceptions": ["4.5:1 normal text, 3.0:1 large/bold text"],
            "manual_review_required": False,
            "affected_components": raw.get("low_contrast_tags", []),
        },
        {
            "criterion_id": "1.4.10",
            "name": "Reflow",
            "level": "AA",
            "applicability": "APPLICABLE",
            "status": "PASS" if raw["page_overflow_px"] <= 4 else ("MANUAL_REVIEW_REQUIRED" if (raw["has_2d_container"] and raw["scrollable_2d_container"]) else "FAIL"),
            "evidence": f"page_overflow_px={raw['page_overflow_px']}, scrollable_2d={raw['scrollable_2d_container']}",
            "exceptions": ["2D content (tables, charts, scrollable carousels) exempt from single-direction reflow"],
            "manual_review_required": bool(raw["page_overflow_px"] > 4 and raw["has_2d_container"]),
            "affected_components": ["viewport_root"] if raw["page_overflow_px"] > 4 else [],
        },
        {
            "criterion_id": "2.5.8",
            "name": "Target Size (Minimum 24x24px)",
            "level": "AA",
            "applicability": "APPLICABLE" if raw["interactive_count"] > 0 else "NOT_APPLICABLE",
            "status": "NOT_APPLICABLE" if raw["interactive_count"] == 0 else ("FAIL" if raw["fail24_count"] > 0 else "PASS"),
            "evidence": f"interactive={raw['interactive_count']}, below_24px={raw['fail24_count']}, inline_exempt={raw['inline_exceptions']}",
            "exceptions": ["Inline links inside text blocks exempted"],
            "manual_review_required": False,
            "affected_components": ["interactive_target"] if raw["fail24_count"] > 0 else [],
        },
        {
            "criterion_id": "2.5.5",
            "name": "Target Size (Enhanced 44x44px)",
            "level": "AAA",
            "applicability": "APPLICABLE" if raw["interactive_count"] > 0 else "NOT_APPLICABLE",
            "status": "NOT_APPLICABLE" if raw["interactive_count"] == 0 else ("FAIL" if raw["fail44_count"] > 0 else "PASS"),
            "evidence": f"interactive={raw['interactive_count']}, below_44px={raw['fail44_count']}",
            "exceptions": ["Inline links exempted"],
            "manual_review_required": False,
            "affected_components": ["interactive_target"] if raw["fail44_count"] > 0 else [],
        },
        {
            "criterion_id": "2.4.7 / 2.4.11",
            "name": "Focus Visible & Focus Not Obscured",
            "level": "AA",
            "applicability": "APPLICABLE" if raw["interactive_count"] > 0 else "NOT_APPLICABLE",
            "status": "MANUAL_REVIEW_REQUIRED" if raw["interactive_count"] > 0 else "NOT_APPLICABLE",
            "evidence": "Static no-JS DOM scan cannot verify interactive :focus-visible keyboard states",
            "exceptions": [],
            "manual_review_required": raw["interactive_count"] > 0,
            "affected_components": [],
        },
    ]

    # Layout/i18n defects (non-WCAG-SC or supplementary)
    extra_defects: List[str] = []
    if raw["clipped_count"] > 0:
        extra_defects.append("clipped_text")
    if raw["overlap_interactive"] > 0:
        extra_defects.append("element_overlap")
    if expected_rtl and raw["dir"] != "rtl":
        extra_defects.append("broken_rtl")

    # Overall conformance status: NEVER full PASS when any criterion is MANUAL_REVIEW_REQUIRED
    aa_statuses = [c["status"] for c in criteria if c["level"] in ("A", "AA")]
    if "FAIL" in aa_statuses or extra_defects:
        overall = "PARTIAL_FAIL"
    elif "MANUAL_REVIEW_REQUIRED" in aa_statuses:
        overall = "AUTOMATED_CHECKS_PASS_MANUAL_REVIEW_REQUIRED"
    else:
        overall = "AUTOMATED_CHECKS_PASS"

    return {
        "overall_status": overall,
        "criteria": criteria,
        "extra_defects": extra_defects,
    }


def write_registry():
    reg = {
        "schema_version": "0.9.0",
        "sources": [
            "https://www.w3.org/TR/WCAG22/",
            "https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum",
            "https://www.w3.org/WAI/WCAG22/Understanding/reflow.html",
            "https://www.w3.org/WAI/WCAG22/Understanding/conformance",
        ],
        "policy": "Never emit blanket wcag22_aa_pass=True when keyboard/dynamic criteria require manual review.",
        "criteria_implemented": ["1.1.1", "1.3.1/4.1.2", "1.4.3", "1.4.10", "2.5.8", "2.5.5", "2.4.7/2.4.11"],
    }
    (RESEARCH_DIR / "wcag-criterion-registry-v0.9.json").write_text(json.dumps(reg, indent=2), encoding="utf-8")


if __name__ == "__main__":
    write_registry()
    print("Wrote wcag-criterion-registry-v0.9.json")

"""
UX Quality Engine V1.0 — Extended WCAG 2.2 Reliability Checks.

Addresses V0.9 remaining reliability gaps:
  - Dangling aria-labelledby references
  - Placeholder-only input labeling (insufficient for SC 1.3.1 / 4.1.2)
  - 24px spacing offset exception for SC 2.5.8
  - Alpha/gradient/background-image contrast manual review flagging
"""

from __future__ import annotations

from typing import Any, Dict, List

WCAG_V10_JS = r"""
() => {
  const inputs = Array.from(document.querySelectorAll("input,select,textarea")).filter(el => {
    const st = getComputedStyle(el);
    return st.display !== "none" && st.visibility !== "hidden";
  });
  let placeholderOnly = 0;
  let danglingAriaLabelledBy = 0;

  for (const el of inputs) {
    const alb = el.getAttribute("aria-labelledby");
    if (alb) {
      const ids = alb.trim().split(/\s+/);
      const anyMissing = ids.some(id => !document.getElementById(id));
      if (anyMissing) danglingAriaLabelledBy++;
    }
    const hasRealLabel = Boolean(
      el.getAttribute("aria-label") ||
      (alb && !alb.trim().split(/\s+/).some(id => !document.getElementById(id))) ||
      el.closest("label") ||
      (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`))
    );
    if (!hasRealLabel && el.getAttribute("placeholder")) {
      placeholderOnly++;
    }
  }

  // Check spacing exception for <24px targets (24px center-to-center / bounding clearance)
  const smallTargets = Array.from(document.querySelectorAll("a,button,input,select,textarea,[role='button']")).filter(el => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24);
  });
  const allTargets = Array.from(document.querySelectorAll("a,button,input,select,textarea,[role='button']")).map(el => el.getBoundingClientRect()).filter(r => r.width > 0);
  let smallWithoutSpacing = 0;
  for (const stEl of smallTargets) {
    const a = stEl.getBoundingClientRect();
    const acx = (a.left + a.right) / 2, acy = (a.top + a.bottom) / 2;
    const tooClose = allTargets.some(b => {
      if (b.left === a.left && b.top === a.top && b.width === a.width && b.height === a.height) return false;
      const bcx = (b.left + b.right) / 2, bcy = (b.top + b.bottom) / 2;
      return Math.hypot(acx - bcx, acy - bcy) < 24;
    });
    if (tooClose) smallWithoutSpacing++;
  }

  // Complex background (gradient or background-image)
  const complexBgCount = Array.from(document.querySelectorAll("*")).filter(el => {
    const bgImg = getComputedStyle(el).backgroundImage;
    return bgImg && bgImg !== "none";
  }).length;

  return {
    placeholder_only_inputs: placeholderOnly,
    dangling_aria_labelledby: danglingAriaLabelledBy,
    small_targets_violating_spacing_24: smallWithoutSpacing,
    complex_bg_elements: complexBgCount,
  };
}
"""


def evaluate_wcag_v10_reliability(v10_raw: Dict[str, Any]) -> Dict[str, Any]:
    findings: List[str] = []
    manual_flags: List[str] = []
    if v10_raw.get("dangling_aria_labelledby", 0) > 0:
        findings.append("SC_1.3.1_dangling_aria_labelledby")
    if v10_raw.get("placeholder_only_inputs", 0) > 0:
        findings.append("SC_3.3.2_placeholder_only_not_sufficient_label")
    if v10_raw.get("small_targets_violating_spacing_24", 0) > 0:
        findings.append("SC_2.5.8_target_spacing_violation")
    if v10_raw.get("complex_bg_elements", 0) > 0:
        manual_flags.append("SC_1.4.3_complex_bg_requires_manual_review")
    return {
        "v10_findings": findings,
        "v10_manual_review_flags": manual_flags,
        "partial_check_never_full_pass": True,
    }

"""Tests for UX Quality Engine V0.9 artifacts, P0 fixes, WCAG 2.2, and Anti-Gaming."""

import json
import sys
from pathlib import Path

RESEARCH_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH_DIR))

from recommendation_and_antigaming_v09 import check_semantic_anti_gaming, recommend_without_artificial_fixes
from semantic_intelligence_v09 import check_brief_requirements
from wcag_criterion_engine_v09 import evaluate_wcag22_criteria


def test_v09_artifacts_exist():
    required = [
        "research-results-v0.9.md",
        "independent-audit-v0.9.md",
        "data-alignment-audit-v0.9.json",
        "statistical-validation-v0.9.json",
        "render-fidelity-report-v0.9.md",
        "semantic-intelligence-results-v0.9.json",
        "multilingual-ocr-results-v0.9.json",
        "dataset-registry-v0.9.json",
        "coverage-matrix-v0.9.json",
        "independent-diagnostic-results-v0.9.json",
        "wcag-criterion-registry-v0.9.json",
        "recommendation-validation-v0.9.json",
        "agent-ab-protocol-v0.9.md",
        "agent-ab-results-v0.9.json",
        "continuous-research-audit-v0.9.md",
        "storage-and-compute-report-v0.9.md",
        "ml-model-card-v0.9.md",
    ]
    for rel in required:
        assert (RESEARCH_DIR / rel).exists(), f"Missing V0.9 artifact: {rel}"


def test_p0_alignment_and_grouped_bootstrap():
    align = json.loads((RESEARCH_DIR / "data-alignment-audit-v0.9.json").read_text(encoding="utf-8"))
    assert align["explicit_id_joins"]["cv_43_match"] is True
    assert align["explicit_id_joins"]["dom_49_match"] is True
    assert align["permutation_invariance_test"]["passed"] is True

    stats = json.loads((RESEARCH_DIR / "statistical-validation-v0.9.json").read_text(encoding="utf-8"))
    for m in stats["models"].values():
        assert m["grouped_bootstrap"]["n_boot"] == 1000
        assert m["antisymmetry_raw"]["swap_error_mean"] <= 1e-4


def test_independent_diagnostic_and_antigaming_v09():
    diag = json.loads((RESEARCH_DIR / "independent-diagnostic-results-v0.9.json").read_text(encoding="utf-8"))
    assert diag["clean_control_false_positives"] == 0
    assert diag["micro_f1"] == 1.0

    ag = json.loads((RESEARCH_DIR / "recommendation-validation-v0.9.json").read_text(encoding="utf-8"))
    assert ag["anti_gaming_total"] == 10
    assert ag["anti_gaming_passed"] == 10


def test_wcag22_never_blanket_pass_with_interactive_elements():
    ev = evaluate_wcag22_criteria({
        "img_count": 0, "missing_alt_count": 0,
        "input_count": 0, "unlabeled_input_count": 0,
        "text_checked": 2, "low_contrast_count": 0,
        "page_overflow_px": 0, "has_2d_container": False, "scrollable_2d_container": False,
        "interactive_count": 1, "fail24_count": 0, "fail44_count": 0, "inline_exceptions": 0,
        "clipped_count": 0, "overlap_interactive": 0, "dir": "ltr",
    })
    assert ev["overall_status"] == "AUTOMATED_CHECKS_PASS_MANUAL_REVIEW_REQUIRED"


def test_no_artificial_patches_and_semantic_brief_check():
    flags = check_semantic_anti_gaming("<img alt='UI illustration'/><input aria-label='Field input'/><h1>Section Overview</h1>")
    assert len(flags) == 3
    recs = recommend_without_artificial_fixes(["1.1.1"])
    assert recs[0]["auto_patch_allowed"] is False
    assert recs[0]["human_or_dev_agent_required"] is True

    bc = check_brief_requirements("<html dir='rtl'><body><form><input/><button>שלח</button></form></body></html>", {"require_form_complete": True, "expected_dir": "rtl"})
    assert bc["all_passed"] is True

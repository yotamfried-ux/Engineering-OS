"""Tests for UX Quality Engine V0.8 research artifacts and deterministic modules."""

import json
import sys
from pathlib import Path

import pytest

RESEARCH_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH_DIR))

from diagnostic_wcag22_v08 import diagnose_structural_metrics
from structural_extractor_v08 import STRUCTURAL_FEATURE_NAMES, extract_single_html


def test_v08_artifacts_exist_and_valid():
    required = [
        "structural-feature-registry-v0.8.json",
        "dataset-registry-v0.8.json",
        "coverage-matrix-v0.8.json",
        "recommendation-registry-v0.8.json",
        "continuous-research-audit-v0.8.md",
        "ml-model-card-v0.8.md",
        "research-results-v0.8.md",
        "results_v08/pairwise_results_v08.json",
        "results_v08/dom_ocr_benchmark_v08.json",
        "results_v08/diagnostic_wcag22_benchmark_v08.json",
        "results_v08/autonomous_loop_pilot_v08.json",
        "results_v08/anti_gaming_v08.json",
        "results_v08/render_parity_v08.json",
    ]
    for rel in required:
        p = RESEARCH_DIR / rel
        assert p.exists(), f"Missing V0.8 artifact: {rel}"


def test_independent_benchmark_v08_60_renders_and_no_fabricated_labels():
    bm_dir = RESEARCH_DIR / "independent-benchmark"
    manifest = json.loads((bm_dir / "renders_manifest_v08.json").read_text(encoding="utf-8"))
    assert manifest["total_briefs"] == 20
    assert manifest["total_rendered_interfaces"] == 60
    assert manifest["human_ratings_fabricated"] is False
    assert len(manifest["records"]) == 60
    for rec in manifest["records"]:
        assert rec["human_ratings"] is None
        assert (bm_dir / rec["html_relpath"]).exists()
        assert (bm_dir / rec["screenshot_relpath"]).exists()


def test_diagnostic_benchmark_and_antigaming_results():
    diag = json.loads((RESEARCH_DIR / "results_v08/diagnostic_wcag22_benchmark_v08.json").read_text(encoding="utf-8"))
    assert diag["total_cases"] >= 100
    assert diag["clean_control_false_positive_cases"] == 0
    assert diag["micro_f1"] >= 0.99

    ag = json.loads((RESEARCH_DIR / "results_v08/anti_gaming_v08.json").read_text(encoding="utf-8"))
    assert ag["total"] == 8
    assert ag["passed"] == 8

    loop = json.loads((RESEARCH_DIR / "results_v08/autonomous_loop_pilot_v08.json").read_text(encoding="utf-8"))
    assert loop["agent_a_pass_count"] == 3
    assert loop["agent_b_pass_count"] == 0


def test_isolated_structural_extractor_live_and_wcag22():
    html = "<html dir='rtl'><body><h1>כותרת ראשית</h1><p>טקסט תקין לבדיקה</p><button style='min-width:28px;min-height:28px'>אישור</button></body></html>"
    m = extract_single_html(html, width=800, height=600)
    assert set(STRUCTURAL_FEATURE_NAMES).issubset(m.keys())
    assert m["is_rtl"] == 1
    d = diagnose_structural_metrics(m, expected_rtl=True)
    assert d["wcag22_aa_pass"] is True
    assert d["defect_count"] == 0


def test_research_only_isolation_in_pairwise_results():
    pr = json.loads((RESEARCH_DIR / "results_v08/pairwise_results_v08.json").read_text(encoding="utf-8"))
    assert "RESEARCH_ONLY" in pr["license_tier"]
    assert 0.45 <= pr["experiments"]["fusion_cv_emb_dom_logreg"]["auc"] <= 0.70

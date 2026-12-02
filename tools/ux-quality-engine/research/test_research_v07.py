import os
import json
import pytest

RES_DIR = os.path.dirname(os.path.abspath(__file__))


def test_v07_independent_benchmark_and_recommendations():
    bm_dir = os.path.join(RES_DIR, "independent-benchmark")
    assert os.path.exists(os.path.join(bm_dir, "schema.json"))
    assert os.path.exists(os.path.join(bm_dir, "annotator.html"))
    with open(os.path.join(bm_dir, "pilot_items.json"), "r", encoding="utf-8") as f:
        items = json.load(f)
    assert len(items) == 20
    assert any(it["rtl"] for it in items)
    assert any(it["theme"] == "dark" for it in items)

    with open(os.path.join(RES_DIR, "recommendation-registry-v0.7.json"), "r", encoding="utf-8") as f:
        rreg = json.load(f)
    cats = {r["category"] for r in rreg["recommendations"]}
    assert "mandatory_deterministic" in cats
    assert "empirical_hypothesis" in cats


def test_v07_e2e_defect_loop_and_ablation():
    with open(os.path.join(RES_DIR, "results_v07", "e2e_and_ood_v07.json"), "r", encoding="utf-8") as f:
        e2e = json.load(f)
    assert e2e["metrics"]["f1"] == 1.0
    assert all(v == "FAIL" for v in e2e["extended_anti_gaming"].values())
    assert e2e["risk_coverage_sweep"]["cov_60"]["ood_mae"] < e2e["risk_coverage_sweep"]["cov_100"]["ood_mae"]

    with open(os.path.join(RES_DIR, "results_v07", "fine_grained_ranking_results_v07.json"), "r", encoding="utf-8") as f:
        fg = json.load(f)
    assert fg["innsbruck_local_ablation"]["Global_Plus_Local2x2_CV"]["r2"] > fg["innsbruck_local_ablation"]["Global_CV_Only"]["r2"]
    assert fg["innsbruck_local_ablation"]["GlobalCV_PCA32_Context"]["r2"] > 0.39

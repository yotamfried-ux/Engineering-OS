import os
import json
import pytest

RES_DIR = os.path.dirname(os.path.abspath(__file__))


def test_v06_registries_and_benchmark_protocol():
    with open(os.path.join(RES_DIR, "dataset-registry-v0.6.json"), "r", encoding="utf-8") as f:
        dreg = json.load(f)
    embs = {e["id"]: e for e in dreg["embedding_models"]}
    assert embs["clip_b32"]["commercial_eligible"] is True
    assert embs["dinov2_s"]["commercial_eligible"] is True

    with open(os.path.join(RES_DIR, "independent-benchmark-protocol-v0.6.json"), "r", encoding="utf-8") as f:
        bp = json.load(f)
    assert "Hebrew/Arabic RTL" in bp["target_domains"]
    assert "prohibited" in bp["ground_truth_policy"]


def test_v06_representation_and_fusion_gains():
    p = os.path.join(RES_DIR, "results_v06", "model_comparison_v06.json")
    assert os.path.exists(p)
    with open(p, "r", encoding="utf-8") as f:
        res = json.load(f)
    reps = res["representation_benchmark"]
    assert reps["1_CV_43"]["holdout"]["r2"] > reps["2_CLIP_Full_512"]["holdout"]["r2"]
    assert res["lightgbm_pca64_fusion"]["r2"] > reps["1_CV_43"]["holdout"]["r2"]
    assert res["cross_dataset_calista_fusion_spearman"] > 0.59
    assert res["risk_coverage_mae"]["cov_60"] < res["risk_coverage_mae"]["cov_100"]

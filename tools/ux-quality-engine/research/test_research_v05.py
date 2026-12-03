import os
import json
import joblib
import numpy as np
import pandas as pd
import pytest

RES_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = r"C:\Users\Yotam\uxqe-data"


def test_v05_registries_and_commercial_isolation():
    with open(os.path.join(RES_DIR, "dataset-registry-v0.5.json"), "r", encoding="utf-8") as f:
        dreg = json.load(f)
    ds = {d["id"]: d for d in dreg["datasets"]}
    assert ds["innsbruck_3domain"]["classification"] == "COMMERCIAL_ELIGIBLE"
    assert ds["innsbruck_3domain"]["observations"] == 3157
    assert ds["apple_rldf"]["classification"] == "RESEARCH_ONLY"
    assert ds["manchester_nc"]["classification"] == "RESEARCH_ONLY"

    with open(os.path.join(RES_DIR, "coverage-matrix-v0.5.json"), "r", encoding="utf-8") as f:
        cmat = json.load(f)
    doms = {d["domain"]: d for d in cmat["domains"]}
    assert doms["Hebrew / Arabic / RTL"]["status"] == "NOT_CERTIFIED_OOD"


def test_v05_model_comparison_metrics():
    p = os.path.join(RES_DIR, "results_v05", "model_comparison_v05.json")
    assert os.path.exists(p)
    with open(p, "r", encoding="utf-8") as f:
        res = json.load(f)
    c3 = res["commercial_3domain_innsbruck"]
    assert c3["global_models"]["Ridge"]["overall_holdout"]["r2"] > 0.30
    assert c3["cross_dataset_calista_spearman"] > 0.55
    assert res["calibration"]["conformal_90_coverage"] >= 0.85
    assert res["ood_benchmark"]["mahalanobis"]["far_ood_or_system_auroc"] >= 0.99
    assert res["anti_gaming"]["color_spike_caught"] == "50/50"
    assert res["anti_gaming"]["edge_clutter_caught"] == "50/50"


def test_v05_3domain_model_inference():
    mod_p = os.path.join(DATA_DIR, "models_v05", "innsbruck_3domain_ae_winner.joblib")
    if not os.path.exists(mod_p):
        pytest.skip("V0.5 model not present")
    with open(os.path.join(RES_DIR, "feature-registry-v0.3.json"), "r", encoding="utf-8") as f:
        cv_cols = json.load(f)["v03_cv_deterministic_features"]
    pipe = joblib.load(mod_p)
    X = pd.DataFrame(np.zeros((3, len(cv_cols))), columns=cv_cols)
    preds = pipe.predict(X)
    assert len(preds) == 3 and np.all(np.isfinite(preds))

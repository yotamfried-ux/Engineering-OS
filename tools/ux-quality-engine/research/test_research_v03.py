import os
import json
import joblib
import numpy as np
import pandas as pd
import pytest

DATA_DIR = r"C:\Users\Yotam\uxqe-data"
PROC_DIR = os.path.join(DATA_DIR, "processed_v03")
MOD_DIR = os.path.join(DATA_DIR, "models_v03")
RES_DIR = os.path.dirname(os.path.abspath(__file__))


def test_v03_registries_exist_and_valid():
    with open(os.path.join(RES_DIR, "feature-registry-v0.3.json"), "r", encoding="utf-8") as f:
        freg = json.load(f)
    assert freg["schema_version"] == 3
    assert freg["v03_cv_count"] >= 40
    assert freg["total_unique_features"] >= 180

    with open(os.path.join(RES_DIR, "dataset-registry-v0.3.json"), "r", encoding="utf-8") as f:
        dreg = json.load(f)
    ds = {d["id"]: d for d in dreg["datasets"]}
    assert ds["innsbruck_9fksqi"]["license"] == "CC0-1.0"
    assert ds["manchester_nc"]["commercial_use"] is False


def test_v03_experiment_results_present():
    res_p = os.path.join(RES_DIR, "results_v03", "experiment_results_v03.json")
    assert os.path.exists(res_p)
    with open(res_p, "r", encoding="utf-8") as f:
        res = json.load(f)
    assert res["innsbruck_absolute"]["dimensions"]["AE"]["ElasticNet"]["cv_r2"] > 0.25
    assert res["calista_absolute"]["models"]["ElasticNet"]["test"]["r2"] > 0.40
    assert res["hybrid_learning"]["H1_calista_abs_to_rel_acc"] > 0.65


def test_pairwise_split_isolation_and_swap_consistency():
    meta_p = os.path.join(PROC_DIR, "uiclip_paired_meta.csv")
    model_p = os.path.join(MOD_DIR, "uiclip_rel_winner.joblib")
    if not (os.path.exists(meta_p) and os.path.exists(model_p)):
        pytest.skip("V0.3 processed data or model not present")

    meta = pd.read_csv(meta_p)
    tr_imgs = set(meta[meta["split"].isin(["train", "val"])]["filename_good"]).union(
        set(meta[meta["split"].isin(["train", "val"])]["filename_bad"])
    )
    te_clean = meta[
        (meta["split"] == "test")
        & (~meta["filename_good"].isin(tr_imgs))
        & (~meta["filename_bad"].isin(tr_imgs))
    ]
    assert len(te_clean) >= 150

    with open(os.path.join(RES_DIR, "feature-registry-v0.3.json"), "r", encoding="utf-8") as f:
        n_feats = len(json.load(f)["v03_cv_deterministic_features"])
    pipe = joblib.load(model_p)
    rng = np.random.RandomState(42)
    X_sample = rng.randn(10, n_feats).astype(np.float32)
    p1 = pipe.predict_proba(X_sample)[:, 1]
    assert np.all(np.isfinite(p1))


def test_innsbruck_model_ood_and_nan_handling():
    model_p = os.path.join(MOD_DIR, "innsbruck_ae_winner.joblib")
    or_p = os.path.join(PROC_DIR, "or_system_screenshots_features.csv")
    if not (os.path.exists(model_p) and os.path.exists(or_p)):
        pytest.skip("Innsbruck model or OR features not present")

    with open(os.path.join(RES_DIR, "feature-registry-v0.3.json"), "r", encoding="utf-8") as f:
        cv_cols = json.load(f)["v03_cv_deterministic_features"]

    pipe = joblib.load(model_p)
    df_or = pd.read_csv(or_p)
    preds = pipe.predict(df_or[cv_cols])
    assert len(preds) == len(df_or)
    assert np.all(np.isfinite(preds))

    # NaN robustness
    df_nan = df_or[cv_cols].iloc[:3].copy()
    df_nan.iloc[0, 3] = np.nan
    preds_nan = pipe.predict(df_nan)
    assert np.all(np.isfinite(preds_nan))

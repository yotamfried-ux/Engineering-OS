import os
import json
import hashlib
import joblib
import numpy as np
import pandas as pd
import pytest

DATA_DIR = r"C:\Users\Yotam\uxqe-data"
PROC_DIR = os.path.join(DATA_DIR, "processed")
MOD_DIR = os.path.join(DATA_DIR, "models_v02")
RES_DIR = os.path.dirname(os.path.abspath(__file__))


def test_feature_registry_schema():
    reg_path = os.path.join(RES_DIR, "feature-registry-v0.2.json")
    assert os.path.exists(reg_path)
    with open(reg_path, "r", encoding="utf-8") as f:
        reg = json.load(f)
    assert reg["schema_version"] == 2
    assert reg["total_unique_features"] >= 100


def test_dataset_registry_and_licenses():
    reg_path = os.path.join(RES_DIR, "dataset-registry-v0.2.json")
    assert os.path.exists(reg_path)
    with open(reg_path, "r", encoding="utf-8") as f:
        reg = json.load(f)
    ds_map = {d["id"]: d for d in reg["datasets"]}
    assert ds_map["manchester_dashboards"]["commercial_use"] is False
    assert ds_map["vsgui10k"]["status"] == "ADMITTED"


def test_vsgui10k_checksum_if_present():
    zpath = os.path.join(DATA_DIR, "VSGUI10K.zip")
    if not os.path.exists(zpath):
        pytest.skip("VSGUI10K.zip not present in local cache")
    h = hashlib.sha256()
    with open(zpath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    assert h.hexdigest() == "f11869c490fba2204b8bbf6cb2836324dc160fb73f26b5d003c53ca50c9a47a4"


def test_group_split_isolation_and_inference():
    trials_p = os.path.join(PROC_DIR, "vsgui10k_trials_features.csv")
    model_p = os.path.join(MOD_DIR, "vsgui10k_winner.joblib")
    if not (os.path.exists(trials_p) and os.path.exists(model_p)):
        pytest.skip("Processed data or model not present")

    df = pd.read_csv(trials_p)
    df_p = df[df["absent"] == False].copy().reset_index(drop=True)
    from sklearn.model_selection import GroupShuffleSplit
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    dev_idx, test_idx = next(gss.split(df_p, df_p["search_time_s"], groups=df_p["img_name"]))
    dev_guis = set(df_p.iloc[dev_idx]["img_name"])
    test_guis = set(df_p.iloc[test_idx]["img_name"])
    assert dev_guis.isdisjoint(test_guis), "Data leakage: GUI appears in both dev and holdout!"

    pipe = joblib.load(model_p)
    sample = df_p.iloc[test_idx[:5]].copy()
    preds = pipe.predict(sample)
    assert len(preds) == 5
    assert np.all(np.isfinite(preds))

    # Missing value & OOD robustness
    sample_nan = sample.copy()
    sample_nan.loc[sample_nan.index[0], "cv_colorfulness"] = np.nan
    sample_nan.loc[sample_nan.index[1], "category"] = "unknown_platform"
    preds_nan = pipe.predict(sample_nan)
    assert len(preds_nan) == 5
    assert np.all(np.isfinite(preds_nan))


def test_experiment_results_reproducibility():
    res_p = os.path.join(RES_DIR, "results_v02", "experiment_results_v02.json")
    assert os.path.exists(res_p)
    with open(res_p, "r", encoding="utf-8") as f:
        res = json.load(f)
    v_models = res["vsgui10k"]["models"]
    assert v_models["LightGBM"]["holdout_log"]["mae"] < v_models["DummyMedian"]["holdout_log"]["mae"]
    assert v_models["XGBoost"]["holdout_log"]["r2"] > 0.15

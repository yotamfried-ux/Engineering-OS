import os
import json
import joblib
import pandas as pd
import pytest

from quality_gate_prototype import evaluate_quality_gate

RES_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = r"C:\Users\Yotam\uxqe-data"


def test_quality_gate_schema_exists():
    with open(os.path.join(RES_DIR, "quality-gate-output.schema.json"), "r", encoding="utf-8") as f:
        schema = json.load(f)
    assert schema["title"] == "UXQualityGateReport"
    assert "non_compensatory_pass" in schema["required"]


def test_non_compensatory_hard_gate_and_anti_gaming():
    # Even with great aesthetics features, overflow_px > 1 MUST force FAIL
    det_bad = {"overflow_px": 24, "overflow_elements": 2, "small_targets": 3}
    cv_good = {"cv_michelson_contrast": 0.65, "cv_edge_density": 0.06, "cv_sat_p90": 0.5, "cv_whitespace_ratio": 0.55, "cv_colorfulness": 35.0}
    rep = evaluate_quality_gate(det_bad, cv_good)
    assert rep["gate_verdict"] == "FAIL"
    assert rep["non_compensatory_pass"] is False
    assert len(rep["defects"]) == 2
    assert rep["defects"][0]["metric_id"] == "overflow_px"

    # Anti-gaming: excessive clutter & color noise must trigger gaming_detected
    det_ok = {"overflow_px": 0, "overflow_elements": 0, "small_targets": 0}
    cv_gamed = {"cv_michelson_contrast": 0.8, "cv_edge_density": 0.35, "cv_sat_p90": 0.99, "cv_whitespace_ratio": 0.08, "cv_colorfulness": 110.0}
    rep_g = evaluate_quality_gate(det_ok, cv_gamed)
    assert rep_g["anti_gaming_checks"]["gaming_detected"] is True
    assert rep_g["gate_verdict"] == "FAIL"


def test_ood_abstention_on_or_system():
    inns_p = os.path.join(DATA_DIR, "processed_v03", "innsbruck_9fksqi_features.csv")
    or_p = os.path.join(DATA_DIR, "processed_v03", "or_system_screenshots_features.csv")
    mod_p = os.path.join(DATA_DIR, "models_v03", "innsbruck_ae_winner.joblib")
    if not (os.path.exists(inns_p) and os.path.exists(or_p) and os.path.exists(mod_p)):
        pytest.skip("V0.3 data/models not present")

    with open(os.path.join(RES_DIR, "feature-registry-v0.3.json"), "r", encoding="utf-8") as f:
        cv_cols = json.load(f)["v03_cv_deterministic_features"]

    df_inns = pd.read_csv(inns_p)
    df_or = pd.read_csv(or_p)
    inns_pipe = joblib.load(mod_p)
    desktop_row = df_or[df_or["group"] == "01-Desktop"].iloc[0].to_dict()

    rep = evaluate_quality_gate(
        {"overflow_px": 0, "overflow_elements": 0, "small_targets": 0},
        desktop_row,
        inns_pipe=inns_pipe,
        inns_ref_df=df_inns,
        cv_cols=cv_cols,
    )
    assert rep["ood_status"]["is_ood"] is True
    assert rep["gate_verdict"] in ("ABSTAIN_OOD", "FAIL")
    assert "visual_aesthetics_ml" in rep["ood_status"]["abstained_dimensions"]

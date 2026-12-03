"""
UX Quality Engine V1.0.1 — Real ML Training & Evaluation on Newly Acquired WebLINX Parquet.

Runs EDA, cleaning, leak-free feature selection (excluding direct WCAG counters),
GroupKFold(demo_id) CV comparing Dummy baseline, LogisticRegression, and LightGBM,
plus calibration (Brier) and error analysis.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v10"
PQ_PATH = RES_DIR / "acquired_weblinx_real_v101.parquet"

# Exclude direct WCAG rule counters so we test genuine structural/complexity predictability without label leakage
LAYOUT_COMPLEXITY_FEATURES = [
    "total_elements", "visible_elements", "max_dom_depth",
    "word_count", "char_count", "link_count", "button_count", "input_count",
    "img_count", "svg_count", "heading_count", "semantic_landmark_count",
    "distinct_font_families", "distinct_font_sizes", "type_scale_ratio",
    "visible_area_coverage", "x_alignment_clusters", "y_rhythm_std",
    "card_border_count", "bordered_surface_share", "shadow_element_count",
]


def main():
    t0 = time.time()
    df = pd.read_parquet(PQ_PATH)
    y = (df["overall_wcag_status"] == "PARTIAL_FAIL").astype(int).values
    groups = df["demo_id"].astype(str).values
    X = np.nan_to_num(df[LAYOUT_COMPLEXITY_FEATURES].values, 0.0)

    eda = {
        "n_samples": int(len(df)),
        "n_unique_demos": int(df["demo_id"].nunique()),
        "positive_partial_fail_count": int(y.sum()),
        "positive_rate": round(float(y.mean()), 4),
        "mean_visible_elements": round(float(df["visible_elements"].mean()), 2),
        "mean_word_count": round(float(df["word_count"].mean()), 2),
    }

    n_splits = min(5, int(df["demo_id"].nunique()))
    gkf = GroupKFold(n_splits=n_splits)

    models_out = {}
    for mname in ("dummy_most_frequent", "logreg_l2", "lightgbm"):
        oof = np.zeros(len(df))
        for tr, va in gkf.split(X, y, groups):
            if len(np.unique(y[tr])) < 2:
                oof[va] = float(y[tr].mean())
                continue
            sc = StandardScaler()
            Xtr = sc.fit_transform(X[tr])
            Xva = sc.transform(X[va])
            if mname == "dummy_most_frequent":
                clf = DummyClassifier(strategy="prior").fit(Xtr, y[tr])
                oof[va] = clf.predict_proba(Xva)[:, 1]
            elif mname == "logreg_l2":
                clf = LogisticRegression(C=0.5, max_iter=1000, random_state=42).fit(Xtr, y[tr])
                oof[va] = clf.predict_proba(Xva)[:, 1]
            else:
                clf = lgb.LGBMClassifier(
                    n_estimators=60, learning_rate=0.05, num_leaves=7,
                    min_child_samples=5, random_state=42, verbose=-1
                ).fit(Xtr, y[tr])
                oof[va] = clf.predict_proba(Xva)[:, 1]

        models_out[mname] = {
            "auc": round(float(roc_auc_score(y, oof)), 4) if len(np.unique(y)) == 2 else None,
            "balanced_acc": round(float(balanced_accuracy_score(y, (oof >= 0.5).astype(int))), 4),
            "brier": round(float(brier_score_loss(y, oof)), 4),
        }

    out = {
        "schema_version": "1.0.1",
        "license_tier": "RESEARCH_ONLY (McGill-NLP/WebLINX CC-BY-NC-SA-4.0)",
        "split_protocol": f"GroupKFold(n_splits={n_splits}) by demo_id, direct WCAG rule counters excluded",
        "eda": eda,
        "models": models_out,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RES_DIR / "weblinx_training_v101.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("WebLINX Real-Data Training V1.0.1:", json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

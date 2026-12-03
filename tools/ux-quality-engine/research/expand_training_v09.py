"""
UX Quality Engine V0.9 — Dataset Expansion & Learning Curves (UICrit+RICO Mobile + Innsbruck Web).

Evaluates UICrit+RICO (640 mobile screens) separately on Aesthetics, Usability, Design Quality,
Learnability, and Efficiency using RICO structural features, plus Learning Curves (20%..100%).
Also logs honest disk/access status of Appsthetics, UEyes, and OwlEye.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupShuffleSplit, KFold
from sklearn.preprocessing import StandardScaler

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v09"
RES_DIR.mkdir(parents=True, exist_ok=True)

PROC_DIR = Path(r"C:\Users\Yotam\uxqe-data\processed")
DATA_COMM = Path(r"C:\Users\Yotam\uxqe-data\processed_v05")


def eval_uicrit_target(df: pd.DataFrame, feat_cols: list[str], target: str) -> dict:
    sub = df[df[target].notna()].reset_index(drop=True)
    X = np.nan_to_num(sub[feat_cols].values, 0.0)
    y = sub[target].values

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_ridge = np.zeros(len(sub))
    oof_lgb = np.zeros(len(sub))
    for tr, va in kf.split(X):
        sc = StandardScaler()
        Xtr = sc.fit_transform(X[tr])
        Xva = sc.transform(X[va])
        oof_ridge[va] = Ridge(alpha=10.0).fit(Xtr, y[tr]).predict(Xva)
        oof_lgb[va] = lgb.LGBMRegressor(
            n_estimators=100, learning_rate=0.05, num_leaves=15, min_child_samples=15, random_state=42, verbose=-1
        ).fit(Xtr, y[tr]).predict(Xva)

    return {
        "n": int(len(sub)),
        "ridge": {
            "mae": round(float(mean_absolute_error(y, oof_ridge)), 4),
            "r2": round(float(r2_score(y, oof_ridge)), 4),
            "spearman": round(float(spearmanr(y, oof_ridge).statistic), 4),
        },
        "lgb": {
            "mae": round(float(mean_absolute_error(y, oof_lgb)), 4),
            "r2": round(float(r2_score(y, oof_lgb)), 4),
            "spearman": round(float(spearmanr(y, oof_lgb).statistic), 4),
        },
    }


def learning_curve_fixed_test(X: np.ndarray, y: np.ndarray, groups: np.ndarray, fracs=(0.2, 0.4, 0.6, 0.8, 1.0)) -> list:
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    tr_idx, te_idx = next(gss.split(X, y, groups))
    rng = np.random.default_rng(42)
    perm_tr = rng.permutation(tr_idx)

    curve = []
    for f in fracs:
        k = max(20, int(round(f * len(perm_tr))))
        sub_tr = perm_tr[:k]
        sc = StandardScaler()
        Xtr = sc.fit_transform(X[sub_tr])
        Xte = sc.transform(X[te_idx])
        pred = lgb.LGBMRegressor(
            n_estimators=150, learning_rate=0.05, num_leaves=15, min_child_samples=15, random_state=42, verbose=-1
        ).fit(Xtr, y[sub_tr]).predict(Xte)
        curve.append({
            "train_frac": f,
            "n_train": int(k),
            "test_mae": round(float(mean_absolute_error(y[te_idx], pred)), 4),
            "test_r2": round(float(r2_score(y[te_idx], pred)), 4),
            "test_spearman": round(float(spearmanr(y[te_idx], pred).statistic), 4),
        })
    return curve


def main():
    t0 = time.time()
    df_ui = pd.read_csv(PROC_DIR / "uicrit_rico_features.csv")
    feat_cols = [c for c in df_ui.columns if c.startswith(("sem_", "grp_", "ico_"))]

    targets = ["aesthetics_mean", "usability_mean", "design_quality_mean", "learnability_mean", "efficiency_mean"]
    uicrit_results = {t: eval_uicrit_target(df_ui, feat_cols, t) for t in targets}

    # Learning curves: UICrit+RICO (aesthetics_mean) & Innsbruck 3-Domain (AE)
    sub_ui = df_ui[df_ui["aesthetics_mean"].notna()].reset_index(drop=True)
    lc_uicrit = learning_curve_fixed_test(
        np.nan_to_num(sub_ui[feat_cols].values, 0.0),
        sub_ui["aesthetics_mean"].values,
        sub_ui["rico_id"].astype(str).values,
    )

    df_inns = pd.read_csv(DATA_COMM / "innsbruck_all_3domains_features.csv")
    df_inns = df_inns[df_inns["AE"].notna()].reset_index(drop=True)
    cv_cols = [c for c in df_inns.columns if c.startswith("cv_")]
    lc_inns = learning_curve_fixed_test(
        np.nan_to_num(df_inns[cv_cols].values, 0.0),
        df_inns["AE"].values,
        df_inns["stimulusId"].astype(str).values,
    )

    out = {
        "schema_version": "0.9.0",
        "uicrit_rico_mobile": {
            "n_screens": int(len(df_ui)),
            "n_structural_features": len(feat_cols),
            "license": "Apache-2.0 / CC-BY-4.0 (COMMERCIAL_ELIGIBLE)",
            "targets": uicrit_results,
            "learning_curve_aesthetics": lc_uicrit,
        },
        "innsbruck_web_cv_learning_curve": lc_inns,
        "other_local_datasets_audit": {
            "appsthetics": "ACCESS_BLOCKED / DATA_NOT_INCLUDED (repo contains appsthetics.ipynb only, no images/CSV labels)",
            "ueyes": "ACCESS_BLOCKED / NOT_DOWNLOADED (repo contains analysis scripts only; Zenodo images/logs absent)",
            "owleye": "ACCESS_BLOCKED / INCOMPLETE_MIRROR (Dataset/bug-aug.rar is 0 bytes; only normal-aug.rar present)",
        },
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RES_DIR / "expanded_training_v09.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("UICrit+RICO Mobile (640 screens):", json.dumps(uicrit_results, indent=2))
    print("UICrit Learning Curve:", lc_uicrit)
    print("Innsbruck CV Learning Curve:", lc_inns)


if __name__ == "__main__":
    main()

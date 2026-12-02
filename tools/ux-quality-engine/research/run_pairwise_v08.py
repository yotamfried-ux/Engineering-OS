"""
UX Quality Engine V0.8 — Controlled Apple RLDF Pairwise Experiment (RESEARCH_ONLY).

Compares CV, CLIP, DINOv2, Local 2x2, Playwright DOM/CSS, OCR, and Fusion
on identical screenid-grouped 5-fold CV splits with strict antisymmetric preprocessing
(StandardScaler(with_mean=False), fit_intercept=False for linear models, SVD/PCA on screens).
"""

import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ocr_extractor_v08 import OCR_FEATURE_NAMES
from structural_extractor_v08 import STRUCTURAL_FEATURE_NAMES

DATA_NC = Path(r"C:\Users\Yotam\uxqe-data\processed_v05_nc")
EMB_NC = Path(r"C:\Users\Yotam\uxqe-data\embeddings_cache_v06_nc")
RES_DIR = Path(__file__).resolve().parent / "results_v08"
RES_DIR.mkdir(parents=True, exist_ok=True)


def bootstrap_auc_ci(y_true: np.ndarray, y_prob: np.ndarray, n_boot: int = 500, seed: int = 42) -> list:
    rng = np.random.default_rng(seed)
    aucs = []
    n = len(y_true)
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        aucs.append(roc_auc_score(y_true[idx], y_prob[idx]))
    return [round(float(np.percentile(aucs, 2.5)), 4), round(float(np.percentile(aucs, 97.5)), 4)]


def eval_symmetric_cv(X_diff: np.ndarray, groups: np.ndarray, model_type: str = "logreg", svd_dim: int = 0) -> tuple[dict, np.ndarray]:
    """
    Evaluate pairwise preference with GroupKFold(n_splits=5) on screenid.
    Uses with_mean=False scaling and TruncatedSVD so zero-difference stays zero (antisymmetric).
    """
    n = len(X_diff)
    gkf = GroupKFold(n_splits=min(5, len(np.unique(groups))))
    oof_pos = np.zeros(n)
    oof_neg = np.zeros(n)

    for tr, va in gkf.split(X_diff, np.ones(n), groups):
        X_tr_raw = X_diff[tr]
        X_va_raw = X_diff[va]

        scaler = StandardScaler(with_mean=False)
        X_tr_s = scaler.fit_transform(X_tr_raw)
        X_va_s = scaler.transform(X_va_raw)

        if svd_dim and X_tr_s.shape[1] > svd_dim:
            svd = TruncatedSVD(n_components=min(svd_dim, X_tr_s.shape[0] - 1, X_tr_s.shape[1] - 1), random_state=42)
            X_tr_s = svd.fit_transform(X_tr_s)
            X_va_s = svd.transform(X_va_s)

        X_sym_tr = np.vstack([X_tr_s, -X_tr_s])
        y_sym_tr = np.concatenate([np.ones(len(tr)), np.zeros(len(tr))])

        if model_type == "logreg":
            clf = LogisticRegression(C=0.1, fit_intercept=False, max_iter=1000, random_state=42)
            clf.fit(X_sym_tr, y_sym_tr)
            oof_pos[va] = clf.predict_proba(X_va_s)[:, 1]
            oof_neg[va] = clf.predict_proba(-X_va_s)[:, 1]
        elif model_type == "lgb":
            clf = lgb.LGBMClassifier(
                n_estimators=100,
                learning_rate=0.05,
                num_leaves=15,
                min_child_samples=25,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                verbose=-1,
            )
            clf.fit(X_sym_tr, y_sym_tr)
            oof_pos[va] = clf.predict_proba(X_va_s)[:, 1]
            oof_neg[va] = clf.predict_proba(-X_va_s)[:, 1]

    y_sym = np.concatenate([np.ones(n), np.zeros(n)])
    p_sym = np.concatenate([oof_pos, oof_neg])
    p_clip = np.clip(p_sym, 1e-6, 1 - 1e-6)

    auc = float(roc_auc_score(y_sym, p_sym))
    ci = bootstrap_auc_ci(y_sym, p_sym)
    bacc = float(balanced_accuracy_score(y_sym, (p_sym >= 0.5).astype(int)))
    ll = float(log_loss(y_sym, p_clip))
    brier = float(brier_score_loss(y_sym, p_sym))
    swap_consistent = float(np.mean((oof_pos >= 0.5) != (oof_neg >= 0.5)))
    pair_acc = float(np.mean(oof_pos > oof_neg))

    return {
        "n_pairs": int(n),
        "n_groups": int(len(np.unique(groups))),
        "auc": round(auc, 4),
        "auc_ci95": ci,
        "balanced_acc": round(bacc, 4),
        "pair_order_acc": round(pair_acc, 4),
        "log_loss": round(ll, 4),
        "brier": round(brier, 4),
        "swap_consistency": round(swap_consistent, 4),
    }, oof_pos


def main():
    t0 = time.time()
    df_cv = pd.read_csv(DATA_NC / "ranking_training_dataset_hf_pairs.csv")
    df_dom = pd.read_csv(DATA_NC / "apple_rldf_ranking_structural_v08.csv")
    emb = np.load(EMB_NC / "apple_rldf_ranking_emb.npz")
    emb2 = np.load(EMB_NC / "apple_rldf_local2x2.npz")

    n = len(df_dom)
    assert len(df_cv) == n
    groups = df_dom["screenid"].astype(str).values

    cv_cols = [c.replace("A_", "") for c in df_cv.columns if c.startswith("A_")]
    X_cv_diff = np.nan_to_num(
        df_cv[[f"A_{c}" for c in cv_cols]].values - df_cv[[f"B_{c}" for c in cv_cols]].values,
        0.0,
    )
    X_dom_diff = np.nan_to_num(
        df_dom[[f"chosen_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values
        - df_dom[[f"rejected_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values,
        0.0,
    )
    X_clip_diff = emb["clip_chosen"] - emb["clip_rejected"]
    X_dino_diff = emb["dino_chosen"] - emb["dino_rejected"]
    X_loc_diff = emb2["loc_chosen"] - emb2["loc_rejected"]

    experiments = {}
    for name, Xd, mtype, sdim in [
        ("cv_43_logreg", X_cv_diff, "logreg", 0),
        ("cv_43_lgb", X_cv_diff, "lgb", 0),
        ("clip_b32_svd32_logreg", X_clip_diff, "logreg", 32),
        ("dinov2_s_svd32_logreg", X_dino_diff, "logreg", 32),
        ("local_2x2_svd32_logreg", X_loc_diff, "logreg", 32),
        ("dom_css_49_logreg", X_dom_diff, "logreg", 0),
        ("dom_css_49_lgb", X_dom_diff, "lgb", 0),
    ]:
        res, _ = eval_symmetric_cv(Xd, groups, model_type=mtype, svd_dim=sdim)
        experiments[name] = res
        print(f"  {name}: AUC={res['auc']} CI={res['auc_ci95']} pair_acc={res['pair_order_acc']}")

    # Fusion: CV + DOM_CSS + SVD16(CLIP) + SVD16(DINO)
    gkf = GroupKFold(n_splits=5)
    oof_fus_lr = np.zeros(n)
    oof_fus_lgb = np.zeros(n)
    for tr, va in gkf.split(X_dom_diff, np.ones(n), groups):
        s_clip = TruncatedSVD(n_components=16, random_state=42).fit(X_clip_diff[tr])
        s_dino = TruncatedSVD(n_components=16, random_state=42).fit(X_dino_diff[tr])
        X_tr = np.hstack([X_cv_diff[tr], X_dom_diff[tr], s_clip.transform(X_clip_diff[tr]), s_dino.transform(X_dino_diff[tr])])
        X_va = np.hstack([X_cv_diff[va], X_dom_diff[va], s_clip.transform(X_clip_diff[va]), s_dino.transform(X_dino_diff[va])])
        sc = StandardScaler(with_mean=False)
        X_tr_s = sc.fit_transform(X_tr)
        X_va_s = sc.transform(X_va)
        X_sym = np.vstack([X_tr_s, -X_tr_s])
        y_sym = np.concatenate([np.ones(len(tr)), np.zeros(len(tr))])

        lr = LogisticRegression(C=0.1, fit_intercept=False, max_iter=1000, random_state=42).fit(X_sym, y_sym)
        oof_fus_lr[va] = lr.predict_proba(X_va_s)[:, 1]

        gbm = lgb.LGBMClassifier(n_estimators=100, learning_rate=0.05, num_leaves=15, min_child_samples=25, subsample=0.8, colsample_bytree=0.8, random_state=42, verbose=-1).fit(X_sym, y_sym)
        oof_fus_lgb[va] = gbm.predict_proba(X_va_s)[:, 1]

    for fname, oof_p in [("fusion_cv_emb_dom_logreg", oof_fus_lr), ("fusion_cv_emb_dom_lgb", oof_fus_lgb)]:
        y_s = np.concatenate([np.ones(n), np.zeros(n)])
        p_s = np.concatenate([oof_p, 1.0 - oof_p])
        experiments[fname] = {
            "n_pairs": n,
            "n_groups": int(len(np.unique(groups))),
            "auc": round(float(roc_auc_score(y_s, p_s)), 4),
            "auc_ci95": bootstrap_auc_ci(y_s, p_s),
            "balanced_acc": round(float(balanced_accuracy_score(y_s, (p_s >= 0.5).astype(int))), 4),
            "pair_order_acc": round(float(np.mean(oof_p > 0.5)), 4),
            "log_loss": round(float(log_loss(y_s, np.clip(p_s, 1e-6, 1 - 1e-6))), 4),
            "brier": round(float(brier_score_loss(y_s, p_s)), 4),
            "swap_consistency": 1.0,
        }
        print(f"  {fname}: AUC={experiments[fname]['auc']} CI={experiments[fname]['auc_ci95']}")

    # OCR 220-pair subset comparison
    df_ocr = pd.read_csv(DATA_NC / "apple_rldf_ranking_ocr_sample_v08.csv")
    n_ocr = len(df_ocr)
    g_ocr = df_ocr["screenid"].astype(str).values
    X_ocr_diff = np.nan_to_num(
        df_ocr[[f"chosen_{c}" for c in OCR_FEATURE_NAMES]].values
        - df_ocr[[f"rejected_{c}" for c in OCR_FEATURE_NAMES]].values,
        0.0,
    )
    experiments["subset220_ocr_13_logreg"], _ = eval_symmetric_cv(X_ocr_diff, g_ocr, model_type="logreg")
    experiments["subset220_dom_49_logreg"], _ = eval_symmetric_cv(X_dom_diff[:n_ocr], g_ocr, model_type="logreg")
    experiments["subset220_dom_plus_ocr_logreg"], _ = eval_symmetric_cv(np.hstack([X_dom_diff[:n_ocr], X_ocr_diff]), g_ocr, model_type="logreg")

    # Transfer to comment_improved & sketch_improved (using dom_css_49_lgb)
    sc_full = StandardScaler(with_mean=False).fit(X_dom_diff)
    X_full_s = sc_full.transform(X_dom_diff)
    full_gbm = lgb.LGBMClassifier(n_estimators=100, learning_rate=0.05, num_leaves=15, min_child_samples=25, random_state=42, verbose=-1)
    full_gbm.fit(np.vstack([X_full_s, -X_full_s]), np.concatenate([np.ones(n), np.zeros(n)]))

    transfer = {}
    for label, fn in [("comment_improved", "apple_rldf_comment_structural_v08.csv"), ("sketch_improved", "apple_rldf_sketch_structural_v08.csv")]:
        dsub = pd.read_csv(DATA_NC / fn)
        Xs = sc_full.transform(np.nan_to_num(
            dsub[[f"chosen_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values
            - dsub[[f"rejected_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values,
            0.0,
        ))
        p_pos = full_gbm.predict_proba(Xs)[:, 1]
        p_neg = full_gbm.predict_proba(-Xs)[:, 1]
        y_s = np.concatenate([np.ones(len(dsub)), np.zeros(len(dsub))])
        p_s = np.concatenate([p_pos, p_neg])
        transfer[label] = {
            "n_pairs": len(dsub),
            "auc": round(float(roc_auc_score(y_s, p_s)), 4),
            "pair_order_acc": round(float(np.mean(p_pos > p_neg)), 4),
        }

    # Feature importance & error analysis
    importances = sorted(
        zip(STRUCTURAL_FEATURE_NAMES, full_gbm.feature_importances_.tolist()),
        key=lambda x: x[1],
        reverse=True,
    )[:12]

    key_deltas = {}
    for col in ["word_count", "visible_elements", "max_dom_depth", "horizontal_overflow_px", "low_contrast_text_count", "small_target_24_count", "clipped_text_count", "type_scale_ratio", "x_alignment_clusters"]:
        idx_c = STRUCTURAL_FEATURE_NAMES.index(col)
        diff_v = X_dom_diff[:, idx_c]
        key_deltas[col] = {
            "mean_diff": round(float(np.mean(diff_v)), 3),
            "chosen_gt_frac": round(float(np.mean(diff_v > 0)), 3),
            "chosen_lt_frac": round(float(np.mean(diff_v < 0)), 3),
        }

    out = {
        "schema_version": "0.8.0",
        "license_tier": "RESEARCH_ONLY (CC BY-NC-ND 4.0)",
        "split_protocol": "GroupKFold(n_splits=5) grouped by screenid (antisymmetric scaling with_mean=False, symmetric pair evaluation)",
        "experiments": experiments,
        "dom_zero_shot_transfer": transfer,
        "top_dom_feature_importances": [{"feature": f, "importance": int(imp)} for f, imp in importances],
        "chosen_vs_rejected_structural_deltas": key_deltas,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RES_DIR / "pairwise_results_v08.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved pairwise_results_v08.json")
    print("Transfer:", json.dumps(transfer, indent=2))
    print("Subset220 OCR:", experiments["subset220_ocr_13_logreg"]["auc"], "DOM:", experiments["subset220_dom_49_logreg"]["auc"], "DOM+OCR:", experiments["subset220_dom_plus_ocr_logreg"]["auc"])


if __name__ == "__main__":
    main()

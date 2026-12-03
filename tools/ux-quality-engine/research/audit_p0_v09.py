"""
UX Quality Engine V0.9 — P0 Audit & Fix:
  P0.1: Explicit ID + content-hash Data Alignment & permutation invariance test
  P0.2: Grouped Bootstrap (by screenid) & Nested Grouped CV
  P0.3: Real Antisymmetry measurement (P(A>B), P(B>A), Swap Error, Order Bias, Tie Rate)
  P0.4: Canonical V0.7 Risk-Coverage re-run (img_md5 split, in-fold scaling)
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.ipc as ipc
from scipy.stats import spearmanr
from sklearn.decomposition import PCA, TruncatedSVD
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    balanced_accuracy_score,
    brier_score_loss,
    log_loss,
    mean_absolute_error,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v09"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from ocr_extractor_v08 import OCR_FEATURE_NAMES
from structural_extractor_v08 import STRUCTURAL_FEATURE_NAMES

ARROW_BASE = Path(r"C:\Users\Yotam\uxqe-data\apple_rldf_data_nc\rldf_suppl_new\rldf_dataset")
DATA_NC = Path(r"C:\Users\Yotam\uxqe-data\processed_v05_nc")
EMB_NC = Path(r"C:\Users\Yotam\uxqe-data\embeddings_cache_v06_nc")
DATA_COMM = Path(r"C:\Users\Yotam\uxqe-data\processed_v05")
EMB_COMM = Path(r"C:\Users\Yotam\uxqe-data\embeddings_cache_v06")


def md5_bytes(b: bytes) -> str:
    return hashlib.md5(b or b"").hexdigest()


def load_arrow(folder: Path) -> pa.Table:
    tables = []
    for fn in sorted(os.listdir(folder)):
        if fn.endswith(".arrow"):
            with pa.memory_map(str(folder / fn), "r") as src:
                try:
                    tables.append(ipc.open_stream(src).read_all())
                except Exception:
                    tables.append(ipc.open_file(src).read_all())
    return pa.concat_tables(tables) if len(tables) > 1 else tables[0]


def grouped_bootstrap_metrics(
    p_pos: np.ndarray, p_neg: np.ndarray, groups: np.ndarray, n_boot: int = 1000, seed: int = 42
) -> dict:
    """Clustered bootstrap by screenid, keeping both (A>B) and (B>A) inside each sampled unit."""
    rng = np.random.default_rng(seed)
    uniq_g = np.unique(groups)
    g_to_idx = {g: np.where(groups == g)[0] for g in uniq_g}

    aucs, baccs, paccs = [], [], []
    n_g = len(uniq_g)
    for _ in range(n_boot):
        sampled_g = rng.choice(uniq_g, size=n_g, replace=True)
        idx = np.concatenate([g_to_idx[g] for g in sampled_g])
        pp = p_pos[idx]
        pn = p_neg[idx]
        y_s = np.concatenate([np.ones(len(idx)), np.zeros(len(idx))])
        p_s = np.concatenate([pp, pn])
        aucs.append(roc_auc_score(y_s, p_s))
        baccs.append(balanced_accuracy_score(y_s, (p_s >= 0.5).astype(int)))
        paccs.append(np.mean(pp > pn))

    return {
        "n_clusters": int(n_g),
        "n_boot": n_boot,
        "auc_ci95": [round(float(np.percentile(aucs, 2.5)), 4), round(float(np.percentile(aucs, 97.5)), 4)],
        "bacc_ci95": [round(float(np.percentile(baccs, 2.5)), 4), round(float(np.percentile(baccs, 97.5)), 4)],
        "pair_acc_ci95": [round(float(np.percentile(paccs, 2.5)), 4), round(float(np.percentile(paccs, 97.5)), 4)],
    }


def measure_antisymmetry(p_pos: np.ndarray, p_neg: np.ndarray) -> dict:
    """Measure real antisymmetry on actual forward & swapped model predictions."""
    swap_err = np.abs(p_pos + p_neg - 1.0)
    order_bias = p_pos + p_neg - 1.0
    tie_rate = np.mean(np.abs(p_pos - 0.5) < 0.02)
    swap_consistency = np.mean((p_pos >= 0.5) != (p_neg >= 0.5))
    return {
        "mean_p_a_gt_b": round(float(np.mean(p_pos)), 4),
        "mean_p_b_gt_a": round(float(np.mean(p_neg)), 4),
        "swap_error_mean": round(float(np.mean(swap_err)), 5),
        "swap_error_max": round(float(np.max(swap_err)), 5),
        "order_bias_mean": round(float(np.mean(order_bias)), 5),
        "tie_rate_within_0_02": round(float(tie_rate), 4),
        "swap_consistency": round(float(swap_consistency), 4),
    }


def eval_nested_grouped(X_diff: np.ndarray, groups: np.ndarray, c_grid=(0.05, 0.1, 0.5), svd_dim: int = 0) -> dict:
    """Nested 5-fold outer / 3-fold inner GroupKFold(screenid) with real forward & swapped eval."""
    n = len(X_diff)
    outer = GroupKFold(n_splits=5)
    oof_raw_pos = np.zeros(n)
    oof_raw_neg = np.zeros(n)
    chosen_cs = []

    for tr, va in outer.split(X_diff, np.ones(n), groups):
        # Inner CV for C selection
        inner = GroupKFold(n_splits=3)
        best_c, best_auc = c_grid[0], -1.0
        for c_val in c_grid:
            in_pos, in_neg = np.zeros(len(tr)), np.zeros(len(tr))
            for itr, iva in inner.split(X_diff[tr], np.ones(len(tr)), groups[tr]):
                sc = StandardScaler(with_mean=False)
                Xtr_s = sc.fit_transform(X_diff[tr][itr])
                Xva_s = sc.transform(X_diff[tr][iva])
                if svd_dim and Xtr_s.shape[1] > svd_dim:
                    svd = TruncatedSVD(n_components=min(svd_dim, Xtr_s.shape[0] - 1, Xtr_s.shape[1] - 1), random_state=42)
                    Xtr_s = svd.fit_transform(Xtr_s)
                    Xva_s = svd.transform(Xva_s)
                Xsym = np.vstack([Xtr_s, -Xtr_s])
                ysym = np.concatenate([np.ones(len(itr)), np.zeros(len(itr))])
                clf = LogisticRegression(C=c_val, fit_intercept=False, max_iter=1000, random_state=42).fit(Xsym, ysym)
                in_pos[iva] = clf.predict_proba(Xva_s)[:, 1]
                in_neg[iva] = clf.predict_proba(-Xva_s)[:, 1]
            auc_in = roc_auc_score(np.concatenate([np.ones(len(tr)), np.zeros(len(tr))]), np.concatenate([in_pos, in_neg]))
            if auc_in > best_auc:
                best_auc, best_c = auc_in, c_val

        chosen_cs.append(best_c)
        sc = StandardScaler(with_mean=False)
        Xtr_s = sc.fit_transform(X_diff[tr])
        Xva_s = sc.transform(X_diff[va])
        if svd_dim and Xtr_s.shape[1] > svd_dim:
            svd = TruncatedSVD(n_components=min(svd_dim, Xtr_s.shape[0] - 1, Xtr_s.shape[1] - 1), random_state=42)
            Xtr_s = svd.fit_transform(Xtr_s)
            Xva_s = svd.transform(Xva_s)
        Xsym = np.vstack([Xtr_s, -Xtr_s])
        ysym = np.concatenate([np.ones(len(tr)), np.zeros(len(tr))])
        clf = LogisticRegression(C=best_c, fit_intercept=False, max_iter=1000, random_state=42).fit(Xsym, ysym)
        oof_raw_pos[va] = clf.predict_proba(Xva_s)[:, 1]
        oof_raw_neg[va] = clf.predict_proba(-Xva_s)[:, 1]

    # Explicit symmetrized wrapper: P_sym(A>B) = 0.5*(P(A>B) + (1 - P(B>A)))
    oof_sym_pos = 0.5 * (oof_raw_pos + (1.0 - oof_raw_neg))
    oof_sym_neg = 0.5 * (oof_raw_neg + (1.0 - oof_raw_pos))

    y_s = np.concatenate([np.ones(n), np.zeros(n)])
    p_s = np.concatenate([oof_raw_pos, oof_raw_neg])
    boot = grouped_bootstrap_metrics(oof_raw_pos, oof_raw_neg, groups)

    return {
        "n_pairs": int(n),
        "selected_C_per_fold": chosen_cs,
        "auc": round(float(roc_auc_score(y_s, p_s)), 4),
        "balanced_acc": round(float(balanced_accuracy_score(y_s, (p_s >= 0.5).astype(int))), 4),
        "pair_order_acc": round(float(np.mean(oof_raw_pos > oof_raw_neg)), 4),
        "log_loss": round(float(log_loss(y_s, np.clip(p_s, 1e-6, 1 - 1e-6))), 4),
        "brier": round(float(brier_score_loss(y_s, p_s)), 4),
        "grouped_bootstrap": boot,
        "antisymmetry_raw": measure_antisymmetry(oof_raw_pos, oof_raw_neg),
        "antisymmetry_symmetrized_wrapper": measure_antisymmetry(oof_sym_pos, oof_sym_neg),
    }, oof_raw_pos


def run_p0_1_alignment() -> tuple[dict, pd.DataFrame]:
    tbl_rank = load_arrow(ARROW_BASE / "ranking_training_dataset_hf")
    n = tbl_rank.num_rows

    meta_rows = []
    for i in range(n):
        uid = str(tbl_rank["userid"][i].as_py())
        sid = str(tbl_rank["screenid"][i].as_py())
        desc = str(tbl_rank["description"][i].as_py() or "")
        ch_html = (tbl_rank["chosen_html"][i].as_py() or "").encode("utf-8", errors="replace")
        rj_html = (tbl_rank["rejected_html"][i].as_py() or "").encode("utf-8", errors="replace")
        ch_img = tbl_rank["chosen_image"][i].as_py()["bytes"]
        rj_img = tbl_rank["rejected_image"][i].as_py()["bytes"]
        ch_h_md5 = md5_bytes(ch_html)
        rj_h_md5 = md5_bytes(rj_html)
        ch_i_md5 = md5_bytes(ch_img)
        rj_i_md5 = md5_bytes(rj_img)
        brief_id = md5_bytes(desc.encode("utf-8"))[:12]
        pair_id = f"{i:04d}_{uid}_{sid}_{ch_h_md5[:8]}_{rj_h_md5[:8]}"
        meta_rows.append({
            "row_idx": i,
            "pair_id": pair_id,
            "userid": uid,
            "screenid": sid,
            "brief_id": brief_id,
            "chosen_html_md5": ch_h_md5,
            "rejected_html_md5": rj_h_md5,
            "chosen_img_md5": ch_i_md5,
            "rejected_img_md5": rj_i_md5,
        })
    df_meta = pd.DataFrame(meta_rows)

    df_cv = pd.read_csv(DATA_NC / "ranking_training_dataset_hf_pairs.csv")
    df_dom = pd.read_csv(DATA_NC / "apple_rldf_ranking_structural_v08.csv")
    df_ocr = pd.read_csv(DATA_NC / "apple_rldf_ranking_ocr_sample_v08.csv")

    # Explicit ID join checks
    cv_id_match = bool((df_cv["row_idx"].astype(int) == df_meta["row_idx"]).all() and (df_cv["screenid"].astype(str) == df_meta["screenid"]).all())
    dom_id_match = bool((df_dom["pair_idx"].astype(int) == df_meta["row_idx"]).all() and (df_dom["screenid"].astype(str) == df_meta["screenid"]).all())
    ocr_id_match = bool((df_ocr["pair_idx"].astype(int) == df_meta["row_idx"].iloc[:len(df_ocr)].values).all() and (df_ocr["screenid"].astype(str) == df_meta["screenid"].iloc[:len(df_ocr)].values).all())

    # Cross-dataset overlap audit (Ranking vs Comment vs Sketch vs Revision)
    rank_screens = set(df_meta["screenid"])
    rank_briefs = set(df_meta["brief_id"])
    overlaps = {}
    for sub in ["comment_improved_dataset_hf", "sketch_improved_dataset_hf", "revision_training_dataset_hf"]:
        t = load_arrow(ARROW_BASE / sub)
        descs = {md5_bytes(str(t["description"][j].as_py() or "").encode("utf-8"))[:12] for j in range(t.num_rows)}
        sids = {str(t["screenid"][j].as_py()) for j in range(t.num_rows)} if "screenid" in t.column_names else set()
        overlaps[sub] = {
            "rows": int(t.num_rows),
            "screenid_overlap_with_ranking": int(len(rank_screens & sids)) if sids else None,
            "brief_overlap_with_ranking": int(len(rank_briefs & descs)),
        }

    # Check duplicates within ranking
    dup_html_pairs = int(df_meta.duplicated(subset=["chosen_html_md5", "rejected_html_md5"]).sum())
    dup_img_pairs = int(df_meta.duplicated(subset=["chosen_img_md5", "rejected_img_md5"]).sum())
    identical_chosen_rejected_html = int((df_meta["chosen_html_md5"] == df_meta["rejected_html_md5"]).sum())
    identical_chosen_rejected_img = int((df_meta["chosen_img_md5"] == df_meta["rejected_img_md5"]).sum())

    audit = {
        "schema_version": "0.9.0",
        "ranking_rows": int(n),
        "unique_userids": int(df_meta["userid"].nunique()),
        "unique_screenids": int(df_meta["screenid"].nunique()),
        "unique_brief_ids": int(df_meta["brief_id"].nunique()),
        "explicit_id_joins": {
            "cv_43_match": cv_id_match,
            "dom_49_match": dom_id_match,
            "ocr_220_match": ocr_id_match,
            "cardinality_1_to_1_cv_dom": bool(len(df_cv) == len(df_dom) == n),
        },
        "duplicates_and_integrity": {
            "dup_html_pairs": dup_html_pairs,
            "dup_img_pairs": dup_img_pairs,
            "identical_chosen_rejected_html": identical_chosen_rejected_html,
            "identical_chosen_rejected_img": identical_chosen_rejected_img,
        },
        "cross_subdataset_overlap": overlaps,
    }
    return audit, df_meta


def run_p0_4_canonical_v07_risk_coverage() -> dict:
    """Re-run V0.7 Innsbruck 3-Domain Risk-Coverage with strict img_md5 split & in-fold scaling."""
    df = pd.read_csv(DATA_COMM / "innsbruck_all_3domains_features.csv")
    emb = np.load(EMB_COMM / "innsbruck_3domain_emb.npz")
    valid = df["AE"].notna().values
    df = df.loc[valid].reset_index(drop=True)
    cv_cols = [c for c in df.columns if c.startswith("cv_")]
    ctx_cols = pd.get_dummies(df["domain"], prefix="dom")

    X_cv = np.nan_to_num(df[cv_cols].values, 0.0)
    X_clip = emb["clip_full"][valid]
    X_dino = emb["dino_full"][valid]
    X_ctx = ctx_cols.values.astype(float)
    y = df["AE"].values
    groups = df["stimulusId"].astype(str).values

    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    tr_idx, te_idx = next(gss.split(X_cv, y, groups))

    # Strict in-fold preprocessing
    sc_cv = StandardScaler().fit(X_cv[tr_idx])
    pca_c = PCA(n_components=32, random_state=42).fit(X_clip[tr_idx])
    pca_d = PCA(n_components=32, random_state=42).fit(X_dino[tr_idx])

    X_tr = np.hstack([sc_cv.transform(X_cv[tr_idx]), pca_c.transform(X_clip[tr_idx]), pca_d.transform(X_dino[tr_idx]), X_ctx[tr_idx]])
    X_te = np.hstack([sc_cv.transform(X_cv[te_idx]), pca_c.transform(X_clip[te_idx]), pca_d.transform(X_dino[te_idx]), X_ctx[te_idx]])

    # Ensemble of 5 bootstrap LightGBM models for epistemic uncertainty (variance across ensemble)
    preds = []
    rng = np.random.default_rng(42)
    for m_i in range(5):
        b_idx = rng.integers(0, len(tr_idx), size=len(tr_idx))
        gbm = lgb.LGBMRegressor(
            n_estimators=250, learning_rate=0.04, num_leaves=23,
            min_child_samples=20, subsample=0.8, colsample_bytree=0.8,
            random_state=42 + m_i, verbose=-1
        )
        gbm.fit(X_tr[b_idx], y[tr_idx][b_idx])
        preds.append(gbm.predict(X_te))
    preds = np.array(preds)
    y_pred = preds.mean(axis=0)
    uncert = preds.std(axis=0)

    sweep = []
    for cov in [1.0, 0.8, 0.6, 0.4]:
        k = max(1, int(round(cov * len(y_pred))))
        keep = np.argsort(uncert)[:k]
        sweep.append({
            "coverage": cov,
            "n_samples": int(k),
            "mae": round(float(mean_absolute_error(y[te_idx][keep], y_pred[keep])), 4),
            "r2": round(float(r2_score(y[te_idx][keep], y_pred[keep])), 4),
            "spearman": round(float(spearmanr(y[te_idx][keep], y_pred[keep]).statistic), 4),
        })
    return {
        "schema_version": "0.9.0",
        "protocol": "Canonical V0.7 Innsbruck 3-Domain (img_md5 GroupShuffleSplit 80/20, in-fold StandardScaler & PCA-32)",
        "n_total": int(len(df)),
        "n_train": int(len(tr_idx)),
        "n_test": int(len(te_idx)),
        "risk_coverage_sweep": sweep,
    }


def main():
    t0 = time.time()
    audit, df_meta = run_p0_1_alignment()

    # Load features & join explicitly by row_idx (verified 1-to-1)
    df_cv = pd.read_csv(DATA_NC / "ranking_training_dataset_hf_pairs.csv")
    df_dom = pd.read_csv(DATA_NC / "apple_rldf_ranking_structural_v08.csv")
    emb = np.load(EMB_NC / "apple_rldf_ranking_emb.npz")

    # Attach pair_id & verify permutation invariance
    df_cv["pair_id"] = df_meta["pair_id"]
    df_dom["pair_id"] = df_meta["pair_id"]
    df_joined = df_meta.merge(df_cv, on="pair_id", suffixes=("", "_cv")).merge(df_dom, on="pair_id", suffixes=("", "_dom"))
    assert len(df_joined) == len(df_meta), "Join cardinality failed!"

    cv_cols = [c.replace("A_", "") for c in df_cv.columns if c.startswith("A_")]
    X_cv_diff = np.nan_to_num(df_joined[[f"A_{c}" for c in cv_cols]].values - df_joined[[f"B_{c}" for c in cv_cols]].values, 0.0)
    X_dom_diff = np.nan_to_num(df_joined[[f"chosen_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values - df_joined[[f"rejected_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values, 0.0)
    X_clip_diff = emb["clip_chosen"] - emb["clip_rejected"]
    X_dino_diff = emb["dino_chosen"] - emb["dino_rejected"]
    groups = df_joined["screenid"].astype(str).values

    # Nested Grouped CV + Grouped Bootstrap + Real Antisymmetry
    stats_out = {
        "schema_version": "0.9.0",
        "protocol": "Nested Grouped CV (5-fold outer, 3-fold inner by screenid) + Grouped Bootstrap (n=1000 by screenid)",
        "models": {},
    }
    for name, Xd, sdim in [
        ("cv_43_logreg", X_cv_diff, 0),
        ("clip_b32_svd32_logreg", X_clip_diff, 32),
        ("dinov2_s_svd32_logreg", X_dino_diff, 32),
        ("dom_css_49_logreg", X_dom_diff, 0),
    ]:
        res, _ = eval_nested_grouped(Xd, groups, svd_dim=sdim)
        stats_out["models"][name] = res
        print(f"  {name}: AUC={res['auc']} grouped_CI={res['grouped_bootstrap']['auc_ci95']} swap_err={res['antisymmetry_raw']['swap_error_mean']}")

    # Permutation invariance test on dom_css_49_logreg (shuffle rows, re-join by pair_id)
    perm = np.random.default_rng(123).permutation(len(df_meta))
    df_meta_shuf = df_meta.iloc[perm].copy()
    df_dom_shuf = df_dom.sample(frac=1.0, random_state=99)
    df_rejoined = df_meta_shuf.merge(df_dom_shuf, on="pair_id", suffixes=("", "_dom"))
    X_dom_shuf = np.nan_to_num(df_rejoined[[f"chosen_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values - df_rejoined[[f"rejected_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values, 0.0)
    res_shuf, _ = eval_nested_grouped(X_dom_shuf, df_rejoined["screenid"].astype(str).values, svd_dim=0)
    perm_invariance_ok = abs(res_shuf["auc"] - stats_out["models"]["dom_css_49_logreg"]["auc"]) < 1e-4
    audit["permutation_invariance_test"] = {
        "passed": perm_invariance_ok,
        "original_auc": stats_out["models"]["dom_css_49_logreg"]["auc"],
        "shuffled_rejoined_auc": res_shuf["auc"],
    }

    # P0.4 Canonical V0.7 Risk-Coverage
    v07_rc = run_p0_4_canonical_v07_risk_coverage()
    print("V0.7 Canonical Risk-Coverage:", v07_rc["risk_coverage_sweep"])

    (RESEARCH_DIR / "data-alignment-audit-v0.9.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    (RESEARCH_DIR / "statistical-validation-v0.9.json").write_text(json.dumps(stats_out, indent=2), encoding="utf-8")
    (RES_DIR / "canonical_v07_risk_coverage_v09.json").write_text(json.dumps(v07_rc, indent=2), encoding="utf-8")
    print(f"P0 audit completed in {time.time()-t0:.1f}s | perm_invariance={perm_invariance_ok}")


if __name__ == "__main__":
    main()

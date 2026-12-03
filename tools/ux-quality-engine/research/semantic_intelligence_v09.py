"""
UX Quality Engine V0.9 — Semantic Intelligence & Brief-to-UI Alignment.

Tests whether semantic Brief-to-UI alignment (TF-IDF similarity, requirement coverage,
CTA/form/language match) improves pairwise preference prediction on Apple RLDF (RESEARCH_ONLY)
beyond Visual-only and Structural-only baselines, using GroupKFold(screenid) + Grouped Bootstrap.
Also validates deterministic brief requirement checks.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.ipc as ipc
from bs4 import BeautifulSoup
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

RESEARCH_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH_DIR))
from audit_p0_v09 import grouped_bootstrap_metrics, measure_antisymmetry
from structural_extractor_v08 import STRUCTURAL_FEATURE_NAMES

ARROW_BASE = Path(r"C:\Users\Yotam\uxqe-data\apple_rldf_data_nc\rldf_suppl_new\rldf_dataset")
DATA_NC = Path(r"C:\Users\Yotam\uxqe-data\processed_v05_nc")
EMB_NC = Path(r"C:\Users\Yotam\uxqe-data\embeddings_cache_v06_nc")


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


def html_visible_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def extract_semantic_brief_features(brief: str, html: str) -> Dict[str, float]:
    txt = html_visible_text(html).lower()
    b_low = (brief or "").lower()
    b_tokens = set(re.findall(r"[a-z]{3,}", b_low))
    t_tokens = set(re.findall(r"[a-z]{3,}", txt))
    overlap = len(b_tokens & t_tokens)
    jaccard = overlap / max(1, len(b_tokens | t_tokens))
    recall = overlap / max(1, len(b_tokens))

    # Structural component presence checks
    has_form_intent = int(any(w in b_low for w in ("form", "login", "signup", "checkout", "input", "submit", "search")))
    has_input = int("<input" in html.lower() or "<textarea" in html.lower() or "<select" in html.lower())
    form_match = 1.0 if (not has_form_intent or has_input) else 0.0

    has_nav_intent = int(any(w in b_low for w in ("nav", "menu", "sidebar", "header", "dashboard")))
    has_nav = int("<nav" in html.lower() or "<header" in html.lower())
    nav_match = 1.0 if (not has_nav_intent or has_nav) else 0.0

    has_table_intent = int(any(w in b_low for w in ("table", "list", "invoice", "grid", "data")))
    has_table = int("<table" in html.lower() or "grid" in html.lower())
    table_match = 1.0 if (not has_table_intent or has_table) else 0.0

    return {
        "brief_token_recall": float(recall),
        "brief_jaccard": float(jaccard),
        "form_intent_match": form_match,
        "nav_intent_match": nav_match,
        "table_intent_match": table_match,
        "visible_text_len": float(len(txt)),
        "visible_word_count": float(len(txt.split())),
    }


def check_brief_requirements(html: str, req: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic brief requirement checker (no LLM)."""
    low = (html or "").lower()
    vis = html_visible_text(html).lower()
    checks = {}
    for comp in req.get("required_components", []):
        checks[f"component:{comp}"] = comp.lower() in low
    for kw in req.get("required_keywords", []):
        checks[f"keyword:{kw}"] = kw.lower() in vis
    if req.get("require_form_complete"):
        checks["form_complete"] = ("<input" in low) and ("<button" in low or "type=\"submit\"" in low)
    if req.get("expected_dir"):
        checks["dir_match"] = f'dir="{req["expected_dir"].lower()}"' in low or f"dir='{req['expected_dir'].lower()}'" in low
    passed = sum(1 for v in checks.values() if v)
    return {
        "checks": checks,
        "coverage_ratio": round(passed / max(1, len(checks)), 4),
        "all_passed": all(checks.values()) if checks else True,
    }


def eval_diff_cv(X_diff: np.ndarray, groups: np.ndarray, svd_dim: int = 0) -> dict:
    n = len(X_diff)
    gkf = GroupKFold(n_splits=5)
    oof_pos, oof_neg = np.zeros(n), np.zeros(n)
    for tr, va in gkf.split(X_diff, np.ones(n), groups):
        sc = StandardScaler(with_mean=False)
        Xtr = sc.fit_transform(X_diff[tr])
        Xva = sc.transform(X_diff[va])
        if svd_dim and Xtr.shape[1] > svd_dim:
            svd = TruncatedSVD(n_components=min(svd_dim, Xtr.shape[0] - 1, Xtr.shape[1] - 1), random_state=42)
            Xtr = svd.fit_transform(Xtr)
            Xva = svd.transform(Xva)
        Xsym = np.vstack([Xtr, -Xtr])
        ysym = np.concatenate([np.ones(len(tr)), np.zeros(len(tr))])
        clf = LogisticRegression(C=0.1, fit_intercept=False, max_iter=1000, random_state=42).fit(Xsym, ysym)
        oof_pos[va] = clf.predict_proba(Xva)[:, 1]
        oof_neg[va] = clf.predict_proba(-Xva)[:, 1]

    y_s = np.concatenate([np.ones(n), np.zeros(n)])
    p_s = np.concatenate([oof_pos, oof_neg])
    return {
        "auc": round(float(roc_auc_score(y_s, p_s)), 4),
        "balanced_acc": round(float(balanced_accuracy_score(y_s, (p_s >= 0.5).astype(int))), 4),
        "pair_order_acc": round(float(np.mean(oof_pos > oof_neg)), 4),
        "grouped_bootstrap": grouped_bootstrap_metrics(oof_pos, oof_neg, groups),
        "antisymmetry": measure_antisymmetry(oof_pos, oof_neg),
    }


def main():
    t0 = time.time()
    tbl = load_arrow(ARROW_BASE / "ranking_training_dataset_hf")
    n = tbl.num_rows
    groups = np.array([str(tbl["screenid"][i].as_py()) for i in range(n)])

    briefs = [str(tbl["description"][i].as_py() or "") for i in range(n)]
    ch_htmls = [str(tbl["chosen_html"][i].as_py() or "") for i in range(n)]
    rj_htmls = [str(tbl["rejected_html"][i].as_py() or "") for i in range(n)]

    # Extract semantic brief-to-UI features & visible texts
    ch_texts = [html_visible_text(h) for h in ch_htmls]
    rj_texts = [html_visible_text(h) for h in rj_htmls]

    sem_keys = ["brief_token_recall", "brief_jaccard", "form_intent_match", "nav_intent_match", "table_intent_match", "visible_text_len", "visible_word_count"]
    ch_sem = np.array([[extract_semantic_brief_features(briefs[i], ch_htmls[i])[k] for k in sem_keys] for i in range(n)])
    rj_sem = np.array([[extract_semantic_brief_features(briefs[i], rj_htmls[i])[k] for k in sem_keys] for i in range(n)])

    # TF-IDF cosine between brief and chosen/rejected visible text
    vec = TfidfVectorizer(max_features=4000, stop_words="english")
    vec.fit(briefs + ch_texts + rj_texts)
    B_tf = vec.transform(briefs)
    C_tf = vec.transform(ch_texts)
    R_tf = vec.transform(rj_texts)
    cos_ch = np.asarray(B_tf.multiply(C_tf).sum(axis=1)).ravel()[:, None]
    cos_rj = np.asarray(B_tf.multiply(R_tf).sum(axis=1)).ravel()[:, None]

    X_brief_ui_diff = np.hstack([ch_sem - rj_sem, cos_ch - cos_rj])
    X_text_diff = (C_tf - R_tf).toarray()

    df_dom = pd.read_csv(DATA_NC / "apple_rldf_ranking_structural_v08.csv")
    X_dom_diff = np.nan_to_num(df_dom[[f"chosen_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values - df_dom[[f"rejected_{c}" for c in STRUCTURAL_FEATURE_NAMES]].values, 0.0)
    emb = np.load(EMB_NC / "apple_rldf_ranking_emb.npz")
    X_vis_diff = np.hstack([emb["clip_chosen"] - emb["clip_rejected"], emb["dino_chosen"] - emb["dino_rejected"]])

    models = {
        "1_visual_only_clip_dino": eval_diff_cv(X_vis_diff, groups, svd_dim=32),
        "2_structural_dom_only": eval_diff_cv(X_dom_diff, groups, svd_dim=0),
        "3_text_tfidf_only": eval_diff_cv(X_text_diff, groups, svd_dim=32),
        "4_brief_to_ui_semantic": eval_diff_cv(X_brief_ui_diff, groups, svd_dim=0),
        "5_fusion_visual_struct_semantic": eval_diff_cv(np.hstack([X_vis_diff[:, :64], X_dom_diff, X_brief_ui_diff]), groups, svd_dim=32),
    }

    # Deterministic brief requirement fixture test
    det_req = check_brief_requirements(
        "<html dir='rtl'><body><h1>תשלום</h1><form><input aria-label='Card'/><button>שלם</button></form></body></html>",
        {"required_components": ["<form", "<button"], "required_keywords": ["תשלום"], "require_form_complete": True, "expected_dir": "rtl"},
    )

    out = {
        "schema_version": "0.9.0",
        "license_tier": "RESEARCH_ONLY (Apple RLDF)",
        "models": models,
        "mean_brief_tfidf_cosine": {"chosen": round(float(cos_ch.mean()), 4), "rejected": round(float(cos_rj.mean()), 4)},
        "deterministic_brief_check_sample": det_req,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RESEARCH_DIR / "semantic-intelligence-results-v0.9.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for k, v in models.items():
        print(f"  {k}: AUC={v['auc']} CI={v['grouped_bootstrap']['auc_ci95']}")
    print("Mean Brief TF-IDF cosine:", out["mean_brief_tfidf_cosine"])


if __name__ == "__main__":
    main()

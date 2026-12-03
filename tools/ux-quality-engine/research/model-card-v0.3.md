# UX Quality Engine — Model Card V0.3 (Visual Design Intelligence & Relative Learning)

**Date:** 2026-12-02  
**Branch:** `feat/deterministic-ux-quality-engine`  
**Status:** `RESEARCH / NOT CERTIFIED FOR PRODUCTION`

## 1. Track A — Absolute Visual Quality Models
- **A1: Innsbruck eCommerce (`CC0-1.0`, `n = 1,064`, `851` dev / `213` untouched holdout)**
  - **Aesthetics (`AE`):** `ElasticNet` CV `R² = 0.2930` (`Spearman = 0.5327`), Holdout `R² = 0.2233` (`Spearman = 0.5104`); `RandomForest` Holdout `R² = 0.2553` (`17.0%` MAE lift over `DummyMedian`).
  - **Other Dimensions (Holdout `R²`):** `TRU = 0.1679`, `US = 0.1557`, `TYP = 0.3033`, `EXMPL = 0.2700`, `AVG = 0.3049`.
  - **Cross-Subdomain (`Fashion <-> Homeware`):** `Fashion -> Homeware R² = 0.2388` (`Sp = 0.5152`), `Homeware -> Fashion R² = 0.1779` (`Sp = 0.4177`).
  - **Top SHAP Drivers (`AE`):** `cv_colorfulness`, `cv_saliency_entropy`, `cv_laplacian_var`, `cv_mid_ws`, `cv_hue_circ_std`.
- **A2: Calista Rating-Based (`MIT`, `n = 398`: `300` train / `98` official test)**
  - `ElasticNet` Test `R² = 0.4758`, `Spearman = 0.6585`, `MAE = 0.5509` (`28.3%` lift over `DummyMedian = 0.7685`); `LightGBM` `Spearman = 0.6798`.
  - **Cross-Dataset Generalization:** `Innsbruck (n=1,064) -> Calista (n=98)` achieves **`Spearman = 0.4855`** zero-shot!

## 2. Track B — Relative / Pairwise Learning Models
- **B1: Calista Pairwise (`MIT`, `80` dev sites / `20` strictly unseen holdout sites, `187` test pairs)**
  - `RandomForest`: `Acc = 0.5882`, `AUC = 0.6075`; `XGBoost`: `AUC = 0.6090`; `LogisticReg`: `Acc = 0.5722`, `AUC = 0.5997`, `SwapErr = 0.0035`.
- **B2: UIClip-Paired (`691` dev pairs / `201` strictly unseen UI test pairs)**
  - `XGBoost`: `Acc = 0.5970`, `AUC = 0.5815`; `RandomForest`: `Acc = 0.5871`, `AUC = 0.5813`.

## 3. Track C — Hybrid Learning (H1 & H2)
- **H1 (`Absolute -> Relative` on Calista 20-site Holdout):** `CalistaAbs` achieves **`Pairwise Accuracy = 0.6791`**, outperforming direct pairwise models (`0.5882`) by `+9.1pp` because absolute ratings leverage `300` independent websites vs `80` websites in pairwise training.
- **H2 (`Relative -> Absolute`):** Linear relative weights trained on Calista pairs correlate at **`Spearman = 0.4884`** with Calista absolute scores and **`0.2040`** with Innsbruck `AE`.

## 4. OOD & Abstention Policy (Verified on OR-system)
- OR-system Desktop screenshots (`n = 11`) have `ood_mean_abs_z = 6.86` relative to Innsbruck (`cv_whitespace_ratio = 0.945`, `cv_colorfulness = 12.79`). Models **MUST ABSTAIN** when `ood_mean_abs_z > 2.5`.

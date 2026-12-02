# UX Quality Engine — Model Card V0.2 (Research Phase)

**Date:** 2026-12-02  
**Branch:** `feat/deterministic-ux-quality-engine`  
**Status:** `RESEARCH / NOT CERTIFIED FOR PRODUCTION` (No automatic promotion)

## 1. Model A — Visual Search Efficiency Predictor (VSGUI10K, Level B)
- **Task:** Predict human visual search time (`log1p(search_time_s)`) on GUIs given screen visual/complexity features + target geometry/local saliency + cue type.
- **Training Data:** `VSGUI10K` (`CC BY 4.0` / `MIT`), `9,366` present-target trials across `894` unique GUIs (`7,500` dev / `1,866` untouched GUI-grouped holdout) and `84` participants.
- **Best Model:** `LightGBM` / `XGBoost` (`RandomForest` & `CatBoost` within `0.001` MAE).
  - **Holdout Results (untouched 179 GUIs):** `MAE = 0.4115` (`8.15%` lift over `DummyMedian = 0.4480`), `R² = 0.1546` (`XGBoost R² = 0.1576`), `Spearman = 0.3858`.
- **Ablation Proof:** Context only (`R² = 0.0995`), Target geometry (`0.0308`), AIM screen (`0.0620`), Deterministic CV screen (`0.0776`), Full combined (`0.1546`).
- **Top SHAP Drivers:** `cue_i` (image vs text cue), `tgt_area_ratio`, `tgt_y_norm`, `cv_text_band_count`, `cv_laplacian_var`, `cv_edge_density`, `m8_0` (feature congestion), `cv_colorfulness`.
- **Known Limitations:**
  - Leave-One-Category-Out shows rank transfer (`Spearman 0.22–0.29`), but `mobile` mean search time (`2.96s`) vs `web` (`5.21s`) causes calibration shift (`R² = -0.1259` on mobile when trained only on web+desktop).
  - Predicts **visual search efficiency**, NOT holistic aesthetics or product conversion.

## 2. Model B — Mobile UI Aesthetics & Usability Predictor (UICrit + RICO, Level C)
- **Task:** Predict screen-level human `aesthetics_mean`, `usability_mean`, `design_quality_mean` (`1–10`).
- **Data:** `640` matched screens (`573` dev, `67` test) with `70+` features from `semantics`, `grouping`, and `iconnet`.
- **Result (Honest Null Result):** **REJECTED.** No model outperformed `DummyMedian` on 5-fold CV (`Dummy CV MAE = 0.4882` vs `RandomForest = 0.4984` for aesthetics; `0.4933` vs `0.5005` for usability).
- **Root Cause:** Bounding-box geometry alone lacks pixel-level color, typography rendering, imagery, and content; combined with `0.75` within-screen rater SD and `96.1%` medium-class compression.

## 3. Model C — Dashboard Task Success Predictor (Manchester, Level A/B, NON-COMMERCIAL)
- **License Constraint:** **`CC BY-NC 4.0` — STRICTLY NON-COMMERCIAL RESEARCH ONLY.**
- **Task:** Binary classification of task success (`Answer ∈ {0, 1}`) on `1,008` trials (`63` participants, `8` dashboards, `Baseline` vs `Intervention`).
- **Results (5-fold Participant-Grouped CV):**
  - `DummyMostFreq`: `Acc = 0.5474`, `BalAcc = 0.5000`, `MacroF1 = 0.3536`, `ROC-AUC = 0.5000`
  - `LightGBM`: **`Acc = 0.6809`, `BalAcc = 0.6765`, `MacroF1 = 0.6760`, `ROC-AUC = 0.7165`**
  - `CatBoost`: `Acc = 0.6731`, `BalAcc = 0.6678`, `MacroF1 = 0.6674`, **`ROC-AUC = 0.7271`**

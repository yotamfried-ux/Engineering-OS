# ML Model Card — UX Quality Engine V0.9

## 1. Frozen Commercial Baseline (V0.7) & Canonical Risk-Coverage
- **V0.7 Innsbruck 3-Domain (`CC0-1.0`, `n=3,157`)**: Frozen (`MAE = 0.4059`, `R² = 0.4003`, `Spearman = 0.6096`).
- **V0.9 Canonical Risk-Coverage (`results_v09/canonical_v07_risk_coverage_v09.json`)**: Re-run with `stimulusId` `80/20` split (`n_test = 631`) and strict **in-fold** `StandardScaler` & `PCA-32` (`100%` `MAE = 0.4149` -> `80%` `0.4089` -> `60%` `0.4039` -> `40%` `0.3882`).

## 2. Mobile Structural Evaluation (`UICrit + RICO`, `COMMERCIAL_ELIGIBLE`)
- **Separate Targets (`n=1,000`, 5-fold CV, `98` RICO structural features)**:
  - `aesthetics_mean`: LightGBM `MAE = 0.5209`, `R² = -0.0573`, `Spearman = 0.0351`
  - `usability_mean`: LightGBM `MAE = 0.5246`, `R² = -0.0398`, `Spearman = 0.0373`
  - `design_quality_mean`: LightGBM `MAE = 0.4931`, `R² = -0.0467`, `Spearman = 0.0516`
  - Learning curve (`20% -> 100%`): flat (`Spearman 0.0435 -> 0.0488`), showing bounding-box hierarchy alone is insufficient without pixel/typography features.

## 3. Pairwise & Semantic Intelligence (`Apple RLDF`, `RESEARCH_ONLY`)
- **Grouped Bootstrap (`screenid`, `n_boot=1000`) + Nested Grouped CV**:
  - `1_visual_only_clip_dino`: `AUC = 0.5006` `CI=[0.4689, 0.5325]`
  - `2_structural_dom_only`: `AUC = 0.5077` `CI=[0.4748, 0.5371]`
  - `3_text_tfidf_only`: `AUC = 0.5517` `CI=[0.5128, 0.5921]` (only modality clearing `0.50`)
  - `4_brief_to_ui_semantic`: `AUC = 0.5176` `CI=[0.4785, 0.5525]`

## 4. Deterministic Diagnostics, WCAG 2.2 & Anti-Gaming (`COMMERCIAL_ELIGIBLE`)
- **Independent Diagnostic Suite (`18` tricky controls + defects)**: `Precision = 1.0`, `Recall = 1.0`, `F1 = 1.0`, `CleanFP = 0/10`.
- **WCAG 2.2 Engine**: Criterion-level (`1.1.1`, `1.3.1/4.1.2`, `1.4.3`, `1.4.10`, `2.5.8`, `2.5.5`, `2.4.7/2.4.11`), explicitly emitting `MANUAL_REVIEW_REQUIRED` for keyboard/focus.
- **Anti-Gaming V0.9**: `10/10` adversarial attacks caught (including generic `alt`, meaningless `aria-label`, artificial `<h1>`, hidden text, global CSS override, and OCR-vs-DOM mismatch).

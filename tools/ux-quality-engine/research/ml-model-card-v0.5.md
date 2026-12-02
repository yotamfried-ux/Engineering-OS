# UX Quality Engine — ML Model Card V0.5

**Date:** 2026-12-02  
**Branch:** `feat/deterministic-ux-quality-engine`  
**Status:** `RESEARCH / NOT CERTIFIED FOR PRODUCTION`

## 1. Commercial-Eligible Universal Model (`Innsbruck 3-Domain`, `CC0-1.0`, `n = 3,157`)
- **Global Shared (`Ridge`):** Holdout `R² = 0.3444`, `Spearman = 0.5352`, `MAE = 0.4360` (`19.8%` lift over `DummyMedian = 0.5438`).
- **Domain-Specific (`CatBoost`):** `Universities R² = 0.4804` (`Sp = 0.6885`), `Banks R² = 0.3183` (`Sp = 0.5535`), `eCommerce R² = 0.2677` (`Sp = 0.5054`).
- **Leave-One-Domain-Out (LODO):** `Universities R² = 0.2659` (`Sp = 0.4870`), `Banks Sp = 0.5119`, `eCommerce Sp = 0.3259`.
- **Cross-Dataset Zero-Shot (`3-Domain Innsbruck -> Calista Test n=98`):** **`Spearman = 0.5886`** (up from `0.4855` in V0.3!).
- **Conformal 90% Interval:** `±0.9273`, empirical holdout coverage = **`90.35%`**.
- **OOD Detection (`Mahalanobis`):** Near-OOD (`Universities/Banks` vs `eCommerce`) `AUROC = 0.8106`, Far-OOD (`OR-system`) `AUROC = 1.0000`.

## 2. Research-Only Track (`Apple RLDF`, `CC BY-NC-ND 4.0`)
- **Pairwise Ranking (`1,098` pairs, screen-grouped):** Null result (`AUC = 0.5121`) on LLM-generated sibling UIs.
- **Designer Before -> After Revisions (`333` pairs):** Significant directional shifts (`p < 0.002` Wilcoxon): higher `cv_h_symmetry`, lower `cv_cc_coverage`, `cv_laplacian_var`, `cv_color_entropy_hsv`, and `cv_edge_density`.

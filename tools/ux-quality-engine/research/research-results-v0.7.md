# UX Quality Engine — Research Results & Model Card V0.7

**Date:** 2026-12-03  
**Branch:** `feat/deterministic-ux-quality-engine`  
**Status:** `RESEARCH / NOT CERTIFIED FOR PRODUCTION`

## 1. Key Quantitative Results
- **Controlled PCA Sweep (Innsbruck 3-Domain, `n = 633` holdout):** `PCA-32` (`GlobalCV_PCA32_Context` LightGBM) achieved **`R² = 0.4003`, `MAE = 0.4059`, `Spearman = 0.6096`** (best overall, though short of the `-10%` `0.3660` MAE research target).
- **2×2 Local Spatial CV (`16` quadrant + `4` cross-quadrant features):** Improved CV-only LightGBM from `R² = 0.2532` (`MAE = 0.4546`) to **`R² = 0.2699` (`MAE = 0.4470`)**.
- **Apple RLDF (`RESEARCH_ONLY`, `1,098` pairs):** Honest near-null (`CLIP_Full_Diff AUC = 0.5282`, `Local2x2_Plus_CLIP_Plus_DINO AUC = 0.5081`, `SwapErr = 0.0229`).
- **Playwright E2E Defect-Fix Loop (`engine.py` + Quality Gate):** `Precision = 1.000`, `Recall = 1.000`, `F1 = 1.000` (`7/7` fixtures including RTL & Dark Mode non-penalty).
- **OOD Risk-Coverage (`LedoitWolf Mahalanobis`):** `100%` (`0.3965`) -> `80%` (`0.3864`) -> `60%` (`0.3754` vs Random `0.4039`) -> `40%` (`0.3736`).
- **Extended Anti-Gaming:** `5/5` attacks (`color_spike`, `edge_clutter`, `contrast_collapse`, `nav_break_small_targets`, `overflow_hidden_content`) returned `FAIL`.

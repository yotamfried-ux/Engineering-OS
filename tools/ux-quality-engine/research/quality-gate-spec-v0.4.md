# UX Quality Engine — Autonomous UI/UX Development Quality Gate Specification (V0.4 Architecture)

**Status:** `RESEARCH SPECIFICATION` (Grounded in V0.1–V0.3 empirical findings; not deployed to production)

## 1. Core Architectural Principle: Non-Compensatory Multi-Dimensional Gate
An autonomous UI development agent **MUST NOT** pass the Quality Gate by compensating for a critical deterministic failure (e.g., horizontal overflow, tiny touch targets, low contrast) with a high predicted aesthetic score.

The Quality Gate enforces a **3-tier hierarchical decision**:
1. **Tier 1 — Deterministic Hard Gates (`PASS/FAIL`, non-compensatory):**
   - `layout_gate`: `overflow_px <= 1` and `overflow_elements == 0` (`engine.py`).
   - `touch_target_gate`: `small_targets == 0` (`>= 44x44 CSS px`).
   - `contrast_gate`: deterministic WCAG contrast / `cv_michelson_contrast` floor.
2. **Tier 2 — OOD & Uncertainty Gate (`ABSTAIN_OOD` if triggered):**
   - Computes `ood_mean_abs_z` against the training reference population (e.g., Innsbruck `9FKSQI` eCommerce or `VSGUI10K` Web/Desktop/Mobile).
   - If `ood_mean_abs_z > 2.5`, ML aesthetic/usability predictions **abstain** (`status: "ABSTAIN"`), preventing false confidence on unseen domains (e.g., Hebrew/RTL SaaS apps like `OR-system`).
3. **Tier 3 — Calibrated ML Quality & Relative Improvement Gates:**
   - **Visual Search Efficiency (Level B, `VSGUI10K`):** `log1p(search_time_s)` predictor (`LightGBM`, Holdout `R² = 0.1546`, `Spearman = 0.3858`).
   - **Visual Aesthetics / Trust / Typicality (Level C, `Innsbruck` / `Calista`):** `ElasticNet` / `RandomForest` (`R² = 0.25–0.48`), calibrated by reference percentile.
   - **Before/After Relative Gate:** `UIClip-Paired` / `Calista` relative preference + regression check on deterministic metrics.

## 2. Measurement Contracts
Each metric in `feature-registry-v0.3.json` and `metric-registry.json` carries a formal contract:
- **Formula / Model:** Exact deterministic formula or serialized `.joblib` model ID.
- **Evidence Level:** `Deterministic`, `Level A` (controlled), `Level B` (human task performance), `Level C` (human ratings/preferences), `Level D` (structural/synthetic).
- **Reference Population:** Explicit training domain (`VSGUI10K Web/Desktop/Mobile`, `Innsbruck eCommerce`, `Calista Websites`).
- **Passing Condition & Confidence:** Percentile/threshold + OOD validity bound.
- **Limitations & Actionable Remediation:** Concrete CSS/layout fix + expected directional impact + deterministic post-fix re-verification command.

## 3. Anti-Gaming & Reward Hacking Prevention
Because `ElasticNet` (`AE`) and tree models assign positive weight to features like `cv_colorfulness` and `cv_saliency_entropy`, a naive RL/iterative agent could "game" the score by injecting gaudy colors, artificial noise, or meaningless visual clutter without improving real usability.

**Mandatory Anti-Gaming Guards:**
1. **Non-Compensatory Hard Gates:** Any Tier-1 failure (`overflow_px > 1`, `small_targets > 0`, `blocked_requests > 0`) forces `gate_verdict = "FAIL"` regardless of ML score.
2. **Feature-Bounds & Clutter Guard:** Flag `GAMING_EXCESS_CLUTTER` if `cv_edge_density` or `cv_laplacian_var` spikes above the 95th percentile of `VSGUI10K` (which SHAP proved *slows down* human visual search!).
3. **Color-Noise Guard:** Flag `GAMING_COLOR_SATURATION_SPIKE` if `cv_sat_p90 > 0.95` and `cv_colorfulness > p99` while `cv_whitespace_ratio` drops below `0.15`.
4. **Independent Human / Task-Performance Validation Protocol:** Any iterative agent loop that increases the ML gate score must be periodically audited against:
   - Blind human pairwise preference (`Before` vs `After`), and
   - Objective task-completion / visual-search time (`Level B`),
   confirming real UX improvement rather than Goodhart's Law exploitation.

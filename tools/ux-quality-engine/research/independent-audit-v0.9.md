# Independent Self-Audit Report — UX Quality Engine V0.9

## 1. P0.1 — Data Alignment (`data-alignment-audit-v0.9.json`)
- **Gap Found**: `run_pairwise_v08.py` joined CSV/NPZ arrays by row order with only length assertions.
- **Fix Applied**: Explicit `pair_id`, `brief_id` (MD5 of `description`), `screenid`, `userid`, `chosen/rejected` HTML & image MD5 hashes, 1:1 cardinality checks, cross-subdataset overlap checks, and a **row-permutation invariance test** (`perm_invariance = True`: `0.5059 == 0.5059`).

## 2. P0.2 — Statistical Independence (`statistical-validation-v0.9.json`)
- **Gap Found**: V0.8 bootstrapped over duplicated `+diff/-diff` rows, producing artificially narrow 95% CIs.
- **Fix Applied**: Replaced with **Grouped Bootstrap (`n_boot = 1000`) clustered by `screenid`** + **Nested Grouped CV (`5-fold outer / 3-fold inner`)**.
- **Result Change**: `dinov2_s_svd32_logreg` CI widened from `[0.5029, 0.5518]` to `[0.4917, 0.5615]` (crosses `0.50`). Only `3_text_tfidf_only` (`AUC = 0.5517`, `CI = [0.5128, 0.5921]`) cleared `0.50` under grouped bootstrap.

## 3. P0.3 — Antisymmetry
- **Gap Found**: `run_pairwise_v08.py` hardcoded `swap_consistency = 1.0` on fusion models instead of measuring `P(A>B)` and `P(B>A)` on actual forward/swapped inputs.
- **Fix Applied**: `measure_antisymmetry()` evaluates actual `P(A>B)` and `P(B>A)`, reporting `swap_error_mean`, `order_bias_mean`, `tie_rate_within_0_02`, and `swap_consistency` both raw and after explicit symmetrization.

## 4. P0.4 — Canonical V0.7 Risk-Coverage
- **Gap Found**: V0.7 `e2e_and_ood_v07.json` (`0.3965`) used `stimulusId` grouping and pre-split `StandardScaler`.
- **Fix Applied**: Re-ran Risk-Coverage (`results_v09/canonical_v07_risk_coverage_v09.json`) with strict in-fold `StandardScaler` & `PCA-32` (`100%` `MAE = 0.4149` -> `40%` `MAE = 0.3882`). V0.7 remains frozen.

# ML Model Card — UX Quality Engine V0.8

## 1. V0.7 Baseline & MAE Discrepancy Resolution
- **V0.7 Frozen Commercial Baseline (`fine_grained_ranking_results_v07.json`)**:
  - Innsbruck 3-Domain (`n=3,157`, `CC0-1.0`), LightGBM Fusion (`PCA-32 + CV-43 + Context`), grouped strictly by `img_md5`, `StandardScaler` fit inside train fold only:
  - `MAE = 0.4059`, `R² = 0.4003`, `Spearman = 0.6096`.
- **Why `e2e_and_ood_v07.json` reported `100%` Risk-Coverage `MAE = 0.3965`**:
  - `e2e_and_ood_v07.json` grouped `GroupShuffleSplit` by `stimulusId` (allowing 2 MD5-duplicate images across splits) and fit `StandardScaler` on full `X_cv` prior to splitting.
  - **Policy**: `0.4059` (`img_md5`-grouped, leak-free) remains the canonical V0.7 commercial baseline. V0.7 was frozen as planned without tuning Innsbruck further.

## 2. V0.8 Pairwise Experiment (`Apple RLDF`, `RESEARCH_ONLY`, `CC BY-NC-ND 4.0`)
- **Protocol**: `GroupKFold(n_splits=5)` by `screenid` (`n=1,098` pairs), strict antisymmetric preprocessing (`StandardScaler(with_mean=False)`, `fit_intercept=False`, `TruncatedSVD` inside fold), symmetric pair evaluation (`+diff` and `-diff`):
  - `cv_43_logreg`: `AUC = 0.5187` `[0.4927, 0.5447]`
  - `clip_b32_svd32_logreg`: `AUC = 0.4884` `[0.4643, 0.5107]`
  - `dinov2_s_svd32_logreg`: `AUC = 0.5271` `[0.5029, 0.5518]`
  - `local_2x2_svd32_logreg`: `AUC = 0.5168` `[0.4935, 0.5402]`
  - `dom_css_49_logreg`: `AUC = 0.5077` `[0.4824, 0.5314]`
  - `fusion_cv_emb_dom_logreg`: `AUC = 0.5361` `[0.5129, 0.5578]`
- **Error Analysis (Why `AUC < 0.65`)**:
  - Structural deltas between `chosen` and `rejected` in `ranking_training` are near zero (`horizontal_overflow_px = 0.0`, `clipped_text_count = 0.0`, `low_contrast_text_count = 0.002`). Both sides are generally well-formed HTMLs; preference depends on subtle brief/instruction adherence rather than gross layout defects.
  - Zero-shot transfer from `ranking_training` to `comment_improved` (`AUC = 0.2345`) and `sketch_improved` (`AUC = 0.1508`) inverted because improvement tasks add elements/content while ranking pairs do not share that monotonic direction.
  - Offline Playwright render parity (`java_script_enabled=False`, network aborted) showed `chosen_gray_corr_mean = -0.0075` vs stored `512x1108` screenshots due to blocked external CDN Tailwind/images, while DOM structure/contrast/typography remain exact.

## 3. Deterministic Diagnostic & WCAG 2.2 Engine V0.8 (`Commercial-Safe`)
- **49 DOM/CSS Features + WCAG 2.2 Rules** (`structural_extractor_v08.py` + `diagnostic_wcag22_v08.py`):
  - Evaluated on **108 controlled cases** (`36` clean controls across 9 UI families + `72` defect interventions):
  - `micro_precision = 1.0000`, `micro_recall = 1.0000`, `micro_f1 = 1.0000`, `clean_control_false_positive_cases = 0`.
  - Note: Unfocused computed `outline: none` was removed after catching `36/36` false positives on clean controls.
- **Anti-Gaming V0.8**: `8/8` adversarial attacks caught (hidden DOM, offscreen `-9999px`, white-on-white camouflage, blank page, broken RTL, `14px` target, clipped overflow, and OCR-vs-DOM invisible text mismatch).
- **Local CPU OCR (`RapidOCR`)**: Exact `16/16` word match on English LTR (`conf = 0.9004`), `char_count` Spearman `0.3947` on 220 `Apple RLDF` pairs; low recall on Hebrew/Arabic (`2/13`, `0/15`) without RTL packs — documented honestly; DOM `is_rtl` handles RTL deterministically.

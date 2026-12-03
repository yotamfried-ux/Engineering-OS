# UX Quality Engine V0.8 — Research & Engineering Results

## 1. Executive Summary
V0.8 delivers deterministic DOM/CSS structural intelligence (`49` features), local CPU OCR (`RapidOCR`), WCAG 2.2 AA/AAA calibration across **108 controlled cases** (`Precision = 1.000`, `Recall = 1.000`, `F1 = 1.000`, `0` false positives on `36` clean controls), **8/8** anti-gaming defenses, **60 rendered blind benchmark interfaces** (`20` briefs x `3` variants with screenshots & upgraded `annotator.html`), and a **3/3** closed-loop autonomous improvement pilot (vs `0/3` blind baseline), with **zero LLM calls** during evaluation.

## 2. V0.7 MAE Discrepancy Explained
- Canonical V0.7 (`fine_grained_ranking_results_v07.json`): `MAE = 0.4059`, `R² = 0.4003`, `Spearman = 0.6096` (strict `img_md5` grouping, in-fold `StandardScaler`).
- `e2e_and_ood_v07.json` (`100%` Risk-Coverage `MAE = 0.3965`): grouped by `stimulusId` (allowing 2 MD5 duplicates) and scaled `X_cv` before splitting. V0.7 remains frozen at `0.4059`.

## 3. DOM/CSS Structural Extractor & Render Parity (`Apple RLDF`, `RESEARCH_ONLY`)
- Extracted `49` deterministic DOM/CSS features in isolated Playwright (`java_script_enabled=False`, `service_workers="block"`, `network=abort`) across `1,098` ranking pairs, `152` comment-improved pairs, and `181` sketch-improved pairs (`61.3s` total).
- Render parity (`30` pairs): `chosen_gray_corr_mean = -0.0075` due to blocked external CDN Tailwind/images vs stored `512x1108` screenshots.

## 4. Local CPU OCR Benchmark (`RapidOCR`)
- `220` `Apple RLDF` pairs (`440` screens): `char_count` Spearman `= 0.3947`, `word_count` Spearman `= 0.1929`, `mean_conf = 0.836`.
- Multilingual probe: English LTR `16/16` words (`conf = 0.9004`); Hebrew `2/13` words; Arabic `0/15` words (default EN/ZH PP-OCRv4 lacks RTL packs; DOM `is_rtl` covers RTL reliably).

## 5. Controlled `Apple RLDF` Pairwise Experiment (`RESEARCH_ONLY`)
Strict 5-fold `GroupKFold(screenid)` + antisymmetric scaling (`with_mean=False`, `fit_intercept=False`):
- `cv_43_logreg`: `AUC = 0.5187` `[0.4927, 0.5447]`
- `clip_b32_svd32_logreg`: `AUC = 0.4884`
- `dinov2_s_svd32_logreg`: `AUC = 0.5271`
- `local_2x2_svd32_logreg`: `AUC = 0.5168`
- `dom_css_49_logreg`: `AUC = 0.5077`
- `fusion_cv_emb_dom_logreg`: `AUC = 0.5361` `[0.5129, 0.5578]`
- `subset220_ocr_13_logreg`: `AUC = 0.5456`
- **Root cause for `AUC < 0.65`**: Both `chosen` and `rejected` in `Apple RLDF` have ~0 structural defects (`horizontal_overflow_px = 0.0`, `clipped_text_count = 0.0`, `low_contrast_text_count = 0.002`), and preference reflects subtle brief/instruction adherence rather than layout failure.

## 6. Independent Benchmark Expansion (`60` Interfaces)
- Generated `60` self-contained HTML + PNG renders (`20` briefs x `3` variants across Desktop/Mobile, Light/Dark, EN/HE/AR RTL) in `independent-benchmark/`.
- Upgraded `annotator.html` (bilingual HE/EN, blind shuffle, 5 dimensions, pairwise A/B/Tie, defect tags, confidence/abstain, Before/After, JSON/CSV export, IRR check) + `evaluator-guide.md`. Zero fabricated human labels (`human_ratings: null`).

## 7. Diagnostic Engine (108 Cases), Autonomous Loop & Anti-Gaming
- `diagnostic_wcag22_v08.py`: `108` cases (`36` clean, `72` defects) -> `micro_precision = 1.0`, `micro_recall = 1.0`, `micro_f1 = 1.0`, `0` clean-control false positives.
- `autonomous_loop_v08.py`: UXQE-guided Agent A passed `3/3` tasks (`<=4` iters) vs Blind Agent B `0/3`.
- `anti_gaming_v08.py`: `8/8` adversarial attacks caught (including OCR-vs-DOM invisible text mismatch).

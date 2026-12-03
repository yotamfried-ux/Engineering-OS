# UX Quality Engine V0.9 — Research & Validation Results

## 1. P0 Audit & Methodological Fixes
- **P0.1 Data Alignment (`data-alignment-audit-v0.9.json`)**: Explicit `pair_id`, `brief_id`, `screenid`, HTML/image MD5 hashes, 1:1 cardinality, and permutation invariance (`passed = True`: `0.5059 == 0.5059`).
- **P0.2 Grouped Bootstrap & Nested CV (`statistical-validation-v0.9.json`)**: Grouped by `screenid` (`n_boot = 1000`); `dinov2_s` CI widened to `[0.4917, 0.5615]` (crossing `0.50`).
- **P0.3 Antisymmetry**: Real forward `P(A>B)` and swapped `P(B>A)` measured (`swap_error_mean = 0.0` for antisymmetric linear models).
- **P0.4 Canonical V0.7 Risk-Coverage**: Re-run with in-fold scaling (`100%` `MAE = 0.4149` -> `40%` `0.3882`).

## 2. Render Fidelity (`render-fidelity-report-v0.9.md`)
- `25/25` `Apple RLDF` HTML samples use external `<script>` and `<link>` resources; offline matched-width SSIM is `0.4682` -> **`RENDER_INVALID`**. Self-contained HTML calibrates at `SSIM = 1.0000` (`RENDER_VERIFIED`).

## 3. Semantic Intelligence & Multilingual OCR
- **Semantic (`semantic-intelligence-results-v0.9.json`)**: `3_text_tfidf_only` achieved `AUC = 0.5517` `[0.5128, 0.5921]`, while `brief_to_ui_semantic` scored `0.5176` `[0.4785, 0.5525]`.
- **Multilingual OCR (`multilingual-ocr-results-v0.9.json`)**: With `Tesseract` (`eng+heb+ara` on `D:\uxqe-cache\tessdata`):
  - English: `RapidOCR` `98.08%` (`CER = 0.0029`), `Tesseract` `96.88%` (`CER = 0.0169`)
  - Hebrew: `Tesseract` `86.60%` (`CER = 0.0620`) vs `RapidOCR` `0.0%`
  - Arabic: `Tesseract` `92.86%` (`CER = 0.0549`) vs `RapidOCR` `0.0%`
  - Mixed HE+EN: `40.0%` on both (known BiDi limitation; DOM remains essential).

## 4. Dataset Expansion (`results_v09/expanded_training_v09.json`)
- `UICrit + RICO` (`1,000` screens): separate targets trained (`aesthetics` `MAE = 0.5209`, `usability` `0.5246`, `design_quality` `0.4931`, `R² < 0`).
- `Appsthetics`, `UEyes`, `OwlEye` audited as `ACCESS_BLOCKED` on disk (missing archives/labels or `0 B` `bug-aug.rar`).

## 5. Independent Diagnostics, WCAG 2.2 & Anti-Gaming
- `independent-diagnostic-results-v0.9.json`: `P = 1.0`, `R = 1.0`, `F1 = 1.0`, `CleanFP = 0/10`.
- `wcag-criterion-registry-v0.9.json`: Per-criterion WCAG 2.2 outputs (`MANUAL_REVIEW_REQUIRED` for focus/keyboard).
- `recommendation-validation-v0.9.json`: `10/10` Anti-Gaming attacks caught; zero artificial `alt`/`aria-label`/`h1` patches.

## 6. Independent Benchmark, Fair A/B & n8n Queue
- `60` renders audited (`mean pixel MAE 0.0358–0.0366`, shared HTML skeleton noted); `human_ratings: null`.
- `agent-ab-results-v0.9.json`: Fair A/B harness ready, live LLM execution blocked (`NO_FREE_LOCAL_CODING_LLM_OR_API_BUDGET`).
- n8n Data Table `GpwXAaHbpLKXaR3V` upgraded to `6` rows (`3` snapshots + `3` structured candidate queue entries).

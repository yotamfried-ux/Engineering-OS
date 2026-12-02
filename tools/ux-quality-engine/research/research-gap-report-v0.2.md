# UX Quality Engine — Research Gap Report V0.2

## What Was Proven in V0.2
1. **Objective Performance Modeling Works (Level B):** Using `VSGUI10K` (`9,366` trials, `894` GUIs), deterministic visual/complexity features (`cv_*` + `AIM`) combined with target geometry significantly predict human visual search time (`LightGBM Holdout MAE = 0.4115` vs `Dummy = 0.4480`, `R² = 0.1546`, `Spearman = 0.3858`).
2. **Every Feature Group Contributes (Ablation):** Deterministic CV features (`R² = 0.0776`) outperformed AIM alone (`R² = 0.0620`), and combining target + context + screen features reached `R² = 0.1546`.
3. **Visual Clutter Slows Humans Down (SHAP):** `cv_text_band_count`, `cv_laplacian_var`, `cv_edge_density`, and `m8_0` (feature congestion) are top drivers of longer search times.
4. **JSON Layout Geometry Alone Cannot Predict Subjective Aesthetics (Level C Null Result):** Expanding RICO from 9 icon features to 70+ `semantics` + `grouping` + `iconnet` features still yielded `0` CV lift over `DummyMedian` on UICrit (`n = 573` dev screens).
5. **Non-Commercial Dashboard Task Success Is Predictable (Level A/B):** On Manchester (`CC BY-NC 4.0`), `LightGBM` achieved `0.6809` accuracy (`0.7165` ROC-AUC) vs `0.5474` baseline.

## Remaining Gaps
1. **Innsbruck Web Design Prototypicality (`CC0 1.0`, 3,159 websites):** Harvard Dataverse returned HTTP 403 rate-limit before `ratings.avg.*.txt` and full images completed. Resolving this unlocks pixel-level subjective aesthetics/trust/usability modeling across 3 domains (`eCommerce`, `Universities`, `Banks`).
2. **Raw RICO Screenshots for UICrit:** Needed to test whether pixel-level `cv_*` + `AIM` features unlock aesthetics prediction where JSON bounding boxes failed.
3. **OR-system Screenshot Parity:** `or-baseline-v1.json` stores 6 legacy summary numbers without raw screenshots/DOM, preventing direct inference with the V0.2 CV/AIM pipeline.
4. **n8n Autonomous Discovery Table (`GpwXAaHbpLKXaR3V`):** Workflows `fkdT2O0kdpkUenm6` and `9wxfR8PYP8Ekuy6V` are active with 2 manual successes, but `GpwXAaHbpLKXaR3V` currently contains `0` rows — ingestion/persistence wiring needs verification.
5. **Cross-Platform Calibration:** Mobile search times (`2.96s`) differ systematically from Web (`5.21s`), requiring platform-specific calibration or platform-conditioned training.

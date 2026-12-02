# Actionable Feedback Specification (V0.5)

## 1. Epistemic Distinction (Mandatory)
Every finding emitted by UX Quality Engine MUST declare its epistemic category:
1. **Verified Deterministic Defect (`Deterministic`):** e.g., `overflow_px > 1`, `small_targets > 0` (measured via DOM/Playwright).
2. **Predicted Visual Issue (`Level B/C`):** e.g., elevated visual clutter predicted to slow visual search (`VSGUI10K`) or lower aesthetics (`Innsbruck`).
3. **Diagnostic Hypothesis (`Hypothesis`):** Correlational driver identified via SHAP/Wilcoxon (not causal proof).
4. **Evidence-Backed Recommendation (`Verified`):** Backed by paired designer revisions (`Apple RLDF`: reducing `cv_cc_coverage`, `cv_laplacian_var`, `cv_edge_density`, increasing `cv_h_symmetry`, `p < 0.002`) or deterministic CSS fixes.
5. **Experimental Recommendation (`Experimental`):** Requires A/B or human re-verification.

## 2. Finding JSON Fields (18 Required Fields)
`finding_id`, `quality_dimension`, `screen_state_id`, `component_id`, `selector_or_bbox`, `severity`, `observed_measurement`, `expected_range`, `diagnosis`, `suggested_change`, `alternative_changes`, `evidence_source`, `evidence_level`, `expected_impact`, `confidence`, `constraints`, `retest_instructions`, `regression_checks`.

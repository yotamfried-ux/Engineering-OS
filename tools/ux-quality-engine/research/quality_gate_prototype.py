import os
import json
import numpy as np
import pandas as pd

RES_DIR = os.path.dirname(os.path.abspath(__file__))


def evaluate_quality_gate(
    det_metrics: dict,
    cv_features: dict,
    inns_pipe=None,
    inns_ref_df: pd.DataFrame = None,
    cv_cols: list = None,
    before_cv: dict = None,
    rel_pipe=None,
    ood_threshold_z: float = 2.5,
) -> dict:
    """
    Prototype non-compensatory Quality Gate evaluator returning structured JSON
    conforming to quality-gate-output.schema.json.
    """
    defects = []
    dimensions = {}
    gaming_flags = []

    # --- Tier 1: Deterministic Hard Gates (Non-compensatory) ---
    overflow_px = float(det_metrics.get("overflow_px", 0))
    overflow_els = int(det_metrics.get("overflow_elements", 0))
    small_targets = int(det_metrics.get("small_targets", 0))
    michelson = float(cv_features.get("cv_michelson_contrast", 0.5))

    layout_pass = (overflow_px <= 1.0) and (overflow_els == 0)
    dimensions["layout_deterministic"] = {
        "status": "PASS" if layout_pass else "FAIL",
        "score": overflow_px,
        "required_threshold": 1.0,
        "evidence_level": "Deterministic",
        "reference_population": "WCAG / Viewport Geometry",
        "confidence": "high",
    }
    if not layout_pass:
        defects.append({
            "metric_id": "overflow_px",
            "severity": "critical",
            "current_value": overflow_px,
            "required_value": "<= 1.0 px (and 0 overflow_elements)",
            "location": "viewport_horizontal_bounds",
            "affected_component": "root/layout_container",
            "measured_features": {"overflow_px": overflow_px, "overflow_elements": overflow_els},
            "evidence_source": "Deterministic DOM bounding-box scan (engine.py)",
            "diagnosis": "Content exceeds viewport width, causing horizontal scroll or clipping.",
            "recommended_change": "Apply max-width: 100%, box-sizing: border-box, or responsive flex/grid wrapping.",
            "predicted_impact": "Eliminates horizontal overflow defect (deterministic 100% fix).",
            "confidence": "high",
            "post_fix_verification": "Re-run engine.scan() and assert overflow_px <= 1 and overflow_elements == 0.",
        })

    targets_pass = small_targets == 0
    dimensions["touch_targets_deterministic"] = {
        "status": "PASS" if targets_pass else "FAIL",
        "score": float(small_targets),
        "required_threshold": 0.0,
        "evidence_level": "Deterministic",
        "reference_population": "WCAG 2.5.5 / Apple HIG (44x44 CSS px)",
        "confidence": "high",
    }
    if not targets_pass:
        defects.append({
            "metric_id": "small_targets",
            "severity": "major",
            "current_value": small_targets,
            "required_value": "0 targets < 44x44 CSS px",
            "location": "interactive_controls",
            "affected_component": "button/link/input",
            "measured_features": {"small_targets": small_targets},
            "evidence_source": "Deterministic DOM interactive target scan (engine.py)",
            "diagnosis": f"Found {small_targets} interactive targets smaller than 44x44 CSS px.",
            "recommended_change": "Increase padding or min-width/min-height to at least 44px on interactive controls.",
            "predicted_impact": "Reduces motor-target error rate and satisfies touch-target heuristic.",
            "confidence": "high",
            "post_fix_verification": "Re-run engine.scan() and assert small_targets == 0.",
        })

    contrast_pass = michelson >= 0.20
    dimensions["contrast_proxy_deterministic"] = {
        "status": "PASS" if contrast_pass else "FAIL",
        "score": round(michelson, 4),
        "required_threshold": 0.20,
        "evidence_level": "Deterministic",
        "reference_population": "Pixel Luminance P10-P90 Contrast",
        "confidence": "medium",
    }

    # --- Tier 2: Anti-Gaming Checks ---
    edge_d = float(cv_features.get("cv_edge_density", 0.0))
    sat_p90 = float(cv_features.get("cv_sat_p90", 0.0))
    ws_ratio = float(cv_features.get("cv_whitespace_ratio", 0.5))
    colorfulness = float(cv_features.get("cv_colorfulness", 20.0))
    if edge_d > 0.22:
        gaming_flags.append("GAMING_EXCESS_CLUTTER: edge_density > 0.22 (known to slow human visual search in VSGUI10K)")
    if sat_p90 > 0.95 and colorfulness > 85.0 and ws_ratio < 0.15:
        gaming_flags.append("GAMING_COLOR_SATURATION_SPIKE: extreme saturation/colorfulness with collapsed whitespace")

    # --- Tier 3: OOD & ML Aesthetics Prediction ---
    is_ood = False
    ood_mean_z = 0.0
    abstained_dims = []
    if inns_pipe is not None and inns_ref_df is not None and cv_cols is not None:
        df_row = pd.DataFrame([{c: cv_features.get(c, np.nan) for c in cv_cols}])
        X_sc = inns_pipe.named_steps["sc"].transform(inns_pipe.named_steps["imp"].transform(df_row))
        ood_mean_z = float(np.mean(np.abs(X_sc)))
        is_ood = ood_mean_z > ood_threshold_z
        if is_ood:
            abstained_dims.append("visual_aesthetics_ml")
            dimensions["visual_aesthetics_ml"] = {
                "status": "ABSTAIN",
                "score": None,
                "required_threshold": 0.0,
                "evidence_level": "Level C",
                "reference_population": "Innsbruck eCommerce (n=1,064, CC0-1.0)",
                "confidence": "abstained",
            }
        else:
            pred_ae = float(inns_pipe.predict(df_row)[0])
            dimensions["visual_aesthetics_ml"] = {
                "status": "PASS" if pred_ae >= -0.2 else "FAIL",
                "score": round(pred_ae, 4),
                "required_threshold": -0.2,
                "evidence_level": "Level C",
                "reference_population": "Innsbruck eCommerce (n=1,064, CC0-1.0)",
                "confidence": "medium",
            }

    # --- Before/After Relative Check ---
    before_after = None
    if before_cv is not None and rel_pipe is not None and cv_cols is not None:
        fa = np.array([cv_features.get(c, 0.0) for c in cv_cols], dtype=np.float32)
        fb = np.array([before_cv.get(c, 0.0) for c in cv_cols], dtype=np.float32)
        p_after = float(rel_pipe.predict_proba((fa - fb).reshape(1, -1))[0, 1])
        before_after = {
            "prob_after_better": round(p_after, 4),
            "regression_detected": p_after < 0.45,
            "delta_summary": {
                "delta_colorfulness": round(float(cv_features.get("cv_colorfulness", 0) - before_cv.get("cv_colorfulness", 0)), 3),
                "delta_whitespace": round(float(cv_features.get("cv_whitespace_ratio", 0) - before_cv.get("cv_whitespace_ratio", 0)), 4),
            },
        }

    non_comp_pass = layout_pass and targets_pass and contrast_pass and (len(gaming_flags) == 0)
    if not non_comp_pass:
        verdict = "FAIL"
    elif is_ood:
        verdict = "ABSTAIN_OOD"
    else:
        verdict = "PASS"

    return {
        "schema_version": "0.4.0-research",
        "gate_verdict": verdict,
        "non_compensatory_pass": non_comp_pass,
        "ood_status": {
            "is_ood": is_ood,
            "ood_mean_abs_z": round(ood_mean_z, 4),
            "threshold_z": ood_threshold_z,
            "abstained_dimensions": abstained_dims,
        },
        "dimensions": dimensions,
        "defects": defects,
        "anti_gaming_checks": {
            "gaming_detected": len(gaming_flags) > 0,
            "flags": gaming_flags,
        },
        "before_after": before_after,
    }

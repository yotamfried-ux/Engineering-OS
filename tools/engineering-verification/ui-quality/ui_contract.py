"""Deterministic fixture quality gate; not a subjective aesthetic rating."""
KEYS=("horizontal_overflow","clipped_text","overlaps","small_targets","off_grid","placeholder_text","missing_copy","copy_mismatch","heading_order","visual_hierarchy","primary_action","spacing_tokens","color_tokens","typography_tokens","focus_order","landmarks","interaction_feedback","contrast","broken_assets")
def assess(raw):
    blocked={"status":"BLOCKED","findings":[],"release_authorized":False,"manual_review_required":True}
    if type(raw) is not dict or set(raw)!=set(KEYS)|{"viewport_width","document_width","direction"}:return blocked
    if any(type(raw[k]) is not int or not 0<raw[k]<=100000 for k in ("viewport_width","document_width")):return blocked
    if raw["direction"] not in ("rtl","ltr"):return blocked
    for k in KEYS:
        v=raw[k]
        if type(v) is not list or len(v)>1000 or any(type(x) is not str or not 0<len(x)<=128 for x in v):return blocked
    findings=[k for k in KEYS if raw[k]]
    if raw["direction"]!="rtl":findings.append("direction")
    if raw["document_width"]>raw["viewport_width"]+1 and "horizontal_overflow" not in findings:findings.append("horizontal_overflow")
    return {"status":"FAIL" if findings else "PASS","findings":findings,"release_authorized":False,"manual_review_required":True}

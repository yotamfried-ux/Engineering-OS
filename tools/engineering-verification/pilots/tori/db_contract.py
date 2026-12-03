"""Exact bounded pgTAP control result; no target release verdict."""
def validate(mode,raw,exit_code):
    if mode not in ("clean","leak") or type(raw) is not str or len(raw)>16384 or type(exit_code) is not int or exit_code!=0:
        return "BLOCKED"
    lines=[x.strip() for x in raw.splitlines() if x.strip()]
    if any("# SKIP" in x.upper() or "# TODO" in x.upper() for x in lines):return "BLOCKED"
    rows=[x for x in lines if not x.startswith("#")]
    prefix="ok" if mode=="clean" else "not ok"
    if rows!=["1..2",prefix+" 1 - tenant a sees own only",prefix+" 2 - tenant b sees own only"]:return "BLOCKED"
    if mode=="clean" and len(lines)!=len(rows):return "BLOCKED"
    return "FIXTURE_PASS" if mode=="clean" else "FIXTURE_FAIL"

"""Normalize one-file, three-rule Semgrep fixture reports."""
import hashlib
import json
RULES={"eos-fixture-eval","eos-fixture-shell","eos-fixture-md5"}
def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError("duplicate key")
        result[k]=v
    return result
def normalize(code,raw):
    def error(reason): return {"status":"ERROR","reason":reason,"release_authorized":False}
    if type(code) is not int or code not in (0,1): return error("TOOL_ERROR")
    if type(raw) is not bytes or not 0<len(raw)<=1048576: return error("INVALID_REPORT")
    try:
        obj=json.loads(raw,object_pairs_hook=unique)
        if type(obj) is not dict or type(obj.get("results")) is not list or type(obj.get("errors")) is not list or type(obj.get("paths")) is not dict:
            return error("INVALID_REPORT")
        if obj["errors"]: return error("SCAN_ERRORS")
        paths=obj["paths"]
        if paths.get("scanned")!=["fixture.py"] or paths.get("skipped",[])!=[]: return error("COVERAGE")
        findings=obj["results"]
        for f in findings:
            if type(f) is not dict or type(f.get("check_id")) is not str or f["check_id"] not in RULES or f.get("path")!="fixture.py" or type(f.get("start")) is not dict or type(f["start"].get("line")) is not int or f["start"]["line"]<1:
                return error("INVALID_FINDING")
        if bool(findings)!=(code==1): return error("EXIT_REPORT_MISMATCH")
        return {"status":"FAIL" if findings else "PASS","reason":"FINDINGS" if findings else "NO_FINDINGS_IN_RULESET","rule_ids":sorted({f["check_id"] for f in findings}),"findings":len(findings),"report_sha256":hashlib.sha256(raw).hexdigest(),"release_authorized":False}
    except (ValueError,TypeError,RecursionError): return error("INVALID_REPORT")

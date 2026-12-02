"""Normalize one-file Vitest fixture reports against exact expected test names."""
import hashlib
import json
from pathlib import PurePath
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate key")
        d[k]=v
    return d
def normalize(code,raw,expected):
    def fail(reason,status="ERROR"):
        return {"status":status,"reason":reason,"release_authorized":False}
    if type(code) is not int or code not in (0,1): return fail("TOOL_ERROR")
    if type(raw) is not bytes or not 0<len(raw)<=1048576: return fail("INVALID_REPORT")
    try:
        obj=json.loads(raw,object_pairs_hook=unique)
        if type(obj) is not dict or type(obj.get("testResults")) is not list or type(obj.get("success")) is not bool:
            return fail("INVALID_REPORT")
        rows=obj["testResults"]
        if len(rows)!=1 or type(rows[0]) is not dict or type(rows[0].get("name")) is not str or PurePath(rows[0]["name"]).name!="booking.test.js":
            return fail("TEST_COVERAGE","BLOCKED")
        assertions=rows[0].get("assertionResults")
        if type(assertions) is not list or any(type(a) is not dict or type(a.get("fullName")) is not str or a.get("status") not in ("passed","failed","pending","todo","skipped") for a in assertions):
            return fail("INVALID_REPORT")
        names=[a["fullName"].strip() for a in assertions]
        if len(names)!=len(expected) or set(names)!=set(expected):
            return fail("TEST_COVERAGE","BLOCKED")
        statuses=[a["status"] for a in assertions]
        counts={"numTotalTests":len(statuses),"numPassedTests":statuses.count("passed"),"numFailedTests":statuses.count("failed"),"numPendingTests":statuses.count("pending")+statuses.count("skipped"),"numTodoTests":statuses.count("todo")}
        if any(type(obj.get(k)) is not int or obj[k]!=v for k,v in counts.items()):
            return fail("COUNT_MISMATCH")
        if counts["numPendingTests"] or counts["numTodoTests"]:
            return fail("INCOMPLETE_EXECUTION","BLOCKED")
        failed=[n for n,s in zip(names,statuses) if s=="failed"]
        if bool(failed)!=(code==1) or obj["success"]!=(not failed):
            return fail("EXIT_REPORT_MISMATCH")
        return {"status":"FAIL" if failed else "PASS","reason":"ASSERTION_FAILURE" if failed else "ALL_EXPECTED_TESTS_PASSED","executed":len(names),"failed_tests":failed,"report_sha256":hashlib.sha256(raw).hexdigest(),"release_authorized":False}
    except (ValueError,TypeError,RecursionError): return fail("INVALID_REPORT")

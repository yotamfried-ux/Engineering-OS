"""Normalize one-package fixture report; never authorize release."""
import hashlib
import json
import re

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k]=v
    return d

def normalize(exit_code, raw, expected_package):
    def error(reason):
        return {"status":"ERROR","reason":reason,"release_authorized":False}
    if type(exit_code) is not int or exit_code not in (0,1):
        return error("TOOL_ERROR")
    if type(raw) is not bytes or not 0<len(raw)<=1048576:
        return error("INVALID_REPORT")
    try:
        obj=json.loads(raw,object_pairs_hook=unique)
        if type(obj) is not dict or type(obj.get("results")) is not list:
            return error("INVALID_REPORT")
        rows=obj["results"]
        if len(rows)!=1 or type(rows[0]) is not dict:
            return error("PACKAGE_COVERAGE")
        src=rows[0].get("source")
        packages=rows[0].get("packages")
        if type(src) is not dict or src.get("type")!="lockfile" or not isinstance(src.get("path"),str) or src["path"].split("/")[-1]!="package-lock.json" or type(packages) is not list or len(packages)!=1:
            return error("PACKAGE_COVERAGE")
        row=packages[0]
        if type(row) is not dict or type(row.get("package")) is not dict or any(row["package"].get(k)!=v for k,v in expected_package.items()):
            return error("PACKAGE_COVERAGE")
        vulns=row.get("vulnerabilities")
        if vulns is None:
            vulns=[]
        if type(vulns) is not list or any(type(v) is not dict or type(v.get("id")) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,128}",v["id"]) is None for v in vulns):
            return error("INVALID_REPORT")
        ids=sorted({v["id"] for v in vulns})
        if bool(ids)!=(exit_code==1):
            return error("EXIT_REPORT_MISMATCH")
    except (ValueError,TypeError,RecursionError,AttributeError):
        return error("INVALID_REPORT")
    return {"status":"FAIL" if ids else "PASS","reason":"FINDINGS" if ids else "NO_FINDINGS_IN_CORPUS",
            "packages":1,"advisory_ids":ids,"report_sha256":hashlib.sha256(raw).hexdigest(),"release_authorized":False}

"""Host-side replay of saved native fixture evidence, separate from workload.

Fixed fixture labels are encoded independently of the browser fixture module.
No trust or release authority is conferred on arbitrary reports.
"""
import hashlib
import json
from pathlib import Path
import sys

RULES={"button-name","image-alt","label"}
AXE={"clean":set(),"missing_label":{"label"},"missing_alt":{"image-alt"},
     "missing_button_name":{"button-name"},"multiple":RULES}
DB={"clean":(2,1,"PASS"),"lost_commit":(2,0,"FAIL"),
    "duplicate_write":(2,2,"FAIL"),"submit_error":(0,0,"FAIL")}

def require(condition, code):
    if not condition:
        raise ValueError(code)

def verify(report):
    require(report["status"]=="FIXTURE_VERIFIED" and report["release_authorized"] is False
            and report["target_status"]=="NOT_TESTED","SCOPE")
    require(report["axe"]=="4.11.1" and report["playwright"]=="1.57.0","TOOL_VERSION")
    require(len(report["boundary"])==9 and all(v is True for v in report["boundary"].values()),"BOUNDARY")
    require(set(report["sandbox"])=={"Network namespaces","PID namespaces","Seccomp-BPF sandbox","adequate"}
            and all(v is True for v in report["sandbox"].values()),"SANDBOX")
    a=report["accessibility"]
    require(len(a)==5 and {x["scenario"] for x in a}==set(AXE),"AXE_CASES")
    for item in a:
        raw=item["raw_report"]
        require(hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(",",":")).encode()).hexdigest()
                ==item["raw_sha256"],"RAW_DIGEST")
        require(raw["testEngine"]["name"]=="axe-core" and raw["testEngine"]["version"]=="4.11.1","ENGINE")
        expected=AXE[item["scenario"]]
        categories={k:[v["id"] for v in raw[k]] for k in ("passes","violations","incomplete","inapplicable")}
        require(set(categories["violations"])==expected and len(categories["violations"])==len(expected)
                and set(categories["passes"])==RULES-expected and len(categories["passes"])==len(RULES-expected)
                and not categories["incomplete"] and not categories["inapplicable"],"NATIVE_RULE_RESULTS")
        require(all(len(v["nodes"])==1 and v["impact"] in {"critical","serious","moderate","minor"}
                    for v in raw["violations"]),"NATIVE_NODE_RESULTS")
        normalized=item["result"]
        require(normalized["status"]==("FAIL" if expected else "PASS")
                and normalized["release_authorized"] is False and normalized["manual_review_required"] is True
                and {v["id"] for v in normalized["violations"]}==expected
                and set(normalized["passed_rules"])==RULES-expected,"NORMALIZED_RESULTS")
    d=report["database_journeys"]
    require(len(d)==4 and {x["scenario"] for x in d}==set(DB),"DATABASE_CASES")
    for item in d:
        ui,count,status=DB[item["scenario"]]
        require(item["ui_successes"]==ui and item["independent_db_row_count"]==count
                and item["observed_rows"]==[["fixed-request","Fixture"]]*count
                and item["status"]==status and item["server_stopped"] is True
                and item["persisted_exactly_once"] is (count==1) and item["integrity"]=="ok",
                "DATABASE_OBSERVATION")
    return {"status":"FIXTURE_EVIDENCE_MATCH","raw_axe_cases":5,"database_cases":4,
            "target_status":"NOT_TESTED","release_authorized":False}

if __name__=="__main__":
    source=Path(sys.argv[1])
    raw=source.read_bytes()
    require(0<len(raw)<512*1024,"REPORT_SIZE")
    report=json.loads(raw)
    result=verify(report)
    result["report_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(result,sort_keys=True))

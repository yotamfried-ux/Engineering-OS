"""Read-only Tori pilot planning, pinned to the observed metadata inventory.
This compiler emits obligations, never trusted proof or executable commands.
"""
import hashlib,json
from pathlib import Path
class PlanBlocked(ValueError):pass
EXPECTED="ccf1a14d0e28f142f8f813b52ec66b23e4570c88f6085918a629c05f0cc88213"
TOOLS={
 "U":["Vitest"],"D":["PostgreSQL","pgTAP","schema lint"],
 "I":["local Supabase","independent SQL observer","HTTP contract"],
 "C":["HTTP contract","webhook signature and replay"],
 "E":["Playwright"],"S":["Playwright journeys","independent scenario oracle"],
 "F":["bounded fault injection","independent state observer"],
 "X":["Gitleaks","Semgrep","OSV-Scanner","Trivy","OWASP ZAP passive","tenant access controls"],
 "A":["axe-core","UI quality","visual regression","k6","manual accessibility review"],
 "R":["independent scope review","approved manual or native evidence"]
}
BLOCKERS={
 "source_tree":"Resolve and independently verify full Git tree and exact lock bytes in protected mirror.",
 "signed_scope":"Owner-issued immutable project and scenario scope, approved exclusions and tool policy.",
 "runner":"Qualify isolated target runner G1–G8, separate acquisition and execution, no production egress or secrets.",
 "private_n8n_transport":"Dedicated authenticated submit/poll/collect, no runner shell or Docker access from n8n.",
 "independent_evidence":"Trusted observer/issuer, raw artifacts, immutable bindings, replay protection.",
 "approved_oracle":"Independent scenario-level expectations and defect labels; no reliance on target self-report alone.",
 "cleanup":"Bounded timeout, process/network/database teardown, cancellation and recovery observed."
}
def compile_plan(inventory):
    try:raw=json.dumps(inventory,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    except (TypeError,ValueError,RecursionError) as exc:raise PlanBlocked("INVENTORY_INVALID") from exc
    if hashlib.sha256(raw).hexdigest()!=EXPECTED:raise PlanBlocked("INVENTORY_DRIFT_OR_UNAPPROVED")
    obligations=[];excluded=[]
    for row in inventory["scenarios"]:
        if row["scope"]!="REQUIRED":
            excluded.append(row["id"]);continue
        for layer in row["layers"] or ["R"]:
            obligations.append({"id":row["id"]+":"+layer,"scenario":row["id"],"layer":layer,"priority":row["priority"],"required_tools":TOOLS[layer].copy(),"target_status":"NOT_TESTED","resolution":"SCOPE_OR_LAYER_REVIEW_REQUIRED" if layer=="R" else "TARGET_EVIDENCE_REQUIRED","evidence_required":"fresh target-bound evidence plus independent expected outcome; named tools are candidates, not completed adapter qualification"})
    counts={"scenarios":len(inventory["scenarios"]),"required":len(inventory["scenarios"])-len(excluded),"critical":sum(r["priority"]=="P0" for r in inventory["scenarios"]),"layer_obligations":len(obligations),"excluded_review":len(excluded)}
    return {"schema_version":1,"target":{"repository":inventory["repository"],"commit":inventory["commit"],"tree":inventory["tree"]},"inventory_sha256":EXPECTED,"scope":"PILOT_DRAFT_ONLY","counts":counts,"obligations":obligations,"excluded_review":excluded,"blockers":BLOCKERS.copy(),"readiness":"BLOCKED","decision":"NO_GO","execution_authorized":False,"release_authorized":False,"runtime_ai":False}
if __name__=="__main__":
    inventory=json.loads(Path(__file__).with_name("source-inventory.json").read_text())
    print(json.dumps(compile_plan(inventory),sort_keys=True,ensure_ascii=False))

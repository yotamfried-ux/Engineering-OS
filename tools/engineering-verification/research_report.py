"""Historical fixture observations bound to an immutable research plan.

Only trusted service code may supply expected execution bindings and keyrings.
Neither this module nor the report authorizes execution or deployment.
"""
import hashlib
import json
import re
from collections.abc import Collection, Mapping

from evidence_attestation import EvidenceLedger, verify_fixture_evidence
from plan_store import PlanStore
from processing_contract.bundle import ADAPTER_ID as MEDIA_FIXTURE

_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_DIGEST = re.compile(r"[0-9a-f]{64}")


class ReportBlocked(ValueError):
    """A stable denial for unavailable or inconsistent report context."""


def _plan(store, tenant, request_id):
    plan = store.get(tenant, request_id)
    if plan is None:
        raise ReportBlocked("PLAN_NOT_FOUND")
    try:
        document = json.loads(plan.payload)
        checks = document["checks"]
        target = document["target"]
        if (type(target) is not dict or set(target) != {"repository","commit","tree"}
                or not all(type(x) is str for x in target.values())
                or type(document["policy_sha256"]) is not str
                or not _DIGEST.fullmatch(document["policy_sha256"])
                or type(checks) is not list or not 1 <= len(checks) <= 8192):
            raise ValueError()
        indexed = {}
        for check in checks:
            if (type(check) is not dict or type(check.get("plan_check_id")) is not str
                    or check["plan_check_id"] in indexed or check["status"] != "NOT_TESTED"
                    or check["mode"] not in ("native","manual","external")
                    or type(check["critical"]) is not bool
                    or type(check["required_evidence"]) is not list
                    or not check["required_evidence"]
                    or not all(type(x) is str for x in check["required_evidence"])):
                raise ValueError()
            indexed[check["plan_check_id"]] = check
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise ReportBlocked("INVALID_REPORT_PLAN") from exc
    return plan, document, indexed


def _bound(plan, document, checks, tenant, expected):
    if type(expected) is not dict or type(expected.get("check_id")) is not str:
        raise ReportBlocked("PLAN_BINDING_MISMATCH")
    check = checks.get(expected["check_id"])
    target = document["target"]
    bindings = {"tenant":tenant, "plan_sha256":plan.sha256,
                "policy_sha256":document["policy_sha256"],"repository":target["repository"],
                "commit_sha":target["commit"],"tree_sha":target["tree"]}
    if (any(expected.get(k) != v for k,v in bindings.items())
            or check is None or check["mode"] != "native"
            or check.get("adapter") not in ("python-syntax", "browser-axe-db", MEDIA_FIXTURE)
            or expected.get("adapter_id") != check.get("adapter")
            or expected.get("adapter_sha256") != check.get("adapter_sha256")):
        raise ReportBlocked("PLAN_BINDING_MISMATCH")
    return check


def accept_fixture(store: PlanStore, ledger: EvidenceLedger, tenant: str, request_id: str,
                   expected: dict, payload: bytes, signature: bytes, artifact: bytes,
                   public_keys: Mapping[str, bytes], revoked: Collection[tuple[str,str]], *,
                   now: int) -> dict:
    """Verify fixture evidence against stored plan and trusted caller bindings."""
    plan, document, checks = _plan(store, tenant, request_id)
    _bound(plan, document, checks, tenant, expected)
    return verify_fixture_evidence(payload, signature, artifact, expected, public_keys,
                                  revoked, ledger, now=now, request_id=request_id)


def build_report(store: PlanStore, ledger: EvidenceLedger, tenant: str,
                 request_id: str, run_id: str) -> dict:
    """Return a deterministic, fail-closed report for one historical fixture run."""
    if type(run_id) is not str or not _ID.fullmatch(run_id):
        raise ReportBlocked("INVALID_RUN_ID")
    plan, document, checks = _plan(store, tenant, request_id)
    observations = ledger.observations(tenant, run_id, plan.sha256, request_id=request_id)
    by_check = {key: [] for key in checks}
    for observation in observations:
        binding = observation["binding"]
        _bound(plan, document, checks, tenant, binding)
        by_check[binding["check_id"]].append({
            "status":observation["status"],"attempt_id":binding["attempt_id"],
            "adapter_id":binding["adapter_id"],
            "job_id":binding["job_id"],"issuer":binding["issuer"],
            "tool_version":binding["tool_version"],"tool_sha256":binding["tool_sha256"],
            "source_sha256":binding["source_sha256"],"environment_sha256":binding["environment_sha256"],
            "receipt_id":observation["receipt_id"],"receipt_sha256":observation["receipt_sha256"],
            "artifact_sha256":observation["artifact_sha256"],"finished_at":observation["finished_at"],
            "exit_code":observation["exit_code"],
            "scope":"FIXTURE_ONLY",
            "action":("Historical media fixture evidence was rechecked; this is not target video validation."
                      if binding["adapter_id"]==MEDIA_FIXTURE else
                      "Historical browser, accessibility and database fixture controls matched; qualify target execution separately."
                      if binding["adapter_id"]=="browser-axe-db" else
                      "Inspect the syntax fixture and reproduce the compiler failure; target not tested."
                      if observation["status"]=="FIXTURE_FAIL" else
                      "Fixture compilation succeeded; qualify target execution separately.")})
    rows = [{"check_id":key,"mode":check["mode"],"critical":check["critical"],
             "required_evidence":check["required_evidence"],"target_status":"NOT_TESTED",
             "observations":by_check[key],
             "next_action":("Obtain independent manual or external evidence."
                            if check["mode"] != "native" else
                            "Execute the exact target only on a qualified, authorized runner.")}
            for key, check in sorted(checks.items())]
    return {"schema_version":1,"tenant":tenant,"request_id":request_id,"run_id":run_id,
            "target":document["target"],"plan_sha256":plan.sha256,
            "policy_sha256":document["policy_sha256"],"decision":"NO_GO",
            "execution_authorized":False,"release_authorized":False,
            "scope":"HISTORICAL_RESEARCH_FIXTURE_ONLY",
            "counts":{"required_checks":len(rows),"target_not_tested":len(rows),
                      "fixture_observations":len(observations),
                      "fixture_pass":sum(x["status"]=="FIXTURE_PASS" for x in observations),
                      "fixture_fail":sum(x["status"]=="FIXTURE_FAIL" for x in observations)},
            "checks":rows,
            "limitations":["No target check was qualified by fixture observations.",
                           "Historical local records are not fresh authorization or release evidence.",
                           "Independent production issuer custody and runner admission remain open."]}

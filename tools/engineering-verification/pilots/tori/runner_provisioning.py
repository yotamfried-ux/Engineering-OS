"""Reconcile read-only service, maintenance and n8n observations for the Tori pilot."""

import json
from pathlib import Path
import re
import sys


SERVICE = "engineering-verification-research-runner"
CATEGORY = "owner_security_admin_deploy"
REGISTRATION_SCOPE = "service:register"
WORKFLOWS = {"XgVxKDgFWFw2nGBp", "swzupJIZzUaRP7AX", "L3DJsQVdnPKhTwXg"}
ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}")


def _require(condition):
    if not condition:
        raise ValueError("INVALID_PROVISIONING_OBSERVATIONS")


def assess(snapshot):
    """Classify provisioning prerequisites without issuing a grant or dispatch decision."""
    _require(type(snapshot) is dict and snapshot.keys() == {
        "service_registry", "capability_registry", "authorization", "workflows", "pending_approvals"
    })
    registry = snapshot["service_registry"]
    contracts = snapshot["capability_registry"]
    authorization = snapshot["authorization"]
    workflows = snapshot["workflows"]
    _require(all(type(item) is dict for item in (registry, contracts, authorization)))
    _require(registry.keys() == {"operation_id", "services", "deployable"}
             and contracts.keys() == {"operation_id", "tools", "registration_tools"}
             and authorization.keys() == {"category", "resource", "scope", "missing_scopes",
                                          "has_active_grant", "auto_grant_eligible", "policy_reason"})
    _require(authorization["category"] == CATEGORY and authorization["resource"] == SERVICE
             and authorization["scope"] == REGISTRATION_SCOPE
             and type(authorization["has_active_grant"]) is bool
             and type(authorization["auto_grant_eligible"]) is bool
             and type(authorization["policy_reason"]) is str)
    for names in (registry["services"], registry["deployable"], contracts["registration_tools"],
                  authorization["missing_scopes"]):
        _require(type(names) is list and len(names) <= 256
                 and all(type(name) is str and ID.fullmatch(name) for name in names)
                 and len(set(names)) == len(names))
    _require(all(type(item["operation_id"]) is str and ID.fullmatch(item["operation_id"])
                 for item in (registry, contracts)) and set(registry["deployable"]) <= set(registry["services"])
             and type(contracts["tools"]) is int and contracts["tools"] >= len(contracts["registration_tools"]))
    _require(type(snapshot["pending_approvals"]) is int and snapshot["pending_approvals"] >= 0
             and type(workflows) is list and 3 <= len(workflows) <= 200)
    _require(all(type(workflow) is dict and workflow.keys() == {"id", "active"}
                 and type(workflow["id"]) is str and ID.fullmatch(workflow["id"])
                 and type(workflow["active"]) is bool for workflow in workflows))
    ids = {workflow["id"] for workflow in workflows}
    _require(len(ids) == len(workflows) and WORKFLOWS <= ids)

    registered = SERVICE in registry["services"]
    deployment_supported = SERVICE in registry["deployable"]
    approval_required = authorization["policy_reason"] == "OWNER_APPROVAL_REQUIRED_FOR_CATEGORY"
    blockers = []
    if not registered:
        blockers.append("DEDICATED_RUNNER_NOT_REGISTERED")
        if not contracts["registration_tools"]:
            blockers.append("NO_MAINTENANCE_REGISTRATION_OPERATION")
        if (REGISTRATION_SCOPE in authorization["missing_scopes"] or not authorization["has_active_grant"]
                or approval_required):
            blockers.append("OWNER_REGISTRATION_AUTHORIZATION_REQUIRED")
    if not deployment_supported:
        blockers.append("DEDICATED_RUNNER_NOT_DEPLOYABLE_VIA_MAINTENANCE")
    if any(workflow["active"] for workflow in workflows):
        blockers.append("RESEARCH_WORKFLOW_ACTIVE")
    return {
        "schema_version": 1, "service": SERVICE, "service_registered": registered,
        "eligible_for_maintenance_deployment": deployment_supported,
        "maintenance_registration_operations": sorted(contracts["registration_tools"]),
        "registered_services": len(registry["services"]), "deployable_services": len(registry["deployable"]),
        "owner_policy_reason": authorization["policy_reason"], "registration_scope": REGISTRATION_SCOPE,
        "registration_scope_missing": REGISTRATION_SCOPE in authorization["missing_scopes"],
        "active_grant": authorization["has_active_grant"], "auto_grant_eligible": authorization["auto_grant_eligible"],
        "pending_owner_approvals": snapshot["pending_approvals"],
        "observed_research_workflows": len(workflows), "active_research_workflows": sum(w["active"] for w in workflows),
        "service_registry_operation_id": registry["operation_id"], "capability_registry_operation_id": contracts["operation_id"],
        "blockers": blockers, "status": "BLOCKED" if blockers else "REGISTRY_PRESENT_QUALIFICATION_REQUIRED",
        "decision": "NO_GO", "target_execution_authorized": False, "release_authorized": False,
    }


if __name__ == "__main__":
    source = Path(sys.argv[1])
    with source.open("rb") as stream:
        data = stream.read(64 * 1024 + 1)
    _require(len(data) <= 64 * 1024)
    print(json.dumps(assess(json.loads(data)), sort_keys=True))

"""Audit exactly the inactive evidence intake snapshot, not a target execution."""
import json
import unittest
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICY = json.loads((HERE / "workflow-boundary-policy.json").read_text())
SNAPSHOT = json.loads((HERE / "../../evidence/v1.0-hardened-profile-intake-n8n-snapshot.json").read_text())
ALLOWED = {"manualTrigger", "httpRequest", "code", "crypto"}
PREFIX = "n8n-nodes-base."


def validate(snapshot):
    if (snapshot["workflow_id"] != POLICY["workflow_id"]
            or snapshot["version_id"] != POLICY["version_id"]
            or snapshot["active"] is not False):
        raise ValueError("WORKFLOW_IDENTITY")
    config = snapshot["settings"]
    if (config.get("callerPolicy") != "none"
            or config.get("executionTimeout") != 90
            or config.get("saveExecutionProgress") is not False):
        raise ValueError("RUN_BOUNDARY")
    indexed = {}
    reads = {}
    for node in snapshot["nodes"]:
        name, kind = node["name"], node["type"].removeprefix(PREFIX)
        if (name in indexed or kind not in ALLOWED
                or not node["type"].startswith(PREFIX)
                or node.get("credentials") or node.get("disabled")
                or node.get("webhookId")):
            raise ValueError("NODE_NOT_ADMITTED")
        indexed[name] = kind
        if kind == "httpRequest":
            p = node["parameters"]
            opts = p["options"]
            if (p.get("method") != "GET" or p.get("authentication", "none") != "none"
                    or p.get("sendHeaders") or p.get("sendBody") or p.get("sendQuery")
                    or opts.get("timeout") != 10000
                    or opts["redirect"]["redirect"]["followRedirects"] is not False
                    or opts["response"]["response"].get("responseFormat") != "file"
                    or opts.get("pagination")):
                raise ValueError("READ_BOUNDARY")
            reads[name] = p["url"]
    order = POLICY["ordered_nodes"]
    if set(indexed) != set(order) or len(indexed) != len(order):
        raise ValueError("NODE_INVENTORY")
    if reads != POLICY["allowed_reads"] or len(reads) != 6:
        raise ValueError("SOURCE_IDENTITY")
    if [k for k,v in indexed.items() if v=="manualTrigger"] != [order[0]]:
        raise ValueError("TRIGGER_BOUNDARY")
    expected = {a: {"main": [[{"node":b,"type":"main","index":0}]]} for a,b in zip(order,order[1:])}
    if snapshot["connections"] != expected:
        raise ValueError("TOPOLOGY_DRIFT")
    return {"nodes":len(indexed),"fixed_reads":len(reads),"manual_only":True}


class BoundaryTests(unittest.TestCase):
    def test_verified_snapshot(self):
        self.assertEqual(validate(SNAPSHOT),{"nodes":24,"fixed_reads":6,"manual_only":True})

    def test_unsafe_mutations_are_rejected(self):
        def req(s):
            return next(x["parameters"] for x in s["nodes"] if x["type"].endswith(".httpRequest"))
        controls = [
            lambda s: s.update(active=True),
            lambda s: s.update(version_id="unapproved"),
            lambda s: s["settings"].update(callerPolicy="any"),
            lambda s: s["settings"].pop("executionTimeout"),
            lambda s: s["nodes"][0].update(type="n8n-nodes-base.webhook"),
            lambda s: s["nodes"][1].update(credentials={"example":{"id":"fake"}}),
            lambda s: req(s).update(method="POST"),
            lambda s: req(s).update(url="https://fixture.invalid/not-admitted"),
            lambda s: req(s)["options"]["redirect"]["redirect"].update(followRedirects=True),
            lambda s: s["connections"].pop(POLICY["ordered_nodes"][0]),
        ]
        for index, change in enumerate(controls):
            with self.subTest(control=index):
                s = deepcopy(SNAPSHOT)
                change(s)
                with self.assertRaises(ValueError):
                    validate(s)


if __name__ == "__main__":
    print(json.dumps(validate(SNAPSHOT),sort_keys=True))
    unittest.main(verbosity=2)

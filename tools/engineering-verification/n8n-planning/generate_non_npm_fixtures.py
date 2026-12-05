"""Generate disposable n8n CLI fixtures from real Git objects, with no live HTTP nodes."""

import argparse
import base64
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


CANDIDATE = Path(__file__).with_name("autonomous-repository-lane-non-npm.candidate.workflow.json")
PACKAGE_LOCK = {
    "lockfileVersion": 3,
    "packages": {
        "": {"dependencies": {"example": "1.2.3"}},
        "node_modules/example": {
            "version": "1.2.3",
            "resolved": "https://registry.npmjs.org/example/-/example-1.2.3.tgz",
        },
    },
}
FIXTURES = {
    "pythonpin": {"requirements.txt": "example>=1\n"},
    "badblob": {"requirements.txt": "example>=1\n"},
    "migrations": {
        "supabase/migrations/001_one.sql": "-- first\n",
        "supabase/migrations/001_two.sql": "-- second\n",
    },
    "unsupported": {"README.md": "fixture without a known static surface\n"},
    "npmcontrol": {
        "package.json": json.dumps({"dependencies": {"example": "1.2.3"}}),
        "package-lock.json": json.dumps(PACKAGE_LOCK),
    },
}
GIT_DATE = "2026-01-01T00:00:00Z"


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args],
        env={**os.environ, "GIT_AUTHOR_DATE": GIT_DATE, "GIT_COMMITTER_DATE": GIT_DATE},
    )


def fixture_objects(repo, label, files):
    git(repo, "init", "--quiet", "--object-format=sha1")
    for relative, content in files.items():
        file = repo / relative
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(content, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=Verification Fixture", "-c",
        "user.email=fixture@example.invalid", "commit", "-qm", label)
    commit = git(repo, "rev-parse", "HEAD").decode().strip()
    tree = git(repo, "rev-parse", "HEAD^{tree}").decode().strip()
    inventory, objects = [], {}
    for row in git(repo, "ls-tree", "-rzlt", "HEAD").decode().rstrip("\0").split("\0"):
        metadata, path = row.split("\t", 1)
        mode, kind, sha, size = metadata.split()
        item = {"mode": mode, "type": kind, "sha": sha, "path": path}
        if kind == "blob":
            raw = git(repo, "cat-file", "blob", sha)
            item["size"] = int(size)
            content = b"example>=2\n" if label == "badblob" else raw
            objects[sha] = {
                "sha": sha,
                "size": len(raw),
                "encoding": "base64",
                "content": base64.b64encode(content).decode(),
            }
        inventory.append(item)
    return commit, tree, inventory, objects


def fixture_workflow(base, label, commit, tree, inventory, objects):
    graph = copy.deepcopy(base)
    graph.pop("versionId", None)
    graph.update(id=label, name=f"Offline verification fixture {label}", pinData={})
    graph["settings"]["availableInMCP"] = False
    nodes = {node["name"]: node for node in graph["nodes"]}
    trigger = nodes["Repository request"]
    trigger.update(type="n8n-nodes-base.manualTrigger", typeVersion=1, parameters={})
    trigger.pop("webhookId", None)

    admission = nodes["Admit repository"]["parameters"]["jsCode"]
    approved = json.dumps([{"repository": "fixture/offline", "commit": commit, "tree": tree}])
    admission, changes = re.subn(r"const approved = \[[^\n]+\];", f"const approved = {approved};", admission)
    assert changes == 1 and admission.count("const body = $input.first().json.body;") == 1
    nodes["Admit repository"]["parameters"]["jsCode"] = admission.replace(
        "const body = $input.first().json.body;", 'const body = {repository: "fixture/offline"};'
    )

    commit_response = {"statusCode": 200, "body": {"sha": commit, "commit": {"tree": {"sha": tree}}}}
    tree_response = {"statusCode": 200, "body": {"sha": tree, "tree": inventory, "truncated": False}}
    osv_response = {"statusCode": 200, "body": {"results": [
        {"vulns": [{"id": "GHSA-35jh-r3h4-6jhm", "modified": "2025-01-01"}]}, {}
    ]}}
    scripts = {
        "Fetch exact commit": f"return [{{json:{json.dumps(commit_response)}}}];",
        "Fetch exact tree": f"return [{{json:{json.dumps(tree_response)}}}];",
        "Fetch planned manifest blobs": (
            f"const objects = {json.dumps(objects)}; "
            "return $input.all().map(({json}) => ({json:{statusCode:200, body:objects[json.sha]}}));"
        ),
        "Query live OSV advisories": (
            f"return [{{json:{json.dumps(osv_response)}}}];" if label == "npmcontrol"
            else 'throw Error("Unexpected advisory query for a non-npm fixture");'
        ),
    }
    for name, script in scripts.items():
        nodes[name].update(type="n8n-nodes-base.code", typeVersion=2, parameters={"jsCode": script})
    assert all(node["type"] != "n8n-nodes-base.httpRequest" for node in graph["nodes"])
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    base = json.loads(CANDIDATE.read_text(encoding="utf-8"))
    for label, files in FIXTURES.items():
        with tempfile.TemporaryDirectory() as temp:
            graph = fixture_workflow(base, label, *fixture_objects(Path(temp), label, files))
        (args.output_dir / f"{label}.json").write_text(json.dumps(graph) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

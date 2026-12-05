"""Cross-check reported candidate-root counts using a native Git ls-tree -rz listing."""
from collections import Counter
import json
from pathlib import Path, PurePosixPath
import sys


def verify(data, raw):
    paths = raw.decode("utf-8").rstrip("\0").split("\0") if raw else []
    if len(paths) != len(set(paths)) or data["counts"]["tracked"] != len(paths):
        raise ValueError("TRACKED_DENOMINATOR_MISMATCH")
    roots = {r["root"]: r for r in data["components"]}
    if len(data["components"]) != len(roots):
        raise ValueError("DUPLICATE_COMPONENT_ROOT")
    excluded_markers = {"node_modules","vendor","dist","build",".venv","venv","__pycache__"}
    by_root, ignored, unclassified = Counter(), Counter(), 0
    for path in paths:
        dirparts = PurePosixPath(path).parts[:-1]
        excluded = next((p for p in dirparts if p in excluded_markers), None)
        if excluded:
            ignored[excluded] += 1
            continue
        possible = [root for root in roots if root == "." or path.startswith(root + "/")]
        if not possible:
            unclassified += 1
        else:
            root = max(possible, key=lambda r: 0 if r == "." else len(r))
            by_root[root] += 1
    for root, record in roots.items():
        if by_root[root] != record["tracked_files"]:
            raise ValueError("COMPONENT_COUNT_MISMATCH")
        if any(marker["path"] not in paths for marker in record["markers"]):
            raise ValueError("MARKER_NOT_TRACKED")
    if data["counts"]["assigned"] != sum(by_root.values()) or data["counts"]["unclassified"] != unclassified:
        raise ValueError("ASSIGNMENT_DENOMINATOR_MISMATCH")
    if data["counts"]["excluded"] != sum(ignored.values()) or dict(ignored) != {
        i["marker"]:i["files"] for i in data["excluded_by_marker"]
    }:
        raise ValueError("EXCLUDED_DENOMINATOR_MISMATCH")
    return {"tracked":len(paths), "assigned":sum(by_root.values()), "excluded":sum(ignored.values()),
            "unclassified":unclassified, "component_counts":dict(sorted(by_root.items())),
            "verified_scope":"path assignment and sample marker existence, not component completeness"}


if __name__ == "__main__":
    report, listing = map(Path, sys.argv[1:])
    print(json.dumps(verify(json.loads(report.read_text()), listing.read_bytes()), sort_keys=True))

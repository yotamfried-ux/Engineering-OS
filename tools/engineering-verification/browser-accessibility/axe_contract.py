"""Normalize a bounded axe-core fixture rule profile, never a WCAG verdict."""
RULES=("button-name","image-alt","label")
CATEGORIES=("passes","violations","incomplete","inapplicable")
IMPACTS={"minor","moderate","serious","critical"}

def classify(raw):
    def error():
        return {"status":"ERROR","release_authorized":False}
    if type(raw) is not dict or type(raw.get("testEngine")) is not dict:
        return error()
    if raw["testEngine"].get("name")!="axe-core" or raw["testEngine"].get("version")!="4.11.1":
        return error()
    seen=set()
    groups={k:[] for k in CATEGORIES}
    for category in CATEGORIES:
        rows=raw.get(category)
        if type(rows) is not list or len(rows)>len(RULES):
            return error()
        for row in rows:
            if type(row) is not dict or type(row.get("id")) is not str:
                return error()
            rule=row["id"]
            nodes=row.get("nodes")
            if rule not in RULES or rule in seen or type(nodes) is not list or len(nodes)>1000:
                return error()
            if category!="inapplicable" and not nodes:
                return error()
            if any(type(n) is not dict or type(n.get("target")) is not list or not n["target"] for n in nodes):
                return error()
            impact=row.get("impact")
            if category=="violations" and (type(impact) is not str or impact not in IMPACTS):
                return error()
            seen.add(rule)
            groups[category].append({"id":rule,"impact":impact if category=="violations" else None,"nodes":len(nodes)})
    missing=sorted(set(RULES)-seen)
    status=("FAIL" if groups["violations"] else "BLOCKED" if missing or groups["incomplete"] or groups["inapplicable"] else "PASS")
    return {"status":status,"release_authorized":False,"rules":list(RULES),
            "violations":sorted(groups["violations"],key=lambda x:x["id"]),
            "passed_rules":sorted(x["id"] for x in groups["passes"]),
            "incomplete_rules":sorted(x["id"] for x in groups["incomplete"]),
            "inapplicable_rules":sorted(x["id"] for x in groups["inapplicable"]),
            "missing_rules":missing,"manual_review_required":True}

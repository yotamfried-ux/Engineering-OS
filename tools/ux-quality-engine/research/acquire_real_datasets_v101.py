"""
UX Quality Engine V1.0.1 — Real Dataset License Audit & Commercial Sample Acquisition.

Audits WiserUI-Bench & UIJudgeBench licenses directly from GitHub,
and acquires real samples from Mind2Web (CC-BY-4.0, COMMERCIAL_ELIGIBLE) and
W3C ACT Rules (W3C, COMMERCIAL_ELIGIBLE) into persistent Parquet.
"""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v10"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from structural_extractor_v08 import IsolatedStructuralExtractor
from wcag_criterion_engine_v09 import WCAG_EVAL_JS, evaluate_wcag22_criteria


def fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "UXQE-Real-Acquirer/1.0.1"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def inspect_github_license(repo: str) -> Dict[str, Any]:
    try:
        data = fetch_json(f"https://api.github.com/repos/{repo}/license")
        content_b64 = data.get("content", "")
        text = base64.b64decode(content_b64).decode("utf-8", errors="replace")[:300] if content_b64 else ""
        spdx = (data.get("license") or {}).get("spdx_id", "UNKNOWN")
        return {"repo": repo, "spdx": spdx, "snippet": text.strip().splitlines()[0] if text else ""}
    except Exception as e:
        return {"repo": repo, "error": str(e)}


def main():
    t0 = time.time()
    lic_checks = {
        "wiserui_bench": inspect_github_license("jeochris/wiserui-bench"),
        "uijudge_bench": inspect_github_license("gojiplus/uijudge-bench"),
    }

    # Acquire Mind2Web (CC-BY-4.0, COMMERCIAL_ELIGIBLE) task metadata + action counts (20 tasks across 2 small batches)
    m2w_rows: List[Dict[str, Any]] = []
    try:
        for off in (0, 10):
            resp = fetch_json(f"https://datasets-server.huggingface.co/rows?dataset=osunlp%2FMind2Web&config=default&split=train&offset={off}&length=10")
            for idx, item in enumerate(resp.get("rows", [])):
                row = item.get("row", {})
                actions = row.get("actions") or []
                m2w_rows.append({
                    "annotation_id": str(row.get("annotation_id", off + idx)),
                    "website": str(row.get("website", "")),
                    "domain": str(row.get("domain", "")),
                    "subdomain": str(row.get("subdomain", "")),
                    "task_len_chars": len(str(row.get("confirmed_task", ""))),
                    "n_actions": len(actions) if isinstance(actions, list) else 0,
                    "license_tier": "COMMERCIAL_ELIGIBLE",
                    "label_type": "OBSERVED_USER_OUTCOME",
                })
    except Exception as e:
        print("Mind2Web err:", e)

    m2w_pq = RES_DIR / "mind2web_tasks_v101.parquet"
    if m2w_rows:
        pd.DataFrame(m2w_rows).to_parquet(m2w_pq, compression="snappy", index=False)

    # Acquire W3C ACT Rules real HTML examples from w3c/wcag-act-rules (W3C license, COMMERCIAL_ELIGIBLE)
    act_samples: List[Dict[str, Any]] = []
    try:
        rules_list = fetch_json("https://api.github.com/repos/w3c/wcag-act-rules/contents/content/rules")
        with IsolatedStructuralExtractor(1280, 800) as ext:
            for item in (rules_list if isinstance(rules_list, list) else [])[:15]:
                if not item.get("download_url"):
                    continue
                req = urllib.request.Request(item["download_url"], headers={"User-Agent": "UXQE-ACT/1.0"})
                with urllib.request.urlopen(req, timeout=12) as r:
                    md = r.read().decode("utf-8", errors="replace")
                # Extract ```html ... ``` code blocks from official W3C ACT rule testcases
                import re
                blocks = re.findall(r"```html\s*(.*?)```", md, flags=re.S | re.I)
                for b_i, html_snip in enumerate(blocks[:2]):
                    if "<" not in html_snip:
                        continue
                    sha = hashlib.sha256(html_snip.encode("utf-8", errors="replace")).hexdigest()
                    ext._page.set_content(html_snip, wait_until="domcontentloaded")
                    m = ext.extract_html(html_snip)
                    raw_wcag = ext._page.evaluate(WCAG_EVAL_JS)
                    ev = evaluate_wcag22_criteria(raw_wcag)
                    act_samples.append({
                        "rule_file": item["name"],
                        "block_idx": b_i,
                        "html_sha256": sha,
                        "license_tier": "COMMERCIAL_ELIGIBLE",
                        "label_type": "DETERMINISTIC_VERIFIED",
                        "overall_wcag_status": ev["overall_status"],
                        **m,
                    })
    except Exception as e:
        print("W3C ACT err:", e)

    act_pq = RES_DIR / "w3c_act_examples_v101.parquet"
    if act_samples:
        pd.DataFrame(act_samples).to_parquet(act_pq, compression="snappy", index=False)

    out = {
        "schema_version": "1.0.1",
        "license_inspections": lic_checks,
        "mind2web_tasks_acquired": len(m2w_rows),
        "mind2web_parquet": str(m2w_pq) if m2w_rows else None,
        "w3c_act_html_examples_acquired": len(act_samples),
        "w3c_act_parquet": str(act_pq) if act_samples else None,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    (RES_DIR / "real_datasets_v101.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Real Datasets V1.0.1:", json.dumps({k: v for k, v in out.items() if k != "license_inspections"}, indent=2))
    print("License inspections:", lic_checks)


if __name__ == "__main__":
    main()

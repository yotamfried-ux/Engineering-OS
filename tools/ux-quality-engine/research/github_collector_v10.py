"""
UX Quality Engine V1.0.1 — GitHub Historical UI-Fix Collector (Read-Only).

Queries permissive open-source repositories (MIT/Apache-2.0) for UI/a11y/responsive fix commits/PRs,
explicitly separating functional verifiable fixes from aesthetic changes and human preferences.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v10"
RES_DIR.mkdir(parents=True, exist_ok=True)


def classify_pr_change(title: str) -> str:
    low = (title or "").lower()
    if any(k in low for k in ("a11y", "aria", "contrast", "wcag", "overflow", "clip", "focus", "keyboard", "rtl")):
        return "functional_verifiable_fix"
    if any(k in low for k in ("spacing", "color", "theme", "font", "style", "polish")):
        return "aesthetic_change"
    return "unclassified_ui_change"


def collect_sample_ui_fixes(repos: List[str] | None = None, limit: int = 15) -> Dict[str, Any]:
    repos = repos or ["shadcn-ui/ui", "tailwindlabs/headlessui", "radix-ui/primitives"]
    records: List[Dict[str, Any]] = []
    for repo in repos:
        url = f"https://api.github.com/repos/{repo}/pulls?state=closed&per_page={limit}"
        req = urllib.request.Request(url, headers={"User-Agent": "UXQE-GitHub-Collector/1.0.1"})
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                prs = json.loads(r.read().decode("utf-8", errors="replace"))
            for pr in prs:
                if not pr.get("merged_at"):
                    continue
                title = pr.get("title", "")
                records.append({
                    "repo": repo,
                    "pr_number": pr.get("number"),
                    "title": title[:120],
                    "merged_at": pr.get("merged_at"),
                    "change_category": classify_pr_change(title),
                    "label_type": "RAW_UNLABELED",
                    "merged_is_ux_proof": False,
                })
        except Exception as e:
            records.append({"repo": repo, "error": str(e)})

    out = {"schema_version": "1.0.1", "repos": repos, "license": "MIT", "merged_count": len(records), "records": records}
    (RES_DIR / "github_historical_sample_v10.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"GitHub Collector ({len(repos)} repos): {len(records)} merged PRs classified")
    return out


if __name__ == "__main__":
    collect_sample_ui_fixes()

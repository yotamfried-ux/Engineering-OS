"""
UX Quality Engine V1.0 — Live Dataset Qualification & License Audit.

Queries official APIs (DaRUS/Dataverse, GitHub, HuggingFace, Zenodo) read-only to verify
availability, licenses, sizes, and research contributions for P0/P1 and previously paused datasets.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v10"
RES_DIR.mkdir(parents=True, exist_ok=True)


def fetch_json(url: str, timeout: int = 12) -> tuple[int, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "UXQE-Research-Auditor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        return e.code, {"error": str(e)}
    except Exception as e:
        return 0, {"error": str(e)}


def audit_github_repo(owner_repo: str, role: str, expected_tier: str) -> Dict[str, Any]:
    code, data = fetch_json(f"https://api.github.com/repos/{owner_repo}")
    if code == 200 and isinstance(data, dict):
        lic = (data.get("license") or {}).get("spdx_id") or "UNSPECIFIED"
        return {
            "source": f"github:{owner_repo}",
            "http_status": code,
            "accessible": True,
            "license_spdx": lic,
            "license_tier": expected_tier if lic not in ("UNSPECIFIED", "NOASSERTION") else "LICENSE_UNRESOLVED",
            "size_kb": data.get("size"),
            "stars": data.get("stargazers_count"),
            "role": role,
        }
    return {"source": f"github:{owner_repo}", "http_status": code, "accessible": False, "license_tier": "ACCESS_BLOCKED", "role": role}


def audit_hf_dataset(ds_id: str, role: str, license_tier_override: str | None = None) -> Dict[str, Any]:
    code, data = fetch_json(f"https://huggingface.co/api/datasets/{ds_id}")
    if code == 200 and isinstance(data, dict):
        tags = data.get("tags") or []
        lic_tags = [t.replace("license:", "") for t in tags if t.startswith("license:")]
        lic = lic_tags[0] if lic_tags else "UNSPECIFIED"
        tier = license_tier_override or ("COMMERCIAL_ELIGIBLE" if lic.lower() in ("mit", "apache-2.0", "cc-by-4.0", "cc0-1.0") else ("RESEARCH_ONLY" if "nc" in lic.lower() else "LICENSE_UNRESOLVED"))
        return {
            "source": f"hf:{ds_id}",
            "http_status": code,
            "accessible": True,
            "license_spdx": lic,
            "license_tier": tier,
            "downloads": data.get("downloads"),
            "role": role,
        }
    return {"source": f"hf:{ds_id}", "http_status": code, "accessible": False, "license_tier": "ACCESS_BLOCKED", "role": role}


def audit_darus_accessguru() -> Dict[str, Any]:
    code, data = fetch_json("https://darus.uni-stuttgart.de/api/datasets/:persistentId/?persistentId=doi:10.18419/DARUS-5177")
    if code == 200 and isinstance(data, dict) and data.get("status") == "OK":
        lv = data.get("data", {}).get("latestVersion", {})
        lic = (lv.get("license") or {}).get("name", "CC BY 4.0")
        files = lv.get("files", [])
        tot_bytes = sum((f.get("dataFile") or {}).get("filesize", 0) for f in files)
        return {
            "source": "doi:10.18419/DARUS-5177",
            "http_status": code,
            "accessible": True,
            "license_spdx": lic,
            "license_tier": "COMMERCIAL_ELIGIBLE",
            "file_count": len(files),
            "total_mb": round(tot_bytes / 1e6, 2),
            "role": "P0 component-level accessibility defects (HTML + images + labels)",
            "third_party_rights_note": "Verify third-party website screenshots/assets before commercial model training.",
        }
    return {"source": "doi:10.18419/DARUS-5177", "http_status": code, "accessible": False, "license_tier": "ACCESS_BLOCKED"}


def main():
    t0 = time.time()
    results = {
        "p0_new": {
            "accessguru": audit_darus_accessguru(),
            "wiserui_bench": audit_github_repo("jeochris/wiserui-bench", "P0 Before/After A/B conversion & UX separation", "RESEARCH_ONLY"),
            "uijudge_bench_gh": audit_github_repo("gojiplus/uijudge-bench", "P0 External evaluation benchmark only", "RESEARCH_ONLY"),
            "uijudge_bench_hf": audit_hf_dataset("gojiberries/uijudge-bench", "P0 External evaluation benchmark only"),
            "a11y_bench_hf": audit_hf_dataset("LLM4APR/A11YBench", "P0 Real framework accessibility bugs"),
        },
        "p1_new": {
            "mind2web_hf": audit_hf_dataset("osunlp/Mind2Web", "P1 Task action sequences & structure (not quality score)"),
            "weblinx_hf": audit_hf_dataset("McGill-NLP/WebLINX", "P1 Human interaction & task completion"),
        },
        "paused_rechecked": {
            "appsthetics": audit_github_repo("lapix-ufsc/Appsthetics", "Paused mobile aesthetics", "LICENSE_UNRESOLVED"),
            "ueyes_zenodo": {"source": "zenodo:8010312", "http_status": fetch_json("https://zenodo.org/api/records/8010312")[0], "role": "Visual saliency (not quality rating)"},
            "webui_hf": audit_hf_dataset("biglab/webui", "WebUI dataset"),
            "ui_vision_hf": audit_hf_dataset("ServiceNow/ui-vision", "UI-Vision"),
        },
    }
    results["elapsed_sec"] = round(time.time() - t0, 2)
    (RES_DIR / "dataset_qualification_v10.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for grp, items in results.items():
        if isinstance(items, dict):
            for k, v in items.items():
                print(f"  [{grp}] {k}: status={v.get('http_status')} tier={v.get('license_tier')} lic={v.get('license_spdx')}")


if __name__ == "__main__":
    main()

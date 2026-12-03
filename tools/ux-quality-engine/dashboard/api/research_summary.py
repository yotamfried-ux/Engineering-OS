"""Protected Vercel-compatible API endpoint for UXQE Research Dashboard (never exposes DB directly)."""

from __future__ import annotations

import hmac
import json
import os
from http.server import BaseHTTPRequestHandler
from pathlib import Path

RESEARCH_DIR = Path(__file__).resolve().parent.parent.parent / "research"


def authorize_bearer(auth_header: str) -> bool:
    expected = os.environ.get("UXQE_DASHBOARD_TOKEN", "")
    if not expected or not auth_header.startswith("Bearer "):
        return False
    supplied = auth_header[len("Bearer "):].strip()
    return hmac.compare_digest(supplied, expected)


def build_summary_payload() -> dict:
    snap_path = Path(__file__).resolve().parent.parent / "data" / "summary_snapshot.json"
    if snap_path.exists():
        return json.loads(snap_path.read_text(encoding="utf-8"))
    inv = json.loads((RESEARCH_DIR / "storage-inventory-v1.0.json").read_text(encoding="utf-8"))
    acq = json.loads((RESEARCH_DIR / "results_v10/autonomous_acquisition_pilot_v10.json").read_text(encoding="utf-8"))
    return {
        "schema_version": "1.0.1",
        "datasets_count": len(inv.get("top_datasets_summary", {})),
        "total_gb": inv.get("total_gb", 0.0),
        "acquired_samples": acq.get("original_html_interfaces_acquired", acq.get("acquired_samples_count", 0)),
        "discovered_sources": acq.get("discovered_sources_count", 0),
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if not authorize_bearer(self.headers.get("Authorization", "")):
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":"unauthorized"}')
            return
        payload = json.dumps(build_summary_payload()).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

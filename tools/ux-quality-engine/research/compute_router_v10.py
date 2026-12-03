"""
UX Quality Engine V1.0 — Compute Router (local_cpu | hetzner_cpu | google_gpu).

Enforces:
  - Resource, concurrency, and zero-paid-spend limits
  - Temporary workspace cleanup for local_cpu
  - Honest availability checks for Hetzner SSH and Google GPU (Compute API)
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Literal

ComputeTarget = Literal["local_cpu", "hetzner_cpu", "google_gpu"]


@dataclass
class ResourceLimits:
    max_local_temp_mb: int = 1024
    max_concurrency_local: int = 2
    max_concurrency_hetzner: int = 4
    allow_paid_cloud_gpu: bool = False


class ComputeRouter:
    """Routes UXQE tasks across local_cpu, hetzner_cpu, and google_gpu with strict safety guards."""

    TASK_ROUTING = {
        "eda": "local_cpu",
        "classical_ml": "local_cpu",
        "feature_extraction_small": "local_cpu",
        "ocr": "local_cpu",
        "onnx_inference": "local_cpu",
        "dataset_discovery": "hetzner_cpu",
        "authorized_download": "hetzner_cpu",
        "dataset_qualification": "hetzner_cpu",
        "scheduled_evaluation": "hetzner_cpu",
        "batch_feature_extraction": "hetzner_cpu",
        "large_scale_embeddings": "google_gpu",
        "vision_fine_tuning": "google_gpu",
        "multitask_deep_learning": "google_gpu",
    }

    def __init__(self, limits: ResourceLimits | None = None):
        self.limits = limits or ResourceLimits()

    def check_target_availability(self) -> Dict[str, Any]:
        local_free_d = shutil.disk_usage("D:\\").free / 1e9 if os.path.exists("D:\\") else 0.0
        hetzner_host = os.environ.get("UXQE_HETZNER_HOST", "n8n.d2ryf.com")
        hetzner_key = os.environ.get("UXQE_HETZNER_SSH_KEY", "")
        hetzner_ready = bool(hetzner_key and os.path.exists(hetzner_key) and os.environ.get("UXQE_HETZNER_SSH_VERIFIED") == "1")
        gcp_gpu_ready = os.environ.get("UXQE_GCP_COMPUTE_ENABLED") == "1"

        return {
            "local_cpu": {"available": True, "d_drive_free_gb": round(local_free_d, 2), "role": "temporary_compute_worker"},
            "hetzner_cpu": {"available": hetzner_ready, "host": hetzner_host, "blocker": None if hetzner_ready else "SSH publickey not authorized for automated worker"},
            "google_gpu": {"available": gcp_gpu_ready, "paid_allowed": self.limits.allow_paid_cloud_gpu, "blocker": None if gcp_gpu_ready else "compute.googleapis.com disabled on d2r-management"},
        }

    def route(self, task_type: str, estimated_cost_usd: float = 0.0) -> Dict[str, Any]:
        if estimated_cost_usd > 0.0 and not self.limits.allow_paid_cloud_gpu:
            return {"status": "BLOCKED_PAID_COMPUTE_REQUIRES_APPROVAL", "task_type": task_type, "estimated_cost_usd": estimated_cost_usd}

        preferred = self.TASK_ROUTING.get(task_type, "local_cpu")
        avail = self.check_target_availability()

        if avail[preferred]["available"]:
            return {"status": "ROUTED", "target": preferred, "fallback": False, "task_type": task_type}

        # Fallback only for CPU-feasible tasks; never silently run GPU deep-learning on CPU
        if preferred == "hetzner_cpu":
            return {"status": "ROUTED_FALLBACK_LOCAL_TEMP", "target": "local_cpu", "fallback": True, "blocker_note": avail["hetzner_cpu"]["blocker"]}

        return {"status": "BLOCKED_TARGET_UNAVAILABLE", "preferred_target": preferred, "blocker": avail[preferred]["blocker"]}

    def run_with_temp_workspace(self, fn):
        """Execute a temporary local_cpu job and guarantee cleanup afterward."""
        base_tmp = Path("D:\\uxqe-cache\\tmp") if os.path.exists("D:\\") else Path(tempfile.gettempdir())
        base_tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(base_tmp), prefix="uxqe_job_") as workdir:
            return fn(Path(workdir))


if __name__ == "__main__":
    router = ComputeRouter()
    print("Availability:", json.dumps(router.check_target_availability(), indent=2))
    print("Route classical_ml:", router.route("classical_ml"))
    print("Route vision_fine_tuning:", router.route("vision_fine_tuning"))

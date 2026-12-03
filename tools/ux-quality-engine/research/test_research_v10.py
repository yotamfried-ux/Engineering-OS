"""Tests for UX Quality Engine V1.0 infrastructure, schema, router, scanner, dashboard, and acquisition."""

import json
import sys
from pathlib import Path

RESEARCH_DIR = Path(__file__).resolve().parent
ENGINE_DIR = RESEARCH_DIR.parent
sys.path.insert(0, str(RESEARCH_DIR))
sys.path.insert(0, str(ENGINE_DIR / "dashboard" / "api"))

from compute_router_v10 import ComputeRouter
from research_summary import authorize_bearer, build_summary_payload
from wcag_criterion_engine_v10 import evaluate_wcag_v10_reliability
from website_scanner_v10 import is_safe_public_url


def test_v10_artifacts_and_schema_tables():
    for rel in [
        "migration-manifest-v1.0.json",
        "storage-inventory-v1.0.json",
        "compute_router_v10.py",
        "migrate_to_hetzner_v10.py",
        "qualify_datasets_v10.py",
        "autonomous_acquisition_v10.py",
        "website_scanner_v10.py",
        "github_collector_v10.py",
        "wcag_criterion_engine_v10.py",
        "infrastructure-architecture-v1.0.md",
        "migration-verification-report-v1.0.md",
        "research-results-v1.0.md",
        "results_v10/autonomous_acquisition_pilot_v10.json",
        "results_v10/dataset_qualification_v10.json",
    ]:
        assert (RESEARCH_DIR / rel).exists(), f"Missing V1.0 artifact: {rel}"

    sql = (ENGINE_DIR / "sql/uxqe_schema_v10.sql").read_text(encoding="utf-8")
    for tbl in ["datasets", "dataset_versions", "source_registry", "captures", "defects", "audit_events", "model_registry"]:
        assert f"CREATE TABLE IF NOT EXISTS uxqe.{tbl}" in sql


def test_compute_router_and_zero_paid_spend():
    router = ComputeRouter()
    r_local = router.route("classical_ml")
    assert r_local["target"] == "local_cpu"
    r_paid = router.route("vision_fine_tuning", estimated_cost_usd=5.0)
    assert r_paid["status"] == "BLOCKED_PAID_COMPUTE_REQUIRES_APPROVAL"


def test_website_scanner_ssrf_guard():
    assert is_safe_public_url("http://127.0.0.1:8080")[0] is False
    assert is_safe_public_url("http://localhost/admin")[0] is False
    assert is_safe_public_url("file:///etc/passwd")[0] is False


def test_wcag_v10_reliability_checks():
    res = evaluate_wcag_v10_reliability({
        "placeholder_only_inputs": 1,
        "dangling_aria_labelledby": 1,
        "small_targets_violating_spacing_24": 1,
        "complex_bg_elements": 2,
    })
    assert len(res["v10_findings"]) == 3
    assert len(res["v10_manual_review_flags"]) == 1
    assert res["partial_check_never_full_pass"] is True


def test_acquisition_pilot_and_dashboard_auth(monkeypatch):
    acq = json.loads((RESEARCH_DIR / "results_v10/autonomous_acquisition_pilot_v10.json").read_text(encoding="utf-8"))
    assert acq["zero_llm_calls"] is True
    assert acq["discovered_sources_count"] >= 10
    assert acq["original_html_interfaces_acquired"] >= 50

    monkeypatch.setenv("UXQE_DASHBOARD_TOKEN", "secret-test-token")
    assert authorize_bearer("Bearer secret-test-token") is True
    assert authorize_bearer("Bearer wrong") is False
    assert authorize_bearer("") is False
    summary = build_summary_payload()
    assert summary["acquired_samples"] >= 50


def test_v101_fixes_migration_and_real_acquisition():
    mig = json.loads((RESEARCH_DIR / "results_v10/migration_engine_verification_v101.json").read_text(encoding="utf-8"))
    assert mig["missing_local_files"] == 0
    assert mig["rehash_matched"] == mig["rehash_checked"]
    assert mig["staging_transfer_test"]["remote_sha256_and_restore_verified"] > 0
    assert mig["local_files_deleted_gb"] == 0.0

    acq = json.loads((RESEARCH_DIR / "results_v10/autonomous_acquisition_pilot_v10.json").read_text(encoding="utf-8"))
    assert acq["synthetic_samples_created"] == 0
    assert acq["original_html_interfaces_acquired"] >= 50
    assert acq["source_artifact_missing_count"] > 0
    assert Path(acq["persistent_parquet_path"]).exists()

    ws = json.loads((RESEARCH_DIR / "results_v10/website_scanner_pilot_v101.json").read_text(encoding="utf-8"))
    assert ws["example_com_status"] == "SCANNED_READ_ONLY"
    assert ws["ssrf_localhost_blocked"]["status"] == "BLOCKED"

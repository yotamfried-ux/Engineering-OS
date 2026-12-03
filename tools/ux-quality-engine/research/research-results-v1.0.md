# UX Quality Engine V1.0 — Consolidated Research, Acquisition & Dashboard Report

## 1. Infrastructure & Resource Utilization
- **Local PC**: `C:\` (`0.07 GB` free), `D:\` (`502.33 GB` free); `5.0389 GB` (`7,587` files) inventoried & SHA-256 hashed.
- **Hetzner & PostgreSQL**: Schema DDL (`sql/uxqe_schema_v10.sql`, 25 tables) and `migrate_to_hetzner_v10.py` ready; live transfer `ACCESS_BLOCKED` (SSH `Permission denied` on `n8n.d2ryf.com`).
- **Google GPU (`d2r-management`)**: `gcloud` authenticated (`yotam.fried@gmail.com`), 26 services enabled, **`compute.googleapis.com` disabled** (`ACCESS_BLOCKED`).
- **Actual Spend**: **`$0.00`**.

## 2. Live Dataset Qualification & License Audit (`results_v10/dataset_qualification_v10.json`)
- **Qualified Open/Commercial**: `LLM4APR/A11YBench` (`MIT`), `osunlp/Mind2Web` (`CC-BY-4.0`), `ServiceNow/ui-vision` (`MIT`).
- **Research-Only**: `McGill-NLP/WebLINX` (`CC-BY-NC-SA-4.0`).
- **License Unresolved**: `jeochris/wiserui-bench` (`NOASSERTION`), `gojiplus/uijudge-bench` (`NOASSERTION` / `other`).
- **Access Blocked**: `AccessGuru` (`darus.uni-stuttgart.de` timeout), `UEyes` Zenodo (`HTTP 500`), `biglab/webui` (`HTTP 401`), `Appsthetics` (`HTTP 404`).

## 3. Autonomous Acquisition Pilot, Scanner & GitHub Collector
- **`autonomous_acquisition_v10.py` (`results_v10/autonomous_acquisition_pilot_v10.json`)**:
  - Discovered **`14` sources** (`OpenAlex`, `HuggingFace`, `DataCite`, `W3C ACT Rules`).
  - Acquired **`60` unique samples** from `LLM4APR/A11YBench` (`MIT`), extracted DOM/CSS + WCAG 2.2 features (`0` LLM calls), deduplicated by SHA-256 (`0` dups), and compressed to Snappy Parquet (`40,084 B`).
- **`website_scanner_v10.py`**: Safe Playwright scanner with SSRF/private-IP blocking, `robots.txt` check, domain allowlist, rate limiting, and `is_real_human_outcome = False` tagging.
- **`github_collector_v10.py`**: Read-only GitHub PR classifier separating `functional_verifiable_fix`, `aesthetic_change`, and `unclassified_ui_change`.

## 4. Protected Research Dashboard & WCAG V1.0 Fixes
- **Dashboard (`tools/ux-quality-engine/dashboard/`)**: Auth-gated `index.html` + `api/research_summary.py` (Bearer token check via `hmac.compare_digest`, integrates blind `annotator.html`, never exposes PostgreSQL directly). Vercel live deployment blocked pending `vercel-plugin` sign-in.
- **WCAG V1.0 (`wcag_criterion_engine_v10.py`)**: Added dangling `aria-labelledby`, placeholder-only label rejection, 24px spacing clearance, and complex-background manual review flagging.

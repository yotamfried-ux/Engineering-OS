# Infrastructure Architecture, Database Schema & Compute Router — V1.0

## 1. Mandatory Owner Policy
- The personal PC is a **temporary Compute Worker only**, NOT permanent storage for datasets, embeddings, weights, or caches.
- Central storage & orchestration: **Hetzner Server + PostgreSQL (`uxqe` schema) + n8n**, **Google GPU (via Antigravity/GCP)** for heavy vision/deep learning (only when enabled & approved), **Vercel** for protected Research Dashboard, and **GitHub** for code & documentation.
- **Prohibited**: Opening a new Supabase project, using Cloudflare R2, or incurring paid compute/storage without explicit owner approval.

## 2. PostgreSQL Schema (`tools/ux-quality-engine/sql/uxqe_schema_v10.sql`)
Dedicated `uxqe` schema containing **25 tables**:
`dataset_licenses`, `datasets`, `dataset_versions`, `source_registry`, `products`, `design_briefs`, `interfaces`, `interface_versions`, `captures`, `component_metadata`, `feature_registry`, `feature_values`, `human_annotations`, `pairwise_preferences`, `user_outcomes`, `defects`, `controlled_interventions`, `experiments`, `experiment_runs`, `model_registry`, `model_artifacts`, `evaluation_results`, `research_queue`, `acquisition_jobs`, `audit_events`.
- Heavy artifacts (images, HTML, Parquet, model weights) live on Hetzner FS with SHA-256 content-addressable URIs; PostgreSQL stores metadata, lineages, and structured metrics only.

## 3. Compute Router (`tools/ux-quality-engine/research/compute_router_v10.py`)
- `local_cpu`: EDA, Classical ML, OCR, ONNX inference, small feature extraction (`D:\uxqe-cache\tmp` auto-cleaned).
- `hetzner_cpu`: Dataset discovery, authorized downloads, qualification, scheduled evaluations, batch extraction.
- `google_gpu`: Large-scale visual embeddings, vision fine-tuning, MTL/DL (blocked when `compute.googleapis.com` is disabled or paid spend is unapproved).

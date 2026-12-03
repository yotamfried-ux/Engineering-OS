-- UX Quality Engine V1.0 — Dedicated PostgreSQL Schema (`uxqe`)
-- Heavy blobs (images, HTML, weights, Parquet) live on Hetzner FS with SHA-256 content-addressable pointers.

CREATE SCHEMA IF NOT EXISTS uxqe;

CREATE TABLE IF NOT EXISTS uxqe.dataset_licenses (
    license_id TEXT PRIMARY KEY,
    spdx_or_name TEXT NOT NULL,
    license_tier TEXT NOT NULL CHECK (license_tier IN ('COMMERCIAL_ELIGIBLE', 'RESEARCH_ONLY', 'LICENSE_UNRESOLVED', 'ACCESS_BLOCKED')),
    third_party_rights_verified BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.datasets (
    dataset_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    license_id TEXT REFERENCES uxqe.dataset_licenses(license_id),
    license_tier TEXT NOT NULL CHECK (license_tier IN ('COMMERCIAL_ELIGIBLE', 'RESEARCH_ONLY', 'LICENSE_UNRESOLVED', 'ACCESS_BLOCKED')),
    storage_root_uri TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.dataset_versions (
    version_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL REFERENCES uxqe.datasets(dataset_id),
    version_tag TEXT NOT NULL,
    row_count BIGINT NOT NULL DEFAULT 0,
    total_bytes BIGINT NOT NULL DEFAULT 0,
    manifest_sha256 TEXT NOT NULL,
    parquet_uri TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.source_registry (
    source_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    doi_or_identifier TEXT NOT NULL,
    download_url TEXT,
    dedup_key TEXT UNIQUE NOT NULL,
    license_status TEXT NOT NULL,
    access_status TEXT NOT NULL,
    qualification_status TEXT NOT NULL,
    supported_domains JSONB NOT NULL DEFAULT '[]'::jsonb,
    discovered_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.products (
    product_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    platform TEXT NOT NULL,
    locale TEXT NOT NULL DEFAULT 'en',
    is_owner_product BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.design_briefs (
    brief_id TEXT PRIMARY KEY,
    product_id TEXT REFERENCES uxqe.products(product_id),
    brief_text TEXT NOT NULL,
    brief_sha256 TEXT NOT NULL,
    task_intent JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.interfaces (
    interface_id TEXT PRIMARY KEY,
    product_id TEXT REFERENCES uxqe.products(product_id),
    brief_id TEXT REFERENCES uxqe.design_briefs(brief_id),
    source_dataset_id TEXT REFERENCES uxqe.datasets(dataset_id),
    url_or_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.interface_versions (
    interface_version_id TEXT PRIMARY KEY,
    interface_id TEXT NOT NULL REFERENCES uxqe.interfaces(interface_id),
    version_label TEXT NOT NULL,
    html_sha256 TEXT,
    html_fs_uri TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.captures (
    capture_id TEXT PRIMARY KEY,
    interface_version_id TEXT NOT NULL REFERENCES uxqe.interface_versions(interface_version_id),
    viewport_width INT NOT NULL,
    viewport_height INT NOT NULL,
    screenshot_sha256 TEXT,
    screenshot_fs_uri TEXT,
    render_status TEXT NOT NULL CHECK (render_status IN ('RENDER_VERIFIED', 'RENDER_PARTIAL', 'RENDER_INVALID', 'RENDER_NOT_AVAILABLE')),
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.component_metadata (
    component_id TEXT PRIMARY KEY,
    capture_id TEXT NOT NULL REFERENCES uxqe.captures(capture_id),
    role TEXT NOT NULL,
    bbox_json JSONB NOT NULL,
    attrs_json JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS uxqe.feature_registry (
    feature_name TEXT PRIMARY KEY,
    extractor_version TEXT NOT NULL,
    category TEXT NOT NULL,
    dtype TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS uxqe.feature_values (
    capture_id TEXT NOT NULL REFERENCES uxqe.captures(capture_id),
    extractor_version TEXT NOT NULL,
    features_parquet_uri TEXT,
    features_json JSONB,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (capture_id, extractor_version)
);

CREATE TABLE IF NOT EXISTS uxqe.human_annotations (
    annotation_id TEXT PRIMARY KEY,
    capture_id TEXT NOT NULL REFERENCES uxqe.captures(capture_id),
    rater_id TEXT NOT NULL,
    label_type TEXT NOT NULL CHECK (label_type IN ('HUMAN_RATED', 'OBSERVED_USER_OUTCOME', 'HUMAN_PAIRWISE_PREFERENCE')),
    scores_json JSONB NOT NULL,
    confidence INT,
    abstain BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.pairwise_preferences (
    pair_id TEXT PRIMARY KEY,
    dataset_id TEXT REFERENCES uxqe.datasets(dataset_id),
    brief_id TEXT,
    screen_group_id TEXT,
    chosen_capture_id TEXT,
    rejected_capture_id TEXT,
    label_type TEXT NOT NULL DEFAULT 'HUMAN_PAIRWISE_PREFERENCE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.user_outcomes (
    outcome_id TEXT PRIMARY KEY,
    capture_id TEXT REFERENCES uxqe.captures(capture_id),
    task_completed BOOLEAN,
    duration_ms INT,
    error_count INT,
    is_real_human BOOLEAN NOT NULL DEFAULT FALSE,
    metrics_json JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS uxqe.defects (
    defect_id TEXT PRIMARY KEY,
    capture_id TEXT NOT NULL REFERENCES uxqe.captures(capture_id),
    criterion_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    evidence TEXT,
    label_type TEXT NOT NULL CHECK (label_type IN ('DETERMINISTIC_VERIFIED', 'SYNTHETIC_INTERVENTION', 'HUMAN_RATED')),
    affected_component TEXT
);

CREATE TABLE IF NOT EXISTS uxqe.controlled_interventions (
    intervention_id TEXT PRIMARY KEY,
    base_capture_id TEXT REFERENCES uxqe.captures(capture_id),
    mutated_capture_id TEXT REFERENCES uxqe.captures(capture_id),
    intervention_type TEXT NOT NULL,
    oracle_defects JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS uxqe.experiments (
    experiment_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    license_tier TEXT NOT NULL,
    protocol_doc_uri TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.experiment_runs (
    run_id TEXT PRIMARY KEY,
    experiment_id TEXT NOT NULL REFERENCES uxqe.experiments(experiment_id),
    compute_target TEXT NOT NULL CHECK (compute_target IN ('local_cpu', 'hetzner_cpu', 'google_gpu')),
    git_commit_sha TEXT NOT NULL,
    metrics_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.model_registry (
    model_id TEXT PRIMARY KEY,
    model_family TEXT NOT NULL,
    license_tier TEXT NOT NULL CHECK (license_tier IN ('COMMERCIAL_ELIGIBLE', 'RESEARCH_ONLY')),
    qualification_status TEXT NOT NULL DEFAULT 'RESEARCH_CANDIDATE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.model_artifacts (
    artifact_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL REFERENCES uxqe.model_registry(model_id),
    fs_uri TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS uxqe.evaluation_results (
    eval_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL REFERENCES uxqe.model_registry(model_id),
    dataset_version_id TEXT REFERENCES uxqe.dataset_versions(version_id),
    metrics_json JSONB NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.research_queue (
    queue_id TEXT PRIMARY KEY,
    source_id TEXT REFERENCES uxqe.source_registry(source_id),
    priority INT NOT NULL DEFAULT 5,
    status TEXT NOT NULL DEFAULT 'PENDING',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uxqe.acquisition_jobs (
    job_id TEXT PRIMARY KEY,
    source_id TEXT REFERENCES uxqe.source_registry(source_id),
    worker_target TEXT NOT NULL,
    status TEXT NOT NULL,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS uxqe.audit_events (
    event_id BIGSERIAL PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_ref TEXT,
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_uxqe_source_dedup ON uxqe.source_registry(dedup_key);
CREATE INDEX IF NOT EXISTS idx_uxqe_captures_status ON uxqe.captures(render_status);
CREATE INDEX IF NOT EXISTS idx_uxqe_defects_capture ON uxqe.defects(capture_id);
CREATE INDEX IF NOT EXISTS idx_uxqe_eval_model ON uxqe.evaluation_results(model_id);

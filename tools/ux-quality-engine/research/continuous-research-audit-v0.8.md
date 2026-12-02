# Continuous Research Audit — UX Quality Engine V0.8

## 1. n8n Research Workflows Audited
- **Crossref Daily Workflow (`fkdT2O0kdpkUenm6`)**:
  - Recent executions verified via n8n MCP (`search_workflow_executions`): `#64415` (`success`, `2026-12-02T18:02:08Z`) and `#64414` (`success`, `2026-12-02T18:01:50Z`).
- **DataCite Daily Workflow (`9wxfR8PYP8Ekuy6V`)**:
  - Recent executions verified via n8n MCP: `#64417` (`success`, `2026-12-02T18:04:30Z`) and `#64416` (`success`, `2026-12-02T18:04:09Z`).

## 2. n8n Data Table (`GpwXAaHbpLKXaR3V`, Project `PlRcLZZ3ZfTgDDhM`)
Currently contains **3 rows**:
1. `uicrit:a7abf4ff0cb9f3879c01d89b90d2473caba44117` (`human_numeric_labels`, `count=1000`, `observed_at=2026-12-02`)
2. `crossref:uiux:2026-12-02` (`candidate_metadata`, `count=20`, `observed_at=2026-12-02`)
3. `datacite:uiux:2026-12-02` (`candidate_metadata`, `count=20`, `observed_at=2026-12-02`)

## 3. Deduplicated Candidate Queue & Policy
- Existing local datasets (`appsthetics`, `ueyes`, `owleye`, `rico_semantics`) are already staged under `C:\Users\Yotam\uxqe-data\` and tracked in `dataset-registry-v0.8.json`.
- **Constraint**: `C:` disk space is currently tight (`<1.7 GB` total headroom), so large external downloads (`App Inventor V2`, `GUI EN-AR`) are deferred until storage is expanded.
- **Safety**: Zero unverified external URLs or `RESEARCH_ONLY` datasets are promoted into commercial models.

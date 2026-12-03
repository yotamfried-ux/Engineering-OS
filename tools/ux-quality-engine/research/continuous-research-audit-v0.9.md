# Continuous Research Audit — UX Quality Engine V0.9

## 1. n8n Research Workflows & Data Table Upgrade
- **Workflows**: `fkdT2O0kdpkUenm6` (Crossref daily) & `9wxfR8PYP8Ekuy6V` (DataCite daily), last verified `success` runs `#64414–#64417`.
- **Data Table `GpwXAaHbpLKXaR3V` (`PlRcLZZ3ZfTgDDhM`)**:
  - Upgraded from 3 snapshot-only rows to **6 rows** by inserting 3 structured `candidate_dataset_queue` records (`appsthetics_mobile_2020`, `ueyes_chi2023`, `owleye_ui_defects`) with `dataset_id`, `doi_or_id`, `discovery_date`, `download_url`, `source_type`, `quality_labels`, `supported_domains`, `platform`, `language`, `license_status`, `access_status`, `qualification_status`, `expected_research_contribution`, `dedup_key`, `next_action`.
- **Isolation**: Independent of engineering agent workflows; zero LLM calls in quality measurement; zero automatic production promotion.

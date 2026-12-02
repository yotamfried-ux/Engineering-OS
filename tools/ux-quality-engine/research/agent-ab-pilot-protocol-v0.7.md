# UXQE Agent A/B Pilot Protocol (V0.7)

- **Design:** Controlled comparison between **Agent A (Control — without UXQE)** and **Agent B (Treatment — with UXQE Quality Gate JSON feedback)** using identical LLM model, brief, time budget, and tools across 5 independent briefs from `independent-benchmark/pilot_items.json`.
- **Evaluation:** Blind human ratings (`annotator.html`), deterministic Playwright checks (`overflow_px`, `small_targets`, contrast), and development cost. Internal UXQE score MUST NOT be used as the sole success metric.
- **Status:** `PROTOCOL_READY` (not yet executed with live LLM agents).

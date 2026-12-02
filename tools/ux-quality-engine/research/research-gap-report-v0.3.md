# UX Quality Engine — Research Gap Report V0.3

## Answers to Key Research Questions (Section 25)
1. **Can visual features predict design quality?** **Yes (Level C):** `R² = 0.255–0.293` on Innsbruck (`n=1,064`) and `R² = 0.476` (`Sp = 0.659–0.680`) on Calista (`n=398`).
2. **Do pixels beat JSON bounding boxes?** **Yes, decisively:** V0.2 UICrit JSON boxes gave `R² <= 0`; V0.3 pixel CV features gave `R² = 0.25–0.48`.
3. **Relative vs Absolute & Hybrid:** On `80` websites, **H1 (`Absolute -> Relative`)** beat direct pairwise (`67.9%` vs `58.8%`) due to higher independent-site sample size (`300` vs `80`).
4. **Cross-Dataset Generalization:** Innsbruck (`n=1,064`) transferred zero-shot to Calista (`Spearman = 0.4855`), whereas Calista (`n=300`) did not transfer to Innsbruck (`-0.1693`).
5. **OR-system & Hebrew/RTL:** Desktop OR-system screens are **Out-of-Distribution (`mean |z| = 6.86`)** relative to eCommerce homepages, triggering abstention rather than false scoring.

## Remaining Gaps
1. **Frozen CLIP/DINOv2/UIClip Embeddings Comparison:** Not run yet due to CPU PyTorch wheel size; needed to test deterministic CV features vs neural embeddings.
2. **Innsbruck Universities (`XOI0HI`) & Banks (`Z7KLIH`) Images:** Tabular ratings downloaded; images deferred to avoid Dataverse rate limits.
3. **Gated `vibe-design-arena`:** Requires HuggingFace auth token (`401 Unauthorized`).
4. **SaaS / Authenticated Web-App Calibration:** Need labeled SaaS/RTL datasets so models do not treat clean high-whitespace apps (`OR-system`) as OOD.

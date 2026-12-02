# UX Quality Engine — Research Results & Roadmap (V0.5 -> V0.6)

## Key Achievements in V0.5
- Scaled `Innsbruck` (`CC0-1.0`) from `1,064` (`1` domain) to **`3,157` websites (`3` domains: eCommerce, Universities, Banks)**.
- Cross-dataset zero-shot `Spearman` to `Calista` jumped from `0.4855` (V0.3) to **`0.5886` (V0.5)**.
- Validated `Conformal 90%` intervals (`90.35%` empirical coverage) and `Mahalanobis` OOD detection (`0.8106` near-OOD, `1.0000` far-OOD).
- Isolated `Apple RLDF` (`CC BY-NC-ND 4.0`) in `RESEARCH_ONLY`: discovered significant real designer revision shifts (`p < 0.002`) while reporting the honest null result (`AUC = 0.5121`) on sibling ranking.

## Recommendations for V0.6
1. **Frozen Visual Embeddings (GPU / PyTorch):** Extract `CLIP`, `DINOv2`, and `SigLIP` embeddings to test Visual+Deterministic fusion against our 43 CV features.
2. **SaaS / Dashboard / RTL Labeled Corpus:** Collect licensed SaaS & RTL UI benchmarks so `OR-system` and operational apps move from `NOT_CERTIFIED_OOD` to `RESEARCH_VALIDATED`.
3. **Controlled A/B Agent Loop Experiment:** Run the blind two-agent comparison (Control without UXQE vs Treatment with UXQE Quality Gate) on 3+ product briefs.

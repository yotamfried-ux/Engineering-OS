# UX Quality Engine — ML Model Card & Results V0.6

**Date:** 2026-12-02  
**Branch:** `feat/deterministic-ux-quality-engine`  
**Status:** `RESEARCH / NOT CERTIFIED FOR PRODUCTION`

## 1. Representation Benchmark (Fresh MD5-Isolated 3-Domain Innsbruck Holdout, `n = 633`)
| Representation / Model | Dim | Holdout MAE | Holdout R² | Holdout Spearman |
|---|---:|---:|---:|---:|
| `1_CV_43` (Ridge) | 43 | 0.4506 | 0.2568 | 0.4832 |
| `2_CLIP_Full_512` (Ridge) | 512 | 0.5220 | 0.0472 | 0.4317 |
| `3_DINOv2_Full_384` (Ridge) | 384 | 0.5136 | 0.0843 | 0.4244 |
| `4_CLIP_TopCrop_512` (Ridge) | 512 | 0.5191 | 0.0593 | 0.4195 |
| `5_CLIP_Full_Plus_Crop` (Ridge) | 1024 | 0.5065 | 0.1008 | 0.5198 |
| `6_CLIP_Plus_DINOv2` (Ridge) | 896 | 0.5040 | 0.1147 | 0.4667 |
| `8_Full_Fusion_Plus_Crop_Context` (Ridge) | 1454 | 0.4218 | 0.3316 | 0.5518 |
| **`LightGBM (PCA-64 Embeddings + CV-43 + Context)`** | **110** | **0.4067** | **0.3956** | **0.6001** |
| **`Shared-Encoder MTL-MLP (6 heads jointly)`** | **110** | — | **0.3753 (`AE`) / 0.3795 (`TRU`)** | — |

## 2. Key Scientific Findings
1. **Deterministic CV (`R²=0.257`) strongly outperforms Frozen CLIP (`0.047`) & DINOv2 (`0.084`) alone**, because 224×224 resizing destroys fine typography/contrast/edge information — yet **fusing PCA-64 Embeddings + CV-43 + Context in LightGBM achieves the best result (`R²=0.3956`, `Sp=0.6001`, `-9.8%` MAE vs CV-only)**.
2. **Global + Top-Fold Crop (`CLIP_Full + TopCrop`) doubles CLIP's R² (`0.0472 -> 0.1008`)**, confirming resolution loss in full-page resizing.
3. **True Shared-Encoder Multi-Task MLP** boosts auxiliary dimensions (`TRU R²=0.3795` vs `0.2907` independent Ridge in V0.5).
4. **Cross-Dataset Zero-Shot (`Innsbruck 3-Dom -> Calista n=98`):** Fusion reaches **`Spearman = 0.5998`** (up from `0.5886` in V0.5 and `0.4855` in V0.3).
5. **Apple RLDF (`RESEARCH_ONLY`):** CLIP/DINOv2 achieve `AUC=0.5282/0.5243` (honest near-null on LLM-generated siblings). Separating the `68` direct Revisions with BH-FDR (`<0.05`) leaves only `cv_laplacian_var` and `cv_edge_density`.
6. **OOD & Risk-Coverage:** `CV_43` LedoitWolf Mahalanobis achieves `Near-OOD AUROC=0.7887`, `Far-OOD (OR-system) AUROC=1.0000`, and selective abstention drops MAE from `0.4218` (100% cov) to `0.3977` (60% cov).

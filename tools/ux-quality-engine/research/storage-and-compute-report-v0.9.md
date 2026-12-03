# Storage & Compute Report — UX Quality Engine V0.9

## 1. Current Drive Capacity (Measured 2026-12-03)
- **`C:\`**: `214.75 GB` total | `214.68 GB` used | **`0.07 GB` free** (critical bottleneck).
- **`D:\`**: `808.12 GB` total | `305.79 GB` used | **`502.33 GB` free** (ample capacity).

## 2. Largest Directories in `C:\Users\Yotam\uxqe-data` (~5.03 GB total)
- `innsbruck_prototypicality`: `2,485.4 MB` (raw images; already extracted to `processed_v05/` `2.8 MB` + `embeddings_cache_v06/` `17.9 MB`)
- `owleye`: `600.6 MB` (incl. `.git/lfs/objects` `391.8 MB` + `normal-aug.rar` `184.5 MB`, while `bug-aug.rar` is `0 B`)
- `calista`: `518.4 MB` (incl. `.git/objects/pack` `252.8 MB`)
- `vsgui10k`: `401.0 MB`
- `uiclip_paired`: `388.8 MB`
- `rico_semantics`: `185.4 MB`
- `onnx_models`: `174.9 MB`
- `apple_rldf_data_nc`: `161.6 MB`

## 3. Compute & Policy
- **Compute**: CPU-only Windows host (`onnxruntime` CPU, `LightGBM`, `scikit-learn`, `Playwright`, `RapidOCR`, `Tesseract`). No GPU.
- **V0.9 Action Taken**: New Tesseract `heb`/`ara`/`eng` traineddata placed on **`D:\uxqe-cache\tessdata\`** (`0 MB` added to `C:`).
- **Owner Recommendation**: Move `C:\Users\Yotam\uxqe-data` to `D:\uxqe-data` (e.g., `robocopy /MOVE` + `mklink /J C:\Users\Yotam\uxqe-data D:\uxqe-data`) to free `~5 GB` on `C:\` and unlock `~20–50 GB` on `D:\` for `UEyes`, `Appsthetics`, `OwlEye`, and `GUI EN-AR`. No raw data was deleted.

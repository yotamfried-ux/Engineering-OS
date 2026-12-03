# Render Fidelity Report — UX Quality Engine V0.9

## 1. Root Cause of V0.8 Render Parity (`-0.0075`)
Running `render_fidelity_v09.py` on `25` `Apple RLDF` `chosen_html` samples revealed:
- **External Dependencies**: `25/25` contain `<script src="http...">` and `25/25` contain `<link href="http...">` (`1/25` Google Fonts), all blocked by our offline security policy (`route("**/*", abort)`).
- **Viewport & Cropping**: Original Arrow screenshots are tall mobile/card captures (e.g. `512x1108`), whereas V0.8 rendered at `1280x800` fixed viewport.
- **Matched-Width Full-Page Check**: Even at matched original width + `full_page=True`, mean SSIM is `0.4682` (`pixel_mae = 0.1614`) -> **`25/25` classified `RENDER_INVALID`**.

## 2. Calibration on Known-Good vs Known-Broken Renders
- **Self-contained HTML (`UXQE-BM-001__clean_balanced.html`)**: `SSIM = 1.0000`, `pixel_mae = 0.0000` -> **`RENDER_VERIFIED`**.
- **CSS-stripped HTML (known broken)**: `SSIM = 0.8487`, `pixel_mae = 0.0322` -> **`RENDER_PARTIAL`**.

## 3. Policy Decision
- Offline-rendered `Apple RLDF` visual/CSS metrics are **excluded** from visual ground-truth training.
- For `Apple RLDF` (`RESEARCH_ONLY`), only original Arrow screenshots (`chosen_image` / `rejected_image`), static HTML text/tag features, and OCR are used.

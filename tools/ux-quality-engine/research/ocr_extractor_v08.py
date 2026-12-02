"""
UX Quality Engine V0.8 — Local CPU OCR & Visual Text Intelligence Extractor.

Uses RapidOCR (ONNX Runtime CPU, zero LLM calls, zero network calls).
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

_OCR_INSTANCE: Optional[RapidOCR] = None

OCR_FEATURE_NAMES: List[str] = [
    "ocr_box_count",
    "ocr_word_count",
    "ocr_char_count",
    "ocr_mean_conf",
    "ocr_min_conf",
    "ocr_text_area_ratio",
    "ocr_median_box_height_px",
    "ocr_max_box_height_px",
    "ocr_box_height_ratio",
    "ocr_x_align_clusters",
    "ocr_overlap_box_count",
    "ocr_truncation_proxy_count",
    "ocr_rtl_char_ratio",
]


def get_ocr() -> RapidOCR:
    global _OCR_INSTANCE
    if _OCR_INSTANCE is None:
        _OCR_INSTANCE = RapidOCR()
    return _OCR_INSTANCE


def _to_rgb_array(img: Union[Image.Image, bytes, np.ndarray, str], max_side: int = 1024) -> Tuple[np.ndarray, int, int]:
    if isinstance(img, str):
        pil = Image.open(img).convert("RGB")
    elif isinstance(img, bytes):
        pil = Image.open(io.BytesIO(img)).convert("RGB")
    elif isinstance(img, Image.Image):
        pil = img.convert("RGB")
    elif isinstance(img, np.ndarray):
        pil = Image.fromarray(img).convert("RGB")
    else:
        raise TypeError(f"Unsupported image type: {type(img)}")

    w, h = pil.size
    if max(w, h) > max_side:
        scale = max_side / float(max(w, h))
        pil = pil.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.BILINEAR)
    arr = np.asarray(pil)
    return arr, arr.shape[1], arr.shape[0]


def extract_ocr_features(img: Union[Image.Image, bytes, np.ndarray, str], max_side: int = 1024) -> Dict[str, Any]:
    arr, w, h = _to_rgb_array(img, max_side=max_side)
    img_area = float(max(1, w * h))
    ocr = get_ocr()
    res, _ = ocr(arr)
    if not res:
        return {k: 0.0 for k in OCR_FEATURE_NAMES}

    boxes = []
    confs = []
    texts = []
    heights = []
    text_area = 0.0
    x_clusters = set()
    trunc_count = 0
    rtl_chars = 0
    total_chars = 0
    words = 0

    for item in res:
        pts, txt, conf = item[0], str(item[1] or ""), float(item[2])
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        bw = max(0.0, x1 - x0)
        bh = max(0.0, y1 - y0)
        boxes.append((x0, y0, x1, y1))
        confs.append(conf)
        texts.append(txt)
        heights.append(bh)
        text_area += bw * bh
        x_clusters.add(int(round(x0 / 12.0) * 12))
        s = txt.strip()
        if s.endswith("...") or s.endswith("…"):
            trunc_count += 1
        words += len(s.split()) if s else 0
        total_chars += len(s)
        rtl_chars += len(re.findall(r"[\u0590-\u05FF\u0600-\u06FF]", s))

    overlap_count = 0
    n_b = len(boxes)
    for i in range(min(n_b, 120)):
        ax0, ay0, ax1, ay1 = boxes[i]
        aa = max(1e-6, (ax1 - ax0) * (ay1 - ay0))
        for j in range(i + 1, min(n_b, 120)):
            bx0, by0, bx1, by1 = boxes[j]
            ix = max(0.0, min(ax1, bx1) - max(ax0, bx0))
            iy = max(0.0, min(ay1, by1) - max(ay0, by0))
            if ix > 2 and iy > 2:
                ba = max(1e-6, (bx1 - bx0) * (by1 - by0))
                if (ix * iy) / min(aa, ba) > 0.15:
                    overlap_count += 1

    med_h = float(np.median(heights)) if heights else 0.0
    max_h = float(np.max(heights)) if heights else 0.0
    return {
        "ocr_box_count": float(len(boxes)),
        "ocr_word_count": float(words),
        "ocr_char_count": float(total_chars),
        "ocr_mean_conf": round(float(np.mean(confs)), 4) if confs else 0.0,
        "ocr_min_conf": round(float(np.min(confs)), 4) if confs else 0.0,
        "ocr_text_area_ratio": round(min(2.0, text_area / img_area), 4),
        "ocr_median_box_height_px": round(med_h, 2),
        "ocr_max_box_height_px": round(max_h, 2),
        "ocr_box_height_ratio": round(max_h / med_h, 3) if med_h > 0 else 1.0,
        "ocr_x_align_clusters": float(len(x_clusters)),
        "ocr_overlap_box_count": float(overlap_count),
        "ocr_truncation_proxy_count": float(trunc_count),
        "ocr_rtl_char_ratio": round(rtl_chars / max(1, total_chars), 4),
    }

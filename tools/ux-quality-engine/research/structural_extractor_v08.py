"""
UX Quality Engine V0.8 — Isolated Playwright DOM/CSS Structural Feature Extractor.

Runs in an isolated headless Chromium context:
  - java_script_enabled=False
  - service_workers="block"
  - All network requests aborted (zero external fetches, zero local file access)
  - Extracts deterministic DOM/CSS layout, typography, spacing, contrast, and WCAG 2.2 features.
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from playwright.sync_api import sync_playwright

STRUCTURAL_JS = r"""
() => {
  const vw = window.innerWidth || 1280;
  const vh = window.innerHeight || 800;
  const root = document.documentElement;
  const body = document.body || root;

  const parseColor = (str) => {
    if (!str) return null;
    const m = str.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/i);
    if (!m) return null;
    return {
      r: parseInt(m[1], 10),
      g: parseInt(m[2], 10),
      b: parseInt(m[3], 10),
      a: m[4] !== undefined ? parseFloat(m[4]) : 1.0,
    };
  };

  const relLum = (c) => {
    const ch = [c.r, c.g, c.b].map((v) => {
      const s = v / 255.0;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  };

  const contrastRatio = (fg, bg) => {
    const l1 = relLum(fg);
    const l2 = relLum(bg);
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  };

  const getEffectiveBg = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const st = getComputedStyle(cur);
      const bg = parseColor(st.backgroundColor);
      if (bg && bg.a > 0.15) {
        if (bg.a >= 0.99) return bg;
        // simple blend over white
        return {
          r: Math.round(bg.r * bg.a + 255 * (1 - bg.a)),
          g: Math.round(bg.g * bg.a + 255 * (1 - bg.a)),
          b: Math.round(bg.b * bg.a + 255 * (1 - bg.a)),
          a: 1.0,
        };
      }
      cur = cur.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1.0 };
  };

  const allEls = Array.from(document.querySelectorAll("*"));
  let visibleEls = 0;
  let maxDepth = 0;
  let overflowElCount = 0;
  let offscreenElCount = 0;
  let clippedTextCount = 0;
  let borderedArea = 0;
  let cardBorderCount = 0;
  let shadowCount = 0;
  let mediaFoldArea = 0;
  let visibleLeafArea = 0;

  const fontFamilies = new Set();
  const fontSizes = [];
  const headingSizes = [];
  const bodySizes = [];
  const lineHeightRatios = [];
  const bgColors = new Set();
  const textColors = new Set();
  const contrasts = [];
  let lowContrastCount = 0;
  const xBuckets = new Set();
  const leafRects = [];

  let linkCount = 0;
  let buttonCount = 0;
  let inputCount = 0;
  let imgCount = 0;
  let svgCount = 0;
  let headingCount = 0;
  let semanticLandmarkCount = 0;
  let missingAltCount = 0;
  let unlabeledInputCount = 0;
  let smallTarget24 = 0;
  let smallTarget44 = 0;
  let interactiveCount = 0;
  let zeroOutlineInteractive = 0;

  const interactiveBoxes = [];

  const getDepth = (el) => {
    let d = 0;
    let c = el;
    while (c && c.parentElement) { d++; c = c.parentElement; }
    return d;
  };

  for (const el of allEls) {
    const tag = el.tagName ? el.tagName.toLowerCase() : "";
    if (["script", "style", "meta", "link", "head", "title", "noscript"].includes(tag)) continue;

    const st = getComputedStyle(el);
    if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity || "1") === 0) continue;

    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) continue;

    visibleEls++;
    const d = getDepth(el);
    if (d > maxDepth) maxDepth = d;

    if (rect.right > vw + 2) overflowElCount++;
    if (rect.right < -2 || rect.left > vw + 2) offscreenElCount++;

    // Clipped text check
    const hasDirectText = Array.from(el.childNodes).some(
      (n) => n.nodeType === 3 && n.textContent && n.textContent.trim().length > 0
    );
    if (hasDirectText && (st.overflowX === "hidden" || st.overflowY === "hidden" || st.textOverflow === "ellipsis")) {
      if (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2) {
        clippedTextCount++;
      }
    }

    // Borders & shadows
    const bw = parseFloat(st.borderTopWidth || "0") + parseFloat(st.borderRightWidth || "0") +
               parseFloat(st.borderBottomWidth || "0") + parseFloat(st.borderLeftWidth || "0");
    if (bw > 0 && rect.width > 30 && rect.height > 20 && rect.width < vw * 0.98) {
      cardBorderCount++;
      borderedArea += Math.min(rect.width, vw) * Math.min(rect.height, vh);
    }
    if (st.boxShadow && st.boxShadow !== "none") shadowCount++;

    // Media in fold
    if (["img", "svg", "video", "canvas"].includes(tag) && rect.top < vh && rect.bottom > 0) {
      const ix = Math.max(0, Math.min(rect.right, vw) - Math.max(rect.left, 0));
      const iy = Math.max(0, Math.min(rect.bottom, vh) - Math.max(rect.top, 0));
      mediaFoldArea += ix * iy;
    }

    if (tag === "a") linkCount++;
    if (tag === "button" || st.cursor === "pointer" || el.getAttribute("role") === "button") buttonCount++;
    if (["input", "select", "textarea"].includes(tag)) {
      inputCount++;
      const hasLabel = Boolean(
        el.getAttribute("aria-label") ||
        el.getAttribute("aria-labelledby") ||
        el.getAttribute("placeholder") ||
        (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) ||
        el.closest("label")
      );
      if (!hasLabel) unlabeledInputCount++;
    }
    if (tag === "img") {
      imgCount++;
      const alt = el.getAttribute("alt");
      if (alt === null) missingAltCount++;
    }
    if (tag === "svg") svgCount++;
    if (/^h[1-6]$/.test(tag)) headingCount++;
    if (["header", "nav", "main", "footer", "section", "article", "aside"].includes(tag)) {
      semanticLandmarkCount++;
    }

    // Interactive target size (WCAG 2.2 SC 2.5.8 24x24 AA, SC 2.5.5 44x44 AAA)
    const isInteractive = (
      ["a", "button", "input", "select", "textarea"].includes(tag) ||
      ["button", "link", "menuitem", "tab", "checkbox", "radio", "switch"].includes((el.getAttribute("role") || "").toLowerCase()) ||
      el.hasAttribute("tabindex")
    );
    if (isInteractive && rect.top < vh * 2) {
      interactiveCount++;
      if (rect.width < 24 || rect.height < 24) smallTarget24++;
      if (rect.width < 44 || rect.height < 44) smallTarget44++;
      if (st.outlineStyle === "none" && st.outlineWidth === "0px") zeroOutlineInteractive++;
      if (interactiveBoxes.length < 150) {
        interactiveBoxes.push({ l: rect.left, t: rect.top, r: rect.right, b: rect.bottom });
      }
    }

    // Typography & contrast on direct text nodes
    if (hasDirectText) {
      const fs = parseFloat(st.fontSize || "16");
      fontSizes.push(Math.round(fs * 10) / 10);
      fontFamilies.add((st.fontFamily || "").split(",")[0].trim().replace(/['"]/g, "").toLowerCase());
      if (/^h[1-6]$/.test(tag)) headingSizes.push(fs);
      else bodySizes.push(fs);

      const lh = parseFloat(st.lineHeight);
      if (!Number.isNaN(lh) && fs > 0) lineHeightRatios.push(lh / fs);

      xBuckets.add(Math.round(rect.left / 8) * 8);
      if (leafRects.length < 200) {
        leafRects.push({ l: rect.left, t: rect.top, r: rect.right, b: rect.bottom });
      }
      visibleLeafArea += Math.min(rect.width, vw) * Math.min(rect.height, vh);

      const fg = parseColor(st.color);
      const bg = getEffectiveBg(el);
      if (fg && bg) {
        textColors.add(`${fg.r},${fg.g},${fg.b}`);
        bgColors.add(`${bg.r},${bg.g},${bg.b}`);
        const cr = contrastRatio(fg, bg);
        contrasts.push(cr);
        const isBold = parseInt(st.fontWeight || "400", 10) >= 700;
        const isLarge = fs >= 24 || (isBold && fs >= 18.66);
        const minReq = isLarge ? 3.0 : 4.5;
        if (cr < minReq) lowContrastCount++;
      }
    }
  }

  // Pairwise overlap among interactive boxes
  let overlapPairs = 0;
  for (let i = 0; i < interactiveBoxes.length; i++) {
    const a = interactiveBoxes[i];
    for (let j = i + 1; j < interactiveBoxes.length; j++) {
      const b = interactiveBoxes[j];
      const ix = Math.max(0, Math.min(a.r, b.r) - Math.max(a.l, b.l));
      const iy = Math.max(0, Math.min(a.b, b.b) - Math.max(a.t, b.t));
      if (ix > 2 && iy > 2) {
        const areaA = (a.r - a.l) * (a.b - a.t);
        const areaB = (b.r - b.l) * (b.b - b.t);
        const minArea = Math.min(areaA, areaB);
        if (minArea > 0 && (ix * iy) / minArea > 0.15) overlapPairs++;
      }
    }
  }

  // Vertical rhythm std
  const sortedY = leafRects.map((r) => r.t).sort((a, b) => a - b);
  const gaps = [];
  for (let i = 1; i < sortedY.length; i++) {
    const g = sortedY[i] - sortedY[i - 1];
    if (g > 1 && g < 300) gaps.push(g);
  }
  let yRhythmStd = 0;
  if (gaps.length > 1) {
    const meanG = gaps.reduce((a, b) => a + b, 0) / gaps.length;
    yRhythmStd = Math.sqrt(gaps.reduce((a, b) => a + (b - meanG) ** 2, 0) / gaps.length);
  }

  const text = (body.innerText || "").trim();
  const words = text ? text.split(/\s+/).length : 0;

  const sortedFs = [...fontSizes].sort((a, b) => a - b);
  const medianFs = sortedFs.length ? sortedFs[Math.floor(sortedFs.length / 2)] : 16;
  const minFs = sortedFs.length ? sortedFs[0] : 16;
  const maxFs = sortedFs.length ? sortedFs[sortedFs.length - 1] : 16;
  const distinctFs = new Set(sortedFs.map((x) => Math.round(x))).size;

  const sortedBody = [...bodySizes].sort((a, b) => a - b);
  const bodyFs = sortedBody.length ? sortedBody[Math.floor(sortedBody.length / 2)] : medianFs;
  const maxHeadingFs = headingSizes.length ? Math.max(...headingSizes) : maxFs;

  const sortedCr = [...contrasts].sort((a, b) => a - b);
  const minCr = sortedCr.length ? sortedCr[0] : 21.0;
  const medianCr = sortedCr.length ? sortedCr[Math.floor(sortedCr.length / 2)] : 21.0;

  const minLh = lineHeightRatios.length ? Math.min(...lineHeightRatios) : 1.5;

  const scrollW = Math.max(root.scrollWidth || 0, body.scrollWidth || 0);
  const scrollH = Math.max(root.scrollHeight || 0, body.scrollHeight || 0);
  const vpArea = vw * vh;
  const dir = (getComputedStyle(root).direction || getComputedStyle(body).direction || "ltr").toLowerCase();

  return {
    viewport_width: vw,
    viewport_height: vh,
    scroll_width: scrollW,
    scroll_height: scrollH,
    horizontal_overflow_px: Math.max(0, scrollW - vw),
    vertical_overflow_ratio: scrollH / vh,
    overflow_element_count: overflowElCount,
    offscreen_element_count: offscreenElCount,
    clipped_text_count: clippedTextCount,
    total_elements: allEls.length,
    visible_elements: visibleEls,
    max_dom_depth: maxDepth,
    word_count: words,
    char_count: text.length,
    link_count: linkCount,
    button_count: buttonCount,
    input_count: inputCount,
    img_count: imgCount,
    svg_count: svgCount,
    heading_count: headingCount,
    semantic_landmark_count: semanticLandmarkCount,
    distinct_font_families: fontFamilies.size,
    distinct_font_sizes: distinctFs,
    min_font_size_px: minFs,
    max_font_size_px: maxFs,
    median_font_size_px: medianFs,
    body_font_size_px: bodyFs,
    type_scale_ratio: bodyFs > 0 ? maxHeadingFs / bodyFs : 1.0,
    min_line_height_ratio: minLh,
    visible_area_coverage: Math.min(3.0, visibleLeafArea / vpArea),
    x_alignment_clusters: xBuckets.size,
    y_rhythm_std: yRhythmStd,
    card_border_count: cardBorderCount,
    bordered_surface_share: Math.min(2.0, borderedArea / vpArea),
    shadow_element_count: shadowCount,
    media_fold_share: Math.min(2.0, mediaFoldArea / vpArea),
    min_text_contrast: minCr,
    median_text_contrast: medianCr,
    low_contrast_text_count: lowContrastCount,
    distinct_bg_colors: bgColors.size,
    distinct_text_colors: textColors.size,
    interactive_count: interactiveCount,
    small_target_24_count: smallTarget24,
    small_target_44_count: smallTarget44,
    overlap_pair_count: overlapPairs,
    missing_alt_count: missingAltCount,
    unlabeled_input_count: unlabeledInputCount,
    zero_outline_interactive_count: zeroOutlineInteractive,
    is_rtl: dir === "rtl" ? 1 : 0,
  };
}
"""

STRUCTURAL_FEATURE_NAMES: List[str] = [
    "viewport_width", "viewport_height", "scroll_width", "scroll_height",
    "horizontal_overflow_px", "vertical_overflow_ratio",
    "overflow_element_count", "offscreen_element_count", "clipped_text_count",
    "total_elements", "visible_elements", "max_dom_depth",
    "word_count", "char_count", "link_count", "button_count", "input_count",
    "img_count", "svg_count", "heading_count", "semantic_landmark_count",
    "distinct_font_families", "distinct_font_sizes",
    "min_font_size_px", "max_font_size_px", "median_font_size_px",
    "body_font_size_px", "type_scale_ratio", "min_line_height_ratio",
    "visible_area_coverage", "x_alignment_clusters", "y_rhythm_std",
    "card_border_count", "bordered_surface_share", "shadow_element_count",
    "media_fold_share", "min_text_contrast", "median_text_contrast",
    "low_contrast_text_count", "distinct_bg_colors", "distinct_text_colors",
    "interactive_count", "small_target_24_count", "small_target_44_count",
    "overlap_pair_count", "missing_alt_count", "unlabeled_input_count",
    "zero_outline_interactive_count", "is_rtl",
]


class IsolatedStructuralExtractor:
    """Reusable isolated Playwright DOM/CSS extractor (no network, no JS)."""

    def __init__(self, width: int = 1280, height: int = 800):
        self.width = width
        self.height = height
        self._pw = None
        self._browser = None
        self._context = None
        self._page = None

    def __enter__(self) -> "IsolatedStructuralExtractor":
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)
        self._context = self._browser.new_context(
            viewport={"width": self.width, "height": self.height},
            java_script_enabled=False,
            service_workers="block",
        )
        self._context.route("**/*", lambda route: route.abort())
        self._page = self._context.new_page()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
        finally:
            if self._pw:
                self._pw.stop()

    def extract_html(self, html: str, screenshot_path: Optional[str] = None) -> Dict[str, Any]:
        assert self._page is not None
        self._page.set_content(html or "<html><body></body></html>", wait_until="domcontentloaded")
        metrics = self._page.evaluate(STRUCTURAL_JS)
        if screenshot_path:
            self._page.screenshot(path=screenshot_path, full_page=False)
        return metrics


def extract_single_html(html: str, width: int = 1280, height: int = 800) -> Dict[str, Any]:
    with IsolatedStructuralExtractor(width=width, height=height) as ext:
        return ext.extract_html(html)

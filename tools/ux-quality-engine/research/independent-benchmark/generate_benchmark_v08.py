"""
Generate 60 self-contained rendered HTML interfaces + screenshots (3 variants per brief x 20 briefs)
for the UXQE Independent Benchmark V0.8. Zero external assets, zero fabricated human ratings.
"""

import json
import sys
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parent
RESEARCH_DIR = BENCH_DIR.parent
sys.path.insert(0, str(RESEARCH_DIR))
from structural_extractor_v08 import IsolatedStructuralExtractor

HTML_DIR = BENCH_DIR / "html"
IMG_DIR = BENCH_DIR / "renders"
HTML_DIR.mkdir(parents=True, exist_ok=True)
IMG_DIR.mkdir(parents=True, exist_ok=True)

DOMAIN_CONTENT = {
    "SaaS": ("Billing & Plan", ["Pro Annual Plan", "Seats: 24 / 30", "Next Invoice: $1,440"], "Download PDF", "Upgrade Plan"),
    "CRM": ("Pipeline & Deals", ["Acme Corp — $48,000", "Globex — $22,500", "Initech — $15,000"], "New Deal", "Log Call"),
    "Dashboards": ("System Observability", ["API p99: 142ms", "Error Rate: 0.18%", "Active Alerts: 2"], "Acknowledge", "Inspect Trace"),
    "Healthcare": ("Patient Vitals & Triage", ["BP: 124/78 mmHg", "HR: 72 bpm", "SpO2: 98%"], "Order Lab", "Update Notes"),
    "Finance": ("Treasury Transfer", ["Amount: $125,000.00", "Beneficiary: Northwind Ltd", "Dual Approval: Pending"], "Approve Wire", "Hold Review"),
    "Operational_RTL": ("ניהול תורים ויומן", ["תור 09:30 — דנה לוי", "תור 10:15 — יוסי כהן", "תור 11:00 — מירב אברהם"], "קביעת תור", "שלח תזכורת"),
    "eCommerce": ("Order & Checkout", ["Ethiopian Single Origin", "2x 250g Whole Bean", "Subtotal: $38.00"], "Complete Order", "Apply Promo"),
    "Education": ("Course & Curriculum", ["CS301 Algorithms", "Credits: 4.0 | Mon/Wed 10:00", "Prereq: Passed"], "Enroll Now", "Check Conflict"),
    "Desktop": ("Timeline Studio", ["Track 1: Voiceover.wav", "Track 2: B-Roll_4K.mp4", "Duration: 02:14.08"], "Export 4K", "Split Clip"),
    "Mobile": ("Expense Split", ["Dinner — $84.60", "Split 3 ways ($28.20)", "Receipt OCR: Verified"], "Settle Up", "Add Receipt"),
    "Content": ("Investigative Report", ["Reading time: 11 min", "Updated Dec 2026", "3 Primary Sources Cited"], "Save Article", "Share Brief"),
    "Creative": ("Case Study 2026", ["Brand Identity & Motion", "Conversion +38%", "Role: Lead Design"], "View Prototype", "Contact Studio"),
}

AR_CONTENT = ("بوابة الخدمات البلدية", ["طلب رقم #4821 — قيد المراجعة", "تصريح بناء — مكتمل", "موعد المراجعة: الأحد 10:00"], "تقديم طلب", "تحديث الحالة")


def build_html(item: dict, variant: str) -> str:
    rtl = bool(item.get("rtl"))
    dark = item.get("theme") == "dark"
    is_mobile = item.get("platform") in ("mobile_app", "web_mobile")
    domain = item.get("domain", "SaaS")
    brief = item.get("design_brief", domain)
    eval_id = item["eval_id"]

    if eval_id == "UXQE-BM-007":
        title, kpis, cta1, cta2 = AR_CONTENT
        lang = "ar"
    elif rtl:
        title, kpis, cta1, cta2 = DOMAIN_CONTENT.get(domain, DOMAIN_CONTENT["Operational_RTL"])
        lang = "he"
    else:
        title, kpis, cta1, cta2 = DOMAIN_CONTENT.get(domain, DOMAIN_CONTENT["SaaS"])
        lang = "en"

    dir_attr = "rtl" if rtl else "ltr"
    bg = "#0f172a" if dark else "#f8fafc"
    card_bg = "#1e293b" if dark else "#ffffff"
    text_fg = "#f1f5f9" if dark else "#0f172a"
    muted_fg = "#94a3b8" if dark else "#475569"
    border_col = "#334155" if dark else "#cbd5e1"
    accent = "#38bdf8" if dark else "#2563eb"
    accent_fg = "#0f172a" if dark else "#ffffff"

    # Variant styling differences (clean vs dense vs flawed)
    if variant == "clean_balanced":
        pad = "24px"
        gap = "16px"
        h1_size = "24px"
        body_size = "15px"
        btn_pad = "10px 18px"
        btn_h = "44px"
        card_cols = "1fr" if is_mobile else "repeat(3, 1fr)"
        extra_css = ""
        broken_dir = dir_attr
    elif variant == "dense_compact":
        pad = "12px"
        gap = "8px"
        h1_size = "19px"
        body_size = "13px"
        btn_pad = "6px 12px"
        btn_h = "32px"
        card_cols = "1fr" if is_mobile else "repeat(3, 1fr)"
        extra_css = ".card { border-radius: 4px; } .subgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-top: 8px; }"
        broken_dir = dir_attr
    else:  # flawed_contrast_or_layout
        pad = "10px"
        gap = "6px"
        h1_size = "15px"  # weak hierarchy
        body_size = "14px"
        btn_pad = "2px 6px"
        btn_h = "18px"  # WCAG 2.2 SC 2.5.8 small target!
        muted_fg = "#475569" if dark else "#cbd5e1"  # low contrast!
        card_cols = "repeat(3, 1fr)"  # cramped on mobile!
        extra_css = ".clip { max-width: 110px; white-space: nowrap; overflow: hidden; }"
        broken_dir = "ltr" if rtl else dir_attr  # broken RTL if rtl!

    cards_html = "".join(
        f"""<div class="card">
          <div class="kpis-label clip">{k}</div>
          <div class="meta">Status: Active • Verified</div>
        </div>"""
        for k in kpis
    )

    return f"""<!doctype html>
<html lang="{lang}" dir="{broken_dir}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{eval_id} — {title}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: {pad};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: {bg}; color: {text_fg}; font-size: {body_size}; line-height: 1.5;
  }}
  header {{
    display: flex; justify-content: space-between; align-items: center;
    padding-bottom: 14px; border-bottom: 1px solid {border_col}; margin-bottom: {gap};
  }}
  h1 {{ margin: 0; font-size: {h1_size}; font-weight: 700; }}
  .brief {{ color: {muted_fg}; font-size: 13px; margin-top: 4px; }}
  .actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .btn {{
    display: inline-flex; align-items: center; justify-content: center;
    min-height: {btn_h}; padding: {btn_pad}; border-radius: 8px;
    font-weight: 600; font-size: 13px; border: 1px solid {border_col}; cursor: pointer;
    background: {card_bg}; color: {text_fg}; text-decoration: none;
  }}
  .btn-primary {{ background: {accent}; color: {accent_fg}; border-color: {accent}; }}
  .grid {{ display: grid; grid-template-columns: {card_cols}; gap: {gap}; }}
  .card {{
    background: {card_bg}; border: 1px solid {border_col};
    border-radius: 10px; padding: {pad};
  }}
  .kpis-label {{ font-weight: 600; margin-bottom: 6px; }}
  .meta {{ color: {muted_fg}; font-size: 12px; }}
  .panel {{
    margin-top: {gap}; background: {card_bg}; border: 1px solid {border_col};
    border-radius: 10px; padding: {pad};
  }}
  .bar-wrap {{ height: 10px; background: {border_col}; border-radius: 99px; overflow: hidden; margin-top: 10px; }}
  .bar-fill {{ width: 68%; height: 100%; background: {accent}; }}
  {extra_css}
</style>
</head>
<body>
  <header>
    <div>
      <h1>{title}</h1>
      <div class="brief">{brief}</div>
    </div>
    <div class="actions">
      <button class="btn">{cta2}</button>
      <button class="btn btn-primary">{cta1}</button>
    </div>
  </header>
  <main>
    <section class="grid" aria-label="Key metrics">
      {cards_html}
    </section>
    <section class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong>Operational Summary ({domain})</strong>
        <span class="meta">{eval_id}</span>
      </div>
      <div class="bar-wrap"><div class="bar-fill"></div></div>
      <p class="meta" style="margin-top:10px;">Self-contained benchmark interface rendered offline for blind human evaluation.</p>
    </section>
  </main>
</body>
</html>"""


def main():
    items = json.loads((BENCH_DIR / "pilot_items.json").read_text(encoding="utf-8"))
    variants = ["clean_balanced", "dense_compact", "flawed_variant"]
    records = []

    with IsolatedStructuralExtractor(1280, 800) as ext:
        for item in items:
            is_mob = item.get("platform") in ("mobile_app", "web_mobile")
            ext._page.set_viewport_size({"width": 390, "height": 844} if is_mob else {"width": 1280, "height": 800})
            for v in variants:
                sid = f"{item['eval_id']}__{v}"
                html = build_html(item, v)
                html_path = HTML_DIR / f"{sid}.html"
                img_path = IMG_DIR / f"{sid}.png"
                html_path.write_text(html, encoding="utf-8")
                metrics = ext.extract_html(html, screenshot_path=str(img_path))
                records.append({
                    "sample_id": sid,
                    "eval_id": item["eval_id"],
                    "variant_internal_tag": v,
                    "domain": item["domain"],
                    "platform": item["platform"],
                    "rtl": item["rtl"],
                    "theme": item["theme"],
                    "design_brief": item["design_brief"],
                    "html_relpath": f"html/{sid}.html",
                    "screenshot_relpath": f"renders/{sid}.png",
                    "structural_metrics": metrics,
                    "human_ratings": None,
                    "status": "awaiting_human_rating",
                })

    manifest = {
        "schema_version": "0.8.0",
        "total_briefs": len(items),
        "variants_per_brief": len(variants),
        "total_rendered_interfaces": len(records),
        "human_ratings_fabricated": False,
        "records": records,
    }
    (BENCH_DIR / "renders_manifest_v08.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated {len(records)} rendered interfaces & screenshots in {BENCH_DIR}")


if __name__ == "__main__":
    main()

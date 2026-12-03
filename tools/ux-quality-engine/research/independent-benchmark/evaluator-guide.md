# UXQE Independent Benchmark — Human Evaluator Guide (V0.8)

## Purpose
This benchmark evaluates **60 rendered interfaces** (3 blind variants across 20 product briefs covering SaaS, CRM, Dashboards, Healthcare, Finance, Hebrew/Arabic RTL, eCommerce, Education, Desktop, Mobile, Content, and Creative).
No model scores or variant tags are shown to raters.

## Workflow
1. Open `annotator.html` in a browser (from `tools/ux-quality-engine/research/independent-benchmark/`).
2. Load `renders_manifest_v08.json`.
3. Enter your `Rater ID`.
4. Rate each screen across the 5 dimensions (`1 = Poor` to `5 = Excellent`):
   - **Visual Aesthetics**: visual polish, balance, spacing, color harmony.
   - **Clarity & Hierarchy**: clear primary action, heading-to-body contrast, scanability.
   - **Usability & Task Fit**: appropriateness for the stated brief, platform, and density.
   - **Accessibility & Readability**: text contrast, readable font size, target size, proper RTL/LTR alignment.
   - **Overall Quality**: holistic judgment.
5. Check any **Component-level Defects** observed (`overflow`, `overlap`, `low_contrast`, `small_target`, `broken_rtl`, `clipped_text`, `clutter`, `weak_hierarchy`).
6. Set **Confidence (`1–5`)** or check **Abstain** if the brief/render is ambiguous.
7. Export `JSON` / `CSV`. To verify inter-rater reliability (IRR), load 2+ rater JSON files via the IRR selector.

---

## הנחיות למעריכים אנושיים (עברית)
1. פתחו את `annotator.html` וטענו את `renders_manifest_v08.json`.
2. המערכת מציגה את המסכים בסדר אקראי ועיוור (ללא ציון שם הווריאנט או ציון מודל).
3. דרגו כל ממשק מ־1 עד 5 בחמשת הממדים (אסתטיקה, בהירות והיררכיה, שימושיות, נגישות וקריאות, איכות כוללת), סמנו ליקויי רכיבים במידת הצורך, וציינו רמת ביטחון.
4. בסיום ייצאו JSON/CSV. לבדיקת עקביות בין־מעריכים (IRR), ניתן לטעון שני קובצי JSON של מעריכים שונים.

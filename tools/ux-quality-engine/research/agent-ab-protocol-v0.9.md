# Fair Agent A/B Evaluation Protocol — UX Quality Engine V0.9

## 1. Why V0.8 (3/3 vs 0/3) Was Invalid as an AI Agent Comparison
In V0.8 (`autonomous_loop_v08.py`), Agent A applied up to 4 regex patches directly mapped from UXQE defects while Agent B applied 1 fixed cosmetic padding tweak, and UXQE itself acted as the judge. That was a deterministic loop smoke test, not a fair AI agent A/B experiment, and regex HTML patching is NOT an AI agent.

## 2. Fair A/B Protocol Specification
- **Arm A (Control)**: Coding agent WITHOUT UXQE feedback.
- **Arm B (Treatment)**: Identical coding agent WITH structured UXQE JSON feedback (`wcag_criterion_engine_v09` + `check_brief_requirements` + domain calibration).
- **Controlled Constants**: Identical base model, identical design brief, identical initial codebase/HTML, identical token/API budget, identical `max_iters = 4`, identical build/test tools, identical timeout.
- **Judge Isolation**:
  - Development agents have **zero read/write access** to protected evaluation scripts, thresholds, or ground-truth oracles.
  - Outcomes are scored by an **independent judge**: Playwright functional E2E assertions, `independent_diagnostic_v09` (WCAG 2.2 + layout), `check_brief_requirements`, and blind human ratings via `annotator.html`.
- **Metrics**: Requirement completion rate, real defect fix rate, regressions introduced, iterations used, token cost, wall-clock time, visual quality, and recommendation utility.

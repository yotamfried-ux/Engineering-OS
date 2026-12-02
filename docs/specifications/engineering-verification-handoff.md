# Engineering Verification Engine — current state and continuation
Updated: 2026-12-02 | Implementation baseline V0.13 | Documentation reconciliation V0.13.1
Status: RESEARCH / NO_GO / NOT PRODUCTION-READY

## Objective
Build a deterministic, reusable software qualification pipeline orchestrated by self-hosted n8n, separate from the autonomous-agent system and the UI/UX ML project. Reuse the original Engineering-OS knowledge library. No LLM or AI call in the runtime testing pipeline. A developer/assistant may develop the pipeline outside runtime. Given an authorized project and exact revision, discover its stack, compile mandatory and project-specific tests, execute native tools in disposable qualified isolation, verify independent evidence, and produce a machine-readable and human-readable readiness report. Never claim absolute absence of defects. Mandatory missing/failed/blocked/unknown checks prevent release eligibility; owner approval is separate.

## Start here
- Repository: yotamfried-ux/Engineering-OS (not Improved); branch research/engineering-verification-engine. No main merge.
- [System specification](engineering-verification-engine.md), [research map](engineering-verification-research-map.md), [runner threat model](engineering-verification-runner-threat-model.md).
- [EOS testing map](../../patterns/testing/TESTING-KNOWLEDGE-MAP.md), [fast path](../../patterns/testing/FAST-PATH.json), [project qualification](../../patterns/testing/project-qualification.md), [manifest](../../templates/testing/test-manifest.yaml), [qualification report](../../templates/testing/qualification-report.md), [release gates](../../capability-registry/release-readiness/RELEASE-EVIDENCE-AND-GATES.md).
- Use the connected self-hosted n8n instance, not n8n cloud. Verify live state and read current tools' schemas before edits. Do not touch other projects.

## Verified n8n inventory
All nine workflows were confirmed inactive during documentation reconciliation. Manual, limited research scope only; no production activation.
| Workflow | ID | Evidence / limit |
|---|---|---|
| Readiness policy pilot | ALyIEQJ8wJynKa5X | 19/19 synthetic |
| Project discovery pilot | 4J2Facm84SMzCcUN | 21/21 synthetic |
| Mandatory policy compiler | 5VrdR3f53EQffIF3 | 20/20 synthetic |
| Plan-bound readiness | dR3xsphX7EGqnKVJ | 30/30 synthetic |
| Read-only repository acquisition | Q8O18Y6E5KfuNg6S | V0.5 real pinned public Tori inventory: 697 files, 40 direct/dev dependencies, 47 API routes, 17 NOT_TESTED gates; ten altered-response controls blocked; no application execution |
| Runner admission broker | 6sbMOwoMv63RKQI7 | 28/28 synthetic; no dispatch authority |
| CI metadata contract | 4ym34Q0PdamDGVIe | 26/26 synthetic |
| Live CI metadata ingestion | 2Kve7F7xnz7vIplE | V0.9 fixed public run metadata, no artifact bytes verified inside this workflow |
| Archive byte verification | xETkHc0hKJHijyl0 | V0.10 fixed historical mirrored ZIP and member digest verified in n8n; five altered-response controls blocked before decompression; direct unauthenticated artifact endpoint returned 401 |
Latest V0.13 regression 144/144 across six contract suites (executions 65221–65226). Not a rerun of every historical suite. No new execution during documentation-only reconciliation.

## Tool qualification evidence
| Tool | Scope | Native controls | Contract tests | Verified record |
|---|---|---:|---:|---|
| CPython compiler | Compile-only, no target bytecode execution | 11 fixture tests (includes validation) | included | [V0.6 adapter](../../tools/engineering-verification/fixture-syntax/syntax_adapter.py) |
| Gitleaks 8.30.1 | Clean, synthetic canary, default GitHub PAT rule, allowlist | 4/4 | 14/14 | [V0.8](../../tools/engineering-verification/evidence/v0.8-gitleaks-fixture-ci.json) |
| OSV-Scanner 2.7.1 | One pinned historical advisory, lodash 4.17.20 vs 4.17.21; not complete DB | 2/2 | 17/17 | [V0.11](../../tools/engineering-verification/evidence/v0.11-osv-pinned-fixture-ci.json) |
| Semgrep CE 1.187.0 | Three local Python syntactic rules, six small controls | 6/6 | 17/17 | [V0.12](../../tools/engineering-verification/evidence/v0.12-semgrep-pinned-fixture-ci.json) |
| Vitest 5.0.4 / Vite 8.0.10 | Booking-logic fixtures, two selected mutations, skipped/missing tests | 5/5 | 21/21 | [V0.13](../../tools/engineering-verification/evidence/v0.13-vitest-fixture-ci.json) |
Other evidence: local HMAC-SHA256/SQLite verifier 24/24; local archive verifier 13/13; provider archive V0.9 independently downloaded and hashed; V0.10 mirror verified in n8n. These are separate historic experiments, not a single E2E qualification. Last increment 170/170 = 144 n8n contract cases + 21 Vitest normalization tests + 5 actual fixture controls. Do not sum overlapping historical regression totals. No runtime LLM. No representative precision/recall or project readiness demonstrated.

## What is not complete
- Generalized project admission and authoritative scope/manifest; authenticated owner approvals; immutable tool catalog; dispatch from n8n to runner; integrated protected ledger and independent signer/collector.
- Independent qualification of execution isolation (G4/G7/G8), actual resource/network/credential probes, timeout descendant cleanup, hard streaming caps, teardown; no arbitrary target code execution until applicable gates pass. Semgrep successfully used constrained Docker for benign fixtures, not proof of isolation. Vitest fixture CI did not use equivalent independently verified boundaries.
- Artifact source retrieval: public metadata works; direct archive download requires Actions-read authorization. Historical sanitized mirror is not a general solution, not a bypass for expiry. Do not broaden credentials, publish private data or present provider digest as independent attestation.
- Vitest exact direct versions installed with npm lifecycle scripts disabled; transitive lock regenerated per run, observed lock SHA-256 recorded but full reviewed lock not committed. Need fix dependency reproducibility and review supply chain. Prior Node action deprecation warning still open.
- Existing scanner/unit adapters are fixture-specific. No generalized runner, full application scan, E2E, performance, API/DB integration, accessibility, DAST, recovery, operational validation, representative benchmark, unified production report or MCP service.
- Nine n8n drafts inactive, no production changes or main merge. No new permission or paid resource approved.

## Next execution order (proposed engineering priorities)
1. Read the three canonical docs, evidence, current branch and live n8n inventory. Resolve inconsistencies before modifying code. Continue V0.14; do not restart or claim old tests as new.
2. Qualify Playwright on a self-authored disposable local browser application (not Tori or any live target). Use fixed package/browser versions, vetted lock, bounded execution and loopback-only fixture; no external network during tests where feasible, no production credentials. Establish RED/GREEN for normalizer, real browser controls for successful journey, intentionally broken journey, missing/skipped required checks and failure of backend authoritative assertion where relevant. Reject false green, empty reports and identity mismatches. Distinguish browser E2E from mocked UI-only tests. If needed, first fix Vitest lock reproducibility and qualify safe runner controls; do not pretend infrastructure is ready.
3. Develop axe-core accessibility, API contract/integration and pgTAP authorization/migration, then OWASP ZAP only against explicitly authorized disposable local fixture, k6 bounded load, resilience/observability/recovery. Expand native tool selection by stack; do not assume the initial ten-tool list is exhaustive.
4. In parallel planning, close general runner G1–G8 and protected evidence admission; implement approved read-only Actions artifact retrieval only with authorization and narrowly scoped credential, immutable plan/tool/runtime bindings and replay prevention; wire actual n8n -> runner -> verified evidence -> policy report. Never treat fixture verification as production approval. No new paid infrastructure or security-sensitive authority without owner approval.
5. Build representative independently labeled corpora and holdout by project from authoritative EOS sources (OWASP Benchmark/Juice Shop etc. subject to license and safe environment); record source/license/version/hash; measure detection by class, false positives/negatives, coverage, reproducibility, cost/time; unknown not counted as true negative. Use negative/mutation controls and independent expected outcomes. Add consolidated per-gate report and audit trail. Pilot on authorized disposable copies of real projects only when isolation and admission are qualified.
6. After each increment run relevant RED/GREEN tests and regressions, read real job logs, save actual evidence, update all three canonical docs and this handoff, report blockers and decisions. Do not activate production, merge main or grant release authority without explicit authorization.

## Reporting
Report exact revision, workflow/run IDs, observed test counts, scope, evidence links and limitations. Distinguish synthetic tests, actual native tool fixtures and actual authorized application tests; preserve failed attempts. Continue implementation in the current response; no promises of future background work.

## V0.14 partial increment (2026-12-03)
Status: NO_GO; V0.13 remains the last native-tool-qualified baseline. GitHub branch starting head ffe5c59b64698954137aa3e4b581ea48864abe4a; no main merge. [Observed evidence](../../tools/engineering-verification/evidence/v0.14-partial-local.json).
- Recovered original GitHub Actions artifact 15659550607 from run 46979301264 via existing connector; independently hashed ZIP bytes (9482 bytes) and original lock member (38017 bytes). Both SHA-256 values match V0.13. Lock has 67 package entries including root, all non-root entries have npm registry resolved URL and integrity; fsevents has install script. This is structural inspection only, not dependency security audit. Full lock not yet committed and npm ci not rerun against it; do not regenerate lock and claim identical reproduction. Preserve exact recovered bytes and commit a reviewed lock, use npm ci with lifecycle scripts disabled, compare SHA-256 and record actual Node/npm versions in the next authorized fixture CI.
- Browser normalizer [candidate](../../tools/engineering-verification/browser-runner/): local RED 10 expected assertion failures out of 11 tests (exit 1), GREEN 11/11 (exit 0). Handles missing/duplicate/skipped cases, invalid data, wrong run identity, inconsistent logical exit and known failures; never authorizes release. This is synthetic contract qualification, not proof of raw report authenticity or native Playwright runner exit. No independent issuer or general evidence parser.
- Native probe on self-authored loopback booking fixture (Playwright Python 1.57.0, Chromium 144.0.7559.96) stopped at first navigation with ERR_BLOCKED_BY_ADMINISTRATOR; zero of five planned browser scenarios completed. Initial local root probe had browser sandbox disabled; it cannot establish isolation. Committed candidate now requires browser sandbox enabled, reports ERROR on exception, and was not executed in this increment. No attempt to override environment policy. Do not mark any E2E gate PASS. Five fixture scenarios: clean, submit failure, successful-looking UI with backend data loss, omitted mandatory assertion, skipped mandatory assertion. Backend records are in-memory test state, not database qualification. Next use a supported disposable non-root fixture runner with sandbox and loopback access, pin dependencies/browser, externally enforce network/time/resource limits and validate teardown. No arbitrary target project execution.
- Live n8n inventory confirmed nine inactive workflows; six existing manual synthetic contract suites freshly rerun: 65238 (19), 65239 (21), 65241 (20), 65242 (30), 65243 (28), 65244 (26): 144/144 passed, no failures. No workflow edit, activation, new credential, dispatch or production change. Combined with 11 local browser contracts, 155/155 synthetic assertions in separate suites; zero new native functional browser results. General n8n-to-runner/evidence/report integration and protected replay ledger remain open.

### Resume order
1. Retrieve verified lock artifact while available; commit exact lock bytes and enforce pinned npm ci. Do not count archive recovery as installation reproduction.
2. Run committed browser candidate only in explicitly supported isolated fixture environment; do not disable browser sandbox or bypass administrator restrictions. Verify native controls, report normalization and independent receipt integration. Then axe-core, API/DB and subsequent R07–R12 work.
3. Keep V0.14 partial until actual browser fixture results and evidence are captured. All runner qualification blockers remain.

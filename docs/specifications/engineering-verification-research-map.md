# Engineering Verification Engine — research map
Updated: 2026-12-02 | Version 0.4 | Companion: [specification](engineering-verification-engine.md)

## Research method
Use existing EOS [testing source map](../../patterns/testing/TESTING-KNOWLEDGE-MAP.md), [qualification](../../patterns/testing/project-qualification.md), [security registry](../../capability-registry/security/README.md) and [release evidence](../../capability-registry/release-readiness/RELEASE-EVIDENCE-AND-GATES.md) first. Every candidate source must have owner, canonical URL, license/use terms, exact version or revision, retrieval date, method, known limitations and reproducible evidence. Official standards/vendor docs outrank community examples. Links below are research starting points from existing EOS knowledge or proposed upstreams; no new external source or benchmark was independently qualified during this increment.

## Research workstreams
| ID | Question / candidate sources | Experiment and evidence | State |
|---|---|---|---|
| R01 | Deterministic inventory and capability inference; EOS fast path; Git tree and manifest formats | Independently label repo/commit/component truth; test mixed, unsupported, truncated and misleading inventories; precision/recall per surface, critical omissions, exact reproduction | Synthetic pilot 16/16; real benchmark pending |
| R02 | Independent policy and applicability; EOS qualification + OWASP ASVS, NIST SSDF, WCAG | Versioned mapping from requirements to layers; test missing, conflicting, malicious policy override and approved N/A; 0 false green on required gates | Fixed baseline 19/19; mandatory policy compiler 20/20 synthetic cases; plan-bound evaluator 30/30 synthetic; independent scope approval and durable policy identity pending |
| R03 | Execution isolation and supply chain; OCI/container runtime docs, SLSA, NIST SSDF | Threat model; benign sandbox boundary probes, resource limits, network allowlist, dependency installation isolation, no production access, teardown | Pending |
| R04 | Evidence integrity; SLSA provenance, in-toto, Sigstore and EOS evidence requirements | Verify artifact bytes, issuer, identity, policy hash, freshness and anti-replay; forged/missing/changed evidence must block | Native SHA-256 plan binding and synthetic receipt validation 30/30; artifact bytes, issuer authentication and durable replay prevention pending |
| R05 | Build/unit/coverage; native runners Vitest/Jest/pytest, EOS fast path | Pin tools; known build/type/unit defects, clean controls, empty/skip/timeout/parser cases; independently confirm status | Pending |
| R06 | Integration/API/DB; Testcontainers, OpenAPI/Pact/Schemathesis, pgTAP, Supabase RLS docs | Disposable DB and services; schema drift, invalid requests, cross-tenant roles, migration and persistence; verify backend state | Pending |
| R07 | UI and mobile; Playwright, Maestro, Appium, axe-core/WCAG | Real browser/device journeys, backend assertions, viewport and keyboard/assistive checks; known regression fixtures | Pending |
| R08 | Security; EOS security registry, OWASP ASVS/WSTG/API Security/MASVS, Gitleaks, OSV, Trivy, ZAP, Semgrep, MobSF | Known vulnerabilities and clean controls in disposable authorized systems; report detection by class, false positives, scan scope and tool versions; no production scanning | Pending |
| R09 | Load and recovery; k6, Google SRE, Toxiproxy, provider recovery docs | Reproducible workloads with defined p95/p99, errors and saturation; outage/duplicate/retry/restore drills; RTO/RPO and teardown | Pending |
| R10 | Test quality; Stryker, Hypothesis, fast-check, fuzzing references in EOS | Known seeded defects and clean controls, mutation survival, property counterexamples, flaky tests across repeat runs | Pending |
| R11 | Release reporting and automation; EOS report/manifest, SARIF, JUnit XML, CycloneDX/SPDX | Golden report fixtures; malformed/unsupported adapter reports fail closed; reconcile missing gates, raw evidence and owner approval | Pending |
| R12 | Dataset/benchmark governance; official tool test suites, OWASP Benchmark, deliberately vulnerable apps (e.g. Juice Shop), independently seeded internal fixtures | License, isolated runtime, independent labels, no production data, project-level train/dev/holdout separation; do not tune on holdout; evaluate across stacks | Candidate sources, not acquired |
| R13 | Token and compute efficiency | Compare manual AI testing workflow vs deterministic pipeline for same scoped requirements, same target and ground truth; measure LLM calls, tokens, CPU/memory, wall time and cost per verified capability | No runtime LLM in four synthetic pilots; savings unmeasured |
| R14 | Business-specific requirements, legal/operational gates and UX ML integration | Evaluate approved capability manifests, uncovered journeys, specialist review and independently calibrated UX output; no substitution for security or release authority | Pending |

## Benchmark protocol
1. Register candidates with provenance and licenses; freeze exact revisions and tools. Prefer documented reference implementations and controlled synthetic fault fixtures. Store labels independently from code under test.
2. Partition by project/family to prevent leakage, including clean controls and defects with independently confirmed outcomes. Keep holdout untouched until candidate policy is frozen.
3. Measure TP/FP/FN/TN per applicable defect/surface class, recall/precision, false-green rate on known critical blockers, invalid-evidence rejection, unsupported/incomplete coverage rate, repeatability, duration and cost. Treat untested/unknown separately; do not count as TN or PASS.
4. Compare baseline and candidate on identical inputs, with raw evidence, environment, versions and hashes. Retain all failures and reruns. Report confidence intervals when sample size supports them.
5. Initial hard acceptance proposals: all known critical fixture failures block; no missing/invalid required evidence yields qualification; all scoped negative-control scenarios behave as expected; no LLM calls; no unsafe execution. These are proposed acceptance gates, not proven real-world guarantees. Numerical performance/accuracy thresholds require calibration and owner approval.
6. Requalification on source/tool/policy/adapter updates; review new research results without automatic production changes. No continuous research workflow has been enabled for this project.

## Priority for next increment
R01 real read-only corpus with exact commit/tree identity; R02 mandatory policy compiler synthetic pilot now reconciles discovery and baseline, and the integrated pilot now binds receipt evaluation to a compiled plan digest; independently approved scope/applicability and durable plan identity remain; R03/R04 runner and evidence threat model before real execution. Then implement R05 adapters as smallest executable vertical slice (one clean and one known-bad fixture). Freeze requirements before broader R06–R14 rollout.

## V0.3 experiment record
- R02: RED compiler stub failed the expected positive/mandatory cases; GREEN 20/20 synthetic cases. All cases preserved NO_GO, no execution/release authority and NOT_TESTED for planned checks. Unknown/disagreeing scope requires review; invalid inventory blocks; caller override and claimed PASS do not influence policy. Dual-mobile check IDs separate platform evidence. No live policy governance or plan digest is implemented.
- Regression: R01 synthetic discovery 16/16; R02 fixed baseline evaluation 19/19. Total 55/55 synthetic cases across three suites, not a measure of software defect detection. No external sources newly validated or real benchmark acquired.
- Research gaps: policy/plan identity and evidence binding, component-specific checks, authenticated scope, justified N/A, actual adapter versions, isolated runners. No threshold calibration or real savings measurement.

## V0.4 experiment record
- R02/R04: integrated discovery → policy → canonical plan SHA-256 → synthetic receipts → dynamic readiness evaluator. RED failed expected contract assertions after correcting a sandbox restriction (native credential-free hash node used instead of disallowed crypto import). GREEN 30/30, including 3 complete plans and 27 expected NO_GO decisions. Exact blocker codes checked. No change to server permissions.
- Fresh regression: fixed readiness 19/19, discovery 16/16, compiler 20/20. Total 85/85 synthetic cases. No external benchmark acquired, no real scanner or application test executed.
- Research limitations: hash binds plan content but does not authenticate authority or artifact bytes; timestamps and boundary claims are simulated, duplicate receipt protection only within a bundle. Real scope/commit acquisition, pinned adapters, durable replay store and independent evidence custody remain pending. Prioritize read-only acquisition and isolated runner threat model before active scanning.

## Canonical research starting points
- https://owasp.org/www-project-application-security-verification-standard/
- https://owasp.org/www-project-web-security-testing-guide/
- https://csrc.nist.gov/Projects/ssdf
- https://www.w3.org/TR/WCAG22/
- https://slsa.dev/ ; https://in-toto.io/ ; https://www.sigstore.dev/
- https://playwright.dev/ ; https://testcontainers.com/ ; https://docs.pact.io/
- https://docs.schemathesis.io/ ; https://pgtap.org/
- https://github.com/gitleaks/gitleaks ; https://google.github.io/osv-scanner/ ; https://trivy.dev/ ; https://www.zaproxy.org/
- https://grafana.com/docs/k6/ ; https://sre.google/books/
- https://stryker-mutator.io/ ; https://hypothesis.readthedocs.io/ ; https://fast-check.dev/
- https://owasp.org/www-project-benchmark/ ; https://owasp.org/www-project-juice-shop/

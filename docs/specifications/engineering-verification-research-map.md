# Engineering Verification Engine — research map
Updated: 2026-12-02 | Version 0.6 | Companion: [specification](engineering-verification-engine.md)

## Research method
Use existing EOS [testing source map](../../patterns/testing/TESTING-KNOWLEDGE-MAP.md), [qualification](../../patterns/testing/project-qualification.md), [security registry](../../capability-registry/security/README.md) and [release evidence](../../capability-registry/release-readiness/RELEASE-EVIDENCE-AND-GATES.md) first. Every candidate source must have owner, canonical URL, license/use terms, exact version or revision, retrieval date, method, known limitations and reproducible evidence. Official standards/vendor docs outrank community examples. Links below are research starting points from existing EOS knowledge or proposed upstreams; V0.5 includes a real public GitHub read-only experiment against one pinned owner project; external standards/benchmark candidates remain unqualified.

## Research workstreams
| ID | Question / candidate sources | Experiment and evidence | State |
|---|---|---|---|
| R01 | Deterministic inventory and capability inference; EOS fast path; Git tree and manifest formats | Independently label repo/commit/component truth; test mixed, unsupported, truncated and misleading inventories; precision/recall per surface, critical omissions, exact reproduction | Discovery 21/21; one real pinned GitHub acquisition, 10/10 modified-response controls; representative benchmark pending |
| R02 | Independent policy and applicability; EOS qualification + OWASP ASVS, NIST SSDF, WCAG | Versioned mapping from requirements to layers; test missing, conflicting, malicious policy override and approved N/A; 0 false green on required gates | Fixed baseline 19/19; mandatory policy compiler 20/20 synthetic cases; plan-bound evaluator 30/30 synthetic; broker contract 28/28; independent scope approval and durable policy identity pending |
| R03 | Execution isolation and supply chain; OCI/container runtime docs, SLSA, NIST SSDF | Threat model; benign sandbox boundary probes, resource limits, network allowlist, dependency installation isolation, no production access, teardown | Threat model + 28/28 synthetic broker admission cases; no runner or isolation probes executed |
| R04 | Evidence integrity; SLSA provenance, in-toto, Sigstore and EOS evidence requirements | Verify artifact bytes, issuer, identity, policy hash, freshness and anti-replay; forged/missing/changed evidence must block | Native SHA-256 plan binding and synthetic receipt validation 30/30; real manifest Git blob SHA-1 verified; test artifact bytes, issuer authentication and durable replay prevention pending |
| R05 | Build/unit/coverage; native runners Vitest/Jest/pytest, EOS fast path | Pin tools; known build/type/unit defects, clean controls, empty/skip/timeout/parser cases; independently confirm status | Native CPython fixture syntax adapter 11/11; project build/unit/coverage pending |
| R06 | Integration/API/DB; Testcontainers, OpenAPI/Pact/Schemathesis, pgTAP, Supabase RLS docs | Disposable DB and services; schema drift, invalid requests, cross-tenant roles, migration and persistence; verify backend state | Pending |
| R07 | UI and mobile; Playwright, Maestro, Appium, axe-core/WCAG | Real browser/device journeys, backend assertions, viewport and keyboard/assistive checks; known regression fixtures | Pending |
| R08 | Security; EOS security registry, OWASP ASVS/WSTG/API Security/MASVS, Gitleaks, OSV, Trivy, ZAP, Semgrep, MobSF | Known vulnerabilities and clean controls in disposable authorized systems; report detection by class, false positives, scan scope and tool versions; no production scanning | Pending |
| R09 | Load and recovery; k6, Google SRE, Toxiproxy, provider recovery docs | Reproducible workloads with defined p95/p99, errors and saturation; outage/duplicate/retry/restore drills; RTO/RPO and teardown | Pending |
| R10 | Test quality; Stryker, Hypothesis, fast-check, fuzzing references in EOS | Known seeded defects and clean controls, mutation survival, property counterexamples, flaky tests across repeat runs | Pending |
| R11 | Release reporting and automation; EOS report/manifest, SARIF, JUnit XML, CycloneDX/SPDX | Golden report fixtures; malformed/unsupported adapter reports fail closed; reconcile missing gates, raw evidence and owner approval | Pending |
| R12 | Dataset/benchmark governance; official tool test suites, OWASP Benchmark, deliberately vulnerable apps (e.g. Juice Shop), independently seeded internal fixtures | License, isolated runtime, independent labels, no production data, project-level train/dev/holdout separation; do not tune on holdout; evaluate across stacks | Candidate sources, not acquired |
| R13 | Token and compute efficiency | Compare manual AI testing workflow vs deterministic pipeline for same scoped requirements, same target and ground truth; measure LLM calls, tokens, CPU/memory, wall time and cost per verified capability | No runtime LLM in five pilots, including actual read-only acquisition; savings unmeasured |
| R14 | Business-specific requirements, legal/operational gates and UX ML integration | Evaluate approved capability manifests, uncovered journeys, specialist review and independently calibrated UX output; no substitution for security or release authority | Pending |

## Benchmark protocol
1. Register candidates with provenance and licenses; freeze exact revisions and tools. Prefer documented reference implementations and controlled synthetic fault fixtures. Store labels independently from code under test.
2. Partition by project/family to prevent leakage, including clean controls and defects with independently confirmed outcomes. Keep holdout untouched until candidate policy is frozen.
3. Measure TP/FP/FN/TN per applicable defect/surface class, recall/precision, false-green rate on known critical blockers, invalid-evidence rejection, unsupported/incomplete coverage rate, repeatability, duration and cost. Treat untested/unknown separately; do not count as TN or PASS.
4. Compare baseline and candidate on identical inputs, with raw evidence, environment, versions and hashes. Retain all failures and reruns. Report confidence intervals when sample size supports them.
5. Initial hard acceptance proposals: all known critical fixture failures block; no missing/invalid required evidence yields qualification; all scoped negative-control scenarios behave as expected; no LLM calls; no unsafe execution. These are proposed acceptance gates, not proven real-world guarantees. Numerical performance/accuracy thresholds require calibration and owner approval.
6. Requalification on source/tool/policy/adapter updates; review new research results without automatic production changes. No continuous research workflow has been enabled for this project.

## Priority for next increment
R01 generalize independently approved read-only acquisition beyond the one pinned public repository, then build a representative corpus with exact commit/tree identity; R02 mandatory policy compiler synthetic pilot now reconciles discovery and baseline, and the integrated pilot now binds receipt evaluation to a compiled plan digest; independently approved scope/applicability and durable plan identity remain; R03/R04 qualify the proposed [runner isolation and evidence threat model](engineering-verification-runner-threat-model.md) before real execution. Then implement R05 adapters as smallest executable vertical slice (one clean and one known-bad fixture). Freeze requirements before broader R06–R14 rollout.

## V0.3 experiment record
- R02: RED compiler stub failed the expected positive/mandatory cases; GREEN 20/20 synthetic cases. All cases preserved NO_GO, no execution/release authority and NOT_TESTED for planned checks. Unknown/disagreeing scope requires review; invalid inventory blocks; caller override and claimed PASS do not influence policy. Dual-mobile check IDs separate platform evidence. No live policy governance or plan digest is implemented.
- Regression: R01 synthetic discovery 16/16; R02 fixed baseline evaluation 19/19. Total 55/55 synthetic cases across three suites, not a measure of software defect detection. No external sources newly validated or real benchmark acquired.
- Research gaps: policy/plan identity and evidence binding, component-specific checks, authenticated scope, justified N/A, actual adapter versions, isolated runners. No threshold calibration or real savings measurement.

## V0.4 experiment record
- R02/R04: integrated discovery → policy → canonical plan SHA-256 → synthetic receipts → dynamic readiness evaluator. RED failed expected contract assertions after correcting a sandbox restriction (native credential-free hash node used instead of disallowed crypto import). GREEN 30/30, including 3 complete plans and 27 expected NO_GO decisions. Exact blocker codes checked. No change to server permissions.
- Fresh regression: fixed readiness 19/19, discovery 16/16, compiler 20/20. Total 85/85 synthetic cases. No external benchmark acquired, no real scanner or application test executed.
- Research limitations: hash binds plan content but does not authenticate authority or artifact bytes; timestamps and boundary claims are simulated, duplicate receipt protection only within a bundle. Real scope/commit acquisition, pinned adapters, durable replay store and independent evidence custody remain pending. Prioritize read-only acquisition and isolated runner threat model before active scanning.

## V0.5 experiment record
- Real read-only acquisition: public Appointment-scheduling-system, pinned commit 57f30cb64411bb5c473c5973d1d19871743cd49b, tree 35a0f4b0bcb64f55f9618385c4787d18c68f2328, root package.json blob 29837af1ef0da6e9eeb0eb4efb3790213033bf89. Actual n8n HTTPS GET results matched independently retrieved GitHub metadata; native Git blob SHA-1 recomputation verified decoded manifest bytes. 898 entries, 697 files, 40 direct/development package names, 47 App Router API routes. No target execution. No independent commit/tree recomputation or signature verification.
- Initial run exposed missing Next.js API detection (REVIEW_REQUIRED). Five synthetic discovery regression cases: RED on three missing API classifications; GREEN 21/21. Updated all discovery snapshots; final live run identified web/API/database/Supabase and JavaScript, produced 17 NOT_TESTED checks, PLAN_DRAFT/NO_GO and zero mismatch against the fixed scope. No release/execution authorization.
- Acquisition negative controls: 10/10 expected block reasons in recorded-response tests: truncated tree, wrong commit/tree, duplicate path, unsupported symlink, wrong manifest SHA, changed valid JSON bytes with original blob identity, malformed JSON, HTTP failure and extra manifest. Preliminary malformed mutation blocked before digest; distinct valid-JSON mutation exercised digest guard.
- Regression: 19/19 fixed readiness, 21/21 discovery, 20/20 compiler, 30/30 plan-bound = 90/90 synthetic tests; separate 10 controls and one real successful acquisition. No actual security/functional tests or new external benchmark. No claims of application quality.
- R03/R04: proposed runner threat model, job/receipt contract and G1–G8 qualification gates recorded. Still no isolated runner or tool execution. Next qualify the boundary, then first pinned static adapter with clean and known-fault fixtures. Open decisions remain documented.

## V0.6 experiment record
- R03/G2: 28/28 fixed-fixture n8n admission contract; 27 invalid requests blocked and one simulated admission, actual dispatch always false. No real isolation/resource limits or authenticated approval tested. Fixture clock is fixed. RED 65125; GREEN 65126.
- R05: actual CPython 3.13.5 compile-only adapter on self-authored fixture bytes, 11/11 unit tests after RED. Input size cap 64 KiB; sanitized output and input SHA-256; no bytecode execution. This is a narrow compiler adapter, not security scanner, general build or independent runner. Tested repository blobs match local tested files. See [adapter](../../tools/engineering-verification/fixture-syntax/syntax_adapter.py) and [tests](../../tools/engineering-verification/fixture-syntax/test_syntax_adapter.py).
- Fresh regression 90/90; with broker 118/118 synthetic contract cases; separately 11/11 actual compiler-fixture tests. Previous 10/10 acquisition response controls not rerun. No benchmark coverage or defect-detection accuracy claimed. No deployment, no new cloud resource and no target application testing.
- R03/R04 blockers: independent runner availability and cost unverified; tool catalog and approval authority still simulated; real resource limits/network/credentials/teardown and independent evidence collection/replay gates pending. Local available environment had Python but not Gitleaks, OSV-Scanner or Semgrep; do not equate syntax validation with security. Next verify approved backend, qualify isolation using benign probes, then connect pinned external tools and independent receipts.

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

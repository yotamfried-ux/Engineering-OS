# Engineering Verification Engine — system specification
Version: 0.2 | Updated: 2026-12-02 | State: research / isolated draft, NOT production-ready

## Objective and boundaries
Build an autonomous, deterministic, reusable software qualification pipeline orchestrated by n8n. No LLM calls at runtime, no AI-generated verdicts. Reduce AI engineering cost by delegating discovery, approved test execution, evidence normalization, diagnosis and report generation to independently governed software. Existing EOS is a knowledge library, not the runtime. Reuse its capability registry, source policy, test manifest, qualification and release gates. Keep runtime and approval authority separate from the agent system and the UX ML project. UX ML may later provide scoped evidence, never override a hard gate. Human authorization remains required for production deployment, specialist/legal judgments and risk acceptance.

## Current implementation and evidence
- Readiness policy pilot: four-node inactive manual n8n workflow; fixed web baseline of 13 categories (build, unit, integration, contract, e2e, secrets, dependencies, authorization, security, performance, recovery, observability, accessibility). RED observed on complete synthetic bundle; GREEN 19/19 synthetic cases, 0 failures. Rejects missing/duplicate/unknown/nonpass gates, mismatched repository/revision/environment/deployment/run, malformed digest/provenance, mocked dependency evidence and zero/failed/skipped execution. Valid digest syntax is NOT digest verification. Output SIMULATED_PASS or NO_GO, always release_authorized=false.
- Discovery pilot: separate four-node inactive manual workflow. RED observed against 16 synthetic inventories; GREEN 16/16, 0 failures. Detects JS/Python, web, API, Supabase/database, containers, Android/iOS, payment markers, and mixed repositories; rejects incomplete/malformed inventories; flags unrecognized/ambiguous scope; filters common vendored directories. Outputs candidate check IDs, tool names, reasons and NOT_TESTED statuses, never commands or authorization.
- Neither pilot is connected to a runner, verified repository acquisition, signed artifact store or production deployment. No real application has been qualified. Both use only manual trigger and local Code nodes, no credentials, network or AI.
- Integration gap: fixed readiness baseline and discovery candidate check IDs are not interchangeable (e.g. contract may be absent, mobile/migration/payment checks are additional). Must implement a versioned independent policy compiler and capability/layer mapping before integration. No missing marker can establish NOT_APPLICABLE.
- Runtime evidence is retained in the owner's n8n execution history; no internal host details are committed to this public library.

## Architecture and trust boundaries
1. Admission: authorized repository + exact commit SHA, declared target scope, environment and run ID; reject ambiguous identity, unapproved targets, unknown scope, incomplete inventory.
2. Read-only acquisition: trusted service obtains immutable commit/tree/manifest metadata; never execute target code here; exclude credentials, do not fetch arbitrary URLs supplied by target.
3. Discovery: classify observed metadata; report unknowns, monorepo component boundaries and coverage gaps. Treat target manifests as untrusted input, not policy.
4. Policy compiler: owner-controlled versioned baseline plus approved capability matrix, risk tiers and explicit applicability reasoning. Map each required capability to layers, tool adapter and expected evidence; missing required evidence blocks. Approval and policy source must be outside evaluated repo.
5. Scheduler: n8n orchestrates bounded jobs, idempotent run/check IDs, cancellation, retries with full history, independent time/resource limits; never executes arbitrary target commands in n8n.
6. Runner: disposable VM or appropriately hardened sandbox with no production data/credentials, no host socket or privileged mount, least privilege, restricted network/egress, pinned toolchain; separate acquisition, dependency build, testing and artifact collection. No active DAST/load tests without authorized isolated target. Destroy resources on completion.
7. Adapters: native runners and pinned scanners convert tool-native output to structured results; unknown version, parse failure, timeout, absent results, crashes or missing expected assertions cannot become PASS. Preserve raw evidence, redacted logs, exit code and test counts.
8. Evidence: independent collector binds repository, commit, tree/build digest, environment, deployment, run, check, policy version/hash, tool version/digest, start/end and artifact hashes. Verify bytes and trusted issuer, freshness, replay protection, immutable audit history; target code cannot forge or overwrite evidence. Signature architecture requires qualification before use.
9. Decision: capability × required layer × evidence; statuses PASS, FAIL, PARTIAL, BLOCKED, NOT_TESTED, FLAKY, NOT_APPLICABLE, ERROR. N/A only from approved applicable policy, with rationale. A failing/missing/invalid critical gate yields NO_GO. Qualified engineering gates yield TECHNICALLY_QUALIFIED within scope; explicit owner authorization separately required for release. No overall percent until weighting calibrated and justified.
10. Report: machine-readable JSON plus readable report; exact target, policy, scope, counts, blockers, evidence refs, expected/actual, reproduction command from trusted adapter, residual risks, unknowns, owner signoff status. Never claim defect-free, compliance-certified or approved by external platform.
11. MCP/API: authenticated least-privilege submit/status/report interface after core qualification; no arbitrary shell, no authority escalation; request validation, quotas, audit.

## Proposed interfaces (not finalized)
Discovery input: {repository, revision, complete, paths[], packages[]}; pilot treats repository/metadata as claims, not authenticated facts. Output: {state: PLAN_DRAFT|REVIEW_REQUIRED|BLOCKED, identity, surfaces[], checks[{id,tools[],reasons[],status}], execution_authorized:false, limitations[]}. A real inventory must also include verified tree identity and component-level manifest provenance.
Policy plan: {schema_version, policy_version, policy_hash, target_identity, capabilities[], checks[{id,capability_id,layer,adapter_id,criticality,applicability,evidence_requirements}], approval_ref}. IDs unique; no raw caller shell commands. 
Evidence result: {run_id,check_id,target_identity,policy_hash,tool_id,tool_version,tool_digest,status,executed,failed,skipped,dependency_mode,started_at,finished_at,exit_code,artifact_refs[],issuer,attestation_ref}. Real schema and cryptography pending.
Report: {target_identity,run_id,policy_hash,decision,release_authorized:false,counts,capability_results,blockers,untested_scope,evidence_refs,limitations}. Pilot output is a restricted prototype, not this complete interface.

## Requirements and acceptance gates
- R1 No LLM/API inference in execution path; prove by graph audit and network/usage evidence.
- R2 Independent policy, runner, evidence and authorization; test target attempts to alter policy, forge results or access credentials.
- R3 Deterministic discovery; benchmark against independently labeled repos including sparse/unsupported/mixed cases; incomplete or unknown critical scope blocks, never silently excludes.
- R4 Full traceability from capability to check/layer to raw evidence; regression fixtures for adapter failure, skipped tests, replay, wrong SHA, wrong deployment and duplicate/conflicting results.
- R5 Functional: build/type/lint, native unit, integration with disposable real dependencies, contract, E2E + authoritative backend effects, failure/negative paths, regression, fuzz/property/mutation where applicable.
- R6 Security: secrets/history, dependency and SBOM, static analysis, authorized dynamic scanning, cross-user/tenant/role checks, rate limits, validation, infrastructure/container/mobile checks as applicable; critical findings block.
- R7 Operational: load/stress/soak, defined SLOs, failure injection, restore/rollback, observability and alert drills, resource budgets and teardown.
- R8 Experience: accessibility, cross-device/browser, visual regression and future separately qualified UX score; no simulated user journey counts as real success.
- R9 Release: policy/legal/privacy and external platform requirements tracked as manual/specialist or external gates; no automatic deployment or claims of compliance.
- R10 Benchmark self-qualification: seeded known defects, clean controls, holdout by project, report per-category detection and false positives, repeatability and runtime/cost; do not tune on holdout.
- R11 Project-specific semantics: owner-approved requirements and expected outcomes; discovered tests or metadata alone cannot prove all business requirements.
- R12 Durable, versioned docs and research map updated when evidence, policy or architecture changes.

## Implementation sequence and current gate
P0 completed scoped: inventory EOS source library and implement synthetic decision pilot.
P1 completed scoped: discovery and candidate selection pilot; next: trusted metadata acquisition, component-scoped evidence and real read-only corpus benchmark.
P2 pending: independent policy compiler, reconcile candidate checks with baseline, approved applicability and traceability. Test unknown surfaces and policy bypass; no real qualification until P2 passes.
P3 pending: disposable runner threat model, isolated execution, bounded resource policy, trusted evidence collector and artifact store. Test exfiltration protections and cleanup using benign fixtures.
P4 pending: adapters for Gitleaks/OSV/native unit/build first, then integration/Playwright, API/security, performance/operational/accessibility/mobile. Test clean/fault fixtures with actual binaries.
P5 pending: end-to-end evidence verification, report, mutation/negative corpus, validation on authorized projects. Only then consider production interface/MCP.
Open decisions: runner isolation technology and host capacity; artifact retention and privacy; attestation mechanism; scope of first supported stack; acceptance thresholds by risk tier; policy owner and permitted release process. Defaults are conservative; no auto release.

## Reused EOS sources
- [Testing map](../../patterns/testing/TESTING-KNOWLEDGE-MAP.md), [fast path](../../patterns/testing/FAST-PATH.json), [qualification](../../patterns/testing/project-qualification.md)
- [Manifest](../../templates/testing/test-manifest.yaml), [report](../../templates/testing/qualification-report.md), [release evidence](../../capability-registry/release-readiness/RELEASE-EVIDENCE-AND-GATES.md)
- [Security registry](../../capability-registry/security/README.md), [application testing registry](../../capability-registry/application-testing/README.md), [prelaunch checks](../launch-readiness/twenty-checks.md)
- [Research map](engineering-verification-research-map.md)

# Engineering Verification Engine — runner isolation and evidence threat model
Version 0.1 | 2026-12-02 | PROPOSED, NOT IMPLEMENTED OR QUALIFIED

Companion: [system specification](engineering-verification-engine.md) and [research map](engineering-verification-research-map.md).

## Scope and security invariant
This is the P3/R03/R04 design gate before the first real tool adapter. The evaluated repository, dependency lifecycle scripts, scanner inputs, output files, test reports and target processes are untrusted. n8n must never run arbitrary project commands, mount the host Docker socket, expose credentials to the target, or act as the evidence signer. A successful exit code alone cannot authorize release. No live production testing, cloud provisioning, server configuration change or paid resource is authorized by this document.

## Proposed first vertical slice
Use a dedicated disposable VM or equivalent independently qualified isolation boundary, separate from the n8n host and agent system. Select provider and capacity only after verifying available infrastructure and obtaining any required cost/access authorization. Start with a fixed public, owner-approved pinned repository or a tiny local synthetic fixture. Run a pinned static scanner in a read-only workspace, offline where supported; no installation scripts, application boot, DAST, load tests or real user data in this slice. A clean fixture and a known synthetic secret-pattern fixture must produce distinguishable outcomes without revealing raw sensitive findings. Later add dependency and native unit adapters only after the isolation gates pass.

## Trust zones and lifecycle
1. Control plane (n8n): accepts an approved job reference, exact repository/commit/tree, immutable policy and plan digest, allowed adapter ID/version, resource limits and idempotency key. No arbitrary shell, image, URL or environment variable from target content. Authenticated broker enforces an independent allowlist; n8n does not choose elevated permissions.
2. Acquisition plane: fetch exact approved commit and verify checkout identity, reject unsupported tree/link/submodule conditions until explicitly handled. Resolve pinned tool/artifact hashes via the trusted catalog, never use target-controlled build definitions as policy. Acquisition has narrowly scoped egress; runner does not inherit acquisition credentials.
3. Execution plane: one disposable job, non-root, read-only source for static analysis, isolated writable scratch, default-deny network and no host/API credential exposure. No privileged mounts/socket, shared writable caches, cross-job data, host PID/network or metadata-service access. CPU/memory/disk/process/time/output limits enforced outside the target; cancellation terminates all descendants. No secrets or production infrastructure in the runner.
4. Evidence plane: trusted supervisor outside target process observes actual tool identity/digest, exact invocation template ID, exit/timeout, start/end, output bounds and artifact hashes. Collector independently validates artifact bytes, formats, identity and completeness; treats stdout/test report claims as untrusted. Redact sensitive output; store only approved artifacts with access and retention policy. Issuer key must not be readable by runner. Bind receipt to exact job, target, plan, tool, check and unique receipt ID; signed attestation and replay ledger remain required, not implemented.
5. Decision plane: compare independently obtained receipts with required checks, reject missing/invalid/unknown/duplicate/out-of-scope evidence, preserve NOT_TESTED/BLOCKED/ERROR/FAIL distinctions. All preliminary runner receipts explicitly deny release authority. Teardown is independently observed; cleanup failure blocks reuse.

## Proposed bounded job and receipt
Job: schema_version, job_id, run_id, target {repository, commit_sha, tree_sha}, policy_version, policy_hash, plan_hash, check_id, adapter_id, adapter_digest, resource_limits, approval_ref. No raw command or arbitrary URL. Broker resolves all trusted catalog values and compares approval scope. Proposed receipt: job_id/run_id, exact target/plan/policy/check/adapter identities, actual exit/timeout, started_at/finished_at, raw-artifact SHA-256, artifact_ref, parsed_result, limits_observed, teardown_status, collector_id, signed_attestation_ref. A missing field, invalid signature or unverifiable content must never be interpreted as PASS. The schema is a proposed contract; no real signing service or durable store exists.

## Threats, controls, required qualification
| Threat | Required control | Benign qualification probe and expected outcome |
|---|---|---|
| Target requests arbitrary command/image/URL | Independent catalog and immutable job template | Unsupported adapter and unexpected target denied before dispatch |
| Target escapes job or sees n8n/host credentials | Separate isolation, no host mounts/socket, non-root, credential-free job | Harmless sentinel probes for unavailable host file/socket/env; no sentinel leakage |
| Target accesses network/cloud metadata | Default-deny runner egress, separate acquisition | Request to test-only denied endpoint fails; controlled acquisition only reaches allowlisted source |
| Path traversal/symlink/submodule abuse | Strict acquisition/checkout and artifact paths; reject unsupported objects | Fixture paths and link objects denied, no write outside scratch |
| Resource exhaustion or stuck process | External CPU/memory/disk/time/process/output limits | Bounded timeout and oversized-output fixtures terminate, ERROR/BLOCKED, cleanup observed |
| Malicious dependency scripts | Static first, no install; later approved isolated build phase | Marker lifecycle script not executed during static scan |
| Forged or stale receipt/report | External collector, signed identity, byte verification, unique durable IDs | Mutate artifact, wrong SHA, replay and conflicting receipt rejected |
| Secret in findings/logs | Redaction, bounded storage, access policy | Synthetic canary never appears in user-visible summary or inappropriate storage |
| Cross-job contamination | Disposable workspace and isolation, no shared writable cache | Subsequent job cannot see previous synthetic sentinel |
| Production/unauthorized target | Exact approval/environment gates, deny by default | Unknown repo, changed commit, production URL or expired approval denied |
| False green through tool error | Strict adapter exit/parse/completeness mapping | Known clean and known synthetic-fault fixtures; empty/invalid/crash/timeout cannot pass |
| Cleanup failure | Supervisor verifies teardown and quarantines unhealthy runner | Controlled cleanup-error fixture blocks future reuse |

## Qualification gates before execution of target code
G1 approved isolation backend and verified boundaries; G2 job schema and allowlist reject invalid inputs; G3 source and tool identities verified independently; G4 resource/network/credential boundary probes pass; G5 collector and artifact byte verification plus redaction and anti-replay; G6 actual pinned static adapter clean/fault controls, correct error mapping; G7 teardown and negative-control report; G8 repeatability and measured runtime/cost. Gates are required design criteria, not current test results. Do not activate a production workflow until separately approved. No arbitrary target code until the applicable boundary gates pass.

## Open decisions
Runner backend/host capacity and cost; tool distribution and version pinning; identity and approval issuer; storage retention and access; attestation scheme and durable replay store; acceptable output and execution limits; first clean/fault fixtures. Next implement a small broker/runner contract qualification on a disposable, non-production environment and record actual independent evidence. Sources: existing EOS [qualification](../../patterns/testing/project-qualification.md), [security registry](../../capability-registry/security/README.md) and [release evidence](../../capability-registry/release-readiness/RELEASE-EVIDENCE-AND-GATES.md); SLSA, in-toto and NIST SSDF in the research map remain candidate authoritative sources pending current review.

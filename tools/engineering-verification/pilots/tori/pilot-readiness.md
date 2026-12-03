# Tori controlled pilot — readiness gates

Status: **BLOCKED / NO_GO**. This is a project-specific pilot profile, not a deployment authorization or a finding that Tori is defective.

Target repository: yotamfried-ux/Appointment-scheduling-system
Commit: 57f30cb64411bb5c473c5973d1d19871743cd49b
Observed Git tree: 35a0f4b0bcb64f55f9618385c4787d18c68f2328
Lock SHA-256: 90937cfcdce3cf65ee02ffb08747fdf89a9a11ad5f2eed3f7067393c65b4d5ab

## Pilot boundary

- Disposable isolated runner; no production Supabase, Vercel, email, payment, customer data, cloud credentials, deployment hooks or public scanner targets. Local database seeded with synthetic tenants, bookings and dates; fake billing/email providers. Any external integration not explicitly approved stays NOT_TESTED.
- Read-only immutable acquisition separated from execution. Pin actual Node/npm/browser/CLI/container and dependency identities; no install scripts or project execution before admitted runner and acquisition policy are qualified. Project scripts are untrusted until reviewed; no commands supplied by n8n callers.
- No AI during pipeline execution. Independent approved oracle and fault labels are not derived from target success reports. No release authority; no mutations to Tori main or production. One future catalog row BIL-12 is a proposed exclusion requiring owner review, not an approved N/A.
- Reuse Tori's existing native tests as a comparison baseline, not the sole proof of quality. The pilot engine must generate fresh, revision-bound artifacts and independently check persistent state where relevant.

## Actual verified inputs

Source inventory: 144 catalog scenarios, 143 marked required for draft review, 63 P0, 188 explicitly declared layer obligations and eight unresolved layer/scope obligations (196 total). P0 OPS-07 backup/restore and OPS-08 preview isolation are among the eight. Other six unlayered rows require scope review rather than silent exclusions. Source acquisition verified 697 tracked entries, all regular files, eight exact source blobs and lock with 738 entries, without checking out or executing target code. See source-proof.json. The previous CI run lookup returned logs for a different revision; none counted as target evidence.

## Checkpoint 33 — dependency acquisition and traceability

Verified CI [47102349809](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47102349809), revision 5ee0057bfe4945499ca3387689b6aaccf3783cfa: 9/9 preflight tests, actual pinned package acquisition completed twice with npm ci --ignore-scripts, no target code checkout/run. 737 non-root lock entries: 731 registry tarballs with SHA-512 integrity, six explicitly bundled entries bound to an integrity-pinned parent, four entries declaring lifecycle scripts. 611 packages installed for hosted Linux profile with exact lock and manifest bytes unchanged. Node 22.23.5/npm 10.9.9; six tool package versions confirmed. Acquisition is not a verified offline runner or immutable cache. CLI/browser images, native module behavior, and actual Next.js build/test remain unverified.

Read-only scan of 167 test-source files, 378 exact scenario-ID references in 64 blobs: 91/143 required scenarios have at least one lexical reference, 45/63 P0. Remaining 52 (18 P0) require review; lexical matches can be comments and are neither evidence of executable test coverage nor proof that unreferenced scenarios are untested. Use traceability-summary.json to prioritize independently mapped tests and oracles. All 196 obligations remain NOT_TESTED.

T04–T08 remain blocked. Next engineering work must target safe actual runtime qualification and dedicated private n8n-to-runner transport, with owner-scoped authorization; do not expand production permissions or execute target before G1–G8 gates. Continuous data collection/self-improvement is a deferred future requirement, not a prerequisite for this pilot.

## Execution readiness — ordered gates

| Gate | Current status | Required acceptance |
|---|---|---|
| T01 source identity | VERIFIED in disposable acquisition | Recheck commit/tree/lock in protected operator mirror and admission record. No branch substitution. |
| T02 draft obligations | VERIFIED | 196 obligations; independently review all 143 required rows, approve/reject exclusions and assign executable case IDs and expected outcomes. |
| T03 signed scope | BLOCKED | Owner-approved exact repo/commit/tree, run profile, permitted tools, resource budgets, expiry, revocation and isolation rules. No production permissions. |
| T04 runner | BLOCKED | Dedicated registered service, nonroot isolated worker, no Docker socket or host command execution from HTTP/n8n; qualify applicable G1–G8 and verify acquisition separation, blocked egress, secret isolation, quotas, cleanup, browser sandbox, fresh local database and recovery. |
| T05 live transport | BLOCKED | Actual self-hosted n8n authenticated submit/poll/collect on private route; fixed fixture positive and negative, duplicate/expiry/cancel/recovery tests and no arbitrary command input. |
| T06 target adapters | BLOCKED (dependency acquisition verified; execution not verified) | Real Tori JS/TS lint/types/build, Vitest and coverage; fresh local Supabase/pgTAP/RLS; Playwright with actual Chromium sandbox and persisted-state assertions; axe and design-policy UI/RTL/responsive, static scanners, API/webhook, bounded k6, operations and recovery. Pin all tool/dependency assets, normalize actual exits and missing/skipped results. Only applicable tools selected by signed plan. |
| T07 evidence and safety | BLOCKED | Protected independent issuer and expected-context store, fresh signed run/check/attempt/target/tool bindings, raw artifact digest verification, durable replay denial, test-only keys and production issuer not conflated; cleanup and no real external effects observed. |
| T08 pilot launch | BLOCKED | Independently sign off T01–T07, freeze scenario oracle and isolated snapshot plus approved known defects, execute baseline and defect variants and repeat. Report per scenario/layer PASS/FAIL/BLOCKED/NOT_TESTED, no false PASS on critical controls. |

## Concrete priorities for the first pilot

1. Register and provision only a dedicated **research** runner in an owner-approved isolated environment; do not reuse agent/audit service credentials or broaden their scope. Current maintenance registry does not include this service and does not expose a registration operation. Provide distinct dispatcher/worker/observer identities, private authenticated endpoint and protected state. Existing dispatch_service.py is compile-fixture-only, not target execution.
2. Complete one live n8n → private runner → fresh fixed compile fixture → signed raw evidence → report round trip; qualify safe target execution before admitting Tori.
3. Develop and independently test the Tori runtime profile: immutable source and lock, acquisition cache, isolated local Supabase (not the hosted project), deterministic seeds and fake side effects. Run JS build/unit, database/RLS and browser journeys using repository scripts only after review and qualification; independently assert no overlapping booking and cross-tenant denial, webhook idempotency, actual persisted state.
4. Cover all applicable scenario layers with independent oracle, resolve the eight unlayered rows and proposed future exclusion, then run a baseline and controlled fault variants. Keep unavailable provider/manual/accessibility or deployment-only checks explicitly blocked. A successful pilot is evidence of engine capability on this scope, not release approval or commercialization.

No code from Tori has been executed by this checkpoint. No service deployment or credential change was made. The source proof is portable evidence, not a protected production mirror.

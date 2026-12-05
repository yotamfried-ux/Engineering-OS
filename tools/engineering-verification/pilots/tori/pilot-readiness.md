# Tori controlled pilot — readiness gates

## Governing implementation plan — 2026-12-05

[Autonomous execution plan](../../../../docs/specifications/engineering-verification-execution-plan.md) is the current owner-directed continuation contract for this project; supersedes conflicting historical sequencing only. Tori readiness remains NO_GO; prioritize shared execution/evidence path and authorized synthetic environment. All historical obligations remain unchanged until actual evidence. The plan is not completion evidence.


Status: **BLOCKED / NO_GO**. This is a project-specific pilot profile, not a deployment authorization or a finding that Tori is defective.

Target repository: yotamfried-ux/Appointment-scheduling-system
Commit: 57f30cb64411bb5c473c5973d1d19871743cd49b
Observed Git tree: 35a0f4b0bcb64f55f9618385c4787d18c68f2328
Lock SHA-256: 90937cfcdce3cf65ee02ffb08747fdf89a9a11ad5f2eed3f7067393c65b4d5ab

## Checkpoint 51 — local preparation and evidence safeguards

2026-12-04 — RESEARCH / NO_GO. Tori pinned source unchanged; 196/196 obligations NOT_TESTED, 94 critical, zero target credit. No server pilot or n8n mutation. Evidence: tools/engineering-verification/evidence/v1.0-continuation-51.json.

- Local config removes missing default seed dependency, not seed creation requirement. 9/9 JS-isolate transform checks; native Node CLI, Supabase boot, migrations, Auth, seed and fake providers unverified.
- Python process capture passes native exit, bounded combined output and preregistered counts to existing pgTAP gate; 9/9 local synthetic-output subprocess checks. Actual pg_prove and signed evidence integration pending.
- Booking persistence evaluator: 8/8 synthetic snapshot checks. Draft read-only observer SQL and booking lane; no target DB/browser, independent admission or coverage credit. Candidate mappings only; eight unassigned obligations open.
- Next: qualified local runtime, reviewed deterministic fixtures, frozen independent oracles and counts, then actual tool and signed evidence integration into existing n8n. Dedicated server runner deferred.


## Checkpoint 50 — current verified state and local continuation

Updated 2026-12-04. [Reconciliation evidence](../../evidence/v1.0-continuation-50.json) · [Handoff](codex-execution-handoff.md).

- 196 obligations (94 critical), all NOT_TESTED; 143 provisionally required scenarios, 63 P0. Eight unresolved layer obligations and BIL-12 proposed exclusion remain subject to independent review. Mixed evidence and review queue do not grant target credit.
- Native synthetic recovery and preview controls verified at checkpoints 42–46, including real isolated PostgreSQL named-point recovery. The hardened 24-node inactive n8n evidence intake cS630Zc13lHaUCWm, execution 67626, preserved the five fixture outcomes and passed 58 checks; ten unsafe graph mutations rejected by prior CI. Live readback confirmed 18 inactive research workflows and no dedicated registered runner.
- pgTAP evidence gate CI 47375676696 passed 5/5 synthetic test methods at f08e7826fb55de772dec4fcb3232fa8ab0ed5c1b; gate, tests and workflow match current blobs. Still wire true native exit independently of target output, exact preregistered file/test counts and complete summary. No actual Tori SQL executed.
- **Current scope: develop locally/in disposable research environments without a server pilot.** This supersedes earlier provisioning-first priorities. Resolve synthetic seed/config overlay with exact reviewed schema/Auth/role prerequisites; independently review scenario outcomes and eight unresolved layers; prepare a bounded local booking date/time/confirmation lane plus an independent observer of exactly one persisted booking. Actual target execution only after applicable independently approved scope and safety gates. Dedicated server provisioning, private live n8n transport, broader pilot and release authority remain open/deferred, not waived. Do not repeat synthetic simulations unrelated to removing these gates. No continuous collection/self-improvement work now.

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

## Checkpoint 34 — verified toolchain and database runtime

- CI [47105899693](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47105899693): 13 contract tests, eight native TypeScript/ESLint/Vitest/Next.js controls on Tori's locked dependencies, seven isolation observations. Build control clean/invalid exits 0/1. Self-authored fixtures only, not Tori application execution.
- Native Supabase PostgreSQL 17.6/pgTAP 1.2.0: [47111005508](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47111005508) and digest-pinned repeat [47111782302](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47111782302), identical report bytes. Two contract tests, two native cases/four TAP assertions, ten boundary observations, separate SQL observations and container cleanup. Both psql exits 0; the deliberately leaking RLS policy correctly classified as FIXTURE_FAIL by TAP and independent row observation. No actual Tori migration execution.
- [47112388521](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47112388521): three inventory contract tests, actual 48 migration and 32 SQL test blobs (871222 bytes) from exact target tree; all 80 explicitly REVIEW_REQUIRED, no execution authorization. No supabase/seed.sql exists despite declared config; design a reviewed synthetic seed or explicitly disable default seed in disposable pilot overlay. Lexical extension marker in catalog_availability migration reviewed as btree_gist, not evidence of an external network call. Remaining SQL review and extension/role prerequisites, full local Auth/REST/mail stack, target test oracle and admission still open.
- Downloaded and independently hashed native artifacts and source inventory. Short-retention raw database inventory archive, durable summary and reproducible source scanner. See evidence/v1.0-continuation-34.json. No target execution, production access, deployment or credential change. 
- **Critical path:** dedicated isolated runner registration/provisioning and private authenticated live n8n connection. Maintenance registry does not expose a new-service registration action. Do not reuse existing agent services or broad credentials; request operator provisioning of a dedicated research service, protected state, distinct HTTP/worker/observer identities, private endpoint and scoped credential. Then qualify live fixed fixture submit/poll/collect and all applicable G1–G8 before any Tori admission. T03–T08 remain BLOCKED.

## Checkpoint 35 — handoff to Codex

Read-only capability inspection verified missing service:register for engineering-verification-research-runner, category owner_security_admin_deploy, no active or auto-grant, OWNER_APPROVAL_REQUIRED_FOR_CATEGORY. Registry op-80cd78d20904 has seven existing services and six deployable IDs, no new-service registration operation. No request or deployment performed. Operator-approved provisioning route remains mandatory. Follow [Codex execution handoff](codex-execution-handoff.md) and [checkpoint evidence](../../evidence/v1.0-continuation-35.json). T03–T08 remain blocked; no additional target tests executed. Continue independent work where possible and execute actual pilot only after admission.

## Checkpoint 36 — live provisioning and target-source preflight

- Live maintenance readback confirmed seven registered services, six deployable targets, 134 tool contracts, no dedicated runner registration operation and no pending owner approval. The current principal has registered-target deployment scopes. It lacks `service:register`, and the existing maintenance Compose source is read-only through the connector. All 15 matching self-hosted n8n workflows were inactive. The runner still needs a supported operator route and separate narrow owner authorization. [Exact owner request](runner-owner-request.md)
- The pinned Tori configuration enables `./seed.sql`, but the file is absent. The verifier binds the configuration and lock, scans 48 migration and 32 SQL test blobs, and identifies source prerequisites for Auth, database roles, `btree_gist` and pgTAP. The seed report matched GitHub CI byte for byte. The existing demo, scanner and capacity drill seeds were reviewed as source references. The synthetic seed overlay and actual migration execution remain open. [Seed preflight](seed-preflight-proof.json) · [Database inventory CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47116810899)
- The 18 P0 rows without exact lexical references and the eight unlayered required rows overlap at OPS-07. The draft records 46 proposed cases for the resulting 25 required rows plus the proposed BIL-12 exclusion. It records independent expected observations and preserves all original statuses. Every oracle awaits independent approval. All 196 obligations remain `NOT_TESTED`. [Draft case registry](draft-critical-oracles.json) · [Checkpoint evidence](../../evidence/v1.0-continuation-36.json)

## Execution readiness — ordered gates

Checkpoint 38 added pinned PostgreSQL 17 static grammar and statement review. All 80 files parsed and the CI report matched the Git copy byte for byte. All 32 SQL tests contain visible BEGIN and ROLLBACK statements, 30 contain a `no_plan` marker, and two contain explicit RLS-disable statements. These facts identify reviews for test isolation, expected assertion counts and real tenant permissions. SQL transactions, routines, RLS and persistence have yet to be observed with the actual target. [Full static review](sql-review-proof.json) · [Evidence](../../evidence/v1.0-continuation-38.json)

Checkpoint 37 verified bounded dispatch supervision on the self-authored compile fixture and a controlled deadline. The supplied SSH endpoint refused TCP from managed Cloud, so the dedicated server remains unqualified and no Tori obligations were executed. [Checkpoint evidence](../../evidence/v1.0-continuation-37.json) · [Operator request](runner-owner-request.md)

| Gate | Current status | Required acceptance |
|---|---|---|
| T01 source identity | VERIFIED in disposable acquisition | Recheck commit/tree/lock in protected operator mirror and admission record. No branch substitution. |
| T02 draft obligations | VERIFIED | 196 obligations; independently review all 143 required rows, approve/reject exclusions and assign executable case IDs and expected outcomes. |
| T03 signed scope | BLOCKED | Owner-approved exact repo/commit/tree, run profile, permitted tools, resource budgets, expiry, revocation and isolation rules. No production permissions. |
| T04 runner | BLOCKED | Dedicated registered service, nonroot isolated worker, no Docker socket or host command execution from HTTP/n8n; qualify applicable G1–G8 and verify acquisition separation, blocked egress, secret isolation, quotas, cleanup, browser sandbox, fresh local database and recovery. |
| T05 live transport | BLOCKED | Actual self-hosted n8n authenticated submit/poll/collect on private route; fixed fixture positive and negative, duplicate/expiry/cancel/recovery tests and no arbitrary command input. |
| T06 target adapters | BLOCKED (locked JS/Next and PostgreSQL/pgTAP fixtures verified; target execution not verified) | Real Tori JS/TS lint/types/build, Vitest and coverage; fresh local Supabase/pgTAP/RLS; Playwright with actual Chromium sandbox and persisted-state assertions; axe and design-policy UI/RTL/responsive, static scanners, API/webhook, bounded k6, operations and recovery. Pin all tool/dependency assets, normalize actual exits and missing/skipped results. Only applicable tools selected by signed plan. |
| T07 evidence and safety | BLOCKED | Protected independent issuer and expected-context store, fresh signed run/check/attempt/target/tool bindings, raw artifact digest verification, durable replay denial, test-only keys and production issuer not conflated; cleanup and no real external effects observed. |
| T08 pilot launch | BLOCKED | Independently sign off T01–T07, freeze scenario oracle and isolated snapshot plus approved known defects, execute baseline and defect variants and repeat. Report per scenario/layer PASS/FAIL/BLOCKED/NOT_TESTED, no false PASS on critical controls. |

## Concrete priorities for the first pilot

1. Register and provision only a dedicated **research** runner in an owner-approved isolated environment; do not reuse agent/audit service credentials or broaden their scope. Current maintenance registry does not include this service and does not expose a registration operation. Provide distinct dispatcher/worker/observer identities, private authenticated endpoint and protected state. Existing dispatch_service.py is compile-fixture-only, not target execution.
2. Complete one live n8n → private runner → fresh fixed compile fixture → signed raw evidence → report round trip; qualify safe target execution before admitting Tori.
3. Develop and independently test the Tori runtime profile: immutable source and lock, acquisition cache, isolated local Supabase (not the hosted project), deterministic seeds and fake side effects. Run JS build/unit, database/RLS and browser journeys using repository scripts only after review and qualification; independently assert no overlapping booking and cross-tenant denial, webhook idempotency, actual persisted state.
4. Cover all applicable scenario layers with independent oracle, resolve the eight unlayered rows and proposed future exclusion, then run a baseline and controlled fault variants. Keep unavailable provider/manual/accessibility or deployment-only checks explicitly blocked. A successful pilot is evidence of engine capability on this scope, not release approval or commercialization.

No code from Tori has been executed by this checkpoint. No service deployment or credential change was made. The source proof is portable evidence, not a protected production mirror.

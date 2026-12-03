# Engineering Verification Engine — current state and continuation
Updated: 2026-12-03 | Implementation baseline V0.13; V0.14 partial increment 3
Status: RESEARCH / NO_GO / NOT PRODUCTION-READY

## V1.0 continuation checkpoint 22 — plan-bound research report

**Status: RESEARCH / NO_GO.** Tested implementation `38558335e293cfc3b5bf56fecfb1e84c30e75168`. [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-22.json) · [Actual sanitized report](../../tools/engineering-verification/evidence/v1.0-research-report-sample.json) · [CI run](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47077024143).

- Connect an immutable plan generated from independently signed scope to a native compile-only fixture receipt and durable reporting. The verified normalized observation and replay consumption are written atomically; failure to insert the observation rolls back consumption. Tampered records fail closed, competing duplicate receipts produce one observation, and separate failed/successful attempts are retained. Older consumed receipts do not gain retroactive report observations.
- Tenant-authenticated, read-only `GET /v1/plans/{request_id}/reports/{run_id}` on the research WSGI service. Optional operator-owned `--evidence-database` enables report retrieval in the existing loopback launcher. No client evidence submission or dispatch endpoint; other tenants cannot read the report. Two new service processes returned byte-identical serialized sanitized results. The independently downloaded archive and report member hashes matched. Report: one verified fixture observation, two mandatory target checks NOT_TESTED, NO_GO, no execution or release authority.
- RED 47076197834: 6 cases, 11 expected assertion failures including subtests; GREEN 47076442798: 6/6 and 67/67 focused regression checks. RED 47076555178: 1 expected missing HTTP route failure, other 8 passed. Final GREEN 47077024143: 10/10 report tests and 67/67 related regression checks. Separate baseline CI 47076705481 passed 122 Python + 13 JS contracts and four native Gitleaks fixture controls; runner regression 47076705472 succeeded. Counts overlap; do not sum as unique coverage or claim the 236 Cloud tests were rerun. The restart/storage tests added after core implementation are regression controls, not all separate RED/GREEN cycles.
- Trust boundary: fixture source is not verified as the actual Git target blob; expected execution environment and trusted context are fixture inputs. Local checksum and SQLite durability do not establish independent production custody, fresh target authorization, or multi-host recovery. No arbitrary project execution, browser qualification, real n8n transport or new permissions. All V1.0 milestones retain their existing state.
- Next: establish independently admitted run context and evidence routing, integrate report retrieval into the authenticated n8n path once private connectivity is approved, and execute real end-to-end target qualification only after applicable runner gates pass. Continue compatible browser isolation and unblocked adapter work.

## V1.0 continuation checkpoint 21

**Status: RESEARCH / NO_GO.** Latest tested implementation `57802b189b99ab94b75cca0c766a43b9d0924b33`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-21.json)

- GitHub CI killed and restarted the coordinator at three points. The new process verified teardown of the still-running workload, accepted an existing witness when it independently verified absence, and recorded `CANCEL_BLOCKED` when the workload was absent without a witness. A competing coordinator and altered workload identities were rejected. Repeated recovery preserved the terminal decisions. [Successful CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47073678449)
- Two earlier runs stopped on missing Docker event attribution and a Python worker import failure. Separate containers now verify one OOM event each. A subprocess regression verifies the corrected worker startup. Passed 236 Cloud regression checks. Cross-host recovery, integration with dispatch and live n8n, browser coverage and independent acceptance remain open. [Memory observation failure](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47073006391) · [Worker startup failure](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47073371446)

## V1.0 continuation checkpoint 20

**Status: RESEARCH / NO_GO.** Latest tested implementation `2465adf3a8842dd8cbebcb8a9cbe7d1c68bfd59a`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-20.json)

- Runner CI passed 18 HTTP controls for authenticated cancellation. An overlapping retry saw `CANCELLING`. Exactly one authorized request stopped the actual fixture, and the host verified all four original process identities and the container were gone before the service recorded `CANCELLED`. Other-tenant requests were denied, a completed job retained its outcome and simulated missing teardown evidence returned `CANCEL_BLOCKED`. A fresh HTTP server and a separate SQLite connection confirmed the final states. [Runner CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47071937329)
- Passed 229 Cloud regression checks. The native workload ran only in CI. Interrupted claim recovery, final integration with an approved runner and self-hosted n8n, browser coverage, and independent acceptance remain open.

## V1.0 continuation checkpoint 19

**Status: RESEARCH / NO_GO.** Latest tested implementation `aceb87394caf0d7780cd9441e112ac377c828032`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-19.json)

- GitHub CI verified the exact container cgroup at 64 MiB with zero swap. The kernel recorded one child OOM kill while the parent survived. A separate Docker event recorded a second OOM, and the container exited with code 137. The host verified both original process identities and the container were gone. The archived observations passed independent digest checks. [Runner CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47070882085)
- Passed 223 Cloud regression checks. Managed Cloud declined the pressure test before starting a workload because its rootless daemon had no cgroup driver. General cancellation, representative project execution, browser coverage and live self-hosted n8n remain open.

## V1.0 continuation checkpoint 18

**Status: RESEARCH / NO_GO.** Latest tested implementation `aad6c80ba1268a2f92ee76faa1d36d14c2c11d8c`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-18.json)

- Thirteen sequential and two concurrent requests exercised a signed synthetic webhook against native PostgreSQL. An independent connection observed both writers waiting before one created a credit and the other reported a duplicate. Database snapshots confirmed that invalid requests and the failed credit transaction created no delivery or credit. The final three synthetic credits matched exactly in three cold Cloud runs and dedicated GitHub CI. [PostgreSQL CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47069982893)
- Passed 218 Cloud regression checks. The fixture used synthetic values and a fixed clock. Payment-provider testing, real project acceptance, browser coverage and live self-hosted n8n transport remain open.

## V1.0 continuation checkpoint 17

**Status: RESEARCH / NO_GO.** Latest tested implementation `415f74d77d8040d94c40bb4d9cb8df17c98685ed`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-17.json)

- OpenAPI Core 0.23.1 validated all 21 live booking fixture responses, classified nine invalid requests and rejected five controlled response changes. Forced PostgreSQL row policies remained active, and independent database observations confirmed no effects from rejected requests. The GitHub Actions archive matched the Cloud fixture reports byte for byte. [PostgreSQL CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47069106266)
- Passed 218 Cloud regression checks. GitHub holds the versioned contract and sanitized proof. Provider-backed sessions, a reusable OpenAPI adapter, authorized project coverage, browser verification and live self-hosted n8n transport remain open.

## V1.0 continuation checkpoint 16

**Status: RESEARCH / NO_GO.** Latest tested implementation `64c3158858707dfe5030374ec432544c1da1a230`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-16.json)

- Eighteen HTTP requests ran against a temporary loopback booking application backed by real PostgreSQL SCRAM sessions and forced row-level security. Separate database observations showed both rows unchanged after the rejected requests and exactly one row changed after the authorized update. The hash-verified GitHub Actions archive matched the Cloud fixture reports byte for byte. [PostgreSQL CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47068193203)
- Passed 218 Cloud regression checks. The code and sanitized evidence are stored in the GitHub research branch. Provider-backed sessions, an OpenAPI contract, Supabase, approved project testing, browser coverage and live self-hosted n8n transport remain open.

## V1.0 continuation checkpoint 15

**Status: RESEARCH / NO_GO.** Latest tested implementation `92b84a1b49dd037ec547a36e6fe3070cc9eddc0b`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-15.json)

- The native PostgreSQL fixture now authenticates two temporary roles using SCRAM-SHA-256 over a Unix socket. Both sessions confirmed their identities and saw only their own row. Missing, wrong and crossed passwords and cross-role switching were denied. The separate administrator observation confirmed the loaded authentication rules, SCRAM verifier format, restricted roles and exact table contents without recording credentials. The archived CI observations matched the local reports byte for byte. [PostgreSQL CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47067332242)
- Passed 218 local checks and the dedicated CI fixture suite. Application-layer sessions and HTTP contracts, Supabase, actual authorized project targets and full product readiness remain open.

## V1.0 continuation checkpoint 14

**Status: RESEARCH / NO_GO.** Latest tested implementation `020815a23fd4667c5cf243a818b30d92abd9d832`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-14.json)

- The PostgreSQL fixture now applies and reverts an additive column, checks compatibility with old-column writes, and verifies the committed snapshots. Two tenant-role sessions contend for the same row. A third connection independently witnesses the lock, then verifies that only the first session decrements the seats and all expected rows remain. Three exact-revision cold local runs and GitHub CI returned matching lifecycle and backend bytes. [PostgreSQL CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47066679932)
- Passed 218 local checks and the dedicated CI suite with four snapshot contracts, 12 baseline native controls and the lifecycle trial. The archive and scoped members were independently verified. Credential login, provider sessions, broader migration/concurrency coverage and application-level API integration remain open.

## V1.0 continuation checkpoint 13

**Status: RESEARCH / NO_GO.** Latest tested implementation `493e60acce2d92ebb80a986ddb5ca02581cc555d`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-13.json)

- PostgreSQL 17.12 ran 12 native checks in a disposable, no-network fixture in Cloud Docker and GitHub CI. Tests covered row visibility for two database roles, authorized mutations, denied cross-tenant access and transfer, integrity constraints and transaction rollback. A separate backend connection independently read the role catalog and exact three rows. The local and CI control summaries and backend snapshots matched byte for byte. Container removal was verified. [PostgreSQL CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47066007887)
- Passed 218 local checks. The PostgreSQL CI job also passed all four snapshot contracts. Its archive and all member hashes were verified independently. User authentication, application API checks, Supabase, migration and concurrent data behavior remain open.

## V1.0 continuation checkpoint 12

**Status: RESEARCH / NO_GO.** Latest tested implementation `f041728bc63d223e01cfeceff8de01322ef1c74c`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-12.json)

- On the systemd-backed CI runner, the host identified Docker init, parent, child and grandchild before a five-second deadline. An explicit SIGKILL produced exit 137. Host `/proc` and Docker inspection confirmed all four original identities disappeared and the container was removed. The archived observation and scanner bundle were independently hashed. [Runner CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47065158532)
- The first CI attempt reported STOP_EXIT_UNVERIFIED after using Docker stop with zero grace. The revised experiment sent SIGKILL directly and kept the same exit and disappearance criteria. Managed Cloud rootless remains unqualified and did not start the container fixture.
- Passed 214 local checks, 135 CI contracts and four native Gitleaks fixture controls. The evidence is scoped to the fixed timeout fixture. Generalized cancellation, memory-limit termination, a qualified browser runner, and end-to-end n8n execution remain open. [Fixture CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47065158517)

## V1.0 continuation checkpoint 11

**Status: RESEARCH / NO_GO.** Latest tested implementation `7f6287cdd892047e710ec7ccbcf7d6a2230b0f49`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-11.json)

- The resource probe compared requested Docker settings to the active cgroup v2 controllers. Managed Cloud rootless reported cgroup driver `none` and exposed two CPUs, 8 GiB and unlimited PIDs. The experiment refused pressure and verified container removal. This environment cannot qualify per-job resource limits on the observed profile.
- GitHub runner-boundary CI showed the requested quarter CPU, 128 MiB and eight task slots. The bounded fixture recorded seven throttle events, charged 8 MiB, and observed PID denial and a positive kernel event delta. It reaped the six children and the Docker observer confirmed removal. Memory-limit termination, deadline descendant termination and real workload isolation remain open. [Runner CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46995928461)
- Passed 211 local checks, 132 CI contracts and four native Gitleaks fixture controls. Both CI artifact ZIP hashes and scoped observations were independently verified. [Fixture CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46995928489)

## V1.0 continuation checkpoint 10

**Status: RESEARCH / NO_GO.** Latest tested implementation `1b779cd4a8ff72634439f4111fb3f66606b6001d`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-10.json)

- Fixed self-authored CPython controls ran in a digest-pinned nonroot Docker profile with no network and a single read-only fixture mount. Clean and malformed input returned observed exits 0 and 1 respectively in both Cloud rootless Docker and GitHub CI. The observer signed only after matching the independently observed container exit and confirming cleanup. Both detached signatures and raw fixture artifacts were independently reverified per backend. [CI proof bytes](../../tools/engineering-verification/evidence/v1.0-isolated-compile-ci-proof.json) · [Runner CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46995185135)
- An initial Cloud setup timeout left a fixture container in Created state. The exact container was removed and its absence confirmed. A separate setup budget preserved the 12-second attachment deadline. Passed 208 local checks, 129 exact-revision CI contracts and four native Gitleaks fixture controls. [Fixture CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46995185293)
- These observations do not qualify arbitrary source execution, actual resource limits under load, descendant termination, the browser sandbox or production signing custody. Live authenticated self-hosted n8n transport and end-to-end acceptance remain open.

## V1.0 continuation checkpoint 09

**Status: RESEARCH / NO_GO.** Latest tested implementation `b6b4951f7792b326ca1805bee330c858e8705e8b`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-09.json)

- A distinct Ed25519 evidence domain now binds exact compile-only fixture receipts to an independently supplied attempt, target, plan, tool and environment identity. A real CPython child exercised clean and invalid syntax. Signed exit/result contradictions, modified bytes, skipped assertions, expired or revoked receipts and wrong plan bindings were rejected. A local SQLite ledger accepted one of four concurrent deliveries and rejected replay across reopening and changed receipt ID. [Runner evidence protocol](engineering-verification-runner-threat-model.md#compile-only-runner-evidence-fixture)
- Passed 205 local checks, 126 CI contracts and four native Gitleaks fixture controls. The native scanner artifact was independently verified. [Run 46994228767](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46994228767)
- The observer holds a test key, and the plan and environment identities are fixture bindings. Production custody, separate runner deployment, actual qualification and the comparative study remain open. No live n8n API connection or browser isolation evidence was added.

## V1.0 continuation checkpoint 08

**Status: RESEARCH / NO_GO.** Latest tested implementation `419522f0753abc10ad149d6dd1998d9e465d4a8a`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-08.json)

- Self-hosted n8n now has an unpublished manual research draft, ID `YB6sEAA09gGdapwW`. Manual run `65331` passed all 13 cases using native SHA-256. A captured local signed planning response validated as a draft. Altered approval bytes, wrong target/policy, an unsafe verdict and incorrect checks were rejected. The workflow has no outbound node or credential. Its trust context and negative cases are fixtures. [Contract](engineering-verification-engine.md#offline-n8n-planning-contract)
- Passed 198 local tests, 119 exact-revision CI contracts and four native Gitleaks fixture cases. The scanner archive and member were independently verified. GitHub logged an existing Node 20 compatibility notice for two pinned CI actions. [Run 46993520348](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46993520348)
- A protected HTTPS route and scoped test credential are needed for real n8n planning API connectivity. Independent runner evidence, a qualified browser sandbox, an actual full-system run and measured comparative value remain open.

## V1.0 continuation checkpoint 07

**Status: RESEARCH / NO_GO.** Latest tested implementation `a21d92f0f04616d8b7a8fce66888c7ba9e8ff882`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-07.json)

- Local research service now loads bounded operator-owned configuration, independently supplied policies and tenant token fingerprints. Its dry run leaves database and network state untouched. Actual loopback HTTP persisted and retrieved a signed draft across two separate service processes. Nine focused checks also passed from an exact clean source export using system Python. [Setup](engineering-verification-engine.md#local-research-service-setup)
- Passed 185 local tests, 106 exact-revision CI contracts and four native Gitleaks fixture controls. The native scanner artifact was independently verified. [Run 46992694831](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46992694831)
- A protected HTTPS route from self-hosted n8n to the research service has not been established. Runtime dispatch, runner qualification, independent acceptance of the product and the comparative study remain open.

## V1.0 continuation checkpoint 06

**Status: RESEARCH / NO_GO.** Latest tested implementation `ea5fcdc2286418f92a3de48f1936c300ab1baaef`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-06.json)

- The research API authenticates bearer credentials and reads or submits only drafts for the associated tenant. Real loopback requests exercised valid signed input, retry/conflict, different-tenant 404, invalid signatures, malformed or oversized input and attempted caller overrides. Native curl matched the saved digest against the SQLite row independently. [API contract](engineering-verification-engine.md#research-plan-http-interface)
- Passed 181 local tests, 102 exact-revision CI contracts and four native Gitleaks fixture controls. The sanitized scanner archive was independently verified. [Run 46992064518](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46992064518)
- The self-hosted n8n connection still needs a reproducible protected service launch and an approved route. Runner and browser isolation, tool execution on real authorized projects, and independent acceptance and research remain open.

## V1.0 continuation checkpoint 05

**Status: RESEARCH / NO_GO.** Latest tested implementation `4f7f0dea1c1016c1d4e07d0eb2e4b10327c19871`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-05.json)

- SQLite persists signed-scope drafts under a tenant and request ID. Identical submissions reuse the original draft. A conflicting submission cannot replace it. Current approval is checked even on retry. The tests cover concurrent writes, tenant separation, database reopen, corrupted bytes and revoked submissions. Direct SQLite access from a separate process reproduced the stored draft digest after the writer connection closed. [Plan store](../../tools/engineering-verification/plan_store.py)
- Passed 176 local tests, 97 exact-revision CI contracts and four native Gitleaks fixture controls. The sanitized Gitleaks archive and member were independently verified. [Run 46991504504](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46991504504)
- Tenant-scoped storage assumes caller authentication and tenant-specific configuration. The next integration boundary must authenticate callers and load trust configuration outside evaluated targets. Self-hosted n8n access, production storage safeguards, native browser isolation and comparative evaluation remain open.

## V1.0 continuation checkpoint 04

**Status: RESEARCH / NO_GO.** Latest tested revision `9f015d9733360751c53d62792b6985bc1b866614`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-04.json)

- M01/M02 now connect verified Git metadata to component-scoped policy planning. The read-only Tori calibration reproduced the capability set for 697 paths and produced a stable six-check draft, bound to the inventory and policy digests. Six checks remained NOT_TESTED. The research policy and scope approval for this calibration were synthetic. Workspace links, transitive dependency resolution, unknown stack coverage and a representative labelled corpus remain open. [Planner](../../tools/engineering-verification/planning.py)
- The signed planning entry point verifies exact scope envelope bytes with OpenSSL Ed25519, validates the trusted clock and revocation set, and restricts mirror selection to the service's repository/issuer map. The fixture used temporary keys and exercised altered, expired, revoked and outside-scope approvals. Production custody, durable trust state, immutable plan persistence and live n8n usage remain open. [Protocol](engineering-verification-engine.md#research-scope-approval-protocol)
- Passed 167 local tests, 88 exact-revision CI contracts and four native Gitleaks fixture controls. The sanitized scanner archive and sole member were independently verified. The browser sandbox still requires a compatible approved runner. [Run 46990841754](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46990841754)

Continue with durable plan persistence and idempotent submission, then connect the independently controlled research service to a self-hosted n8n test tenant. Keep runtime dispatch disabled until the applicable runner and evidence gates are qualified.

## V1.0 continuation checkpoint 03

**Status: RESEARCH / NO_GO.** Latest tested revision `10cbb4f5d2b6b9f53beee1585721c2160aebd449`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-03.json)

- M01 now extracts npm dependency names from independently verified manifest bytes and rejects malformed dependency declarations. Versions, URLs, scripts and raw source remain outside the inventory report. Separate read-only acquisition of the previously used pinned Tori revision verified 697 tracked paths, two manifest/lock objects, one candidate component and 40 distinct direct/development npm names. Native Git independently matched the exact path set. No repository commands or application code executed. This is acquisition evidence for one known revision, not target qualification or representative discovery benchmark evidence.
- Nine local suites passed 149 checks. The matching CI run passed 70 contracts and four self-authored native Gitleaks controls. The sanitized ZIP and its only member were independently verified. [Run 46989282938](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46989282938)
- The existing GitHub integration returned HTTP 403 when listing self-hosted runners. A compatible approved browser runner has yet to be identified. The protected approval and evidence services, actual application execution, and comparative M10 evaluation remain open.

Continue with immutable workspace/dependency linkage and authenticated repository approval, using approved fixture data until the relevant runner and evidence gates are qualified.

## V1.0 continuation checkpoint 02

**Status: RESEARCH / NO_GO.** Latest tested branch revision `e6878b86ad9beb533938b1d8fe2ef0157acc72a2`. [Completion manifest](../../tools/engineering-verification/completion-manifest.json) · [Evidence](../../tools/engineering-verification/evidence/v1.0-continuation-02.json) · [Source catalog](../../tools/engineering-verification/source-catalog.json)

- M02 now has a deterministic local plan compiler. It binds the exact policy bytes, approved target and component capability scope, and requires catalog-defined evidence for native, manual and external gates. The initial test run failed before implementation, then 10 scoped fixture contracts passed. The fixture assumes its inputs have already been authenticated. A protected approval service, expiry, independently authorized N/A, persistence/signatures and live n8n wiring are still open. [Compiler](../../tools/engineering-verification/policy/plan.py)
- The nine local suites passed 147 checks. CI at the tested revision independently ran 68 contracts and four actual Gitleaks fixture controls. The retrieved archive and its single member matched the recorded run, tested revision, exact digest and expected fixture verdicts. [Run 46988675166](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46988675166)
- The Cloud rootless Docker backend separately reproduced 9 host settings, 11 guest checks, normal container removal, timeout exit 124 and removal after timeout for trusted fixture code. Rootless process observation could not establish descendant termination. Configuration observations alone do not establish enforced CPU/memory/PID limits. The browser sandbox remains blocked from checkpoint 01. [Boundary observations](../../tools/engineering-verification/evidence/v1.0-continuation-02.json)

Continue with authenticated scope admission, authoritative component and dependency discovery, and protected plan/evidence intake. The study remains unregistered and unrun pending authorized corpus, independent oracle and runnable candidate.

## V1.0 continuation checkpoint 01

**Status: RESEARCH / NO_GO.** Use the [completion manifest](../../tools/engineering-verification/completion-manifest.json) for milestone state, requirements and runner-gate traceability, planned acceptance tests, evidence hashes and blockers. The verified implementation revision for this checkpoint is `e1a83e2d43a68b8f3fdf70f701c72c776546c058`. The planning baseline inspected was `db1c0b1e8288b6f7a4c7f7efb8923006de172a89`.

- M01 reads raw Git objects from an operator-controlled SHA-1 store. It checks the approved commit and tree identifiers, hashes each traversed tree and recognized manifest/lock blob, and detects candidate JS/Python manifest directories. It verified 654 tracked paths on the planning baseline against a separate Git listing. Remote authorization, approved repository-to-mirror binding, semantic scope, dependency parsing, ordinary source blob verification and build identity remain open. No working-tree payload was executed. [Acquisition source](../../tools/engineering-verification/acquisition/inventory.py)
- M04 requires BOM-free UTF-8 for local fixture receipts. Five encoding variants that previously verified now block without consuming the replay identity. Valid evidence still uses the same ledger key. Independent issuer, authenticated admission and protected durable storage remain open. [Receipt regression](../../tools/engineering-verification/fixture-syntax/test_receipt.py)
- Observed 137 local tests across eight suites and 179 synthetic n8n cases across executions 65284–65290. Eleven existing research drafts were inactive when inspected. Four native Gitleaks controls ran separately on generated fixture bytes in GitHub Actions job 143844728948. The downloaded fixture ZIP and its only member were independently hashed. [Observed evidence](../../tools/engineering-verification/evidence/v1.0-continuation-01.json) · [GitHub Actions run 46987384977](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/46987384977)
- Cloud rootless Docker reproduced the Chromium sandbox startup failure after resolving fixture staging and dependency readability. The Playwright fixture ran 0/5 browser controls. Container absence was observed after each attempt. This leaves M03/M07 blocked for the browser profile, pending an approved compatible sandbox and independent qualification. [Browser evidence](../../tools/engineering-verification/evidence/v1.0-continuation-01.json)
- M10 has a draft study protocol. The corpus, authorized projects, oracle, paired tasks and registration are pending. [Study protocol](engineering-verification-study-protocol.md)

Resume with independent policy and scope admission, a durable immutable plan and defensive evidence intake. Keep advancing backend-independent work while the browser and representative-study dependencies are open. Preserve release decisions and authority separately.

## Start of next development session — mandatory V1.0 completion program
Current verified baseline: V0.14 partial increment 3, source head 3830099bb74ecac0a8bac58adca12e243beaacc1 before this planning update. Read [normative product roadmap](engineering-verification-product-roadmap.md) first, then specification, research map, threat model and evidence. This planning update adds no implemented functionality or passing experiment. 11 inactive research workflows; locked Vitest reproduction completed, 35/35 synthetic multi-adapter receipts, 23/23 scoped Docker observations; Playwright native 0/5 due sandbox. Older statements below about nine workflows or uncommitted lock are historical/superseded.
Codex/implementer: execute M00–M11 to verified V1.0 candidate, not a single next increment. Maintain completion manifest, checkpoint and independent acceptance artifacts; work across unblocked tasks continuously within actual tool/session limits. No background promises. Respect owner approval for additional paid resources, permission changes, live targets, main merge or production activation. If blocked, record exact approval/dependency and continue independent tasks; never fake completion. Complete supported profile, actual native end-to-end testing, held-out quality and paired developer-value measurement before claiming product readiness. Stop only under roadmap §8 or genuine runtime/authorization constraints with resumable checkpoint. No automatic target release.

## Objective
Build a deterministic, reusable software qualification pipeline orchestrated by self-hosted n8n, separate from the autonomous-agent system and the UI/UX ML project. Reuse the original Engineering-OS knowledge library. No LLM or AI call in the runtime testing pipeline. A developer/assistant may develop the pipeline outside runtime. Given an authorized project and exact revision, discover its stack, compile mandatory and project-specific tests, execute native tools in disposable qualified isolation, verify independent evidence, and produce a machine-readable and human-readable readiness report. Never claim absolute absence of defects. Mandatory missing/failed/blocked/unknown checks prevent release eligibility; owner approval is separate.

## Start here
- Repository: yotamfried-ux/Engineering-OS (not Improved); branch research/engineering-verification-engine. No main merge.
- [System specification](engineering-verification-engine.md), [research map](engineering-verification-research-map.md), [runner threat model](engineering-verification-runner-threat-model.md).
- [EOS testing map](../../patterns/testing/TESTING-KNOWLEDGE-MAP.md), [fast path](../../patterns/testing/FAST-PATH.json), [project qualification](../../patterns/testing/project-qualification.md), [manifest](../../templates/testing/test-manifest.yaml), [qualification report](../../templates/testing/qualification-report.md), [release gates](../../capability-registry/release-readiness/RELEASE-EVIDENCE-AND-GATES.md).
- Use the connected self-hosted n8n instance, not n8n cloud. Verify live state and read current tools' schemas before edits. Do not touch other projects.

## Verified n8n inventory
Eleven research workflows exist; all are intended to remain inactive (latest live inventory recorded below). Manual, limited research scope only; no production activation.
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
| Vitest verified summary intake | Ko4tyLAFLLFkrbLG | 6/6, one real historical summary + 5 modified digest controls |
| Multi-adapter receipt semantics | LpqM47QdK1pvgz7n | 35/35 synthetic, including digest-valid semantic negatives |
Latest full six-suite synthetic regression recorded at V0.14 partial increment 1: 144/144 (65238, 65239, 65241, 65242, 65243, 65244). New focused 35/35 suite at increment 3; no repeated full regression claimed yet.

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

## V0.14 partial increment 2 (2026-12-03)
Status: NO_GO. [Evidence record](../../tools/engineering-verification/evidence/v0.14-locked-vitest-and-browser-ci.json).
- Committed original V0.13 Vitest lock (67 entries), pinned Node 22.23.5/npm 10.9.9, required exact lock SHA-256 before and after npm ci with lifecycle scripts disabled. Run 46982221316, revision 0272a8edddb24989e3edd8d0d20e7fa9b35c6dd1: 21/21 contracts and 5/5 actual unit-fixture controls. Independently downloaded artifact 15661300598, verified ZIP SHA-256 and original lock/summary member bytes. Reproducible dependency resolution demonstrated for this fixture/runtime, not dependency security audit or qualified arbitrary-code execution. Initial lock-only commit also triggered old CI; it is not counted as locked reproduction.
- Browser CI attempts 46982396061 and 46982631459 failed loading greenlet from noexec temporary filesystem. Prepared exact-version wheels in acquisition phase, pinned observed SHA-256 for four wheels and Docker image digest, mounted installed dependencies read-only, kept noexec tmpfs. Latest run 46982636913 at e29230deaf1af3784d445b83f01a1321f1b1fe2a passed 11/11 synthetic browser contracts and toolchain acquisition but failed Chromium launch (TargetClosedError, Chromium sandboxing failed). Zero of five browser controls executed; ERROR, never PASS. Container configuration includes network none, nonroot, cap-drop ALL, no-new-privileges, read-only root and mounts, CPU/memory/PID/time/output limits. No sandbox disabling, privileged override, production change or arbitrary target execution. This is not independent boundary qualification. Observed image/wheel hashes are reproducibility pins, not an independent security review.
- New inactive n8n draft Ko4tyLAFLLFkrbLG (eight nodes, no credentials, callerPolicy none) reads fixed public CI run and artifact metadata and immutable sanitized summary mirror. Native crypto node recomputes summary SHA-256 before fixed semantic validation. RED 65258 observed expected positive-case failure; GREEN 65259 6/6 (one real summary plus five mutated controls, all mutations blocked at digest gate). Summary matches five actual unit fixture controls; report remains NO_GO, unit gate NOT_TESTED, release_authorized false. ZIP verified externally, not by this workflow. Mirror manual, fixed historical run; expiry fails closed. No general dispatcher, protected replay ledger, signature issuer, automatic authenticated artifact retrieval or integrated plan-bound readiness yet. [Workflow snapshot](../../tools/engineering-verification/evidence/v0.14-vitest-summary-n8n-snapshot.json).

### Next execution order (updated)
1. Vitest lock recovery and matching-runtime fixture installation completed; preserve reviewed lock and address supply-chain/runtime action deprecation separately.
2. Identify an existing, authorized disposable nonroot environment with supported Chromium sandbox and default-deny external egress. Do not disable sandbox or grant broader host permissions. Verify boundary/cleanup probes, execute all five real browser fixtures, then axe-core.
3. Generalize fixed historical intake into independently admitted, plan-bound evidence receipt with exact job/attempt/tool/target IDs, authenticated read-only artifact retrieval, protected replay ledger and independent issuer. Preserve fixture scope and NO_GO until actual target evidence.
4. Continue R12 corpus/holdout research; no representative external corpus tested in this increment.

## V0.14 partial increment 3 (2026-12-03)
Status: RESEARCH / NO_GO. [Multi-adapter receipt contract results](../../tools/engineering-verification/evidence/v0.14-multi-adapter-receipt-results.json) and [workflow snapshot](../../tools/engineering-verification/evidence/v0.14-multi-adapter-receipt-snapshot.json).
- New inactive seven-node n8n draft LpqM47QdK1pvgz7n (version dcbf9a45-5368-4cc9-b8dd-b9d998d1f00f, no credentials, callerPolicy none) qualifies a common normalized receipt format for Vitest and Playwright fixture adapters, with two synthetic run identities. Independently computed SHA-256 of expected and observed bytes, exact 13-field target/job/attempt/check/plan/policy/tool/environment binding, strict compact JSON, expected assertion set and authoritative backend assertion designation, explicit exit-code consistency and no release authority. RED 65267 failed all 35 expectations with unimplemented evaluator, GREEN 65268 passed 35/35 (3 fixture-pass, 2 fixture-fail, 30 blocked). Earlier setup failures 65265/65266 preserved; native hash drops binary, restored from original fixture node by case ID; corrected Code-node language spelling. Digest-valid semantic negatives test the validator beyond mere digest mismatch.
- All inputs are synthetic, including expected digests and policy/plan identity; expected and observed inputs originate within one fixture node. No actual independent trust authority, signature, freshness, durable replay, general native report adapter, authenticated dispatcher, automatic retrieval or target gate PASS. Do not promote this to a target or production verdict.
- Browser sandbox remains blocked: official [Playwright Docker documentation](https://playwright.dev/docs/docker) describes extra user namespace permissions for containerized browser sandbox; [Chromium AppArmor documentation](https://chromium.googlesource.com/chromium/src/+/main/docs/security/apparmor-userns-restrictions.md) describes additional OS restrictions. These are plausible mechanisms, not a confirmed diagnosis of the exact previous failure. No seccomp/AppArmor relaxation, added capabilities, sandbox disabling or host permission change authorized or performed. Seek an already-supported disposable environment; otherwise explicitly approve a reviewed bounded policy before changing permissions.
- A separate self-authored benign runner boundary probe and restrictive Docker CI workflow were added at debe132e577cf30a23483976c3222b9a4c4b7287: [probe](../../tools/engineering-verification/runner-boundary/fixture_probe.py), [CI](../../.github/workflows/verification-runner-boundary-ci.yml). Run 46984413350 initiated; final observations recorded separately. This cannot qualify Chromium or arbitrary code execution by itself.

### Updated continuation priorities
1. Confirm boundary CI outcomes and preserve actual logs/artifact IDs; independently qualify external enforcement, timeout cleanup and repeatability. The browser sandbox remains blocked and E2E cases unexecuted. Do not weaken isolation for a green result.
2. Connect normalized receipts to an independently admitted immutable plan and authenticated collector; integrate protected replay ledger and freshness from the existing Python fixture experiment, then aggregate only real target-scoped verified evidence into plan-bound report. Never treat synthetic fixture receipts as target evidence.
3. Run actual browser/axe-core only on an already qualified supported environment or following explicitly approved bounded policy change. Expand labelled corpus with pinned, licensed and representative source samples; no external benchmark result yet.

### Runner boundary fixture outcome (V0.14 increment 3)
[Evidence](../../tools/engineering-verification/evidence/v0.14-runner-boundary-results.json): run 46984413350 succeeded; 9/9 host config observations, 11/11 actual in-container benign probes, 3/3 cleanup observations. Artifact 15661083214 downloaded and independently SHA-256 verified (952 bytes); all four members read and hashed. No new permissions, browser or target code execution. Resource enforcement under load, comprehensive egress/credential probes, independent descendant cleanup, repeatability, authenticated provenance and browser sandbox remain open. G4/G7 partial fixture evidence only; general runner NO_GO.

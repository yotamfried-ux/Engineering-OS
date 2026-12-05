# Owner review for the dedicated Tori research runner

## Governing implementation plan — 2026-12-05

[Autonomous execution plan](../../../../docs/specifications/engineering-verification-execution-plan.md) is the current owner-directed continuation contract for this project; supersedes conflicting historical sequencing only. Historical operator request remains conditional; no new server pilot, permission or paid provisioning authorized. Prefer existing qualified disposable route, record exact blockers. The plan is not completion evidence.


**Requested action:** Register and provision one dedicated nonproduction service named `engineering-verification-research-runner` on an existing, operator-approved isolated Hetzner environment. Use the operator's supported provisioning route. The capability category is `owner_security_admin_deploy` and the missing scope is `service:register`. Restrict the action to this service identifier and the exact reviewed deployment revision. Do not grant this scope to the current assistant or to n8n. An authorized operator can carry out the registration.

The maintenance registry and the registered deployment targets do not include this service. The existing maintenance deployment interface accepts registered targets, and the exposed capability registry contains no new-service registration tool. The existing maintenance Compose source is read-only through the connector. Supply the approved operator route, the immutable deployment candidate revision and the owner authorization reference. A pending request or a chat acknowledgment alone does not establish the server-side grant or a successful registration.

The supplied operator SSH command uses a private key on the owner's Windows computer. The managed Cloud executor has no access to that key or a forwarding agent. Its TCP connection to the supplied SSH endpoint was refused before authentication. Continue via a reachable operator-approved route or a host-initiated PowerShell session. Record host inventory and exact deployment authority before transferring a candidate. Keep connection details and credentials in the approved operator channel.

## Candidate boundary for review

- Separate the private request dispatcher, worker and evidence observer. The dispatcher accepts a fixed compile-only job by an authenticated, scoped identity, records durable queue state and cannot reach a Docker socket or invoke host commands. The worker takes only the operator-owned fixed job definition. The observer verifies exits, identity, task cleanup and evidence independently of outputs from the worker. Use separate service identities, restricted credentials, and protected state.
- Place the runner behind a private authenticated HTTPS route reachable from the specific n8n research workflow. Pin trusted endpoint identity, use a dedicated credential in n8n's credential store, and block public ingress. Provide the route and credential reference through the operator's approved secret channel. Keep tokens and private keys out of GitHub and chat.
- Fix the host, artifact retention, allowed deployment revision, resource budgets, expiry and authorized operator before deployment. Leave existing maintenance and agent services, their credentials and production infrastructure outside the change. Use the existing service budget and no new paid resources.
- Authorize only registration, provisioning and a single bounded fixed-fixture qualification at first. Approval to run Tori is separate and must identify repo `yotamfried-ux/Appointment-scheduling-system`, commit `57f30cb64411bb5c473c5973d1d19871743cd49b`, tree `35a0f4b0bcb64f55f9618385c4787d18c68f2328`, sandbox and tool profile, exact scenario/exclusion scope, expiry, revocation and an independent evidence custodian.

## Acceptance and rollback

The operator returns a registration and deployment record naming the immutable revision, supported route, service identity, credential reference and rollback procedure. Verification then checks the absence of target privileges at the HTTP boundary, distinct worker and observer privileges, enforced budgets, immutable inputs, fail-closed admission, teardown and applicable G1–G8 controls. Execute a fresh authenticated self-hosted n8n submit, poll and collect of the bounded compile fixture. Record rejection of missing/foreign credentials, duplicate and expired input, incorrect or missing evidence, replay, cancellation and cleanup. These results are prerequisites for Tori's signed admission.

Rollback stops new queue claims, preserves the evidence retained under the approved policy, revokes the dedicated n8n credential and private route, and removes only the isolated runner service and its disposable workloads. Confirm that the candidate has no active runs and record removal and credential revocation. Hold a blocked outcome if teardown cannot be verified.

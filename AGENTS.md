# Engineering-OS — Agent Map

## Owner direction — whole-project coverage and continuous improvement (2026-12-05)

For Engineering Verification Engine tasks only, apply whole-project scope accounting, reusable dynamic checks and evidence-governed improvement under the [specification](docs/specifications/engineering-verification-engine.md), [research map](docs/specifications/engineering-verification-research-map.md) and [execution plan](docs/specifications/engineering-verification-execution-plan.md). Keep current P0/P1 implementation first, prove actual coverage and development-to-readiness savings, and qualify the improvement cycle before product acceptance. Never claim all possible defects detected or weaken safety, evidence or authorization gates. No runtime AI. This rule does not change unrelated EOS work.


## Governing implementation plan — 2026-12-05

[Autonomous execution plan](docs/specifications/engineering-verification-execution-plan.md) is the current owner-directed continuation contract for this project; supersedes conflicting historical sequencing only. All Engine contributors must execute the governing plan continuously within available authorized resources; milestone-only reporting, no routine owner involvement. Preserve unrelated EOS rules. The plan is not completion evidence.


This repository is a **knowledge library, not a runtime**. Use this file as a map, not as an encyclopedia.

## Start here

0. **Do not spend the session rediscovering setup.** On a persistent host, reuse the existing Engineering-OS clone and update it with `git pull --ff-only`; do not re-clone it. For a project using the live-qualified tool profiles, check `tools/eos_capabilities.py status --json` first. If it says READY, do not reread activation guides or reinstall tools.
1. Identify the job to be done.
2. Open [capability-registry/ROUTING-MAP.md](capability-registry/ROUTING-MAP.md) for task-based knowledge discovery. It is the existing Knowledge Index + advisory Knowledge Router; it is not a hook or enforcement engine.
3. Read only the branch of knowledge relevant to the task. Before spawning agents or choosing an LLM-backed workflow, read `capability-registry/EXECUTION-FAST-PATH.json`. If the task has 3+ independent bounded workstreams, decompose them first. Mandatory delegation applies only when a ready `none`/`local` worker route can execute a bounded slice with deterministic verification. Never spawn a hosted subagent merely to satisfy delegation; hosted delegation must pass the `hosted_delegation_roi_gate`, including the bounded-context rules. Shared project context alone is not enough to skip decomposition. Record the decision with `capability-registry/EXECUTION-TRACE.json`; a whole-project qualification is incomplete without its required trace records. For test-writing/selection, read `patterns/testing/FAST-PATH.json` first; open longer docs only if needed.
4. Prefer authoritative/current sources according to [SOURCE-POLICY.md](capability-registry/SOURCE-POLICY.md).
5. For installable capabilities, use the [60-second start](docs/GETTING-STARTED.md) and the qualified installer profile when supported; open a tool's `activation.md` only when it is outside the automatic profile, missing, broken, or needs troubleshooting.
6. For testing/security/release claims, produce evidence on the exact revision/environment; never turn NOT TESTED, BLOCKED or PARTIAL into PASS.

## Engineering Verification Engine — scoped development rule

For work on `tools/engineering-verification/`, its n8n workflows, execution adapters, or verification-engine product, first read the **Active owner-directed development priority** in [engineering-verification-engine.md](docs/specifications/engineering-verification-engine.md) and the [handoff](docs/specifications/engineering-verification-handoff.md). Follow P0 integrated autonomous execution → P1 reusable native test library/evidence → P2 full multi-project pilots → P3 MCP/Google Cloud/subscription. Extend the existing workflow rather than accumulating disconnected demonstrations; only actual scoped evidence establishes progress. This route applies only to the Engineering Verification Engine, not unrelated EOS work, and does not override existing safety or approval gates.

## Advisory knowledge discovery (not an execution gate)

For a task that crosses disciplines, use the routing map to consider adjacent knowledge domains (e.g. a booking UI may involve UX, accessibility, privacy, analytics and testing). Read only the relevant guides, follow their links selectively, and make trade-offs according to the user's scope. No additional mandatory hook, tool install, report, audit trace, or approval is created by knowledge discovery. If a specialized guide uses the word “mandatory”, treat its workflow as a suggested checklist unless another existing project rule independently requires it. Existing security, qualification and release rules remain unchanged.

## Install-once rule

- Host tools are installed once per persistent machine and reused across projects when versions match.
- Project activation is performed once per project and refreshed only when its project state actually changes.
- A project's `.engineering-os-tools.json` is the durable source for which external tools that project has adopted. `setup --profile auto` processes every declared tool; `core` and `mobile` are only seed profiles.
- The central install catalog covers integrated agent/testing tools; tools outside automatic qualification remain explicit manual/conditional entries rather than being rediscovered from scratch.
- Do not install the knowledge catalog itself. Code examples, reference repositories, docs and patterns are knowledge, not setup dependencies.
- On disposable cloud hosts the filesystem may vanish, so downloads can recur; the installer still prevents repeated discovery and only restores missing/mismatched tools.

## Launch and compliance routing

For any user-facing app/site/API or production release, consult `docs/launch-readiness/README.md` and `docs/launch-readiness/twenty-checks.md`. For Israel-operated products, privacy, consumer terms, marketing, payments, UGC or AI claims, consult `docs/legal-compliance/README.md`. Classify applicability before implementation; do not claim compliance without legal review or PASS without revision-specific test evidence.

- **Legal/privacy/consumer/compliance on EVERY audience-facing product:** start with `docs/legal-compliance/APPLICABILITY-AND-ROUTING.md` before drafting policies, activating trackers, shipping payments, handling personal data, adding new processors, AI-generated content or publishing a product. Read only applicable domain documents; never treat templates as approved legal advice. Legal owner review is required for binding public text.
## Main knowledge domains

- User-facing product experience (ALL channels, not just frontend code): `docs/ui-ux/EXPERIENCE-ROUTING.md` first; load only matching content/source/motion/quality/booking docs; add audience, copy, interaction and evidence deliverables. Existing `patterns/ui/` and `external-skills/ui-ux-pro-max/` remain complementary.
- Build/architecture: `templates/`, `patterns/`, `docs/architecture-guides/`, `docs/frameworks/`
- Agent capabilities/execution: `capability-registry/EXECUTION-FAST-PATH.json` first; then `capability-registry/`, `external-skills/` only as needed
- External services: `external-systems/`
- Testing/qualification: `patterns/testing/FAST-PATH.json` first; then `patterns/testing/`, `templates/testing/` only as needed
- Pre-launch and store publication (any user-facing software): `capability-registry/release-readiness/README.md` first, then universal gate + Google Play / Apple App Store / website + reviewer pack and evidence as applicable. Check official current sources for dynamic SDK/testing/declarations and do not claim platform approval before official status.
- Security: `patterns/security/`, `capability-registry/security/`, `templates/security/`
- Troubleshooting: `docs/troubleshooting/`, `lessons-learned/`, `failed-solutions/`
- Reference implementations: `docs/reference-repositories/`
- Product design, premium UI/motion, UX writing/content design, behavioral design, CRO, analytics and growth: `docs/product-experience/README.md` (when a user-facing experience or business outcome is involved)
- Official docs: `docs/official-docs/`
- Historical imported Stage 3 knowledge: `improved-stage3/`

## Status vocabulary

For executable/installable capabilities:
- **READY / HOST-DEPENDENT** — wrapper is coherent and upstream exists; live use still depends on host/runtime/credentials.
- **CONDITIONAL** — useful but prerequisites or unresolved qualification gaps remain.
- **REFERENCE ONLY** — knowledge/reference, not an executable capability.
- **STALE** — source or instructions need re-verification.
- **BROKEN** — known active path cannot work as documented.

For project verification evidence use: PASS / FAIL / PARTIAL / BLOCKED / NOT TESTED / FLAKY / NOT APPLICABLE.

## Guardrails

- Prefer deterministic/no-model execution first, then qualified local-model execution, before spending hosted model usage when quality/evidence requirements allow it.
- When waiting on CI, prefer a host-native PR/check-suite subscription that can resume the same session; while such a subscription is live, do not add timer/polling fallbacks. Use `CI-CONTINUATION.md` for the fallback hierarchy.
- Do not assume a local model is literally free: local compute, hardware, energy, latency and license constraints still count.
- Do not install every tool by default.
- Do not treat a community repository as an official standard.
- Do not treat a successful agent/tool invocation as proof that the target system works.
- Do not rely on historical paths from the archived runtime.
- Do not commit secrets, share-token query parameters or private credentials.
- If current availability/version matters, verify upstream first.

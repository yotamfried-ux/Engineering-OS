# Engineering-OS Routing Map

Use this map for progressive disclosure: route by **job**, then open only the relevant knowledge.

| Need | First stop | Then inspect | Evidence/exit condition |
|---|---|---|---|
| Install a verified third-party Claude skill or agent discovered from video | `INSTALL-PROFILES.json` + `tools/eos_capabilities.py` | `external-skills/<tool>/activation.md`; `docs/instagram-intake-2026-11-25.md` | actual canonical code installed, no overwrite, idempotent status, representative host smoke; no production task correctness implied |
| Create coded film or agent-assisted video edits | `docs/ui-ux/ai-video-editing-with-context-and-motion.md` | `lemo-opuscar`, `openverse-audio`, `react-bits` and editable composition workflow | licensed media, editable track sources and reviewed render |
| Compare self-hosted alternatives to paid software | `external-systems/instagram-reel-service-candidates.md` | nine full application upstream repos and deployment prerequisites | scoped deployment with secrets, backups, authentication and live smoke; no unqualified READY |
| Diagnose SaaS conversion, activation and retention | `docs/product-experience/saas-conversion-and-retention-reel.md` | PostHog funnel docs, Stripe billing/churn, `marketing-skills` | cohort-backed baseline, tests and measured improvements; no illustrative revenue claims |
| Evaluate social content by format without viral-outlier bias | `docs/product-experience/linkedin-content-format-experiment.md` | verified 50-day creator transcript, customer-acquisition metrics | median/downstream conversion plus outlier concentration and controls |
| Build, test, launch or grow a Roblox game | `docs/roblox/README.md` | `docs/roblox/GAME-DEVELOPMENT-MASTER-GUIDE.md`; task-specific engineering, art, monetization, MCP/skills guides | prototype, authoritative source checks, device/multiplayer tests, safety and launch evidence |
| Build a customer-facing app or website | `docs/product-experience/README.md` | `templates/`, `patterns/`, architecture, accessibility, privacy and testing routes as relevant | design rationale + representative UX/technical evidence |
| Improve generic AI-generated UI with actual component sources | `docs/ui-ux/agent-design-tools-five-reel.md` | `shadcn-mcp`, `21st-mcp` (conditional), `react-bits`, `impeccable`, and visual references | working project component, accessible UI and live MCP qualification |
| Build a consent-respecting sales/marketing feedback loop | `external-systems/sales-marketing-agent-loop.md` | scoped CRM/messaging/calendar accounts, `remotion-agent-skills`, `remotion-project` | owner-approved posting/send, opted-in leads, reliable conversion attribution and logs |
| Design premium UI, motion or 3D experiences | `docs/product-experience/premium-motion-and-design-systems.md` | platform design systems, performance and accessibility guidance | responsive prototype + reduced-motion and performance review |
| Design system messages, notifications, reminders or transactional communication | `docs/user-messaging/README.md` | `docs/user-messaging/MASTER-GUIDE.md`; appointment/CRM, games, delivery, content, testing guides as relevant | event/recipient matrix, accessible copy, reliable delivery and scenario-specific evidence |
| Write or improve human customer-facing text | `docs/product-experience/human-centered-ux-writing.md` | product voice, content design and UX research as relevant | clear, accurate, accessible copy matched to context |
| Improve onboarding, forms, conversion or usability | `docs/product-experience/ux-research-conversion.md` | product analytics guide + research and accessibility references | user journey + hypothesis + usability evidence |
| Acquire first customers, plan founder outreach or set early SaaS pricing | `external-skills/minimalist-entrepreneur/README.md` (opt-in registered plugin, host qualification required) | `docs/product-experience/analytics-experimentation-growth.md`; upstream skill files after security/license review | evidence-backed prospects, manual approval before outreach, validated unit economics; explicit install only |
| Measure growth, retention or experiment on conversion | `docs/product-experience/analytics-experimentation-growth.md` | UX research + privacy/compliance + instrumentation | event taxonomy, baseline and experiment interpretation |
| Build a new application/system | `templates/` | `patterns/`, architecture guides, framework docs, reference repos | chosen architecture + implementation-specific tests |
| Choose architecture | `docs/architecture-guides/` | `architecture-decisions/`, relevant reference repos | explicit trade-offs and target constraints |
| Delegate/parallelize work or choose model cost | `EXECUTION-FAST-PATH.json` | `EXECUTION-FAST-PATH.md` only if explanation is needed | bounded workers + explicit cost class + deterministic verification |
| Run local/open model work | `EXECUTION-FAST-PATH.json` | Ollama + compatible orchestration/agent assets | model/runtime/hardware qualified + task-quality evidence |
| Add/use an agent capability | `capability-registry/agent-tools.md` | matching `external-skills/<tool>/` | installation/connection verified before dependence |
| Reduce tokens/context | `token-context-efficiency.md` | RTK, Graphify, memory tools | measured/observed benefit on the target workflow |
| Connect external data/service | `connectors.md` | `external-systems/`, connector wrapper | auth + representative read/write action as applicable |
| Write/choose a fast code test | `patterns/testing/FAST-PATH.json` | `patterns/testing/FAST-PATH.md` only if a skeleton/explanation is needed | smallest deterministic test that can falsify the claim |
| Test web app | `application-testing/README.md` | Playwright, Chrome DevTools, testing knowledge map | capability matrix with evidence |
| Test mobile app | `application-testing/README.md` | Maestro/Appium/Mobile Next + platform docs | build/install/launch + user journey + authoritative side effects |
| Qualify whole project | `patterns/testing/project-qualification.md` | authoritative testing sources + templates | PASS/FAIL/PARTIAL/BLOCKED/NOT TESTED matrix |
| Stress-test a business idea with simulated buyer personas | `external-skills/founder-skill/README.md` (catalog only) | real customer discovery + product analytics guide | hypotheses only; validate with actual customers |
| Prevent double booking, overselling or concurrent state corruption | `patterns/security/race-conditions-and-atomic-booking.md` | PostgreSQL and OWASP | enforce database invariants and test concurrent requests |
| Coordinate a specialized AI game-development team | `capability-registry/discoveries/game-studios-and-agent-reach.md` | game-development and orchestration guides | compare roles, costs and tests before adoption |
| Read social platforms or video links with an agent | `capability-registry/discoveries/game-studios-and-agent-reach.md` | existing video URL analyzer and browser tooling | verify supported access; no auto-install |
| Choose React UI motion/component libraries | `docs/product-experience/ui-library-candidates-2026.md` | premium motion guide | verify identity, licensing and accessibility |
| Review GDPR, cookies and personal-data consent | `docs/product-experience/gdpr-official-guidance.md` | legal/privacy docs, EDPB and EUR-Lex | lawful-basis and jurisdiction review, actual tracker tests |
| Evaluate autonomous penetration testing | `patterns/security/pentagi-candidate.md` | OWASP ASVS/WSTG and security qualification | authorized isolated test, sandbox and version verification |
| Stress-test a business idea with simulated buyer personas | `external-skills/founder-skill/README.md` (catalog only) | real customer discovery + `docs/product-experience/analytics-experimentation-growth.md` | hypotheses and objections only; validate with actual customers, no forecast or auto-install |
| Prevent double booking, overselling or concurrent state corruption | `patterns/security/race-conditions-and-atomic-booking.md` | PostgreSQL transaction/locking documentation; OWASP business logic testing | database invariant enforced + adversarial simultaneous requests pass on real DB |
| Coordinate a specialized AI game-development team | `capability-registry/discoveries/game-studios-and-agent-reach.md` | existing Roblox/game-development and orchestration guides | compare roles, costs and engine tests before adoption |
| Read social platforms or video links with an agent | `capability-registry/discoveries/game-studios-and-agent-reach.md` | existing video URL analyzer and browser tooling | supported authenticated access verified; no automatic installation |
| Choose React UI motion/component libraries | `docs/product-experience/ui-library-candidates-2026.md` | premium-motion-and-design-systems guide | upstream identity, license, accessibility and reduced motion verified |
| Review GDPR, cookies and personal-data consent | `docs/product-experience/gdpr-official-guidance.md` | legal/privacy docs and official EDPB/EUR-Lex | processing map, jurisdiction review and actual tracker tests |
| Evaluate autonomous penetration testing | `patterns/security/pentagi-candidate.md` | OWASP ASVS/WSTG + existing security qualification route | authorization, isolated target, sandbox and version attestation |
| Decide when to split a frontend and backend | `patterns/architecture/when-to-split-backend.md` | official Next.js/Nuxt server documentation | ADR based on actual load, isolation and operations, not user count |
| Improve short-video openings and retention | `docs/product-experience/video-hooks-and-retention-research.md` | official YouTube Analytics documentation | measured retention and ethical experiment |
| Create 3D scenes with an AI-controlled Blender | `capability-registry/discoveries/blender-mcp-candidate.md` | Blender MCP upstream, Roblox asset/export requirements | audited isolated Python execution and licensed assets |
| Use Claude for social media (workflows, MCP publishers, skill packs) | `capability-registry/discoveries/claude-social-media-workflows-2026-11.md` | `external-skills/instagram-agent-skill/README.md`, `docs/product-experience/video-hooks-and-retention-research.md` | reference only; creator and vendor claims unverified; human approval before any publish |
| Draft Instagram creator content | `external-skills/instagram-agent-skill/README.md` | existing analytics/growth and retention references | human-reviewed copy; no auto-posting |
| Evaluate Cloudflare multi-agent security auditing | `capability-registry/security/cloudflare-audit-skill-candidate.md` | OWASP ASVS/WSTG and existing security registry | source-backed findings and independent validation |
| Segment and track objects in sports videos | `capability-registry/discoveries/sam3-sports-vision.md` | Meta SAM 3 upstream; ground truth validation | accuracy, identity, latency, licensing and cost verified |
| Learn reinforcement learning with LunarLander | `docs/ai/reinforcement-learning-lunarlander.md` | Gymnasium and Stable-Baselines3 official docs | reproducible reward and held-out evaluation |
| Evaluate repository knowledge graphs for token reduction | `capability-registry/discoveries/graphify-code-knowledge.md` | verified upstream pending; existing code navigation | full-cost benchmark and source identity verified |
| Audit seven basic web security failure modes | `patterns/security/web-app-seven-basics.md` | OWASP, Supabase and MDN | server-side authorization and transport evidence |
| Research open robot imitation learning and simulation | `capability-registry/discoveries/open-robotics-sourccey.md` | MuJoCo, LeRobot, Raspberry Pi | maker repo/license and simulation validation |
| Optimize App Store and Play Store listings | `docs/product-experience/app-store-listing-optimization.md` | Apple/Google developer docs | compliant store assets and measured conversion |
| Learn circuit-board and PCB design | `docs/hardware/pcb-design-primary-sources.md` | KiCad official docs | ERC/DRC and manufacturing/safety review |
| Evaluate multi-agent company control planes | `capability-registry/discoveries/paperclip-agent-management.md` | existing Engineering-OS orchestration and governance | independent cost/security/functionality comparison |
| Untangle codebase dependencies | `capability-registry/discoveries/untangle-codebase-skill.md` | current code navigation and architecture tools | upstream verified and tests pass |
| Learn robotics fundamentals | `docs/robotics/learning-roadmap.md` | ROS, MuJoCo, Arduino and LeRobot | safe reproducible simulation |
| Learn DNS, TCP, TLS and HTTP packet flow | `docs/networking/protocol-explorer-reference.md` | RFC specifications | protocol behavior verified against specifications |
| Evaluate relational predictive foundation models | `docs/ai/kumo-relational-prediction.md` | NVIDIA SDGM docs and baseline models | time-split validation and licensing |
| Find buyer-intent discussions | `capability-registry/discoveries/leadsrun-buying-intent.md` | lead generation workflows | vendor/API verification, human-approved outreach |
| Research open-source product concepts | `docs/product-experience/open-source-product-ideas.md` | upstream repos and licensing | source and market validation |
| Design or improve any audience-facing experience (UI, customer messages, flows, marketing) | `docs/ui-ux/EXPERIENCE-ROUTING.md` | relevant source atlas, screen content, motion, booking example and quality gate; reuse existing UI skill/patterns | original user-centered copy + real interaction states + observed UX/accessibility evidence |
| User-facing legal terms, privacy policy, customer disclosures | `docs/legal-compliance/APPLICABILITY-AND-ROUTING.md` | official-source atlas, public documents/microcopy, actual data map | project-scoped DRAFT notices + source-backed scope + human legal review; no unapproved publication |
| Personal data, user rights, tracking or marketing | `docs/legal-compliance/DATA-INVENTORY-AND-RIGHTS.md` | cookie/marketing, processors & transfers, platform policy | verified processing map, consent/rights behavior and tests |
| Legal exposure from security incidents or new vendor | `docs/legal-compliance/SECURITY-AND-INCIDENT-LAW.md` | existing security qualification, vendors/licenses, quality gate | incident classification and factual legal/technical evidence, not blanket 'secure' |
| Commerce, subscriptions, mobile store or accessibility law | `docs/legal-compliance/COMMERCE-ACCESSIBILITY-AND-PLATFORMS.md` | customer-facing terms, official territory/platform guidance, legal gate | priced/cancellation/rights flows and qualified reviewer decision |
| Publish any public software / go-live qualification | `release-readiness/README.md` | `release-readiness/UNIVERSAL-PRELAUNCH.md`, `release-readiness/RELEASE-EVIDENCE-AND-GATES.md`, ops runbook, matching platform guide | exact artifact/build + policy scope + real E2E/security/recovery + authorized go/no-go |
| Launch public website / SaaS on Google Search | `release-readiness/WEBSITE-LAUNCH-AND-SEARCH.md` | deployment, SEO/indexing, TLS/domain, ops and privacy | production domain smoke tests, Search Console, field metrics and rollback evidence |
| Apple App Store submission | `release-readiness/APPLE-APP-STORE-SUBMISSION.md` | Apple guidelines/SDK, TestFlight, review package and policy | tested signed build, App Store Connect metadata, reviewer access and actual review status |
| Store rejection or launch incident | `release-readiness/REJECTION-AND-RECOVERY.md` | official rejection notice, platform policy and post-launch runbook | specific fix + matched build re-verification + resubmission evidence |
| Security qualification | `patterns/security/README.md` | OWASP + CodeQL/SCA/secrets/config/DAST/mobile tools | scoped security evidence + residual gaps |
| Android/Google Play readiness | `release-readiness/google-play.md` | Android reference repos + mobile/security testing | exact build/release evidence + current Play requirements |
| Inspect generated/pipeline video output | `video-analysis/mcp-video-analyzer.md` | focused moment/frame/burst analysis; then pipeline logs/code/tests | visual defect + timestamp/frame evidence + rerun comparison |
| Analyze public/social video URL | `video-analysis/video-url-analyzer-mcp.md` | `video-analysis/mcp-video-analyzer.md` or `external-skills/watch-video/` when local extraction is preferable | visual question + timestamp/frame evidence |
| Create, revise, or inspect a 3D asset | `3d-asset-generation/README.md` | `3d-asset-generation/kiln.md`; then authoritative DCC/engine validation | representative asset generated/revised + downstream open/validation evidence |
| Browser automation/research | `external-skills/browser-use/` | Playwright for deterministic qualification; Page Agent for in-page UI agent use | result + target-specific verification |
| Internet/social retrieval | `external-skills/agent-reach/` | provider/channel docs | diagnostics show requested channel is live |
| Memory across sessions | `token-context-efficiency.md` | claude-mem, agentmemory, OpenViking | retrieval/update/deletion behavior verified |
| Autonomous coding agent | `agent-tools.md` | OpenHands/Hermes/host-native agent tools | bounded task + diff + tests + sandbox review |
| Local typed decisions on Apple Silicon | `external-skills/laya-coreml/` | upstream Core ML docs/tests/benchmarks | representative local decision + target-host evidence |
| Voice/audio capability | `external-skills/voicebox/` | upstream docs | representative local I/O verified |
| WhatsApp automation | `external-systems/open-wa/` | official WhatsApp/Meta route when appropriate | authorized account + representative safe action |
| Debug known failure | `docs/troubleshooting/` | lessons + failed-solutions | reproduced cause + regression evidence |
| Scientific/research workflow | `external-skills/scientific-agent-skills/` | authoritative domain sources | citations/data provenance + domain validation |

## Cross-domain routing examples (advisory)

- “Build a booking app”: combine application architecture, UX flows, accessible forms, privacy, security, instrumentation and testing as the actual scope warrants.
- “Create a startup-quality landing page”: prioritize brand/art direction, typography, purposeful motion, mobile performance, accessibility and conversion clarity; do not assume animation improves sales.
- “Increase checkout conversion”: prioritize user research, analytics validity, checkout friction, pricing transparency and experiment design; do not start with arbitrary color changes.
- “Fix a backend API timeout”: prioritize troubleshooting, architecture and regression testing; skip marketing and motion docs unless relevant.

This is an **index and decision aid**, not a runtime router. No hooks, automated triggers, forced tool execution or universal requirement to open every branch. Existing independent policies still apply.

## Selection rules

1. Before spawning agents, use `EXECUTION-FAST-PATH.json` and prefer deterministic/no-model or qualified local execution when it meets the evidence bar.
2. Prefer an already available, authorized native capability over installing a duplicate.
3. Prefer official docs/standards for claims about behavior, security, release requirements and APIs.
4. Prefer deterministic framework-native tests for qualification; exploratory agent tools complement them.
5. Use community catalogs as discovery sources, not as final authority.
6. Do not load an entire corpus when one branch answers the task.
7. If two tools overlap, choose based on the target job and constraints; do not install both merely because both exist.

## Product Intelligence and design handoff
For cross-project product measurement, acquisition/paid conversion and privacy-preserving research: `templates/analytics-platform/product-intelligence/README.md`. For Figma conversion and quantitative UX: `docs/product-experience/figma-to-code-and-ux-measurement.md`. Both are planning/reference contracts, not live qualification.

## Reuse measured product experience lessons
For new product UI/UX, settings/report discovery, Figma handoff and objective task measurement, consult `lessons-learned/product-experience/or-ui-ux-2026-12-01.md` via `lessons-learned/product-experience/README.md`; evidence is scoped to prototype, not human or production proof.

## Deterministic UI/UX measurement (conditional)
For numeric frontend measurement without AI, see [UX Quality Engine](../tools/ux-quality-engine/README.md). Initial synthetic static HTML only; descriptive metrics are not calibrated aesthetics. Real journeys, data oracle and deployment require further qualification. Reuse Product Intelligence only with its privacy gates.

# Simple front, smart backstage — product experience lesson
Date: 2026-12-01. Classification: product experience / information architecture / service design / cognitive load / workflow simplification. Origin: OR coaching workspace V4. Evidence scope: observed design review and structural prototype validation, not production performance or human usability research.

## Problem and lesson
Adding useful capabilities one at a time can silently turn a service into work for its operator. Each new capability becomes a page, navigation item, independent form, or notification; users have to learn the software's organization instead of completing their real job. The owner explicitly requested a system that handles operational and coaching follow-up work so the coach can concentrate on trainees.

The design principle is **simple front, smart backstage**. Preserve necessary domain rules, security and operational intelligence, but expose only the decisions and actions that users need at the moment they need them. Complexity belongs in well-tested domain services, automation and state models, not in the operator's navigation or memory. This is not permission to conceal risks, remove controls, or automate consequential decisions without approval.

## Case evidence
Source: [OR V4 decision](https://github.com/yotamfried-ux/Or-system/blob/ae01893a82fa151c7fe429358354166d063bdfa2/docs/design/workspace-v4.md), [immutable map](https://github.com/yotamfried-ux/Or-system/blob/ae01893a82fa151c7fe429358354166d063bdfa2/docs/design/workspace-v4-manifest.json), [earlier learning record](or-ui-ux-2026-12-01.md).
- Inventory: 198 previous Figma frames included device variants, states and duplicate conceptual destinations. Frame count was not product route count.
- Proposed six coaching destinations plus secondary settings; single customer list/profile, tabs for related work, filters and contextual feedback, export states instead of extra routes.
- Created 53 editable review frames across three widths; 485 same-width links verified, 22 tablet detail actions unresolved, nine misleading demo-person links disabled. All 198 legacy frames mapped, not all interactions implemented. No human timing, runtime evidence or measured benefit.
- The key error was feature-by-feature surface expansion before rechecking the user's whole workday. Mapping to user jobs instead of modules exposed consolidation opportunities. Existing safety and legal requirements were preserved.

## Reusable procedure (adapt to context)
1. Inventory required capabilities, user jobs, roles, current routes, frames, states, source-of-truth entities, permissions and actual actions. Separate true destinations from device variants, filter states, confirmation states and dialogs.
2. Group by user purpose and frequency, not database table or feature. A daily work queue should surface what needs attention, with explicit reasons and direct actions; informative events need not demand acknowledgement. Show the next useful thing when the queue is empty.
3. Use one canonical identity and one authorized editor per fact. Provide unified entity workspace with contextual tabs, scoped deep links, filters, return-to-context and distinct permission boundaries. Never merge people automatically.
4. Move repetitive coordination, reminders, reconciliation and deduplication to tested backend services. Use idempotency, policy/versioning, observability, controlled retries, undo/recovery and owner controls. Automation must actually reduce operator effort, not create another dashboard to babysit. No silent unsafe actions.
5. Apply progressive disclosure: local form, drawer, panel, tab or state for related actions; full page for substantial workflows, durable links or accessibility needs. Don't force modal nesting or excessive tabs. Retain review/confirmation for sensitive, legal, financial or irreversible actions, and make advanced settings discoverable.
6. Gate new surfaces: document the user job, frequency, value, cognitive cost, alternative within an existing surface, permission/safety and validation. Retire redundant navigation only after mapping every requirement and checking inbound/outbound links. No arbitrary universal limit on nav items.
7. Qualify: observe representative users completing realistic tasks without help; measure success, first click, elapsed time, errors, navigation, duplicate entry, abandonment and perceived ease. Compare a frozen baseline and label sample size/uncertainty. Graph reach and frame counts are structural evidence only. Test actual backend outcomes, role isolation, recovery, keyboard, responsive widths and physical devices.

## Acceptance examples
- One entry for one customer, same record across coaching and business views; authorization cannot be bypassed by switching tabs or deep links.
- Frequent work reachable directly from the daily queue; no extra acknowledgements for informational events. Target one or two navigation transitions when practical, never a universal click quota.
- Search, filter, empty/error and export lifecycle preserve scope and context; export success only after actual authorized server confirmation.
- Settings and optional integrations stay out of daily work until relevant; data sharing remains inspectable and revocable. Backend failures degrade gracefully.
- Every prior requirement has a destination/state/action and actual test. No misleading sample links or decorative controls. No claimed user benefit without observed evidence.

## Related library
[Experience routing](../../docs/ui-ux/EXPERIENCE-ROUTING.md), [screen content](../../docs/ui-ux/SCREEN-CONTENT-PLAYBOOK.md), [quality gate](../../docs/ui-ux/PRODUCT-EXPERIENCE-QUALITY-GATE.md), [UX research](../../docs/product-experience/ux-research-conversion.md), [UX writing](../../docs/product-experience/human-centered-ux-writing.md), [measurement](../../docs/product-experience/figma-to-code-and-ux-measurement.md), [user messaging](../../docs/user-messaging/README.md). Established library principles applied to project evidence; no new external research or tool installation claimed.

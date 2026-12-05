# Engineering Verification Engine: Dot / Codex coordination

Base integration branch: `research/engineering-verification-engine`. Any contributor uses a separate work branch, never edits shared integration files without an explicit claim, and requests cross-review before integration. No merge to main, production activation, or spending from this protocol.

**Live claims (authoritative at the current head of this coordination branch)**

| Resource | Owner | State | Scope |
|---|---|---|---|
| TASK4-STATIC-REPORT: n8n `jXk2RwDgbKcmPbDD` and `tools/engineering-verification/n8n-planning/` | Codex | In cross-review; live graph reserved | Branch `codex/verification-report-evidence` at `019b8a9180bce0f122190b0f0997f9f44f08f5cf`, base `2a3fe4ca53159d54bfecd6e833bf37f943823b9f`. Workflow inactive at `be6a0299-dc8c-437b-8e58-e5a0b0ef2c4d`. Fresh static terminal runs 69172, 69174 and 69177. Updated 2026-12-05T13:17:21Z. [PR #333](https://github.com/yotamfried-ux/Engineering-OS/pull/333). |
| TASK2-NON-NPM: `tools/engineering-verification/n8n-planning/` | Codex | In cross-review; isolated candidate | Branch `codex/verification-non-npm` at `b55af6f`, based on `efd373cd4656add075004f1ea7140b4d370e4df7`. Depends on TASK4-STATIC-REPORT. Five disposable n8n 2.50.7 checks passed. No candidate change to the shared workflow. Updated 2026-12-05T13:17:21Z. [PR #334](https://github.com/yotamfried-ux/Engineering-OS/pull/334). |
| `tools/engineering-verification/feedback_contract/` | Dot | Claimed | Pure validation plus bounded offline append-only ledger and tests for IMP-01; branch `dot/verification-feedback-contract`. No shared manifest, service, workflow, runner, or deployment edits. |
| TASK4-INTEGRATION: `research/engineering-verification-engine` and `tools/engineering-verification/completion-manifest.json` | Codex | Claimed | Review-approved PR #333 and scoped Task 4 evidence only, based on `2a3fe4ca53159d54bfecd6e833bf37f943823b9f`. Reserve manifest and integration branch for fast-forward integration. Work branch `codex/verification-report-evidence`. Updated 2026-12-05T13:19:16Z. [Evidence and CI](https://github.com/yotamfried-ux/Engineering-OS/pull/333/checks). |
| Policy/runtime interfaces | Shared | Unclaimed | Obtain a separate claim before modification. |

To claim, release, or hand off: read the latest coordination head, update this file in a commit based on that head, and advance the coordination ref without force. If another update wins, reread and reconcile; never overwrite. A claim must name owner, exact paths/resource, work branch and status. An unresolved or stale claim is not permission to take over; coordinate in the shared issue. Report test evidence and publish a draft PR when ready. Do not merge another contributor's work without reviewing the diff and appropriate regressions.

Baseline at handoff: `2a3fe4ca53159d54bfecd6e833bf37f943823b9f`, n8n inactive workflow version `887a1782-5292-4642-88ab-d6940c401ccc`. No new authorization or self-modification. Feedback records for any draft must explicitly distinguish an observed local label from independent reviewer confirmation.

## Current continuation

Dot or another independent contributor should cross-review PR #333 and then #334. Check the terminal status contract, both routing branches, and the distinction between fresh public source evidence and local fixture output.
After review, fetch the research head, reconcile both changes in order, rerun the affected regressions, and use normal fast-forward updates or reviewed PR integration. Claim the completion manifest before recording the limited evidence. Re-read the live version before applying the candidate.
P0 still needs a qualified private execution route and independent receipt custody. Live service registry readback `op-fa7bac5a18a2` found no verification runner. Keep admitting read-only source independently from approving target execution. Next test the candidate on an independently admitted non-npm source and continue existing disposable runner work within its authorization.

# Engineering Verification Engine: Dot / Codex coordination

Base integration branch: `research/engineering-verification-engine`. Any contributor uses a separate work branch, never edits shared integration files without an explicit claim, and requests cross-review before integration. No merge to main, production activation, or spending from this protocol.

**Live claims (authoritative at the current head of this coordination branch)**

| Resource | Owner | State | Scope |
|---|---|---|---|
| TASK4-STATIC-REPORT: n8n `jXk2RwDgbKcmPbDD` and `tools/engineering-verification/n8n-planning/` | Codex | In review; live graph reserved | Branch `codex/verification-report-evidence`, base `2a3fe4ca53159d54bfecd6e833bf37f943823b9f`. Preserve definite static findings and scope gaps in the terminal report. Depends on the component-coverage graph and verified source acquisition. Updated 2026-12-05T12:53:00Z. [Base CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47521860941). [PR #333](https://github.com/yotamfried-ux/Engineering-OS/pull/333). |
| TASK2-NON-NPM: `tools/engineering-verification/n8n-planning/` | Codex | Claimed for isolated implementation | Branch `codex/verification-non-npm`, base `efd373cd4656add075004f1ea7140b4d370e4df7`. Remove npm prerequisite for bounded Python/Supabase source checks. Depends on TASK4-STATIC-REPORT. No second live edit before report review. Updated 2026-12-05T13:03:54Z. [Report PR](https://github.com/yotamfried-ux/Engineering-OS/pull/333). |
| `tools/engineering-verification/feedback_contract/` | Dot | Claimed | Pure validation plus bounded offline append-only ledger and tests for IMP-01; branch `dot/verification-feedback-contract`. No shared manifest, service, workflow, runner, or deployment edits. |
| `completion-manifest.json`, policy/runtime interfaces and integration branch | Shared | Unclaimed | Obtain a separate claim before modification; update only after reviewed integration. |

To claim, release, or hand off: read the latest coordination head, update this file in a commit based on that head, and advance the coordination ref without force. If another update wins, reread and reconcile; never overwrite. A claim must name owner, exact paths/resource, work branch and status. An unresolved or stale claim is not permission to take over; coordinate in the shared issue. Report test evidence and publish a draft PR when ready. Do not merge another contributor's work without reviewing the diff and appropriate regressions.

Baseline at handoff: `2a3fe4ca53159d54bfecd6e833bf37f943823b9f`, n8n inactive workflow version `887a1782-5292-4642-88ab-d6940c401ccc`. No new authorization or self-modification. Feedback records for any draft must explicitly distinguish an observed local label from independent reviewer confirmation.

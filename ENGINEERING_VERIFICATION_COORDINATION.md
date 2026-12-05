# Engineering Verification Engine: Dot / Codex coordination

Base integration branch: `research/engineering-verification-engine`. Any contributor uses a separate work branch, never edits shared integration files without an explicit claim, and requests cross-review before integration. No merge to main, production activation, or spending from this protocol.

**Live claims (authoritative at the current head of this coordination branch)**

| Resource | Owner | State | Scope |
|---|---|---|---|
| TASK4-STATIC-REPORT | Codex | Integrated | PR #333 at `019b8a9180bce0f122190b0f0997f9f44f08f5cf`, independently reviewed. Fresh static terminal runs 69172, 69174, 69177. Updated 2026-12-05T13:25:12Z. [PR #333](https://github.com/yotamfried-ux/Engineering-OS/pull/333). |
| TASK2-NON-NPM | Codex | Integrated, bounded static scope | Reviewed behavior at `d4396b165520a5789fcfda380eb7300676c7d7da`, integrated code and evidence at `20f599a31c9e4051df63f898e50b6c7af42d84d0`. Inactive n8n version `d59b672b-1102-42b8-92d6-9848aaa16a94`; runs 69189, 69190, 69191. Updated 2026-12-05T13:25:12Z. [PR #334](https://github.com/yotamfried-ux/Engineering-OS/pull/334). |
| `tools/engineering-verification/feedback_contract/` | Dot | Claimed | Pure validation plus bounded offline append-only ledger and tests for IMP-01; branch `dot/verification-feedback-contract`. No shared manifest, service, workflow, runner, or deployment edits. |
| `research/engineering-verification-engine`, `completion-manifest.json` and inactive n8n workflow `jXk2RwDgbKcmPbDD` | Shared | Unclaimed after integration | Integration and scoped evidence at `bea97619f287b660c23a36373b95a8de9e2f90f8`. Obtain a new claim before changes. Updated 2026-12-05T13:25:12Z. [Fixture CI](https://github.com/yotamfried-ux/Engineering-OS/actions/runs/47524769190). |
| P0-FIXTURE-RESULT-INTEGRITY: `tools/engineering-verification/fixture_dispatch.py` and `tools/engineering-verification/test_fixture_dispatch.py` | Dot | Claimed | Protect persisted terminal fixture outcomes against missing or corrupt storage evidence. Local fixed fixture only; no worker execution changes, shared manifest, n8n, runner provisioning or target authority. Work branch `dot/verification-fixture-result-integrity`. |
| Policy/runtime interfaces | Shared | Unclaimed | Obtain a separate claim before modification. |

To claim, release, or hand off: read the latest coordination head, update this file in a commit based on that head, and advance the coordination ref without force. If another update wins, reread and reconcile; never overwrite. A claim must name owner, exact paths/resource, work branch and status. An unresolved or stale claim is not permission to take over; coordinate in the shared issue. Report test evidence and publish a draft PR when ready. Do not merge another contributor's work without reviewing the diff and appropriate regressions.

Baseline at handoff: `2a3fe4ca53159d54bfecd6e833bf37f943823b9f`, n8n inactive workflow version `887a1782-5292-4642-88ab-d6940c401ccc`. No new authorization or self-modification. Feedback records for any draft must explicitly distinguish an observed local label from independent reviewer confirmation.

## Current continuation

Task 2 and Task 4 remain partial. Fresh source smoke runs establish the existing npm path and denied admission. Five disposable n8n cases verified non-npm routing through fixed Git objects; a fresh independently admitted non-npm repository is still needed.
First remaining P0 dependency is a qualified private execution route and independent receipt custody. Live service registry readback `op-fa7bac5a18a2` found no verification runner. Keep source admission separate from authorization to execute target code.
Dot owns the disjoint feedback-contract and fixed-fixture result integrity work. Continue the earliest unblocked implementation slice with a fresh claim, keep the applicability, study and release gates open, and capture real evidence before advancing any status.

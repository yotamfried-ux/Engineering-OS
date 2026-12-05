# Tori local booking lane — draft, not approved

## Governing implementation plan — 2026-12-05

[Autonomous execution plan](../../../../docs/specifications/engineering-verification-execution-plan.md) is the current owner-directed continuation contract for this project; supersedes conflicting historical sequencing only. Booking lane is one reusable DB/browser profile, not the whole engine; independent persisted state and no fake PASS remain required. The plan is not completion evidence.


Pinned target 57f30cb64411bb5c473c5973d1d19871743cd49b. No target execution authorized. All 196 obligations NOT_TESTED.

- Validate the separate config with actual Supabase CLI; prove isolated disposable runtime and blocked external egress. Apply 48 reviewed migrations; disabling missing seed is not actual seed creation.
- Proposed deterministic fixture: two tenants eos-pilot-alpha and eos-pilot-beta, owner/admin/staff A and owner B, fixed example.invalid emails and ephemeral local credentials. Create actual local Auth accounts and validate real password login, use reviewed create_business and publish_business RPCs, verify membership. Freeze IDs, clock, timezone, slot and expected outcomes independently before launch. Proposed service: 30 minutes, 10-minute buffer, ILS 50. Exact inputs/grants pending.
- Confirm fake mail and billing in pinned implementation (not just .env.example); verify zero external delivery. Do not use real credentials, production resources or customer data.
- Do not reuse tests/e2e/helpers/business.ts SQL helper unchanged: hardcoded container name, privileged session_replication_role override and random fixtures conflict with this profile. Separate restricted observer must have full synthetic appointment visibility, no mutations and independently verified database identity.
- Baseline read-only observation must show zero appointments. Real browser selects frozen service/date/time, submits synthetic details and captures confirmation and request/response evidence. New independent read-only transaction observes exactly one matching appointment. Repeat submission and conflicting slot; compare unchanged DB and independently verify actual denial/response. Attempt forbidden tenant-B mutation of tenant-A appointment with actual authenticated identity; verify denial and unchanged DB. Read denial requires its own check. No snapshot alone proves RLS.
- Bind all evidence to run, target revision and independently verified observers. Missing evidence blocks. The pure evaluator always grants zero target credit.

Candidate mapping: partial BKG-01 E (S/A, email/ICS and duration pending), BKG-02 D/I (50-client concurrency pending), BKG-04 I/E, SEC-01 D/X. BKG-11 unpublished/nonexistent/expired separate. No approval or resolution of eight unassigned obligations.

Source anchors: config.toml 36835dc610fe6811e0879a2971deddd399aa596b; .env.example ce42ce30fe6c2f4cc5c6f16bd88601570440dcdc; tests/e2e/helpers/business.ts 70e2f9c03664eec0c41dd47dcbc5b2be24a3a076; tests/e2e/public-booking-ui.spec.ts a1a2d07f3d90dea0bd4b271d5e8a92c87cd25fde; booking migration 94214d1d6215163ec3c1ff461ef4a74b98782214; scenario catalog 021f697e851660e13c80b3cf48a1ddae501fa77c.

Observer SQL draft not executed; prove full synthetic-row visibility independently. RLS-filtered emptiness is not baseline proof.

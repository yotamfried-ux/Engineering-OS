# PREV-002: Supabase/PostgreSQL backend gotchas observed while building OR V1

**Date added:** 2026-12-01
**Linked source:** OR (yotamfried-ux/Or-system) PR #8, branch `claude/great-johnson-p2etui`
**Type:** Pattern update + review checklist (candidates)
**Status:** Under review — confidence level *Observation* (seen once, on one project). Promote per `core/learning-loop.md` only after recurrence.

## Failure classes and preventions

### 1. Effective-dating with `clock_timestamp()` inside one transaction
- **Failure:** a row stamped `effective_from = clock_timestamp()` (or `starts_at`) is *later* than the transaction's `now()`, so checks like `effective_from <= now()` in the same transaction (triggers, tests, multi-step RPCs) do not see the version/restriction that was just published. Hit three times (settings publication, booking restriction start, publish replay comparison).
- **Prevention:** use `now()` for anything later compared against `now()`; use `clock_timestamp()` only for audit/ordering stamps. Replays must compare the *stored* value, not the raw argument (`greatest(arg, now())` changes it).
- **Validation:** a pgTAP test that publishes and then exercises enforcement in the same transaction.

### 2. Supabase CLI migration splitter and `case … end then`
- **Failure:** `supabase db reset` failed with `syntax error at end of input` when a plpgsql `IF` condition contained an inline `case … end` immediately followed by `then` (or `case` inside a comparison in a condition). The statement was split mid-function.
- **Prevention:** in plpgsql conditions, compute the value into a variable first; keep `case` expressions in `VALUES`/`SELECT` lists only.
- **Validation:** `supabase db reset` in CI applies all migrations from scratch.

### 3. Isolated-mode Python cannot see `pip install --user`
- **Failure:** tests that spawn `python3 -I` (recommended for untrusted input) could not import a package installed with `pip install --user` in CI — `-I` implies `-s` (no user site-packages). Passed locally only because the package was system-wide.
- **Prevention:** install test-only Python deps into a venv and pass its interpreter via an env var (e.g. `OR_TEST_PYTHON`).

### 4. `next start` sets `NODE_ENV=production`
- **Failure:** a guard meant to disable a test-only loopback escape "in production" via `NODE_ENV` also disabled it in local integration tests that run the production build.
- **Prevention:** gate test escapes on platform-specific variables that are always set in deployed environments (e.g. `VERCEL_ENV` on Vercel), never on `NODE_ENV`.

### 5. Restoring a Supabase logical dump
- **Failure:** `pg_restore` as `postgres` fails on Supabase images (`must be able to SET ROLE supabase_auth_admin`, default privileges). The DB container also lacks `openssl`.
- **Prevention:** dump/restore as `supabase_admin` with `--exit-on-error`; encrypt/decrypt on the host; verify with a per-table row-count fingerprint and pgTAP on the restored copy.

### 6. Gitleaks false positives on public design identifiers
- **Failure:** Figma `fileKey` values in design manifests matched `generic-api-key`, failing CI history scans. Commit-bound `.gitleaksignore` fingerprints would break again on the next manifest edit.
- **Prevention:** `.gitleaks.toml` with `[extend] useDefault = true` and an allowlist scoped by path regex **and** line regex (`condition = "AND"`); keep a negative control proving a real key in the same file is still caught.

### 7. Shared local database between pgTAP and integration runs
- **Failure:** pgTAP assertions with absolute counts failed after an integration run left data in the same local stack (CI was unaffected because it starts fresh).
- **Prevention:** `test:db` resets the database first, and assertions filter by fixture ids instead of counting globally.

### 8. Agent tooling: RTK hook rewrites trigger permission re-review
- **Failure:** in auto-permission mode, commands rewritten by the RTK `PreToolUse` hook (e.g. `curl` → `rtk curl`) were held for re-review because the executed input differed from the reviewed input.
- **Prevention:** expect one re-issue of the rewritten command; for evidence-grade output use raw commands.

## Maintenance
Revisit when the Supabase CLI changes its statement splitter, when Next.js changes `NODE_ENV` behaviour, or when a second project confirms any item (then move it into the relevant `patterns/` page).

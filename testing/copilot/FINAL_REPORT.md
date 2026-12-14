# CivicPulse Copilot QA Final Report

**QA branch:** `qa/backend-performance`

The initial commit ID recorded before changes was
`2a2f11abd25f86e7c695363d4a45692a5b076d367bbe985dde01da7f806142ab`.

## Execution summary

| Suite | Executed | Passed | Failed | Skipped | Blocked |
|---|---:|---:|---:|---:|---:|
| Existing backend workflow tests | 20 | 13 | 0 | 7 | 0 |
| Added local QA matrix | 66 | 66 | 0 | 0 | 0 |
| Frontend lint | 1 | 1 | 0 | 0 | 0 |
| Frontend production build | 1 | 1 | 0 | 0 | 0 |
| Production HTTP smoke | 2 | 2 | 0 | 0 | 0 |
| k6 progressive load | 0 | 0 | 0 | 1 | k6 unavailable on the host |

**Combined local automated result:** 79 passed, 7 environment-gated hosted checks skipped,
0 failed.

## Production smoke

| Target | Status | Measured latency |
|---|---:|---:|
| Frontend homepage | 200 | 1,272.37 ms |
| Backend `/api/health` | 200 | 5,259.38 ms |

These were low-volume read smoke checks. They are not a load test. Backend health includes
database, PostGIS, private bucket and classifier readiness. Machine-readable records are
under [testing/results](./results).

## Functional and security coverage

The existing workflow suite covers guest, citizen, worker and administrator workflows,
automatic and manual assignment, duplicate reports, PostGIS and capacity behavior,
privacy, confirmation/reopening, waste operations and live-Auth integration.

The added matrix covers 66 cases across:

- unauthenticated private routes and mutations;
- login validation and injection markers;
- role-escalation fields;
- XSS and SQL marker handling;
- cross-origin mutations;
- public cache and security headers;
- tracking-code validation;
- unsupported MIME types;
- oversized uploads;
- invalid session cookies;
- guest key format;
- administrator status filtering;
- demo-role consistency;
- concurrent tracking reads.

## Bugs identified and fixed

### 1. Display-name validation allowed active-markup and SQL-looking markers

- **Severity:** Medium
- **Original failure:** Registered or guest names containing `<script>`, `<`, `>`, SQL comments,
  semicolons or SQL `DROP TABLE`/`OR 1=1` markers could be accepted.
- **Root cause:** Pydantic and form validation checked length only.
- **Fix:** Added centralized `safe_display_name()` validation and applied it to registration
  and guest submission.
- **Retest:** 66/66 matrix cases pass.

### 2. Frontend lint failure

- **Severity:** Low
- **Original failure:** `SummaryStat` was imported but unused in `Home.jsx`.
- **Root cause:** Stale import.
- **Fix:** Removed the unused import.
- **Retest:** ESLint passes.

## Remaining limitations

- k6 was not installed in the host environment, so the planned full 1–50–1,000 user
  stages were not executed.
- Production load and destructive reliability experiments were intentionally not run.
- Hosted-only pytest checks remain skipped without the isolated live credentials/profile.
- Browser E2E was not rerun in this pass; existing browser verification remains documented
  in the repository.
- Production smoke response latency is a cold/hosted observation, not a sustained p95 result.

## Database and production readiness

The local PostgreSQL/PostGIS suite passed. `/api/health` confirmed PostgreSQL, PostGIS,
the private storage mode and initialized CLIP classifier in production. The existing
workflow suite verifies persisted rows and cleanup of test records. This pass made no
production writes.

**Production readiness:** **conditional** — no reproducible automated failures remain in
the 79 local checks and production read smoke is healthy. Final release should wait for
review of the k6 staging run, browser regression run and hosted-only credential checks,
and should not merge or redeploy until combined QA and AI/browser branches are reviewed.

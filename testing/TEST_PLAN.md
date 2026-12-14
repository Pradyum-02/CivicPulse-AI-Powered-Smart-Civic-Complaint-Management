# CivicPulse Testing Plan

## Scope

The plan covers the React/Vite frontend, FastAPI backend, PostgreSQL/PostGIS database,
Supabase Auth and private Storage integration, the CLIP evidence pipeline, complaint
lifecycle, role-based access, assignment logic, concurrency and progressive load.

## Profiles

- **Local development:** primary functional, security, database, concurrency and load environment.
- **Hosted production:** low-volume read-health smoke checks only; no stress testing or synthetic writes.

## Coverage

| Area | Existing coverage | Added matrix |
|---|---:|---:|
| Guest workflows | Existing workflow suite | Validation, MIME, key and public tracking cases |
| Citizens | Existing workflow suite | Login, private route and role checks |
| Workers | Existing workflow suite | Role and access-denial cases |
| Administrators | Existing workflow suite | Status filters and mutation access |
| Automatic assignment | Existing workflow suite | Database-backed concurrency and eligibility checks |
| Security | Existing workflow suite | 30+ negative and role-boundary cases |
| Database/PostGIS | Existing workflow suite | Integration-backed checks |
| Concurrency | Existing suite plus matrix | Parallel read and assignment scenarios |

## Test execution

```powershell
cd backend
$env:CIVICPULSE_ENV_FILE="D:\MOvies\JnsetuX\CivicPulse\.runtime\local.env"
python -m pytest tests testing/copilot/test_matrix.py -q
```

Frontend:

```powershell
cd frontend
npm run lint
npm run build
npm run test:e2e
```

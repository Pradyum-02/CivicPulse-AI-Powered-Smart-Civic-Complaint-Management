# CivicPulse production deployment

CivicPulse uses the existing `civicpulse-smart-civic` and `civicpulse-smart-api` Vercel projects under `pradyum`. The frontend rewrites `/api/*` to the backend so browsers use the frontend's HTTPS origin for session cookies and private media requests.

| Project | Repository directory | Production domain |
| --- | --- | --- |
| `civicpulse-smart-civic` | `frontend` | `civicpulse-smart-civic.vercel.app` |
| `civicpulse-smart-api` | `backend` | `civicpulse-smart-api.vercel.app` |

Run local CLI deployments from the repository root with the selected project. This uploads local source when the Git integration cannot clone the repository.

```sh
vercel deploy --prod --skip-domain --scope pradyum --project civicpulse-smart-api
vercel deploy --prod --scope pradyum --project civicpulse-smart-civic
```

Check the backend deployment's health before promoting it to the production domain. The backend uses Python 3.12 with Fluid Compute. Set `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` to enable the supported Large Functions path. During the build, `backend/setup_model.py` downloads the pinned quantized CLIP model and tokenizer and verifies both SHA-256 digests. The function loads the packaged model at startup. Its writable runtime directory is `/tmp/civicpulse`.

Set these backend variables in the Vercel production environment. Use the existing Supabase project and a restricted PostgreSQL runtime account through Supavisor's transaction pooler. Store `DATABASE_URL`, `SUPABASE_SECRET_KEY` and `JWT_SECRET` as sensitive variables.

```dotenv
APP_ENV=production
RUN_MODE=hosted
GUEST_DEMO_MODE=false
BROWSER_ORIGIN=https://civicpulse-smart-civic.vercel.app
DATABASE_SCHEMA=civicpulse_demo
SUPABASE_URL=https://xwpxdawskbnmqpryzaoe.supabase.co
SUPABASE_STORAGE_BUCKET=complaint-images
STORAGE_PREFIX=civicpulse-demo/
RUNTIME_DIR=/tmp/civicpulse
TMPDIR=/tmp
VERCEL_SUPPORT_LARGE_FUNCTIONS=1
```

The backend also requires `SUPABASE_PUBLISHABLE_KEY` and `ASSIGNMENT_CRON_TOKEN_SHA256`. Set the frontend's `VITE_API_URL` to `/` or leave it unset so all browser API requests use the relative `/api` path. Production rejects demo accounts. Use verified Supabase identities mapped to active production staff profiles.

Complaint creation still routes and assigns work immediately when a worker is available. Supabase Cron calls the same retry logic every five minutes. Use `supabase/production_assignment_cron.sql` in the hosted SQL editor to create the Vault credential and schedule the job. Copy only the returned SHA-256 verifier to Vercel as `ASSIGNMENT_CRON_TOKEN_SHA256`, then deploy the backend. The cleartext token stays in Vault.

Production verification includes `/api/health` on the backend and frontend domains. A healthy production response confirms PostgreSQL, PostGIS, the private Supabase bucket, and the initialized CLIP classifier. Verify complaint submission and resolution through the frontend so the check includes the rewrite, HTTPS cookies, and signed image access.

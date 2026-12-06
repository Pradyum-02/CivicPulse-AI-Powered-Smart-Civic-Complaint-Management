# CivicPulse Deployment

## Architecture

- Frontend: Vite/React on Vercel.
- Backend: FastAPI on a compatible Linux Python host (Render or Railway).
- Database/auth/storage: existing Supabase project (`xwpxdawskbnmqpryzaoe.supabase.co`).
- AI: local ONNX/OpenCV inference. Do not run the backend on Vercel serverless functions.

The backend keeps runtime state and an assignment queue, so it requires a continuously running web service with enough memory for the ONNX model. A free tier may sleep, start slowly, or lack enough memory. A minimum of 1 GB RAM is the practical starting point; verify actual model startup before production use.

## Supabase

Preserve:

- Schema: `civicpulse_demo`
- Storage bucket: `complaint-images`
- Existing migrations, RLS policies, auth accounts, and complaint data

Do not change the public schema or recreate the project.

## Frontend

In the Vercel project:

1. Set **Root Directory** to `frontend`.
2. Set **Framework Preset** to Vite.
3. Set `VITE_API_URL` to the deployed HTTPS backend URL, without a trailing slash.
4. Deploy.

Build commands:

```bash
npm install
npm run build
```

The frontend output is `dist/`. `vercel.json` forwards direct application routes back to `index.html`.

## Backend

Use Python 3.11 and run from the repository root:

```bash
python -m pip install -r backend/requirements.txt
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

For hosts that do not provide `$PORT`, use `--port 8000`.

Set the backend variables below through the hosting provider's encrypted environment settings.

```dotenv
APP_ENV=production
RUN_MODE=hosted
BROWSER_ORIGIN=https://your-vercel-app.vercel.app
DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/postgres?sslmode=require
DATABASE_SCHEMA=civicpulse_demo
SUPABASE_URL=https://xwpxdawskbnmqpryzaoe.supabase.co
SUPABASE_PUBLISHABLE_KEY=placeholder-public-key
SUPABASE_SECRET_KEY=placeholder-secret-key
SUPABASE_STORAGE_BUCKET=complaint-images
STORAGE_PREFIX=civicpulse-demo/
JWT_SECRET=generate-a-random-value-with-at-least-32-characters
GUEST_DEMO_MODE=false
HOSTED_WARDLESS_WORKER_IDS=[]
```

`SUPABARE_URL` is intentionally not used by the application. Use `SUPABASE_URL` only.

Set `CIVICPULSE_ENV_FILE` only if the hosting provider cannot supply normal environment variables. It may point to an external private configuration file.

Production startup requires:

- HTTPS backend and HTTPS frontend URLs.
- `BROWSER_ORIGIN` exactly matching the deployed Vercel origin.
- `APP_ENV=production` for Secure cookies and cross-site `SameSite=None`.
- A session `JWT_SECRET` that is random and at least 32 characters.
- No demo mode or weak demo credentials enabled publicly.

## CORS and Authentication

The backend allows the exact origin in `BROWSER_ORIGIN` and accepts the `X-CivicPulse-Actor` header. The frontend sends API requests with credentials. Session cookies are HTTP-only, Secure, and `SameSite=None` in production.

Do not add wildcard CORS origins while credentials are enabled.

## Model and Files

The backend initializes the existing local CLIP model once during lifespan startup and caches it in memory. AI model assets must be present under the runtime model path or included in the deployment setup. Ensure the host supports the ONNX Runtime and OpenCV dependencies. Temporary uploads must remain writable under `.runtime` or the platform volume.

## Health and Verification

After deployment:

```text
GET https://your-backend/api/health
```

Then set `VITE_API_URL` in Vercel and redeploy the frontend.

## Updating

Push changes to the connected branch. Vercel rebuilds the frontend; redeploy or let the backend host rebuild the FastAPI service. Existing Supabase migrations must be reviewed and applied separately; deployment does not reset Supabase data.

## Blockers

No credentials or private keys should be stored in this repository. Before public deployment, rotate any weak demo passwords, restrict demo accounts, and verify that the Supabase complaint-images bucket remains private.

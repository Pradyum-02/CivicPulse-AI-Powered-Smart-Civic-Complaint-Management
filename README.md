# CivicPulse

**Smart Civic Issue Reporting & Resolution System**

CivicPulse lets guests and registered citizens report an issue from a phone. Workers receive assignments, administrators review repair evidence, and the person who submitted the complaint confirms or reopens it. The React and Vite browser app uses FastAPI, PostgreSQL, PostGIS, private image storage and a local image classifier.

## Run on Windows

Install Python 3.11 x64, Node.js 22 or later and Google Chrome. Run the following from the CivicPulse directory.

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

The default startup uses hosted Supabase. The ignored `backend/.env` supplies the project's `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SECRET_KEY`. Schema defaults and placeholder values are in `backend/.env.example`; replace the Supabase URL and provide the project's private connection details locally. Setup generates the application signing secret when it creates this file.

Copy the PostgreSQL connection string from the Supabase **Connect** dialog. Choose the official **Session pooler** connection there if your network requires IPv4. The hosted preflight requires SSL, verifies the private `complaint-images` bucket and checks the Auth endpoint. [Supabase PostgreSQL connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres)

The configured deployment uses a dedicated `civicpulse_app` PostgreSQL login over TLS. Its grants and row policies are confined to CivicPulse's application tables, with the schema usage needed for PostGIS. The runtime-role migration creates the role without login access so a database operator can set its password separately. Startup checks the requested profile at FastAPI and through the Vite API proxy.

To provision or verify the hosted demonstration administrator, set `DEMO_ADMIN_PASSWORD` for the script process or enter the requested password at the hidden prompt. The target sign-in email is `admin@gmail.com`. The script requires the designated hosted project in development mode. Its linked application row grants the administrator role.

```powershell
.\.venv\Scripts\python.exe .\scripts\provision_admin.py
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

To add the labeled demonstration complaints, use a database operator connection with the seed privileges, set `DEMO_PASSWORD` privately, then run `..\.venv\Scripts\python.exe -m app.seed` from `backend`. Use `GUEST_DEMO_MODE=true` in a development environment to route test guests to the demo wards and demo workers. The seed uses the real linked Supabase administrator for hosted review history. `--reset-passwords` affects the app-managed demo accounts.

### Hosted staff sign-in

Use the credentials supplied for your hosted Supabase Auth account. CivicPulse verifies the login on the server and uses the role of the matching application UUID.

| Hosted account | Workspace | Department |
| --- | --- | --- |
| `admin@gmail.com` | Administrator | All departments |
| `officer@gmail.com` | Worker | Public Works |
| `worker@gmail.com` | Worker | Solid Waste Management |

Use `/login` for any of these accounts or `/admin/login` for administrator sign-in. CivicPulse opens the workspace for the verified role. Ordinary citizen registration and CivicPulse login IDs continue to use the existing password flow. Hosted demo worker accounts receive demo complaints within their configured jurisdiction.

### Local development profile

The explicit local profile uses the project's loopback PostgreSQL/PostGIS cluster and private, expiring local image links. Initial local provisioning also needs Git for Windows x64.

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Local
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Local
```

Startup checks the selected environment, opens Chrome and prints the actual URLs. Run `powershell -ExecutionPolicy Bypass -File .\stop.ps1` to stop project services. Canonical scripts live in `scripts/` and the root commands forward to them.

| Service | Default address |
| --- | --- |
| Public home | http://localhost:5173 |
| Guest report | http://localhost:5173/report |
| Public tracking | http://localhost:5173/track |
| Administrator login | http://localhost:5173/admin/login |
| General sign-in | http://localhost:5173/login |
| Worker workspace | http://localhost:5173/worker |
| Citizen workspace | http://localhost:5173/citizen |
| Backend | http://localhost:8000 |
| API docs | http://localhost:8000/docs |

### Local demonstration accounts

These logins belong to the local database. Their shared password is generated during local database setup and stored in the ignored `.runtime/local.env`; keep that file private.

| Role | Login ID |
| --- | --- |
| Administrator | `demo-admin` |
| Citizen | `demo-citizen`, `demo-citizen-2` |
| Workers | `demo-waste`, `demo-roads`, `demo-water`, `demo-drainage` |

The local seed includes two synthetic wards, 12 synthetic complaints and four waste collection records. Coordinates **12.9512, 77.5563** fall within the Central Demo Ward. A garbage report there can route to `demo-waste` while that worker has capacity.

## Guest flow

Choose **Report an Issue**, enter a name and mobile number, upload a photo and choose the location by map, coordinates or browser geolocation. You can correct the location before sending. After submission, save the tracking number and the separate private confirmation key. The public tracking page shows the category, department and status timeline. Once the administrator approves the repair, use the private key to view the photos and confirm or reopen the complaint.

The deployment’s guest scope determines which workers are eligible. Demo and ordinary complaint queues match workers in their own scope, category department and ward.

## Project structure and tests

- `frontend/src` contains pages, shared components, the portal layout and the API client. Playwright runs the registered, guest and mobile browser flows in `frontend/tests`.
- `backend/app` contains API routes, configuration, database and session code, complaint and Auth services, and local inference.
- `supabase/migrations` contains the versioned schema. `scripts` contains Windows startup, model setup, administrator provisioning and browser result verification.
- `docs` contains [database architecture](docs/DATABASE_ARCHITECTURE.md) and the [Phase 2 test report](docs/TEST_REPORT.md). `.vscode/settings.json` excludes generated runtime folders in the project Explorer.

Run tests after starting the local profile.

```powershell
$env:CIVICPULSE_ENV_FILE = (Resolve-Path .runtime\local.env).Path
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
Pop-Location
.\.venv\Scripts\python.exe .\scripts\verify_browser_qa.py
```

The browser verifier reads both completed test records from PostgreSQL before removing their synthetic rows and photo files. For the live hosted checks, run `pytest -q -rs tests/test_hosted.py` from `backend` with the hosted environment selected and the required private configuration supplied.

`tests/test_supabase_roles.py` combines real hosted Auth with temporary role and assignment records in the local test database. Pass the shared password as `CIVICPULSE_LIVE_AUTH_PASSWORD` and the three email mappings as a JSON object in `CIVICPULSE_LIVE_AUTH_ACCOUNTS` with keys `admin`, `officer`, and `worker`. The tests remove their temporary database rows.

## Attribution

CivicPulse independently implements the documented workflows of [JanSetu-Swachh](https://github.com/p3iyanshu/JanSetu-Swachh) by Team JanSetu at Presidency University, Bengaluru, led by Priyanshu Choudhary. The upstream repository listed no reuse license at the inspected commit.

The CPU classifier uses the [MIT-licensed CLIP ViT-B/32 ONNX model](https://huggingface.co/Xenova/clip-vit-base-patch32). Setup downloads the pinned model files and verifies their SHA-256 checksums. See the [OpenAI CLIP license](LICENSE-CLIP.txt). The location picker uses [OpenStreetMap](https://www.openstreetmap.org/copyright).

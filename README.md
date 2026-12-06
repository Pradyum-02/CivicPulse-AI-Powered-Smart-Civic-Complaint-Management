# CivicPulse

**Smart Civic Issue Reporting & Resolution System**

CivicPulse lets guests and registered citizens report an issue from a phone. Image checks run locally before intake. Eligible workers receive assignments and submit repair photos for automatic verification. The original reporter confirms the repair or reopens the complaint. Administrators monitor queues, capacity, overdue work and legacy exceptions.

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

## Reporting and resolution

Choose **Report an Issue**, upload a clear photo, choose a category and select a location by map, coordinates or geolocation. A guest enters a name and mobile number. A signed-in citizen's name and saved mobile number are prefilled. An older account can save its mobile number with its first submission. The description is optional.

Save the guest tracking number and the separate private confirmation key from the receipt. The public timeline shows progress. The key unlocks the original photo and, once a repair is verified, the after-photo and the confirmation controls. Earlier tracking codes and keys continue to work. Linked duplicates have their own tracking number and follow the original complaint’s progress.

Workers submit an after-photo from their own assignment. The automated checks compare scene features and look for evidence that the specific issue has cleared. A verified photo goes to citizen confirmation. A failed check keeps the complaint open and asks for a clearer photo showing the original surroundings. An administrator can recheck legacy repairs, approve a legacy exception with an audit note or return it for new evidence.

Routing matches scope, department, ward and active workload. Where the relevant ward map is empty, a wardless worker can cover their department. For hosted development, `HOSTED_WARDLESS_WORKER_IDS` can list the UUIDs of linked demo workers explicitly authorized to handle regular, wardless complaints in their own department. Once regular wards are configured, complaints outside those wards wait for coverage.

## Project structure and tests

- `frontend/src` contains pages, shared components, the portal layout and the API client. Playwright runs the registered, guest and mobile browser flows in `frontend/tests`.
- `backend/app` contains API routes, configuration, database and session code, complaint and Auth services, and local inference.
- `supabase/migrations` contains the versioned schema. `scripts` contains Windows startup, model setup, administrator provisioning and browser result verification.
- `docs` contains the database architecture and test report. The evaluation script downloads attributed fixtures into the ignored runtime directory. [Database architecture](docs/DATABASE_ARCHITECTURE.md) · [Test report](docs/TEST_REPORT.md)

Run tests after starting the local profile.

```powershell
$env:CIVICPULSE_ENV_FILE = (Resolve-Path .runtime\local.env).Path
.\.venv\Scripts\python.exe .\scripts\evaluate_evidence.py --prepare-only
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

Run `..\.venv\Scripts\python.exe ..\scripts\evaluate_evidence.py` from `backend` to reproduce the CPU benchmark. The manifest records licensing, source images, crops and the distinction between real pictures and generated inputs. [Evaluation fixture manifest](scripts/evaluation_sources.json)

`tests/test_supabase_roles.py` combines real hosted Auth with temporary role and assignment records in the local test database. Pass the shared password as `CIVICPULSE_LIVE_AUTH_PASSWORD` and the three email mappings as a JSON object in `CIVICPULSE_LIVE_AUTH_ACCOUNTS` with keys `admin`, `officer`, and `worker`. The tests remove their temporary database rows.

## Attribution

CivicPulse independently implements the documented workflows of [JanSetu-Swachh](https://github.com/p3iyanshu/JanSetu-Swachh) by Team JanSetu at Presidency University, Bengaluru, led by Priyanshu Choudhary. The upstream repository listed no reuse license at the inspected commit.

The CPU classifier uses pinned, quantized CLIP ViT-B/32 weights with ONNX Runtime. OpenCV measures image quality and matches scene geometry. Setup verifies the model files against their pinned SHA-256 checksums. The location picker uses OpenStreetMap. [ONNX model](https://huggingface.co/Xenova/clip-vit-base-patch32) · [OpenAI CLIP license](LICENSE-CLIP.txt) · [OpenStreetMap attribution](https://www.openstreetmap.org/copyright)

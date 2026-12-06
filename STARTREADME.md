# Run CivicPulse on Windows

These steps use the hosted Supabase profile. In VS Code, open
`D:\MOvies\JnsetuX\CivicPulse` and open a PowerShell terminal at the project root.

## 1. First-time installation

Install:

- VS Code
- Python 3.11 x64, including the `py` launcher
- Node.js 22 or later, which includes npm

Google Chrome is optional; the automatic startup script opens it if installed.
The optional local PostgreSQL profile also requires Git for Windows x64.

Create the Python environment and install dependencies once:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r .\backend\requirements.txt
Push-Location .\frontend
npm install
Pop-Location
python .\backend\setup_model.py
```

Alternatively, the existing setup script performs the dependency installation,
creates the environment file if it is missing, and downloads the model:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

## 2. Configure Supabase

The backend reads its hosted configuration from **`backend\.env`**. Create it
from the example if needed:

```powershell
Copy-Item .\backend\.env.example .\backend\.env
```

Edit `backend\.env` and set your project values. Keep this file private; it is
ignored by Git. Replace every placeholder:

```dotenv
APP_ENV=development
RUN_MODE=hosted
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_PUBLISHABLE_KEY=your-supabase-publishable-key
SUPABASE_SECRET_KEY=your-supabase-secret-key
DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/postgres?sslmode=require
DATABASE_SCHEMA=civicpulse_demo
SUPABASE_STORAGE_BUCKET=complaint-images
STORAGE_PREFIX=civicpulse-demo/
JWT_SECRET=replace-with-a-random-value-of-at-least-32-characters
GUEST_DEMO_MODE=true
```

Get the URL and keys from your Supabase project. Copy the PostgreSQL connection
string from **Connect**; use the **Session pooler** if your network requires
IPv4, and ensure the connection uses SSL. Generate a local signing secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Put its output in `JWT_SECRET` in `backend\.env`. Never paste real keys or
passwords into this guide or commit them. The application expects the CivicPulse
database migrations and the private `complaint-images` Storage bucket to exist.

## 3. Daily startup (manual)

Dependencies do not need to be installed again. Open two VS Code terminals at
the project root.

**Terminal 1 — backend:**

```powershell
Set-Location .\backend
..\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend:**

```powershell
Set-Location .\frontend
npm run dev
```

Keep both terminals open while using the app.

## 4. Automatic startup and shutdown

From the project root, start both services, run the hosted preflight checks,
and open Chrome:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The script prints the actual URLs. If the default ports are busy, it selects
free ports and configures the frontend proxy to match. To stop the services:

```powershell
powershell -ExecutionPolicy Bypass -File .\stop.ps1
```

If you started the services manually, press **Ctrl+C** in each terminal instead.

## 5. Application URLs

With the manual default ports:

| Service | URL |
| --- | --- |
| Frontend | <http://localhost:5173> |
| Backend | <http://localhost:8000> |
| Backend health | <http://localhost:8000/api/health> |
| API documentation | <http://localhost:8000/docs> |
| Admin login | <http://localhost:5173/admin/login> |

Use the URLs printed by `start.ps1` if it selected different ports.

## 6. Troubleshooting

- **Port already in use:** Stop the older backend or frontend with **Ctrl+C**.
  The automatic startup script chooses free ports and prints their URLs.
- **Missing Python package:** Activate `.venv` and, from the project root, run
  `python -m pip install -r .\backend\requirements.txt`.
- **Missing frontend package:** From `frontend`, run `npm install`.
- **Activation script is blocked:** In the current PowerShell terminal run
  `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate
  again. This changes policy only for that terminal.
- **Wrong Python environment:** Select
  `.\.venv\Scripts\python.exe` as the VS Code interpreter. You can also run
  `.\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt`
  from the project root without activating it.
- **Supabase or database connection fails:** Check that `backend\.env` exists,
  the URL and keys are for the same project, `DATABASE_URL` is the complete
  Supabase connection string with SSL, and the private bucket and migrations
  are configured. The backend terminal and `.runtime\backend.err.log` contain
  startup errors.
- **Classifier/model unavailable:** From the project root run
  `python .\backend\setup_model.py` again.

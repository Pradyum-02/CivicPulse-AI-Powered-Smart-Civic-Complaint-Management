import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import Settings

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".runtime"
SOURCE_ENV = RUNTIME / "local.env"
TARGET_ENV = RUNTIME / "qa-load.env"
TARGET_RUNTIME = RUNTIME / "qa-load"
TARGET_STATE = RUNTIME / "qa-load-target.json"


def prepare():
    if not SOURCE_ENV.is_file():
        raise RuntimeError("The isolated local database profile is missing.")
    if TARGET_ENV.exists() or TARGET_RUNTIME.exists() or TARGET_STATE.exists():
        raise RuntimeError("A prior isolated QA load environment exists; inspect it before reusing.")

    source = Settings(_env_file=SOURCE_ENV)
    if source.run_mode != "local":
        raise RuntimeError("QA load setup requires the loopback local profile.")
    source_url = make_url(source.database_url.get_secret_value())
    if source_url.host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Refusing to create a load database outside loopback.")

    db_name = "civicpulse_qa_load_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    if not re.fullmatch(r"[a-z0-9_]{1,63}", db_name):
        raise RuntimeError("Generated database name is invalid.")
    port = source_url.port or 5432
    environment = os.environ.copy()
    environment["PGPASSWORD"] = source_url.password or ""
    pg_bin = RUNTIME / "pgsql" / "bin"
    pg_dump = pg_bin / "pg_dump.exe"
    pg_restore = pg_bin / "pg_restore.exe"
    if not pg_dump.is_file() or not pg_restore.is_file():
        raise RuntimeError("The local PostgreSQL backup utilities are missing.")

    with NamedTemporaryFile(prefix="civicpulse-qa-load-", suffix=".dump",
                            dir=RUNTIME, delete=False) as backup:
        backup_path = Path(backup.name)
    try:
        subprocess.run([
            str(pg_dump), "--format=custom", "--no-owner", "--no-acl",
            "--file", str(backup_path), "--host", source_url.host,
            "--port", str(port), "--username", source_url.username,
            "--dbname", source_url.database,
        ], env=environment, check=True, capture_output=True, text=True)

        admin_url = source_url.set(drivername="postgresql+psycopg", database="postgres")
        admin_engine = create_engine(admin_url, pool_pre_ping=True)
        try:
            with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
                exists = db.execute(
                    text("select 1 from pg_database where datname=:name"), {"name": db_name}
                ).first()
                if exists:
                    raise RuntimeError("The generated load database already exists.")
                db.exec_driver_sql(f'create database "{db_name}"')
        finally:
            admin_engine.dispose()

        subprocess.run([
            str(pg_restore), "--exit-on-error", "--no-owner", "--no-acl",
            "--host", source_url.host, "--port", str(port),
            "--username", source_url.username, "--dbname", db_name,
            str(backup_path),
        ], env=environment, check=True, capture_output=True, text=True)
    finally:
        backup_path.unlink(missing_ok=True)

    TARGET_RUNTIME.mkdir(parents=True)
    model_source = RUNTIME / "model"
    if not (model_source / "model_quantized.onnx").is_file() or not (model_source / "tokenizer.json").is_file():
        raise RuntimeError("The local CLIP model assets are missing.")
    shutil.copytree(model_source, TARGET_RUNTIME / "model")

    database_url = source_url.set(database=db_name).render_as_string(hide_password=False)
    TARGET_ENV.write_text(
        "\n".join((
            "RUN_MODE=local",
            "APP_ENV=development",
            f"DATABASE_URL={database_url}",
            f"JWT_SECRET={source.jwt_secret.get_secret_value()}",
            f"DEMO_PASSWORD={source.demo_password.get_secret_value()}",
            "GUEST_DEMO_MODE=true",
            f"BROWSER_ORIGIN=http://127.0.0.1:5174",
            f"RUNTIME_DIR={TARGET_RUNTIME}",
            "",
        )),
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["CIVICPULSE_ENV_FILE"] = str(TARGET_ENV)
    env["PYTHONPATH"] = str(ROOT / "backend")
    python = ROOT / ".venv" / "Scripts" / "python.exe"
    subprocess.run([str(python), "-c",
                    "from app.core.db import engine, one; "
                    "db=engine().connect(); "
                    "print('isolated reports:', one(db, 'select count(*)::int as n from civicpulse_demo.reports')['n']); "
                    "db.close()"],
                   cwd=ROOT / "backend", env=env, check=True)

    TARGET_STATE.write_text(json.dumps({
        "database": db_name,
        "environment_file": str(TARGET_ENV),
        "runtime_directory": str(TARGET_RUNTIME),
        "api_url": "http://127.0.0.1:8001",
        "frontend_url": "http://127.0.0.1:5174",
    }, indent=2), encoding="utf-8")
    print(f"Prepared isolated loopback database {db_name}.")
    print(f"Environment file: {TARGET_ENV}")
    print("Model assets and generated media use a separate runtime directory.")


if __name__ == "__main__":
    prepare()

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil
from sqlalchemy import text

from app.core.config import Settings
from app.core.db import engine

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".runtime"
STATE = json.loads((RUNTIME / "qa-load-target.json").read_text(encoding="utf-8"))
RESULTS = ROOT / "testing" / "results"
SCRIPT = ROOT / "testing" / "load" / "journey.js"
K6 = Path(shutil.which("k6") or r"C:\Program Files\k6\k6.exe")


def process_tree(pid):
    try:
        root = psutil.Process(pid)
        return [root, *root.children(recursive=True)]
    except psutil.Error:
        return []


def sample_resources(api_pid, stop, rows):
    try:
        cfg = Settings(_env_file=STATE["environment_file"])
        pg_pid = int((RUNTIME / "postgres-data" / "postmaster.pid").read_text().splitlines()[0])
        api = process_tree(api_pid)
        postgres = process_tree(pg_pid)
        for proc in api + postgres:
            try:
                proc.cpu_percent(None)
            except psutil.Error:
                pass
        while not stop.is_set():
            timestamp = datetime.now(timezone.utc).isoformat()
            api_cpu = api_memory = pg_cpu = pg_memory = 0.0
            for group, values in ((api, "api"), (postgres, "pg")):
                cpu = memory = 0.0
                alive = []
                for proc in group:
                    try:
                        cpu += proc.cpu_percent(None)
                        memory += proc.memory_info().rss
                        alive.append(proc)
                    except psutil.Error:
                        continue
                if values == "api":
                    api_cpu, api_memory = cpu, memory
                else:
                    pg_cpu, pg_memory = cpu, memory
                if values == "api":
                    api = alive
                else:
                    postgres = alive

            try:
                with engine().connect() as db:
                    connections = db.execute(text("""select
                        count(*)::int as total,
                        count(*) filter(where state='active')::int as active
                        from pg_stat_activity where datname=current_database()""")).mappings().one()
                total, active = connections["total"], connections["active"]
                db_query_error = ""
            except Exception as exc:
                total = active = None
                db_query_error = str(exc)

            rows.append({
                "timestamp": timestamp,
                "api_cpu_percent": round(api_cpu, 2),
                "api_rss_mb": round(api_memory / 1_048_576, 2),
                "postgres_cpu_percent": round(pg_cpu, 2),
                "postgres_rss_mb": round(pg_memory / 1_048_576, 2),
                "db_connections": total,
                "db_active_connections": active,
                "db_query_error": db_query_error,
            })
            stop.wait(1)
    except Exception as exc:
        rows.append({"monitor_error": str(exc)})


def main(target, ramp, steady, api_pid):
    if not K6.is_file():
        raise RuntimeError("k6 was not found after installation.")
    if target not in {1, 5, 10, 25, 50, 100, 250, 500, 1000}:
        raise ValueError("Unsupported progressive load stage.")
    RESULTS.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"_vus{target}"
    stem = f"k6_vus_{target}_{run_id}"
    summary_path = RESULTS / f"{stem}.json"
    telemetry_path = RESULTS / f"{stem}_resources.csv"
    report_path = RESULTS / f"{stem}_stage.json"

    cfg = Settings(_env_file=STATE["environment_file"])
    env = os.environ.copy()
    env.update({
        "API_BASE_URL": STATE["api_url"],
        "FRONTEND_BASE_URL": STATE["frontend_url"],
        "TARGET_VUS": str(target),
        "RUN_ID": run_id,
        "RAMP_SECONDS": f"{ramp}s",
        "STEADY_SECONDS": f"{steady}s",
        "HOLD_SECONDS": str(steady + ramp * 2 + 5),
        "DEMO_PASSWORD": cfg.demo_password.get_secret_value(),
    })
    command = [
        str(K6), "run",
        "--local-ips", "127.0.0.1-127.0.0.14",
        "--summary-export", str(summary_path),
        str(SCRIPT),
    ]

    stop = threading.Event()
    resources = []
    monitor = threading.Thread(target=sample_resources, args=(api_pid, stop, resources), daemon=True)
    monitor.start()
    print(f"Starting isolated k6 stage: target={target}, ramp={ramp}s, steady={steady}s")
    try:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors="replace")
        for line in process.stdout:
            print(line, end="")
        exit_code = process.wait()
    finally:
        stop.set()
        monitor.join(timeout=5)

    if resources:
        with telemetry_path.open("w", newline="", encoding="utf-8") as output:
            fields = [
                "timestamp", "api_cpu_percent", "api_rss_mb", "postgres_cpu_percent",
                "postgres_rss_mb", "db_connections",                 "db_active_connections", "db_query_error", "monitor_error",
            ]
            writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(resources)

    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    else:
        summary = None
    report_path.write_text(json.dumps({
        "run_id": run_id,
        "target_vus": target,
        "ramp_seconds": ramp,
        "steady_seconds": steady,
        "exit_code": exit_code,
        "summary_file": str(summary_path.relative_to(ROOT)),
        "resources_file": str(telemetry_path.relative_to(ROOT)),
        "k6": summary,
    }, indent=2), encoding="utf-8")
    print(f"Stage report: {report_path}")
    if exit_code:
        raise SystemExit(exit_code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, required=True)
    parser.add_argument("--ramp", type=int, default=15)
    parser.add_argument("--steady", type=int, default=45)
    parser.add_argument("--api-pid", type=int, required=True)
    args = parser.parse_args()
    main(args.target, args.ramp, args.steady, args.api_pid)

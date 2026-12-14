import argparse
import re

from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.db import engine, many, sql
from app.services.storage import local_path


def cleanup_stage(run_id):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", run_id):
        raise ValueError("Invalid load-test run identifier.")
    cfg = settings()
    database = make_url(cfg.database_url.get_secret_value()).database
    if cfg.run_mode != "local" or not database.startswith("civicpulse_qa_load_"):
        raise RuntimeError("Cleanup is restricted to the isolated local QA load database.")

    prefix = f"qa-load-{run_id}-%"
    with engine().connect() as db:
        rows = many(db, """select id from civicpulse_demo.reports
                           where title like :prefix and is_demo""", prefix=prefix)
        ids = [row["id"] for row in rows]
        media = many(db, """select m.object_path from civicpulse_demo.report_media m
                    join civicpulse_demo.reports r on r.id=m.report_id
                    where r.id=any(cast(:ids as uuid[]))""", ids=ids) if ids else []

    paths = [row["object_path"] for row in media]
    for path in paths:
        local_path(path).unlink(missing_ok=True)

    if ids:
        with engine().begin() as db:
            sql(db, """delete from civicpulse_demo.reports
                       where id=any(cast(:ids as uuid[])) and title like :prefix and is_demo""",
                ids=ids, prefix=prefix)

    with engine().connect() as db:
        leftovers = many(db, "select id from civicpulse_demo.reports where title like :prefix",
                         prefix=prefix)
    if leftovers:
        raise RuntimeError(f"Exact synthetic cleanup left {len(leftovers)} reports.")
    print(f"Removed {len(ids)} isolated reports and {len(paths)} evidence objects for {run_id}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    cleanup_stage(parser.parse_args().run_id)

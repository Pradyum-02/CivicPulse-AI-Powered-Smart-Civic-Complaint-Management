"""Apply the checked-in Supabase SQL migrations to the standalone development cluster."""
from app.core.config import ROOT, settings
from app.core.db import engine


def migrate_local():
    if settings().run_mode != "local":
        raise RuntimeError("Use Supabase migration history for hosted projects.")
    with engine().begin() as db:
        db.exec_driver_sql("select pg_advisory_xact_lock(12983317, 2)")
        db.exec_driver_sql("create schema if not exists extensions")
        db.exec_driver_sql("create extension if not exists postgis with schema extensions")
        db.exec_driver_sql("""do $$ begin
             if not exists(select 1 from pg_roles where rolname='anon') then create role anon nologin; end if;
             if not exists(select 1 from pg_roles where rolname='authenticated') then
                 create role authenticated nologin;
             end if;
             end $$""")
        db.exec_driver_sql("create schema if not exists supabase_migrations")
        db.exec_driver_sql("""create table if not exists supabase_migrations.schema_migrations
                              (version text primary key, name text not null, statements text[])""")
        known = set(db.exec_driver_sql("select version from supabase_migrations.schema_migrations").scalars())
        for migration in sorted((ROOT / "supabase/migrations").glob("*.sql")):
            version, name = migration.stem.split("_", 1)
            if version in known:
                continue
            # psycopg's simple protocol handles the transaction's multi-statement migration.
            db.connection.driver_connection.execute(migration.read_text(encoding="utf-8"), prepare=False)
            db.exec_driver_sql("insert into supabase_migrations.schema_migrations values (%s,%s,null)",
                               (version, name))
            print(f"Applied {version} {name}")


if __name__ == "__main__":
    migrate_local()

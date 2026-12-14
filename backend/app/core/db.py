from functools import lru_cache
from ipaddress import ip_address

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from .config import settings

@lru_cache
def engine():
    cfg = settings()
    try:
        url = make_url(cfg.database_url.get_secret_value())
        if url.get_backend_name() not in {"postgres", "postgresql"}:
            raise ValueError
        url = url.set(drivername="postgresql+psycopg")
        host = (url.host or "").lower().rstrip(".")
        try:
            loopback = ip_address(host).is_loopback
        except ValueError:
            loopback = host == "localhost" or host.endswith(".localhost")
        if cfg.run_mode == "local" and not loopback:
            raise RuntimeError("Local mode requires a loopback PostgreSQL host.")
        if cfg.run_mode == "hosted" and (not host or loopback or host.startswith("/")):
            raise RuntimeError("Hosted mode requires the hosted PostgreSQL host in DATABASE_URL.")
        if cfg.run_mode == "hosted" and url.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
            url = url.update_query_dict({"sslmode": "require"})
        connect_args = {"connect_timeout": 5}
        if cfg.vercel:
            # Keep one idle connection per instance. Overflow is discarded on return.
            return create_engine(url, pool_size=1, max_overflow=-1, pool_pre_ping=True,
                                 pool_recycle=120, hide_parameters=True,
                                 connect_args=connect_args | {"prepare_threshold": None})
        return create_engine(url, pool_pre_ping=True, pool_size=4, max_overflow=4,
                             connect_args=connect_args, hide_parameters=True)
    except (ArgumentError, ValueError, OSError):
        raise RuntimeError("DATABASE_URL must be a valid PostgreSQL connection string") from None


def sql(db, query, **values):
    return db.execute(text(query), values)


def one(db, query, **values):
    return sql(db, query, **values).mappings().first()


def many(db, query, **values):
    return [dict(row) for row in sql(db, query, **values).mappings()]


def routing_lock(db):
    sql(db, "select pg_advisory_xact_lock(12983317, 1)")

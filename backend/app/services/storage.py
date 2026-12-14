import hashlib
import hmac
import logging
import time
from functools import lru_cache
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import settings

log = logging.getLogger(__name__)


def validate_path(path):
    relative = PurePosixPath(path)
    if (not path.startswith(settings().storage_prefix) or ".." in relative.parts
            or "\\" in path or str(relative) != path):
        raise ValueError("Invalid CivicPulse object path")


def local_path(path):
    validate_path(path)
    return settings().runtime_dir / "media" / path


@lru_cache(maxsize=1)
def storage_client():
    # Keep TLS connections warm. Use explicit requests without client cookies.
    return httpx.Client(timeout=12, limits=httpx.Limits(max_keepalive_connections=2,
                                                       keepalive_expiry=20))


def remote(method, endpoint, **kwargs):
    cfg = settings()
    secret = cfg.supabase_secret_key.get_secret_value()
    headers = {"apikey": secret}
    if not secret.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {secret}"
    headers.update(kwargs.pop("headers", {}))
    try:
        request = httpx.Request(method, f"{cfg.supabase_url.rstrip('/')}/storage/v1/{endpoint}",
                                headers=headers, **kwargs)
        response = storage_client().send(request)
        response.raise_for_status()
        return response
    except httpx.HTTPError:
        log.warning("Supabase Storage operation failed (%s)", method)
        raise HTTPException(503, "Image storage is temporarily unavailable.") from None


def upload(path, content):
    validate_path(path)
    cfg = settings()
    if cfg.run_mode == "hosted":
        remote("POST", f"object/{cfg.supabase_storage_bucket}/{quote(path)}",
               content=content, headers={"Content-Type": "image/jpeg", "x-upsert": "false"})
        return
    target = local_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as out:
        out.write(content)


def download(path):
    validate_path(path)
    cfg = settings()
    if cfg.run_mode == "hosted":
        return remote("GET", f"object/authenticated/{cfg.supabase_storage_bucket}/{quote(path)}").content
    try:
        return local_path(path).read_bytes()
    except OSError:
        raise HTTPException(503, "Original evidence is temporarily unavailable.") from None


def cleanup(path):
    try:
        validate_path(path)
        cfg = settings()
        if cfg.run_mode == "hosted":
            remote("DELETE", f"object/{cfg.supabase_storage_bucket}", json={"prefixes": [path]})
        else:
            local_path(path).unlink(missing_ok=True)
    except (HTTPException, OSError, ValueError):
        log.warning("A failed CivicPulse upload could not be cleaned up")


def local_signature(path, expires):
    key = settings().jwt_secret.get_secret_value().encode()
    return hmac.new(key, f"media:{expires}:{path}".encode(), hashlib.sha256).hexdigest()


def signed(path):
    validate_path(path)
    cfg = settings()
    if cfg.run_mode == "hosted":
        response = remote("POST", f"object/sign/{cfg.supabase_storage_bucket}/{quote(path)}",
                          json={"expiresIn": 300})
        suffix = response.json().get("signedURL", "")
        if not suffix.startswith("/object/sign/"):
            raise HTTPException(503, "Image storage did not return a signed link.")
        return f"{cfg.supabase_url.rstrip('/')}/storage/v1{suffix}"
    expires = int(time.time()) + 300
    return f"/api/local-media/{quote(path)}?expires={expires}&signature={local_signature(path, expires)}"

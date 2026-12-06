import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND / ".env", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    run_mode: Literal["hosted", "local"] = "hosted"
    database_url: SecretStr = SecretStr("")
    database_schema: Literal["civicpulse_demo"] = "civicpulse_demo"
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: SecretStr = SecretStr("")
    supabase_storage_bucket: Literal["complaint-images"] = "complaint-images"
    storage_prefix: Literal["civicpulse-demo/"] = "civicpulse-demo/"
    jwt_secret: SecretStr = SecretStr("")
    demo_password: SecretStr = SecretStr("")
    demo_admin_password: SecretStr = SecretStr("")
    guest_demo_mode: bool | None = None
    hosted_wardless_worker_ids: tuple[UUID, ...] = ()
    browser_origin: str = "http://localhost:5173"
    runtime_dir: Path = ROOT / ".runtime"
    vercel: bool = False
    assignment_cron_token_sha256: str = ""

    @property
    def model_dir(self) -> Path:
        return BACKEND / "app/model_assets" if self.vercel else self.runtime_dir / "model"

    @property
    def guest_is_demo(self) -> bool:
        return self.guest_demo_mode if self.guest_demo_mode is not None else self.run_mode == "local"

    @property
    def wardless_worker_ids(self) -> tuple[UUID, ...]:
        return self.hosted_wardless_worker_ids if self.run_mode == "hosted" and self.app_env == "development" else ()

    def check(self):
        missing = []
        if len(self.jwt_secret.get_secret_value()) < 32:
            missing.append("JWT_SECRET (32 characters minimum)")
        if not self.database_url.get_secret_value():
            missing.append("DATABASE_URL")
        if self.app_env == "production" and not self.browser_origin.startswith("https://"):
            missing.append("BROWSER_ORIGIN (HTTPS)")
        if self.run_mode == "hosted":
            if not self.supabase_url.startswith("https://"):
                missing.append("SUPABASE_URL (HTTPS)")
            if not self.supabase_secret_key.get_secret_value():
                missing.append("SUPABASE_SECRET_KEY")
            if not self.supabase_publishable_key:
                missing.append("SUPABASE_PUBLISHABLE_KEY")
        if self.run_mode == "local" and self.app_env != "development":
            missing.append("APP_ENV=development for RUN_MODE=local")
        if self.vercel and (self.app_env != "production" or self.run_mode != "hosted"):
            missing.append("APP_ENV=production and RUN_MODE=hosted for Vercel")
        if self.vercel and not self.runtime_dir.is_relative_to("/tmp"):
            missing.append("RUNTIME_DIR under /tmp for Vercel")
        if missing:
            raise RuntimeError("Configure " + ", ".join(missing) + " in backend/.env")
        if self.guest_is_demo and self.app_env != "development":
            raise RuntimeError("Guest demo mode requires APP_ENV=development.")


@lru_cache
def settings():
    return Settings(_env_file=os.environ.get("CIVICPULSE_ENV_FILE", BACKEND / ".env"))

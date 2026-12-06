"""Provision an isolated, loopback-only PostgreSQL/PostGIS cluster on Windows."""
import argparse
import hashlib
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
PG = RUNTIME / "pgsql"
DATA = RUNTIME / "postgres-data"
LOCAL_ENV = RUNTIME / "local.env"
PACKAGES = {
    "postgres": ("https://get.enterprisedb.com/postgresql/postgresql-17.12-1-windows-x64-binaries.zip",
                 "sha256", "a2cd8a774389347b70be7748ac4a37ef43cb6ee539c5fc3e85ae264b15e4a04c"),
    "postgis": ("https://download.osgeo.org/postgis/windows/pg17/postgis-bundle-pg17-3.7.0x64.zip",
                "md5", "c5af0daa431ced18810fa8778814f73e"),
}
def install_curl_dependencies():
    # The Windows PostGIS bundle omits three transitive dependencies of its curl DLL.
    git = shutil.which("git.exe")
    dlls = ("libbrotlicommon.dll", "libbrotlidec.dll", "libnghttp2-14.dll")
    for dll in dlls:
        target = PG / "bin" / dll
        if target.exists():
            continue
        roots = Path(git).resolve().parents if git else ()
        source = next((root / "mingw64/bin" / dll for root in roots
                       if (root / "mingw64/bin" / dll).is_file()), None)
        if source is None:
            raise RuntimeError("Local PostGIS requires Git for Windows x64 to supply curl dependencies.")
        shutil.copy2(source, target)


def package(name):
    url, algorithm, expected = PACKAGES[name]
    target = RUNTIME / "downloads" / f"{name}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        candidate = target.with_suffix(".part")
        urllib.request.urlretrieve(url, candidate)
        candidate.replace(target)
    with target.open("rb") as source:
        if hashlib.file_digest(source, algorithm).hexdigest() != expected:
            target.unlink()
            raise RuntimeError(f"Checksum verification failed for {name}. Run setup again to redownload.")
    return target


def install():
    if (PG / ".postgis-installed").exists():
        for name in PACKAGES:
            (RUNTIME / "downloads" / f"{name}.zip").unlink(missing_ok=True)
        return
    for name in PACKAGES:
        archive = package(name)
        with ZipFile(archive) as bundle:
            for entry in bundle.infolist():
                parts = Path(entry.filename).parts
                if len(parts) < 2 or parts[1] not in {"bin", "lib", "share"} or entry.is_dir():
                    continue
                if ".." in parts or not (PG.joinpath(*parts[1:])).resolve().is_relative_to(PG.resolve()):
                    raise RuntimeError("Unexpected path in PostgreSQL download")
                out = PG.joinpath(*parts[1:])
                if name == "postgis" and out.name.lower() in {
                    "libpq.dll", "libssl-3-x64.dll", "libcrypto-3-x64.dll",
                    "libiconv-2.dll", "libintl-9.dll",
                } and out.exists():
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(bundle.read(entry))
    (PG / ".postgis-installed").touch()
    for name in PACKAGES:
        (RUNTIME / "downloads" / f"{name}.zip").unlink(missing_ok=True)


def run(program, *args, check=True, detached=False):
    environment = os.environ.copy()
    environment["PATH"] = str(PG / "bin") + os.pathsep + environment["PATH"]
    environment["PROJ_DATA"] = str(PG / "share" / "proj")
    return subprocess.run([PG / "bin" / (program + ".exe"), *map(str, args)], check=check,
                          creationflags=subprocess.CREATE_NO_WINDOW,
                          env=environment, stdout=subprocess.DEVNULL if detached else subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")


def setup():
    if os.name != "nt":
        raise RuntimeError("The portable PostgreSQL setup is for Windows.")
    install()
    install_curl_dependencies()
    if not LOCAL_ENV.exists():
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", 55432))
            except OSError:
                sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        password = secrets.token_urlsafe(32)
        demo_password = secrets.token_urlsafe(32)
        if (DATA / "PG_VERSION").exists():
            raise RuntimeError("Local cluster exists and its local.env credentials are missing.")
        with tempfile.NamedTemporaryFile(mode="w", dir=RUNTIME, delete=False) as secret_file:
            secret_file.write(password)
        try:
            result = run("initdb", "-D", DATA, "-U", "civicpulse", "--auth=scram-sha-256",
                         "--encoding=UTF8", "--locale=C", f"--pwfile={secret_file.name}", check=False)
            if result.returncode:
                raise RuntimeError(f"PostgreSQL initialization failed.\n{result.stdout}")
        finally:
            Path(secret_file.name).unlink(missing_ok=True)
        with (DATA / "postgresql.conf").open("a", encoding="utf-8") as cfg:
            cfg.write(f"\nlisten_addresses = '127.0.0.1'\nport = {port}\n")
        LOCAL_ENV.write_text(
            f"RUN_MODE=local\nAPP_ENV=development\n"
            f"DATABASE_URL=postgresql://civicpulse:{password}@127.0.0.1:{port}/postgres\n"
            f"JWT_SECRET={secrets.token_urlsafe(48)}\nDEMO_PASSWORD={demo_password}\n", encoding="utf-8")
    print("Local PostgreSQL/PostGIS files are ready.")


def start():
    if not LOCAL_ENV.exists():
        raise RuntimeError("Run setup.ps1 -Local to prepare PostgreSQL.")
    if run("pg_ctl", "-D", DATA, "status", check=False).returncode == 0:
        return
    result = run("pg_ctl", "-D", DATA, "start", "-l", RUNTIME / "postgres.log", "-w", "-t", "25",
                 check=False, detached=True)
    if result.returncode:
        raise RuntimeError("Local PostgreSQL failed to start. See .runtime/postgres.log.")


def stop():
    if DATA.exists() and run("pg_ctl", "-D", DATA, "status", check=False).returncode == 0:
        run("pg_ctl", "-D", DATA, "stop", "-m", "fast", "-w", "-t", "20")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("setup", "start", "stop"))
    action = parser.parse_args().action
    {"setup": setup, "start": start, "stop": stop}[action]()

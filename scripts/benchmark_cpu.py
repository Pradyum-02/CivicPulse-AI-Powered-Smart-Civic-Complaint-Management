"""Measure process CPU and elapsed milliseconds against a seeded local installation."""
import sys
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ai.evidence import intake_assessment, visual_signature
from app.ai.images import photo_from_bytes
from app.core.config import settings
from app.main import app
from app.seed import fixture_photo


def measure(name, count, action):
    samples = []
    for _ in range(3):
        start, clock = process_time(), perf_counter()
        for _ in range(count):
            action()
        samples.append(((process_time() - start) * 1000, (perf_counter() - clock) * 1000))
    cpu, wall = map(median, zip(*samples))
    print(f"{name:36} {count:4} {cpu:10.1f} {wall:10.1f}", flush=True)


def boot():
    with TestClient(app):
        pass


def main():
    cfg = settings()
    if cfg.run_mode != "local" or cfg.app_env != "development":
        raise SystemExit("Select the standalone local development profile.")
    raw = fixture_photo(37)
    photo = photo_from_bytes(raw, "image/png")
    print(f"{'batch':36}    n     CPU ms    wall ms")
    measure("lifespan", 1, boot)
    with TestClient(app) as client:
        def get(path):
            client.get("/api/" + path).raise_for_status()

        measure("health", 40, lambda: get("health"))
        client.post("/api/auth/login", json={
            "login_id": "demo-admin", "password": cfg.demo_password.get_secret_value()
        }).raise_for_status()
        try:
            paths = ["admin/reports?page_size=100", "catalog", "admin/metrics", "admin/workers"]
            for path in paths:
                measure(path, 30, lambda path=path: get(path))
            measure("dashboard", 30, lambda: [get(path) for path in paths])
        finally:
            client.post("/api/auth/logout").raise_for_status()
        measure("preview", 50, lambda: photo_from_bytes(raw, "image/png"))
        classifier = app.state.classifier
        if classifier.model is None:
            raise SystemExit("Missing CLIP model")
        intake_assessment(classifier, photo)
        measure("intake", 5, lambda: intake_assessment(classifier, photo))
        road = cfg.runtime_dir / "qa/automation/roads-before.jpg"
        if road.exists():
            data = road.read_bytes()

            def full():
                image = photo_from_bytes(data, "image/jpeg")
                return image.jpeg, image.sha256, image.fingerprint, visual_signature(image)

            measure("storage preparation", 100, full)


if __name__ == "__main__":
    main()

from concurrent.futures import ThreadPoolExecutor

import httpx
from PIL import Image

from app.ai.images import Classifier, Photo, fingerprint
from app.services import storage


def test_classifier_loads_once_per_instance(tmp_path, monkeypatch):
    calls = []
    model = object()
    classifier = Classifier(tmp_path)
    monkeypatch.setattr(classifier, "_load", lambda directory: calls.append(directory) or model)
    assert not calls
    with ThreadPoolExecutor(8) as threads:
        assert list(threads.map(lambda _: classifier.model, range(32))) == [model] * 32
    assert calls == [tmp_path]


def test_preview_defers_storage_work():
    image = Image.new("RGB", (64, 64))
    photo = Photo(image, "digest")
    assert "fingerprint" not in vars(photo) and "jpeg" not in vars(photo)
    assert photo.fingerprint == fingerprint(image)
    assert photo.jpeg.startswith(b"\xff\xd8")
    assert photo.jpeg is photo.jpeg


def test_storage_connection_reuse_never_forwards_cookies(monkeypatch):
    from app.core.config import Settings

    config = Settings(_env_file=None, run_mode="hosted", supabase_url="https://example.invalid",
                      supabase_secret_key="sb_secret_test")
    monkeypatch.setattr(storage, "settings", lambda: config)
    seen = []

    def handle(request):
        assert "cookie" not in request.headers
        assert request.headers["apikey"] == "sb_secret_test"
        assert request.headers["x-upsert"] == "false"
        seen.append(request.content)
        return httpx.Response(200, headers={"Set-Cookie": "session=private; Path=/"})

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        monkeypatch.setattr(storage, "storage_client", lambda: client)
        for data in (b"first", b"second"):
            storage.upload("civicpulse-demo/test.jpg", data)
    assert seen == [b"first", b"second"]


def test_scheduler_only_wakes_for_candidates():
    from app.core.config import ROOT, settings
    from app.core.db import engine

    assert settings().run_mode == "local"
    source = (ROOT / "supabase/production_assignment_cron.sql").read_text(encoding="utf8")
    gate = source.split("and exists (", 1)[1].split(");", 1)[0]
    gate = gate.replace("civicpulse_demo.", "")
    query = f"""with reports(status,assigned_worker_id,follows_duplicate,department_id,ward_id,is_demo)
                   as (values (%s::text,%s::int,%s::bool,1,2,true)),
                   departments(id,active) as (values (1,%s::bool)),
                   users(id,role,department_id,ward_id,is_demo,active,capacity)
                     as (values (1,'worker',1,2,true,true,1)),
                   wards(code) as (values ('DEMO-A')),
                   assignments(worker_id,ended_at) as (select 1,now() where false)
                select exists ({gate})"""
    with engine().connect() as db:
        for status in ("submitted", "reopened"):
            assert db.exec_driver_sql(query, (status, None, False, True)).scalar()
        for args in (("submitted", 1, False, True), ("submitted", None, True, True),
                     ("assigned", None, False, True), ("reopened", None, False, False)):
            assert not db.exec_driver_sql(query, args).scalar()

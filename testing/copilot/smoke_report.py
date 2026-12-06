import json
import time
from pathlib import Path

import httpx

RESULTS = Path(__file__).resolve().parents[1] / "results"
RESULTS.mkdir(parents=True, exist_ok=True)

for name, url in {
    "frontend": "https://civicpulse-smart-civic.vercel.app/",
    "backend_health": "https://civicpulse-smart-api.vercel.app/api/health",
}.items():
    start = time.perf_counter()
    response = httpx.get(url, timeout=30)
    elapsed_ms = (time.perf_counter() - start) * 1000
    record = {
        "target": name,
        "url": url,
        "status": response.status_code,
        "latency_ms": round(elapsed_ms, 2),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    print(json.dumps(record))
    (RESULTS / f"{name}_smoke.json").write_text(json.dumps(record, indent=2), encoding="utf-8")

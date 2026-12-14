import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "testing" / "results"
TARGETS = (1, 5, 10, 25, 50, 100, 250, 500)
PERCENTILES = ("p(50)", "p(90)", "p(95)", "p(99)")


def metric_value(metrics, name, key, default=None):
    return metrics.get(name, {}).get(key, default)


def load_stages():
    selected = {}
    for path in RESULTS.glob("k6_vus_*_stage.json"):
        report = json.loads(path.read_text(encoding="utf-8-sig"))
        target = report["target_vus"]
        metrics = (report.get("k6") or {}).get("metrics") or {}
        duration = metrics.get("http_req_duration", {})
        if (target not in TARGETS or report["exit_code"] != 0
                or not all(p in duration for p in PERCENTILES)):
            continue
        if target not in selected or report["run_id"] > selected[target]["run_id"]:
            selected[target] = report
    missing = sorted(set(TARGETS) - set(selected))
    if missing:
        raise RuntimeError(f"No successful p99-capable stage reports for: {missing}")
    return [selected[target] for target in TARGETS]


def resource_stats(path):
    with path.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))

    def values(field):
        return [float(row[field]) for row in rows if row.get(field)]

    first = next((row.get("timestamp") for row in rows if row.get("timestamp")), None)
    last = next((row.get("timestamp") for row in reversed(rows) if row.get("timestamp")), None)
    duration_seconds = None
    if first and last:
        duration_seconds = round(
            (datetime.fromisoformat(last) - datetime.fromisoformat(first)).total_seconds(), 2
        )
    fields = {
        "api_cpu_percent": "api_cpu_percent",
        "api_rss_mb": "api_rss_mb",
        "postgres_cpu_percent": "postgres_cpu_percent",
        "postgres_rss_mb": "postgres_rss_mb",
        "db_connections": "db_connections",
        "db_active_connections": "db_active_connections",
    }
    stats = {"sample_count": len(rows), "sampled_duration_seconds": duration_seconds,
             "db_query_errors": sum(bool(row.get("db_query_error")) for row in rows),
             "monitor_errors": sum(bool(row.get("monitor_error")) for row in rows)}
    for source, output in fields.items():
        samples = values(source)
        stats[f"{output}_avg"] = round(sum(samples) / len(samples), 2) if samples else None
        stats[f"{output}_max"] = round(max(samples), 2) if samples else None
    return stats


def stage_row(report):
    metrics = report["k6"]["metrics"]
    requests = metrics["http_reqs"]
    total = int(requests["count"])
    failure_rate = float(metrics["http_req_failed"].get("value", 0))
    failed = round(total * failure_rate)
    duration = metrics["http_req_duration"]
    ordinary = metrics.get("http_req_duration{type:ordinary}", {})
    status_counts = {
        name.removeprefix("response_status_"): int(value.get("count", 0))
        for name, value in metrics.items()
        if name.startswith("response_status_") and name != "response_status_other"
    }
    if "response_status_other" in metrics:
        status_counts["other"] = int(metrics["response_status_other"].get("count", 0))
    resource = resource_stats(ROOT / report["resources_file"])
    completed = int(metric_value(metrics, "completed_user_journeys", "count", 0))
    return {
        "stage_run_id": report["run_id"],
        "environment": "isolated local PostgreSQL clone",
        "concurrent_vus": report["target_vus"],
        "ramp_seconds": report["ramp_seconds"],
        "steady_seconds": report["steady_seconds"],
        "ramp_down_seconds": report["ramp_seconds"],
        "max_vus_observed": int(metric_value(metrics, "vus_max", "value", 0)),
        "total_requests": total,
        "successful_requests": total - failed,
        "failed_requests": failed,
        "failure_rate": round(failure_rate, 6),
        "requests_per_second": round(float(requests["rate"]), 4),
        "avg_latency_ms": round(float(duration["avg"]), 2),
        "p50_latency_ms": round(float(duration["p(50)"]), 2),
        "p90_latency_ms": round(float(duration["p(90)"]), 2),
        "p95_latency_ms": round(float(duration["p(95)"]), 2),
        "p99_latency_ms": round(float(duration["p(99)"]), 2),
        "ordinary_p95_latency_ms": round(float(ordinary.get("p(95)", 0)), 2),
        "ai_endpoint_latency_ms": round(float(metric_value(
            metrics, "ai_endpoint_latency", "p(50)", 0
        )), 2),
        "ai_inference_samples": int(metric_value(
            metrics, "completed_ai_analysis_journeys", "count", 0
        )),
        "report_create_latency_ms": round(float(metric_value(
            metrics, "report_create_latency", "p(50)", 0
        )), 2),
        "report_resolution_latency_ms": round(float(metric_value(
            metrics, "resolution_journey_latency", "p(50)", 0
        )), 2),
        "completed_user_journeys": completed,
        "completed_user_journeys_per_second": round(float(metric_value(
            metrics, "completed_user_journeys", "rate", 0
        )), 4),
        "completed_report_resolution_journeys": int(metric_value(
            metrics, "completed_report_resolution_journeys", "count", 0
        )),
        "http_status_counts": status_counts,
        "resource": resource,
        "stage_passed": (report["exit_code"] == 0 and failure_rate < 0.01
                         and float(ordinary.get("p(95)", math.inf)) < 2000),
        "summary_file": report["summary_file"],
        "resources_file": report["resources_file"],
    }


def render_svg(stages):
    width, height = 1000, 760
    left, right = 95, 960
    colors = {"p50": "#4c78a8", "p90": "#f58518", "p95": "#54a24b", "p99": "#e45756"}
    max_latency = max(row["p99_latency_ms"] for row in stages)
    latency_top, latency_bottom = 105, 350
    latency_max = max(100, math.ceil(max_latency / 50) * 50)
    cpu_top, cpu_bottom = 490, 690
    cpu_max = max(100, math.ceil(max(
        row["resource"]["api_cpu_percent_max"] or 0 for row in stages
    ) / 100) * 100)

    def x_pos(index):
        return left + index * (right - left) / (len(stages) - 1)

    def y_pos(value, top, bottom, maximum):
        return bottom - value * (bottom - top) / maximum

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text{font-family:Segoe UI,Arial,sans-serif;fill:#222}.axis{stroke:#888;stroke-width:1}.grid{stroke:#ddd;stroke-width:1}.series{fill:none;stroke-width:3}.dot{stroke:#fff;stroke-width:1.5}</style>',
        '<text x="95" y="34" font-size="22" font-weight="600">Isolated local load test</text>',
        '<text x="95" y="62" font-size="15">End-to-end HTTP latency percentiles by maximum concurrent VUs</text>',
    ]
    for i in range(5):
        value = latency_max * i / 4
        y = y_pos(value, latency_top, latency_bottom, latency_max)
        parts.append(f'<line class="grid" x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}"/>')
        parts.append(f'<text x="{left-12}" y="{y+5:.1f}" font-size="12" text-anchor="end">{value:.0f}</text>')
    parts.extend([
        f'<line class="axis" x1="{left}" y1="{latency_top}" x2="{left}" y2="{latency_bottom}"/>',
        f'<line class="axis" x1="{left}" y1="{latency_bottom}" x2="{right}" y2="{latency_bottom}"/>',
        f'<text x="24" y="230" font-size="13" transform="rotate(-90 24 230)">Latency (ms)</text>',
    ])
    for index, row in enumerate(stages):
        x = x_pos(index)
        parts.append(f'<text x="{x:.1f}" y="{latency_bottom+22}" font-size="12" text-anchor="middle">{row["concurrent_vus"]}</text>')
    for legend_index, (key, color) in enumerate(colors.items()):
        points = [
            (x_pos(index), y_pos(row[f"{key}_latency_ms"], latency_top, latency_bottom, latency_max))
            for index, row in enumerate(stages)
        ]
        parts.append(f'<polyline class="series" stroke="{color}" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in points)}"/>')
        for x, y in points:
            parts.append(f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>')
        legend_x = left + legend_index * 120
        parts.append(f'<line x1="{legend_x}" y1="83" x2="{legend_x+24}" y2="83" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x+30}" y="88" font-size="12">{key}</text>')

    parts.extend([
        '<text x="95" y="420" font-size="15">Peak API process CPU sample (psutil percent; can exceed 100% across cores)</text>',
    ])
    for i in range(5):
        value = cpu_max * i / 4
        y = y_pos(value, cpu_top, cpu_bottom, cpu_max)
        parts.append(f'<line class="grid" x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}"/>')
        parts.append(f'<text x="{left-12}" y="{y+5:.1f}" font-size="12" text-anchor="end">{value:.0f}</text>')
    parts.extend([
        f'<line class="axis" x1="{left}" y1="{cpu_top}" x2="{left}" y2="{cpu_bottom}"/>',
        f'<line class="axis" x1="{left}" y1="{cpu_bottom}" x2="{right}" y2="{cpu_bottom}"/>',
        '<text x="95" y="730" font-size="12">Target VUs (each stage ramped up and down; all user-journey counters completed)</text>',
    ])
    cpu_points = [
        (x_pos(index), y_pos(row["resource"]["api_cpu_percent_max"] or 0, cpu_top, cpu_bottom, cpu_max))
        for index, row in enumerate(stages)
    ]
    parts.append(f'<polyline class="series" stroke="#7b61a8" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in cpu_points)}"/>')
    for index, (x, y) in enumerate(cpu_points):
        parts.append(f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#7b61a8"/>')
        parts.append(f'<text x="{x:.1f}" y="{cpu_bottom+22}" font-size="12" text-anchor="middle">{stages[index]["concurrent_vus"]}</text>')
    parts.append('<line x1="760" y1="420" x2="784" y2="420" stroke="#7b61a8" stroke-width="3"/>')
    parts.append('<text x="790" y="425" font-size="12">API peak CPU</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def main():
    reports = load_stages()
    stages = [stage_row(report) for report in reports]
    if not all(row["stage_passed"] for row in stages):
        raise RuntimeError("One or more selected stages did not meet pass criteria.")
    peak_rate = max(row["completed_user_journeys_per_second"] for row in stages)
    modeled_daily = round(peak_rate * 86_400)
    scenario_users = []
    for daily_users in (1_000, 10_000, 50_000, 100_000):
        scenario_users.append({
            "daily_users": daily_users,
            "required_journeys_per_second_if_uniform_24h": round(daily_users / 86_400, 6),
            "share_of_local_24h_rate_projection_percent": round(
                daily_users / modeled_daily * 100, 2
            ),
            "production_capacity_claim": False,
        })
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": "isolated local clone of local development PostgreSQL; not staging or production",
        "load_test_method": "k6 staged ramp-up/steady/ramp-down; one synthetic journey per VU; local loopback clients",
        "pass_criteria": {"failed_http_request_rate_below": 0.01,
                          "ordinary_request_p95_ms_below": 2000},
        "maximum_tested_concurrent_vus": max(row["concurrent_vus"] for row in stages),
        "maximum_tested_sustainable_concurrent_vus": {
            "value": 500,
            "qualification": "short staged test with 60-second steady plateau; not a long-duration soak",
        },
        "daily_user_scenarios": {
            "method": "Arithmetic extrapolation of the highest measured completed-journey rate to 24h; not validated production capacity.",
            "measured_local_journey_rate_per_second": round(peak_rate, 4),
            "modeled_local_journeys_per_day": modeled_daily,
            "production_capacity_claim": False,
            "scenarios": scenario_users,
        },
        "1000_vu_stage": {
            "status": "not_run",
            "reason": "After the 500-VU stage, only 2.4 GiB of physical memory was free; doubling local VUs was not considered a safe resource escalation.",
        },
        "stages": stages,
    }
    json_path = RESULTS / "summary.json"
    csv_path = RESULTS / "summary.csv"
    svg_path = RESULTS / "load_performance.svg"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    columns = [
        "concurrent_vus", "ramp_seconds", "steady_seconds", "ramp_down_seconds",
        "max_vus_observed", "total_requests", "successful_requests",
        "failed_requests", "failure_rate", "requests_per_second", "avg_latency_ms",
        "p50_latency_ms", "p90_latency_ms", "p95_latency_ms", "p99_latency_ms",
        "ordinary_p95_latency_ms", "ai_endpoint_latency_ms", "ai_inference_samples",
        "report_create_latency_ms", "report_resolution_latency_ms",
        "completed_user_journeys", "completed_user_journeys_per_second",
        "completed_report_resolution_journeys",
        "api_cpu_percent_max", "api_rss_mb_max", "postgres_cpu_percent_max",
        "postgres_rss_mb_max", "db_connections_max", "db_active_connections_max",
        "http_status_counts", "stage_passed", "stage_run_id",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for row in stages:
            flat = {key: value for key, value in row.items() if key != "resource"}
            flat.update(row["resource"])
            flat["http_status_counts"] = json.dumps(row["http_status_counts"], sort_keys=True)
            writer.writerow({key: flat.get(key, "") for key in columns})
    svg_path.write_text(render_svg(stages), encoding="utf-8")
    print(json.dumps({"stages": len(stages), "csv": str(csv_path),
                      "json": str(json_path), "graph": str(svg_path),
                      "modeled_local_daily_journeys": modeled_daily}, indent=2))


if __name__ == "__main__":
    main()

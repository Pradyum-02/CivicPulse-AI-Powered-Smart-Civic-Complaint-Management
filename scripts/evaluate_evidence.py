"""Download attributed evaluation fixtures and measure the shipped local pipeline."""

import argparse
import json
import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from sys import path

import httpx
from fastapi import HTTPException
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
path.insert(0, str(ROOT / "backend"))

from app.ai.evidence import intake_assessment, perceptual_match, verify_repair, visual_signature
from app.ai.images import Classifier, photo_from_bytes

MANIFEST = Path(__file__).with_name("evaluation_sources.json")


def fetch(directory, source):
    dest = directory / (source["name"] + ".jpg")
    if not dest.is_file():
        response = httpx.get(source["thumbnail"], follow_redirects=True, timeout=30)
        response.raise_for_status()
        image = ImageOps.exif_transpose(Image.open(BytesIO(response.content))).convert("RGB")
        image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
        image.save(dest, quality=92)


def prepare(directory, manifest):
    directory.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as workers:
        list(workers.map(lambda source: fetch(directory, source), manifest["sources"]))
    for source in manifest["sources"]:
        if not source.get("crops"):
            continue
        with Image.open(directory / (source["name"] + ".jpg")) as photo:
            for name, box in source["crops"].items():
                photo.crop(tuple(box)).save(directory / name, quality=96)
    for name, color in (("black", 0), ("white", 255), ("blank", 125), ("spot", 250)):
        image = Image.new("RGB", (640, 480), (color,) * 3)
        if name == "spot":
            ImageDraw.Draw(image).ellipse((265, 185, 374, 294), fill="black")
        image.save(directory / (name + ".png"))
    (directory / "corrupt.jpg").write_bytes(b"\xff\xd8\xff\xe0malformed")
    with Image.open(directory / "pothole-3.jpg") as photo:
        photo.filter(ImageFilter.GaussianBlur(20)).save(directory / "blur.jpg", quality=95)
        ImageEnhance.Brightness(photo).enhance(.38).save(directory / "dim-pothole.jpg", quality=92)
        photo.resize((420, 315)).save(directory / "duplicate.jpg", quality=62)


def read(directory, name):
    return photo_from_bytes((directory / name).read_bytes(),
                            "image/png" if name.endswith(".png") else "image/jpeg")


def measures(rows, key):
    labels = sorted({row["expected"] for row in rows if row["expected"] != "invalid"})
    civic = [row for row in rows if row["expected"] in labels]
    invalid = [row for row in rows if row["expected"] == "invalid"]
    kept = [row for row in civic if row[key] in labels]
    correct = sum(row[key] == row["expected"] for row in civic)
    def accepted(row):
        if key == "baseline":
            return row[key] not in {"unsupported", "invalid"}
        return row["decision"] == "accepted"

    false_accept = sum(accepted(row) for row in invalid)
    f1, precisions, recalls = [], [], []
    for label in labels:
        true_positive = sum(row[key] == row["expected"] == label for row in rows)
        precision = true_positive / max(1, sum(row[key] == label for row in rows))
        recall = true_positive / max(1, sum(row["expected"] == label for row in rows))
        precisions.append(precision)
        recalls.append(recall)
        f1.append(2 * precision * recall / max(precision + recall, 1e-12))
    return {"civic_count": len(civic), "invalid_count": len(invalid), "correct_civic": correct,
            "accepted_civic": len(kept), "classification_accuracy": correct / len(civic),
            "macro_precision": statistics.mean(precisions), "macro_recall": statistics.mean(recalls),
            "macro_f1": statistics.mean(f1), "invalid_rejected": len(invalid) - false_accept,
            "invalid_rejection_rate": 1 - false_accept / len(invalid),
            "false_accept_rate": false_accept / len(invalid),
            "false_reject_rate": 1 - sum(accepted(row) for row in civic) / len(civic)}


def latency(rows, key):
    times = sorted(row[key] for row in rows)
    return {"median": statistics.median(times), "p95": times[math.ceil(.95 * len(times)) - 1]}


def evaluate(directory, manifest):
    classifier = Classifier(ROOT / ".runtime/model")
    if classifier.model is None:
        raise SystemExit("Install the local ONNX model before running the evaluation.")
    rows = []
    for name, expected in manifest["holdout"].items():
        try:
            photo = read(directory, name)
        except HTTPException:
            rows.append({"file": name, "expected": expected, "baseline": "invalid", "current": "invalid",
                         "decision": "decode_rejection", "secondary": False, "baseline_ms": 0, "current_ms": 0})
            continue
        start = time.perf_counter()
        baseline = classifier.assess(photo)
        elapsed = 1000 * (time.perf_counter() - start)
        start = time.perf_counter()
        current = intake_assessment(classifier, photo)
        rows.append({"file": name, "expected": expected,
                     "baseline": baseline["predicted_label"] if baseline["decision"] == "suggested" else baseline["decision"],
                     "current": current["predicted_label"] if current["decision"] == "accepted" else current["decision"],
                     "decision": current["decision"], "secondary": current["details"].get("secondary", False),
                     "baseline_ms": round(elapsed, 2), "current_ms": round(1000 * (time.perf_counter() - start), 2)})
    duplicates = []
    for left, right, expected in manifest["duplicate_pairs"]:
        a, b = read(directory, left), read(directory, right)
        same = a.sha256 == b.sha256 or perceptual_match(a, visual_signature(a), b.fingerprint, visual_signature(b))
        duplicates.append({"files": [left, right], "expected": expected, "matched": same})
    repairs = []
    for before, after, category, expected, kind in manifest["repair_pairs"]:
        a, b = read(directory, before), read(directory, after)
        start = time.perf_counter()
        outcome = verify_repair(classifier, a.jpeg, b, category, a.sha256)
        repairs.append({"files": [before, after], "category": category, "pair_type": kind,
                        "expected": expected, "decision": outcome["decision"],
                        "elapsed_ms": round(1000 * (time.perf_counter() - start), 2)})
    return {"baseline": measures(rows, "baseline"), "current": measures(rows, "current"),
            "baseline_cpu_ms": latency(rows, "baseline_ms"), "current_cpu_ms": latency(rows, "current_ms"),
            "intake": rows, "duplicate_pairs": duplicates, "repair_pairs": repairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT / ".runtime/qa/automation")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prepare(args.directory, manifest)
    if not args.prepare_only:
        results = evaluate(args.directory, manifest)
        (args.directory / "evaluation.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

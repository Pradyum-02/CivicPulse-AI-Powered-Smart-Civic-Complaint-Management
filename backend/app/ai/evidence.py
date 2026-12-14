"""Image quality, perceptual similarity and same-scene verification."""

from PIL import Image, ImageOps

from .images import PROMPTS, distance, photo_from_bytes

MODEL = "CLIP ViT-B/32 (ONNX int8) + OpenCV"
ISSUES = {
    "garbage": ("a cleared roadside where dumped rubbish has been removed", "a heap of dumped rubbish on a roadside"),
    "mixed_waste": ("clean separate recycling and food waste containers", "mixed food waste and plastic garbage in one bin"),
    "missed_pickup": ("an emptied street rubbish collection point", "uncollected full rubbish bags at a rubbish pickup point"),
    "waste_burning": ("a clean outdoor site with no burning waste or smoke", "garbage burning outdoors with fire, ash or smoke"),
    "public_toilet": ("clean and intact public toilet facilities", "a dirty broken public toilet with visible damage or litter"),
    "pothole": ("an intact paved asphalt road surface with a filled pothole or road patch", "a road surface with an open deep pothole"),
    "water_leak": ("a repaired water pipe or dry road at the site of a repaired leak", "water visibly leaking from a pipe or pooling on the road"),
    "sewage": ("an unobstructed clean drain or a dry roadside sewer cover", "a blocked drain overflowing with dirty wastewater"),
}
INTAKE_PROMPTS = {category: prompt for category, prompt in PROMPTS.items() if category != "other"} | {
    "pothole": "a photograph of a pothole, a cavity in a damaged asphalt road",
    "garbage": "a photograph of illegally dumped litter, trash or a pile of rubbish outdoors",
    "missed_pickup": "uncollected tied household rubbish bags waiting beside a curb for collection",
    "sewage": "a photograph of a blocked or overflowing drain filled with dirty water and rubbish",
    "person": "a portrait or selfie of a person, family, or pets",
    "object": "a close up of a household item, food, or an indoor room",
    "landscape": "an ordinary outdoor scene, road or building with no visible civic issue",
    "graphic": "a screenshot, text page, drawing, solid background or artificial geometric design",
}


def result(decision, explanation, *, label=None, score=None, **details):
    return {"model_name": MODEL, "predicted_label": label, "confidence": score,
            "decision": decision, "details": {"explanation": explanation, **details}}


def summary(outcome):
    return {"decision": outcome["decision"], "predicted_label": outcome["predicted_label"],
            "explanation": outcome["details"].get("explanation")}


def gray(image, limit):
    import numpy as np

    sample = image.copy()
    sample.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    return np.asarray(sample.convert("L"))


def quality(photo):
    import cv2
    import numpy as np

    sample = gray(photo.image, 384)
    low, high = np.percentile(sample, [5, 95])
    prob = np.bincount(sample.ravel(), minlength=256) / sample.size
    nonzero = prob[prob > 0]
    entropy = float(-np.sum(nonzero * np.log2(nonzero)))
    laplacian = float(cv2.Laplacian(sample, cv2.CV_32F).var())
    edge_mask = cv2.Canny(sample, 30, 90) > 0
    coverage = float(np.mean([np.mean(tile) >= .012 for row in np.array_split(edge_mask, 4)
                              for tile in np.array_split(row, 4, axis=1)]))
    edges = float(edge_mask.mean())
    measures = {"contrast": float(high - low), "entropy": entropy, "edge_density": edges,
                "edge_coverage": coverage, "laplacian": laplacian}
    if high - low < 10 and entropy < 2.4:
        return result("invalid", "The photo has too little visible detail. Retake it with clearer lighting.",
                      quality=measures)
    if (entropy < 3.0 and coverage < .25) or (edges < .009 and coverage < .1875):
        return result("invalid", "The photo does not show enough scene detail. Include the issue and surroundings.",
                      quality=measures)
    if laplacian < 14 and edges < .023:
        return result("invalid", "The photo is too blurry. Keep the camera steady and focus on the issue.",
                      quality=measures)
    return None


def intake_assessment(classifier, photo):
    import cv2
    import numpy as np

    if invalid := quality(photo):
        return invalid
    if classifier.model is None:
        return result("unavailable", "The image check is temporarily unavailable. Try again shortly.")
    scores = classifier.scores(photo.image, INTAKE_PROMPTS)
    label, runner_up = sorted(scores, key=scores.get, reverse=True)[:2]
    score = scores[label]
    margin = score - scores[runner_up]
    details = {"semantic_scores": scores, "secondary": False}
    if label in ISSUES and score >= .59 and margin >= .19:
        return result("accepted", "The photo shows a recognizable civic issue.", label=label, score=score, **details)
    negative = sum(value for key, value in scores.items() if key not in ISSUES)
    if negative >= .78:
        return result("unsupported", "This photo does not show a recognizable civic issue. Upload another photo.",
                      score=negative, **details)
    candidate = max(ISSUES, key=scores.get)
    # Test if detailed, spatially distinct regions independently support the same label.
    width, height = photo.image.size
    corroborated = []
    for x, y in ((0, 0), (.42, 0), (0, .42), (.42, .42)):
        box = (int(x * width), int(y * height), int((x + .58) * width), int((y + .58) * height))
        crop = photo.image.crop(box)
        sample = gray(crop, 280)
        if np.std(sample) < 11 or np.mean(cv2.Canny(sample, 30, 90) > 0) < .022:
            continue
        regional = classifier.scores(crop, INTAKE_PROMPTS)
        if max(regional, key=regional.get) == candidate and regional[candidate] >= .55:
            corroborated.append(regional[candidate])
    supported = label == candidate and scores[candidate] >= .35 and len(corroborated) >= 2
    details.update(secondary=True, supporting_regions=len(corroborated), regional_scores=corroborated)
    if supported:
        return result("accepted", "The photo shows a recognizable civic issue.",
                      label=candidate, score=scores[candidate], **details)
    return result("uncertain", "The issue is unclear. Upload a closer, sharper photo that includes its surroundings.",
                  label=candidate, score=scores[candidate], **details)


def require_intake(outcome, category):
    from fastapi import HTTPException

    if outcome["decision"] != "accepted":
        code = 503 if outcome["decision"] == "unavailable" else 422
        raise HTTPException(code, outcome["details"]["explanation"])
    inferred = outcome["predicted_label"]
    if inferred != category:
        raise HTTPException(422, {"message": "The selected category does not match the photo.",
                                  "suggested_category": inferred})


def visual_signature(photo):
    import cv2
    import numpy as np

    small = np.asarray(ImageOps.fit(photo.image.convert("L"), (32, 32)), dtype=np.float32)
    low = cv2.dct(small)[:8, :8].ravel()
    median = np.median(low[1:])
    bits = "".join("1" if value > median else "0" for value in low)
    rgb = np.asarray(photo.image.resize((64, 64)).convert("RGB")) // 64
    palette = np.bincount((rgb[:, :, 0] * 16 + rgb[:, :, 1] * 4 + rgb[:, :, 2]).ravel(), minlength=64)
    return {"phash": f"{int(bits, 2):016x}", "palette": palette.tolist()}


def perceptual_match(photo, signature, prior_hash, prior_signature):
    return bool(prior_hash and prior_signature
                and distance(photo.fingerprint, prior_hash) <= 6
                and distance(signature["phash"], prior_signature["phash"]) <= 8
                and sum(abs(a - b) for a, b in zip(signature["palette"], prior_signature["palette"], strict=True))
                <= 1100)


def scene_matches(before, after):
    import cv2

    left, right = gray(before.image, 840), gray(after.image, 840)
    primary = geometric_match(left, right, cv2.ORB_create(nfeatures=1200), cv2.NORM_HAMMING,
                              ratio=.73, minimum=14, fraction=.48, area=.055)
    if primary["same_scene"]:
        return primary | {"method": "ORB"}
    # Gradient features after local contrast normalization handle changed shadows and viewpoints.
    contrast = cv2.createCLAHE(clipLimit=2.0)
    enhanced = [contrast.apply(frame) for frame in (left, right)]
    sift = cv2.SIFT_create(nfeatures=2000)
    strict = geometric_match(*enhanced, sift, cv2.NORM_L2, ratio=.78, minimum=12, fraction=.50, area=.16)
    if strict["same_scene"]:
        return strict | {"method": "SIFT"}
    broader = geometric_match(*enhanced, sift, cv2.NORM_L2, ratio=.82, minimum=14, fraction=.27, area=.10)
    return broader | {"method": "SIFT"}


def geometric_match(left, right, detector, norm, *, ratio, minimum, fraction, area):
    import cv2
    import numpy as np

    kp_left, desc_left = detector.detectAndCompute(left, None)
    kp_right, desc_right = detector.detectAndCompute(right, None)
    if desc_left is None or desc_right is None or min(len(desc_left), len(desc_right)) < 2:
        return {"matches": 0, "inliers": 0, "coverage": 0.0, "same_scene": False}
    pairs = cv2.BFMatcher(norm).knnMatch(desc_left, desc_right, k=2)
    good = [pair[0] for pair in pairs if len(pair) == 2 and pair[0].distance < ratio * pair[1].distance]
    if len(good) < minimum:
        return {"matches": len(good), "inliers": 0, "coverage": 0.0, "same_scene": False}
    source = np.float32([kp_left[m.queryIdx].pt for m in good])
    target = np.float32([kp_right[m.trainIdx].pt for m in good])
    matrix, mask = cv2.findHomography(source, target, cv2.USAC_MAGSAC, 4.0)
    if matrix is None or mask is None:
        return {"matches": len(good), "inliers": 0, "coverage": 0.0, "same_scene": False}
    inliers = mask.ravel().astype(bool)
    count = int(inliers.sum())
    if count < 4:
        return {"matches": len(good), "inliers": count, "coverage": 0.0, "same_scene": False}
    area_left = cv2.contourArea(cv2.convexHull(source[inliers])) / left.size
    area_right = cv2.contourArea(cv2.convexHull(target[inliers])) / right.size
    coverage = min(area_left, area_right)
    return {"matches": len(good), "inliers": count, "coverage": coverage,
            "same_scene": count >= minimum and count / len(good) >= fraction and coverage >= area}


def verify_repair(classifier, original_jpeg, after, category, original_sha):
    import numpy as np

    if invalid := quality(after):
        return invalid
    before = photo_from_bytes(original_jpeg, "image/jpeg")
    original = np.asarray(ImageOps.fit(before.image, (224, 224)), dtype=np.int16)
    submitted = np.asarray(ImageOps.fit(after.image, (224, 224)), dtype=np.int16)
    near_identical = np.mean(np.max(np.abs(original - submitted), axis=2) > 22) < .025
    if original_sha == after.sha256 or (near_identical and perceptual_match(
            after, visual_signature(after), before.fingerprint, visual_signature(before))):
        return result("reuse", "Upload a new photo showing the completed work. This image closely matches the original.")
    scene = scene_matches(before, after)
    if not scene["same_scene"]:
        return result("uncertain_scene", "Include the original surroundings in your repair photo so the site can be matched.",
                      geometry=scene)
    if classifier.model is None or category not in ISSUES:
        return result("unavailable", "Automatic verification is unavailable for this photo. The complaint remains open.")
    prompts = dict(zip(("cleared", "issue_visible"), ISSUES[category]))
    prompts["unclear"] = "an unclear close-up or an unrelated view with no evidence of the reported repair"
    scores = classifier.scores(after.image, prompts)
    cleared = scores["cleared"] >= .68 and scores["cleared"] - max(scores["issue_visible"], scores["unclear"]) >= .28
    message = ("The photo appears to show the issue cleared. The citizen can now review it."
               if cleared else "The repair is unclear. Take another photo showing the repaired area and its surroundings.")
    return result("verified" if cleared else "uncertain_repair", message, label=category,
                  score=scores["cleared"], geometry=scene, semantic_scores=scores)

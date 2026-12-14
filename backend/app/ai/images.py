import hashlib
import logging
from dataclasses import dataclass
from functools import cached_property, lru_cache
from io import BytesIO
from threading import Lock

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps

MAX_UPLOAD = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
PROMPTS = {
    "garbage": "a public street with a large pile of dumped garbage",
    "mixed_waste": "unsegregated organic and plastic rubbish inside a waste bin",
    "waste_burning": "a pile of trash burning outdoors with visible smoke",
    "public_toilet": "a dirty and damaged public toilet",
    "pothole": "an asphalt road with a deep pothole",
    "water_leak": "clean water leaking from a pipe in a street",
    "sewage": "an overflowing sewage drain with dirty wastewater",
    "other": "an ordinary scene or an unrelated image without a visible civic issue",
}


@dataclass
class Photo:
    image: Image.Image
    sha256: str

    @cached_property
    def jpeg(self):
        out = BytesIO()
        self.image.save(out, "JPEG", quality=86, optimize=True)
        return out.getvalue()

    @cached_property
    def fingerprint(self):
        return fingerprint(self.image)


def fingerprint(image):
    pixels = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).get_flattened_data()
    bits = "".join("1" if pixels[i] > pixels[i + 1] else "0"
                   for i in range(72) if i % 9 != 8)
    return f"{int(bits, 2):016x}"


def distance(left, right):
    return (int(left, 16) ^ int(right, 16)).bit_count()


def photo_from_bytes(raw, mime):
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "Choose a photo smaller than 8 MB.")
    if mime not in FORMATS:
        raise HTTPException(415, "Choose a JPEG, PNG or WebP photo.")
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format != FORMATS[mime]:
                raise HTTPException(415, "The photo content does not match its declared format.")
            if source.width * source.height > MAX_PIXELS or min(source.size) < 32:
                raise HTTPException(422, "Photo dimensions must be at least 32 × 32 and at most 20 megapixels.")
            if getattr(source, "is_animated", False):
                raise HTTPException(422, "Choose a still photo.")
            source.verify()
        with Image.open(BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "This file could not be decoded as a photo.") from None
    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    return Photo(image, hashlib.sha256(raw).hexdigest())


def read_photo(file: UploadFile):
    return photo_from_bytes(file.file.read(MAX_UPLOAD + 1), file.content_type)


class Classifier:
    def __init__(self, directory):
        self.directory = directory
        self.init_lock = Lock()
        self.initialized = False
        self.last_key = None
        self.last_result = None
        self.lock = Lock()

    @property
    def model(self):
        # Health and inference both require a real session. Serialize first use.
        with self.init_lock:
            if not self.initialized:
                try:
                    self._model = self._load(self.directory)
                except Exception:
                    logging.getLogger("civicpulse").exception("CLIP classifier initialization failed.")
                    self._model = None
                self.initialized = True
            return self._model

    def _load(self, directory):
        if not (directory / "model_quantized.onnx").is_file() or not (directory / "tokenizer.json").is_file():
            return
        import onnxruntime as ort
        from tokenizers import Tokenizer

        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        model = ort.InferenceSession(str(directory / "model_quantized.onnx"), options,
                                     providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
        # Only static prompt strings are cached, never images or user decisions.
        self.encode_tokens = lru_cache(maxsize=16)(self._encode_tokens)
        return model

    def _encode_tokens(self, prompts):
        import numpy as np

        tokens = self.tokenizer.encode_batch(list(prompts))
        return {
            "input_ids": np.array([token.ids for token in tokens], dtype=np.int64),
            "attention_mask": np.array([token.attention_mask for token in tokens], dtype=np.int64),
        }

    def assess(self, photo):
        if self.model is None:
            return {"model_name": "manual", "predicted_label": None, "confidence": None,
                    "decision": "manual_review", "details": {"reason": "Local model unavailable"}}
        with self.lock:
            if self.last_key == photo.sha256:
                return self.last_result
            self.last_result = self.predict(photo.image)
            self.last_key = photo.sha256
            return self.last_result

    def predict(self, image):
        scores = self.scores(image, PROMPTS)
        label, next_label = sorted(scores, key=scores.get, reverse=True)[:2]
        score = scores[label]
        decision = "manual_review"
        if score >= 0.60 and score - scores[next_label] >= 0.20:
            decision = "unsupported" if label == "other" else "suggested"
        return {"model_name": "CLIP ViT-B/32 (ONNX int8)", "predicted_label": label,
                "confidence": score, "decision": decision,
                "details": {"threshold": 0.60, "minimum_margin": 0.20, "score_type": "prompt-relative softmax"}}

    def scores(self, image, prompts, text=None):
        import numpy as np

        model = self.model
        resized = ImageOps.fit(image, (224, 224), method=Image.Resampling.BICUBIC)
        pixels = np.asarray(resized, dtype=np.float32) / 255
        pixels = (pixels - np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32))
        pixels /= np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
        logits = model.run(["logits_per_image"],
                           (text if text is not None else self.encode_tokens(tuple(prompts.values())))
                           | {"pixel_values": pixels.transpose(2, 0, 1)[None]})[0][0]
        scores = np.exp(logits - logits.max())
        scores /= scores.sum()
        return {label: float(score) for label, score in zip(prompts, scores, strict=True)}

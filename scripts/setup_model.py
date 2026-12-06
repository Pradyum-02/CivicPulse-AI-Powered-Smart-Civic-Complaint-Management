import hashlib
from pathlib import Path
from urllib.request import urlretrieve

model = Path(__file__).resolve().parents[1] / ".runtime/model"
model.mkdir(parents=True, exist_ok=True)
base = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/d15189d/"
files = {
    "onnx/model_quantized.onnx": (
        "model_quantized.onnx",
        "0898a3facfdb27f0a041e57649b4989cfd094e4a0040d6ae75ed69917dfc7328",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    ),
}

for source, (filename, expected_hash) in files.items():
    path = model / filename
    temp = path.with_suffix(path.suffix + ".part")
    candidate = path if path.exists() else temp
    if not path.exists():
        urlretrieve(base + source, temp)
    with candidate.open("rb") as file:
        actual_hash = hashlib.file_digest(file, "sha256").hexdigest()
    if actual_hash != expected_hash:
        if candidate == temp:
            temp.unlink(missing_ok=True)
        raise RuntimeError(f"Checksum verification failed for {filename}.")
    if candidate == temp:
        temp.replace(path)
print("Local CLIP model is ready.")

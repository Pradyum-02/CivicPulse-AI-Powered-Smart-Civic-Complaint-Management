import hashlib
import shutil
import sys
from pathlib import Path
from urllib.request import Request, urlopen


BASE = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/d15189d/"
FILES = {
    "onnx/model_quantized.onnx": (
        "model_quantized.onnx",
        "0898a3facfdb27f0a041e57649b4989cfd094e4a0040d6ae75ed69917dfc7328",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    ),
}


def verify(path, expected_hash):
    with path.open("rb") as file:
        actual_hash = hashlib.file_digest(file, "sha256").hexdigest()
    if actual_hash != expected_hash:
        raise RuntimeError(f"Checksum verification failed for {path.name}.")


def provision(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for source, (filename, expected_hash) in FILES.items():
        path = directory / filename
        if path.exists():
            verify(path, expected_hash)
            continue
        temp = path.with_suffix(path.suffix + ".part")
        try:
            request = Request(BASE + source, headers={"Cache-Control": "no-cache"})
            with urlopen(request, timeout=60) as response, temp.open("wb") as file:
                shutil.copyfileobj(response, file)
            verify(temp, expected_hash)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    print("Verified CLIP model and tokenizer.")


if __name__ == "__main__":
    provision(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / ".runtime/model")

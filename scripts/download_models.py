"""Fetch pinned model assets into this project using verified TLS and SHA-256."""
import hashlib
import subprocess
from pathlib import Path

MODELS = Path(__file__).resolve().parents[1] / ".runtime/models"
BASE = "https://huggingface.co/"
EMBED = BASE + "Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
GGUF = BASE + "bartowski/Qwen2.5-3B-Instruct-GGUF/resolve/f302c64a2269a69fb27b2f9473b362f5bb8e78d8/"
FILES = {
    "planner.gguf": (GGUF + "Qwen2.5-3B-Instruct-Q4_K_M.gguf", "9c9f56a391a3abbd5b89d0245bf6106081bcc3173119d4229235dd9d23253f94"),
    "model_quantized.onnx": (EMBED + "onnx/model_quantized.onnx", "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"),
    "tokenizer.json": (EMBED + "tokenizer.json", "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"),
}

def checksum(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()

if __name__ == "__main__":
    MODELS.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        path = MODELS / name
        if path.is_file() and checksum(path) == digest:
            continue
        part = path.with_suffix(".part")
        subprocess.run(["curl", "-fL", "--retry", "3", url, "-o", str(part)], check=True)
        if checksum(part) != digest:
            raise SystemExit(f"Checksum mismatch for {name}. Run setup again.")
        part.replace(path)

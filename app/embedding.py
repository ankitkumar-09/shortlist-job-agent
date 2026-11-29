from functools import lru_cache
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from .settings import MODELS

# Mean pooling and L2 normalization match the all-MiniLM-L6-v2 sentence encoder.
@lru_cache(maxsize=1)
def encoder():
    tokenizer = Tokenizer.from_file(str(MODELS / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=192)
    tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(MODELS / "model_quantized.onnx"), options,
                                   providers=["CPUExecutionProvider"])
    return tokenizer, session


def encode(texts):
    tokenizer, session = encoder()
    vectors = []
    for offset in range(0, len(texts), 16):
        tokens = tokenizer.encode_batch(texts[offset:offset + 16])
        ids = np.asarray([t.ids for t in tokens], dtype=np.int64)
        mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
        hidden = session.run(None, {"input_ids": ids, "attention_mask": mask,
                                    "token_type_ids": np.zeros_like(ids)})[0]
        pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        unit = pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
        vectors.extend(unit.astype(np.float32).tolist())
    return vectors


def document_text(title, description):
    return f"{title}. {title}. {description[:4500]}"

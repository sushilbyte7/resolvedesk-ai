"""Sentence embeddings via fastembed (ONNX runtime, no PyTorch).

Model: sentence-transformers/all-MiniLM-L6-v2 (384 dimensions) by default,
configurable with EMBEDDING_MODEL. The model downloads once (~90 MB) into
the fastembed cache on first use; after that everything runs locally.
"""
import os
import threading

from django.conf import settings

_lock = threading.Lock()
_model = None
_load_error = None


def _fix_no_proxy():
    # httpx (used by huggingface_hub) crashes on bracketed IPv6 entries in
    # NO_PROXY such as "[::1]". Strip those entries; localhost stays covered.
    for key in ("NO_PROXY", "no_proxy"):
        value = os.environ.get(key)
        if value and "[" in value:
            kept = [p for p in value.split(",") if "[" not in p]
            os.environ[key] = ",".join(kept)


def get_model():
    """Lazy singleton. Raises if the model cannot be loaded."""
    global _model, _load_error
    if _model is not None:
        return _model
    if _load_error is not None:
        raise _load_error
    with _lock:
        if _model is None and _load_error is None:
            try:
                _fix_no_proxy()
                from fastembed import TextEmbedding

                kwargs = {"model_name": settings.EMBEDDING_MODEL}
                if settings.FASTEMBED_CACHE_DIR:
                    kwargs["cache_dir"] = settings.FASTEMBED_CACHE_DIR
                _model = TextEmbedding(**kwargs)
            except Exception as exc:  # network down, model missing, etc.
                _load_error = exc
                raise
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    model = get_model()
    return [[float(x) for x in vec] for vec in model.embed(texts)]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)

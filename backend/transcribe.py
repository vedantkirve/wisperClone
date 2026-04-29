import os
import tempfile
from faster_whisper import WhisperModel

# Module-level model instance — loaded once at startup, reused for every request.
# Loading per-request would cost ~5s each time.
_model: WhisperModel | None = None


def load_model() -> None:
    global _model
    model_name = os.getenv("WHISPER_MODEL", "large-v3-turbo")
    print(f"[transcribe] loading {model_name} (this takes a moment on first run)...")
    _model = WhisperModel(model_name, device="cpu", compute_type="int8")
    print(f"[transcribe] {model_name} ready")


def transcribe(audio_bytes: bytes) -> str:
    assert _model is not None, "Model not loaded — call load_model() first"

    # Write bytes to a temp file because faster-whisper expects a file path
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(audio_bytes)
        tmp_path = f.name

    try:
        segments, _ = _model.transcribe(tmp_path, language="en")
        text = " ".join(segment.text for segment in segments).strip()
    finally:
        os.unlink(tmp_path)

    print(f"[transcribe] result: {text[:100]}")
    return text
